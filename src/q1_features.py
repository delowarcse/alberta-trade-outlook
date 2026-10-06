"""Question 1 - feature construction for the bilateral HS4 trade model.

One row is an (exporter, importer, HS4 product) triple. The same function
builds the 2024 training frame for the seven model economies and the
prediction frame for Alberta, so both share identical feature definitions.

Leakage control: the supply and demand terms always exclude the bilateral flow
being explained (exporter's sales of the product to *other* markets; importer's
purchases of the product from *other* suppliers).
"""
import itertools

import numpy as np
import pandas as pd

import config as C
import data_prep as D

TARGET = "flow_usd_m"          # bilateral exports, US$ millions

PRODUCT_FEATURES = ["ln_supply", "ln_demand", "ln_world", "exp_share",
                    "imp_share", "ln_rca", "hs_section", "hs2"]
PAIR_FEATURES = ["ln_dist", "contig", "comlang", "fta", "gdppc_gap"]
EXPORTER_FEATURES = ["ln_gdp_o", "ln_gdppc_o", "ln_pop_o", "lpi_o"]
IMPORTER_FEATURES = ["ln_gdp_d", "ln_gdppc_d", "ln_pop_d", "tariff_d",
                     "openness_d", "lpi_d", "urban_d", "internet_d",
                     "life_exp_d", "manuf_share_d", "landlocked_d"]
FEATURES = PRODUCT_FEATURES + PAIR_FEATURES + EXPORTER_FEATURES + IMPORTER_FEATURES

# Expected direction of effect, used as monotonic constraints in the model.
MONOTONE = {"ln_supply": 1, "ln_demand": 1, "ln_dist": -1}

FEATURE_LABELS = {
    "ln_supply": "Exporter supply of product (to other markets)",
    "ln_demand": "Importer demand for product (from other suppliers)",
    "ln_world": "World trade in product",
    "exp_share": "Product share of exporter's exports",
    "imp_share": "Product share of importer's imports",
    "ln_rca": "Exporter revealed comparative advantage",
    "hs_section": "HS section",
    "hs2": "HS chapter",
    "ln_dist": "Distance",
    "contig": "Shared land border",
    "comlang": "Common official language",
    "fta": "Free-trade agreement in force",
    "gdppc_gap": "Income gap (GDP per capita)",
    "ln_gdp_o": "Exporter GDP",
    "ln_gdppc_o": "Exporter GDP per capita",
    "ln_pop_o": "Exporter population",
    "lpi_o": "Exporter logistics performance",
    "ln_gdp_d": "Importer GDP",
    "ln_gdppc_d": "Importer GDP per capita",
    "ln_pop_d": "Importer population",
    "tariff_d": "Importer applied tariff",
    "openness_d": "Importer trade openness",
    "lpi_d": "Importer logistics performance",
    "urban_d": "Importer urbanisation",
    "internet_d": "Importer internet use",
    "life_exp_d": "Importer life expectancy",
    "manuf_share_d": "Importer manufacturing share of GDP",
    "landlocked_d": "Importer landlocked",
}

# HS chapter -> HS section (I to XXI)
_SECTION_END = [5, 14, 15, 24, 27, 38, 40, 43, 46, 49, 63, 67, 70, 71, 83, 85,
                89, 92, 93, 96, 97]


def hs_section(hs2):
    return np.searchsorted(_SECTION_END, np.asarray(hs2, dtype=int)) + 1


