"""Question 1 (model): machine-learning model of bilateral HS4 trade and
Alberta's model-estimated export potential.

Model: a two-stage "structural gravity + gradient boosting" hybrid.
  Stage 1  Poisson pseudo-maximum-likelihood (PPML) gravity equation on the
           core drivers, with theory-consistent sign restrictions. Being
           log-linear, it extrapolates sensibly to an exporter the size of
           Alberta, which lies outside the range of the seven training
           economies (tree models cannot extrapolate).
  Stage 2  Histogram gradient boosting learns a multiplicative correction to
           stage 1 from all features (non-linearities and interactions),
           fitted on flow / baseline with baseline weights, i.e. by
           minimising the Poisson Pearson chi-square.

Validation: grouped cross-validation, never random row splits.
  * leave-one-exporter-out: every flow of one economy is held out, which
    mimics predicting for a new exporter such as Alberta;
  * country-pair folds: whole exporter-importer pairs are held out.

Outputs (outputs/q1):
  model_cv_metrics.csv            model_feature_importance.csv
  model_cv_pair_totals.csv        model_summary.json
  potential_by_destination.csv    predicted_top10_destinations.csv
  predicted_top10_top5_hs4.csv    potential_sensitivity.csv
  market_products.csv
and data/processed/alberta_potential_hs4.parquet (every destination x HS4).
"""
import json
import warnings

import numpy as np
import pandas as pd
import sklearn
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_poisson_deviance, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import config as C
import data_prep as D
import q1_features as F
import q1_observed as observed

SEED = 0
MU_FLOOR = 1e-3   # US$ millions; keeps flow / baseline finite

BASELINE_FEATURES = ["ln_supply", "ln_demand", "ln_dist", "contig", "comlang",
                     "fta", "ln_gdp_o", "ln_gdp_d", "ln_gdppc_o", "ln_gdppc_d"]
# Signs implied by gravity theory; a baseline coefficient that violates its
# sign is dropped and the equation re-estimated.
SIGNS = {"ln_supply": 1, "ln_demand": 1, "ln_dist": -1, "contig": 1,
         "comlang": 1, "fta": 1}

# Stage-2 settings compared by leave-one-exporter-out cross-validation.
GBM_GRID = [
    {"max_iter": 50, "max_leaf_nodes": 7},
    {"max_iter": 150, "max_leaf_nodes": 7},
    {"max_iter": 50, "max_leaf_nodes": 31},
    {"max_iter": 150, "max_leaf_nodes": 31},
]


# --------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------
class GravityPPML:
    """Sign-restricted PPML gravity equation (the structural benchmark)."""

    def __init__(self, features=BASELINE_FEATURES, signs=SIGNS):
        self.candidates = list(features)
        self.signs = signs

    def fit(self, X, y):
        features = list(self.candidates)
        while True:
            model = make_pipeline(StandardScaler(),
                                  PoissonRegressor(alpha=1e-4, max_iter=3000))
            model.fit(X[features], y)
            coef = dict(zip(features, model[-1].coef_ / model[0].scale_))
            wrong = [f for f in features if coef[f] * self.signs.get(f, 0) < 0]
            if not wrong:
                break
            features = [f for f in features if f not in wrong]
        self.features, self.model, self.coef_ = features, model, coef
        return self

    def predict(self, X):
        return self.model.predict(X[self.features])


class HybridGravityGBM:
    """PPML baseline x gradient-boosted multiplicative correction."""

    def __init__(self, features=F.FEATURES, **gbm_params):
        params = dict(learning_rate=0.05, max_iter=150, max_leaf_nodes=7,
                      min_samples_leaf=50, l2_regularization=1.0,
                      early_stopping=False, random_state=SEED)
        params.update(gbm_params)
        self.features = list(features)
        self.gbm_params = params
        self.baseline = GravityPPML()
        self.gbm = HistGradientBoostingRegressor(
            monotonic_cst=[SIGNS.get(f, 0) for f in self.features], **params)

    def fit(self, X, y):
        self.baseline.fit(X, y)
        mu = np.clip(self.baseline.predict(X), MU_FLOOR, None)
        self.gbm.fit(X[self.features], y / mu, sample_weight=mu)
        return self

    def multiplier(self, X):
        return np.clip(self.gbm.predict(X[self.features]), 0, None)

    def predict(self, X):
        return self.baseline.predict(X) * self.multiplier(X)


def tradable(df):
    """Rows where potential is defined: the exporter sells the product to at
    least one other market and the importer buys it from at least one other
    supplier. All other rows are assigned zero potential."""
    return ((df["supply_x"] > 0) & (df["demand_x"] > 0)).values