# --------------------------------------------------------------------------
# Shared feature engineering
# --------------------------------------------------------------------------
def _add_features(df, exporter_macro, importer_macro):
    """`df` needs: iso_o, iso_d, hs4, supply_x, demand_x, exp_tot_x, imp_tot_x,
    world_k, world_tot, dist, contig, comlang, fta."""
    df["ln_supply"] = np.log1p(df["supply_x"])
    df["ln_demand"] = np.log1p(df["demand_x"])
    df["ln_world"] = np.log(df["world_k"])
    df["exp_share"] = df["supply_x"] / df["exp_tot_x"]
    df["imp_share"] = df["demand_x"] / df["imp_tot_x"]
    df["ln_rca"] = np.log1p(df["exp_share"] / (df["world_k"] / df["world_tot"]))
    df["hs2"] = df["hs4"].str[:2].astype(int)
    df["hs_section"] = hs_section(df["hs2"])
    df["ln_dist"] = np.log(df["dist"])

    o = exporter_macro.set_index("iso3")
    d = importer_macro.set_index("iso3")
    for side, m in (("o", o), ("d", d)):
        key = df["iso_" + side]
        df["ln_gdp_" + side] = np.log(key.map(m["gdp"]))
        df["ln_gdppc_" + side] = np.log(key.map(m["gdp_pc"]))
        df["ln_pop_" + side] = np.log(key.map(m["pop"]))
        df["lpi_" + side] = key.map(m["lpi"])
    for col in ("tariff", "openness", "urban", "internet", "life_exp",
                "manuf_share", "landlocked"):
        df[col + "_d"] = df["iso_d"].map(d[col])
    df["gdppc_gap"] = (df["ln_gdppc_o"] - df["ln_gdppc_d"]).abs()
    return df


def _importer_macro(year):
    return D.wdi(year).merge(D.geo_cities()[["iso3", "landlocked"]], on="iso3", how="left")


def _world_totals(exports):
    world_k = exports.groupby("hs4")["value_usd"].sum()
    return world_k, float(world_k.sum())


# --------------------------------------------------------------------------
# Training frame: flows among the seven model economies, TRAIN_YEAR
# --------------------------------------------------------------------------
def training_frame():
    exports, imports, flows = D.baci()
    world_k, world_tot = _world_totals(exports)
    products = sorted(world_k.index)
    pairs = list(itertools.permutations(C.MODEL_COUNTRIES, 2))

    df = pd.DataFrame(
        [(o, d, k) for (o, d) in pairs for k in products],
        columns=["iso_o", "iso_d", "hs4"])
    df = df.merge(flows.rename(columns={"value_usd": "flow"}), how="left",
                  on=["iso_o", "iso_d", "hs4"])
    df = df.merge(exports.rename(columns={"iso3": "iso_o", "value_usd": "supply"}),
                  how="left", on=["iso_o", "hs4"])
    df = df.merge(imports.rename(columns={"iso3": "iso_d", "value_usd": "demand"}),
                  how="left", on=["iso_d", "hs4"])
    df[["flow", "supply", "demand"]] = df[["flow", "supply", "demand"]].fillna(0.0)

    pair_flow = df.groupby(["iso_o", "iso_d"])["flow"].transform("sum")
    df["supply_x"] = (df["supply"] - df["flow"]).clip(lower=0)
    df["demand_x"] = (df["demand"] - df["flow"]).clip(lower=0)
    df["exp_tot_x"] = df["iso_o"].map(exports.groupby("iso3")["value_usd"].sum()) - pair_flow
    df["imp_tot_x"] = df["iso_d"].map(imports.groupby("iso3")["value_usd"].sum()) - pair_flow
    df["world_k"] = df["hs4"].map(world_k)
    df["world_tot"] = world_tot

    geo = D.geo_pairs()
    df = df.merge(geo, how="left", on=["iso_o", "iso_d"])
    df = df.rename(columns={"comlang_off": "comlang"})
    df["fta"] = [int(frozenset(p) in C.FTA_PAIRS_TRAIN)
                 for p in zip(df["iso_o"], df["iso_d"])]

    macro = _importer_macro(C.TRAIN_YEAR)
    df = _add_features(df, macro, macro)
    df[TARGET] = df["flow"] / 1e6
    df["pair"] = df["iso_o"] + ">" + df["iso_d"]
    return df


# --------------------------------------------------------------------------
# Prediction frame: Alberta as a stand-alone exporter to every destination
# --------------------------------------------------------------------------
def alberta_exports_usd(year):
    """Alberta domestic exports by destination (ISO3) x HS4 in US dollars."""
    x = D.cimt_exports(year)
    x = x[x["prov"] == "AB"].copy()
    x["iso_d"] = x["cty"].map(D.cimt_iso3())
    x["hs4"] = x["hs6"].str[:4]
    x = x.dropna(subset=["iso_d"]).groupby(["iso_d", "hs4"], as_index=False)["value"].sum()
    x["value_usd"] = x["value"] / D.usd_cad(year)
    return x[["iso_d", "hs4", "value_usd"]]