def fit_predict(model, train, test):
    """Fit on the tradable rows of `train`; predict `test` (zero elsewhere)."""
    keep = tradable(train)
    model.fit(train[keep], train.loc[keep, F.TARGET].values)
    pred = np.zeros(len(test))
    ok = tradable(test)
    pred[ok] = model.predict(test[ok])
    return pred


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
def top_overlap(frame, y, pred, n):
    """Average number of each pair's true top-n products found in the
    model's top-n for that pair."""
    d = frame[["pair", "hs4"]].assign(y=y, p=pred)
    hits = [len(set(g.nlargest(n, "y")["hs4"]) & set(g.nlargest(n, "p")["hs4"]))
            for _, g in d.groupby("pair")]
    return float(np.mean(hits))


def score(frame, pred):
    y = frame[F.TARGET].values
    p = np.clip(pred, 1e-9, None)
    null = mean_poisson_deviance(y, np.full(len(y), y.mean()))
    totals = frame[["pair"]].assign(y=y, p=pred).groupby("pair").sum()
    return {
        "deviance_explained": 1 - mean_poisson_deviance(y, p) / null,
        "spearman": spearmanr(y, pred)[0],
        "r2_log": r2_score(np.log1p(y * 1e6), np.log1p(pred * 1e6)),
        "top5_products_hit": top_overlap(frame, y, pred, 5),
        "top20_products_hit": top_overlap(frame, y, pred, 20),
        "pair_total_r2_log": r2_score(np.log(totals["y"]), np.log(totals["p"])),
        "pair_total_spearman": spearmanr(totals["y"], totals["p"])[0],
        "predicted_to_actual_total": pred.sum() / y.sum(),
    }


def out_of_fold(frame, make_model, groups):
    pred = np.zeros(len(frame))
    for g in np.unique(groups):
        test = groups == g
        pred[test] = fit_predict(make_model(), frame[~test], frame[test])
    return pred


def pair_folds(frame, n_folds=7):
    """Assign whole exporter-importer pairs to folds."""
    pairs = np.array(sorted(frame["pair"].unique()))
    np.random.RandomState(SEED).shuffle(pairs)
    fold = {p: i % n_folds for i, p in enumerate(pairs)}
    return frame["pair"].map(fold).values


def candidate_models():
    """Every specification compared: the PPML benchmark, then the hybrid at
    each stage-2 setting (same order as GBM_GRID)."""
    candidates = {"PPML gravity (benchmark)": lambda: GravityPPML()}
    for params in GBM_GRID:
        label = "Hybrid PPML + GBM ({max_iter} trees, {max_leaf_nodes} leaves)".format(**params)
        candidates[label] = (lambda p=params: HybridGravityGBM(**p))
    return candidates


def cross_validate(frame):
    schemes = {"leave-one-exporter-out": frame["iso_o"].values,
               "country-pair folds": pair_folds(frame)}
    candidates = candidate_models()

    rows, oof = [], {}
    for scheme, groups in schemes.items():
        for label, make_model in candidates.items():
            pred = out_of_fold(frame, make_model, groups)
            rows.append(dict(scheme=scheme, model=label, **score(frame, pred)))
            oof[(scheme, label)] = pred
            print("  {:<24s} {:<44s} D2={:.3f}".format(
                scheme, label, rows[-1]["deviance_explained"]))
    metrics = pd.DataFrame(rows)

    # Select the stage-2 setting on the exporter hold-out, the scheme closest
    # to the Alberta use case.
    loeo = metrics[(metrics["scheme"] == "leave-one-exporter-out")
                   & metrics["model"].str.startswith("Hybrid")]
    best_label = loeo.sort_values("deviance_explained", ascending=False)["model"].iloc[0]
    best_params = GBM_GRID[list(candidates).index(best_label) - 1]
    metrics["selected"] = metrics["model"] == best_label
    return metrics, best_label, best_params, oof[("leave-one-exporter-out", best_label)]


def permutation_importance(model, frame, n_repeats=3):
    """Rise in Poisson deviance when one feature is shuffled (final model)."""
    frame = frame[tradable(frame)]
    y = frame[F.TARGET].values
    base = mean_poisson_deviance(y, np.clip(model.predict(frame), 1e-9, None))
    rng = np.random.RandomState(SEED)
    rows = []
    for f in F.FEATURES:
        rises = []
        for _ in range(n_repeats):
            shuffled = frame.copy()
            shuffled[f] = rng.permutation(shuffled[f].values)
            p = np.clip(model.predict(shuffled), 1e-9, None)
            rises.append(mean_poisson_deviance(y, p) / base - 1)
        rows.append({"feature": f, "label": F.FEATURE_LABELS[f],
                     "deviance_increase_pct": 100 * float(np.mean(rises))})
    return pd.DataFrame(rows).sort_values("deviance_increase_pct", ascending=False)


# --------------------------------------------------------------------------
# Alberta potential
# --------------------------------------------------------------------------
def destination_names():
    """ISO3 -> display name, matching the names used for observed exports."""
    wb = pd.read_csv(C.RAW / "wb_countries.csv", keep_default_na=False)
    names = dict(zip(wb["iso3"], wb["name"]))
    cimt = D.cimt_countries()
    iso = D.cimt_iso3()
    names.update({iso[c]: n for c, n in zip(cimt["cty"], cimt["country"]) if c in iso})
    return names


def predict_cad(model, frame):
    """Predicted exports in Canadian dollars; zero where potential is undefined."""
    ok = tradable(frame)
    pred = np.zeros(len(frame))
    pred[ok] = model.predict(frame[ok])
    return pred * 1e6 * D.usd_cad(C.TARGET_YEAR)


def alberta_potential(model, frame):
    out = frame[["iso_d", "hs4"]].copy()
    out["country"] = out["iso_d"].map(destination_names())
    out["potential_cad"] = predict_cad(model, frame)   # model-estimated potential
    out["observed_cad"] = frame["observed_usd"] * D.usd_cad(C.TARGET_YEAR)
    return out


def potential_sensitivity(train, frame):
    """Alberta's potential by destination under every candidate specification.

    The candidates score almost equally in cross-validation, so the spread of
    their predictions is a direct measure of how far the estimates depend on
    modelling choices."""
    keep = tradable(train)
    y = train.loc[keep, F.TARGET].values
    totals = {}
    for label, make_model in candidate_models().items():
        model = make_model().fit(train[keep], y)
        totals[label] = (frame[["iso_d"]].assign(v=predict_cad(model, frame))
                         .groupby("iso_d")["v"].sum())
    out = pd.DataFrame(totals)
    out["potential_low_cad"] = out.min(axis=1)
    out["potential_high_cad"] = out.max(axis=1)
    out.insert(0, "country", out.index.map(destination_names()))
    return out.reset_index()


def potential_tables(potential):
    dest, prod = observed.top_tables(potential, "potential_cad")
    # Destination totals use all observed exports, including the special
    # transaction chapters (98-99) that are outside the model's product set.
    obs_by_dest = observed.alberta_exports().groupby("country")["value"].sum()
    dest["observed_cad"] = dest["country"].map(obs_by_dest).fillna(0.0)
    dest["gap_cad"] = dest["potential_cad"] - dest["observed_cad"]
    prod["gap_cad"] = prod["potential_cad"] - prod["observed_cad"]
    prod = prod[["dest_rank", "country", "product_rank", "hs4", "product",
                 "potential_cad", "observed_cad", "gap_cad",
                 "share_of_destination_pct"]]

    all_dest = potential.groupby(["iso_d", "country"], as_index=False)["potential_cad"].sum()
    all_dest["observed_cad"] = all_dest["country"].map(obs_by_dest).fillna(0.0)
    all_dest["gap_cad"] = all_dest["potential_cad"] - all_dest["observed_cad"]
    all_dest = all_dest.sort_values("potential_cad", ascending=False)
    all_dest["potential_rank"] = np.arange(1, len(all_dest) + 1)
    all_dest["observed_rank"] = all_dest["observed_cad"].rank(
        ascending=False, method="first").astype(int)
    return dest, prod, all_dest


def market_products(potential, n_markets=60, n_products=5):
    """Top products by observed exports and by potential for the largest
    markets (used by the dashboard's market explorer)."""
    totals = potential.groupby("iso_d")[["potential_cad", "observed_cad"]].sum()
    markets = totals.max(axis=1).nlargest(n_markets).index
    sub = potential[potential["iso_d"].isin(markets)]
    parts = []
    for basis in ("observed", "potential"):
        top = sub.sort_values(basis + "_cad", ascending=False).groupby("iso_d").head(n_products)
        parts.append(top[top[basis + "_cad"] > 0].assign(basis=basis))
    out = pd.concat(parts, ignore_index=True)
    out["product"] = out["hs4"].map(D.hs_names(4))
    return out[["iso_d", "country", "basis", "hs4", "product", "potential_cad", "observed_cad"]]