def alberta_macro():
    """Alberta-specific exporter variables (US dollars); the logistics index is
    not published for provinces, so Canada's value is used as a proxy."""
    gdp, gdp_year = D.latest_provincial("gdp_cad", C.TARGET_YEAR)
    pop = D.provincial_macro().set_index(["prov", "year"])["pop"]
    gdp_usd = gdp["AB"] / D.usd_cad(gdp_year)
    canada = D.wdi(C.TARGET_YEAR).set_index("iso3").loc["CAN"]
    row = {"iso3": C.ALBERTA, "gdp": gdp_usd,
           "gdp_pc": gdp_usd / pop[("AB", gdp_year)],
           "pop": pop[("AB", C.TARGET_YEAR)], "lpi": canada["lpi"]}
    notes = {"gdp_year": gdp_year, "pop_year": C.TARGET_YEAR,
             "canada_proxies": ["lpi_o", "comlang", "fta"]}
    return pd.DataFrame([row]), notes


def alberta_frame():
    exports, imports, _ = D.baci()
    world_k, world_tot = _world_totals(exports)
    products = sorted(world_k.index)

    importer_macro = _importer_macro(C.TARGET_YEAR)
    cities = D.geo_cities().set_index("iso3")
    ok = importer_macro.dropna(subset=["gdp", "gdp_pc", "pop"])["iso3"]
    destinations = sorted((set(ok) & set(cities.index) & set(imports["iso3"])) - {"CAN"})

    df = pd.DataFrame([(C.ALBERTA, d, k) for d in destinations for k in products],
                      columns=["iso_o", "iso_d", "hs4"])

    # Supply: Alberta's TARGET_YEAR exports of the product to all other markets.
    ab_now = alberta_exports_usd(C.TARGET_YEAR)
    df = df.merge(ab_now.rename(columns={"value_usd": "observed_usd"}), how="left",
                  on=["iso_d", "hs4"])
    df["observed_usd"] = df["observed_usd"].fillna(0.0)
    supply_k = ab_now.groupby("hs4")["value_usd"].sum()
    to_dest = ab_now.groupby("iso_d")["value_usd"].sum()
    df["supply_x"] = (df["hs4"].map(supply_k).fillna(0.0) - df["observed_usd"]).clip(lower=0)
    df["exp_tot_x"] = float(supply_k.sum()) - df["iso_d"].map(to_dest).fillna(0.0)

    # Demand: the destination's TRAIN_YEAR imports (latest BACI year) net of
    # what Alberta itself shipped there in that year.
    ab_then = alberta_exports_usd(C.TRAIN_YEAR)
    df = df.merge(imports.rename(columns={"iso3": "iso_d", "value_usd": "demand"}),
                  how="left", on=["iso_d", "hs4"])
    df = df.merge(ab_then.rename(columns={"value_usd": "own_then"}), how="left",
                  on=["iso_d", "hs4"])
    df[["demand", "own_then"]] = df[["demand", "own_then"]].fillna(0.0)
    df["demand_x"] = (df["demand"] - df["own_then"]).clip(lower=0)
    imp_tot = imports.groupby("iso3")["value_usd"].sum()
    own_tot = ab_then.groupby("iso_d")["value_usd"].sum()
    df["imp_tot_x"] = (df["iso_d"].map(imp_tot)
                       - df["iso_d"].map(own_tot).fillna(0.0)).clip(lower=1.0)
    df["world_k"] = df["hs4"].map(world_k)
    df["world_tot"] = world_tot

    # Geography: Alberta-specific distance and border; Canada's language and
    # trade-agreement status as proxies.
    _, lat, lon = C.ALBERTA_CITY
    dest = cities.loc[df["iso_d"]]
    df["dist"] = D.haversine_km(lat, lon, dest["lat"].values, dest["lon"].values)
    df["contig"] = df["iso_d"].isin(C.ALBERTA_CONTIGUOUS).astype(int)
    canada = D.geo_pairs()
    canada = canada[canada["iso_o"] == "CAN"].set_index("iso_d")["comlang_off"]
    df["comlang"] = df["iso_d"].map(canada).fillna(0).astype(int)
    df["fta"] = df["iso_d"].isin(C.CANADA_FTA_PARTNERS).astype(int)

    exporter_macro, notes = alberta_macro()
    df = _add_features(df, exporter_macro, importer_macro)
    return df, notes