def main():
    warnings.filterwarnings("ignore", category=UserWarning)
    train = F.training_frame()
    y = train[F.TARGET].values
    excluded = 100 * y[~tradable(train)].sum() / y.sum()
    print("Training frame: {:,} exporter-importer-HS4 rows ({} pairs, {} products); "
          "{:.2f}% of trade value lies outside the tradable rows".format(
              len(train), train["pair"].nunique(), train["hs4"].nunique(), excluded))

    print("Cross-validation")
    metrics, best_label, best_params, oof = cross_validate(train)
    metrics.to_csv(C.OUT_Q1 / "model_cv_metrics.csv", index=False)
    pair_totals = (train[["iso_o", "iso_d"]]
                   .assign(actual_usd_m=y, predicted_usd_m=oof)
                   .groupby(["iso_o", "iso_d"], as_index=False).sum())
    pair_totals.to_csv(C.OUT_Q1 / "model_cv_pair_totals.csv", index=False)
    print("Selected: {}".format(best_label))

    model = HybridGravityGBM(**best_params)
    keep = tradable(train)
    model.fit(train[keep], y[keep])
    importance = permutation_importance(model, train)
    importance.to_csv(C.OUT_Q1 / "model_feature_importance.csv", index=False)

    frame, notes = F.alberta_frame()
    potential = alberta_potential(model, frame)
    potential.to_parquet(C.PROCESSED / "alberta_potential_hs4.parquet", index=False)
    dest, prod, all_dest = potential_tables(potential)

    market_products(potential).to_csv(C.OUT_Q1 / "market_products.csv", index=False)

    sensitivity = potential_sensitivity(train, frame)
    spread = sensitivity[["country", "potential_low_cad", "potential_high_cad"]]
    dest = dest.merge(spread, on="country", how="left")
    all_dest = all_dest.merge(spread, on="country", how="left")
    sensitivity = sensitivity.sort_values(best_label, ascending=False)
    sensitivity.to_csv(C.OUT_Q1 / "potential_sensitivity.csv", index=False)
    dest.to_csv(C.OUT_Q1 / "predicted_top10_destinations.csv", index=False)
    prod.to_csv(C.OUT_Q1 / "predicted_top10_top5_hs4.csv", index=False)
    all_dest.to_csv(C.OUT_Q1 / "potential_by_destination.csv", index=False)

    summary = {
        "train_year": C.TRAIN_YEAR, "target_year": C.TARGET_YEAR,
        "training_rows": int(len(train)), "training_pairs": int(train["pair"].nunique()),
        "products_hs4": int(train["hs4"].nunique()),
        "selected_model": best_label, "gbm_params": model.gbm_params,
        "baseline_coefficients": {k: round(float(v), 4)
                                  for k, v in model.baseline.coef_.items()},
        "baseline_features_dropped_by_sign_rule": sorted(
            set(BASELINE_FEATURES) - set(model.baseline.features)),
        "alberta_inputs": notes,
        "destinations_scored": int(potential["iso_d"].nunique()),
        "usd_cad": {str(yr): D.usd_cad(yr) for yr in (C.TRAIN_YEAR, C.TARGET_YEAR)},
        "alberta_observed_total_cad": float(potential["observed_cad"].sum()),
        "alberta_potential_total_cad": float(potential["potential_cad"].sum()),
        # The boosting stage is not bit-identical across scikit-learn releases.
        "library_versions": {"scikit-learn": sklearn.__version__,
                             "pandas": pd.__version__, "numpy": np.__version__},
    }
    with open(C.OUT_Q1 / "model_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(metrics.round(3).to_string(index=False))
    print("\nPPML baseline coefficients:", summary["baseline_coefficients"])
    print("Dropped by sign rule:", summary["baseline_features_dropped_by_sign_rule"])
    print("\nTop drivers (permutation importance)")
    print(importance.head(10).round(1).to_string(index=False))
    print("\nAlberta - model-estimated {} export potential vs observed (C$ B)".format(C.TARGET_YEAR))
    print(dest.assign(potential_b=dest["potential_cad"] / 1e9,
                      low_b=dest["potential_low_cad"] / 1e9,
                      high_b=dest["potential_high_cad"] / 1e9,
                      observed_b=dest["observed_cad"] / 1e9)[
        ["rank", "country", "potential_b", "low_b", "high_b", "observed_b"]]
          .round(2).to_string(index=False))
    print("(low_b and high_b: range across the {} specifications compared)".format(
        len(candidate_models())))
    return model, metrics, potential


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    main()
