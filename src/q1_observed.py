"""Question 1 (observed): Alberta's top export destinations and their top HS4
products in TARGET_YEAR, from Statistics Canada CIMT domestic exports.

Outputs (outputs/q1):
  observed_top10_destinations.csv
  observed_top10_top5_hs4.csv
"""
import pandas as pd

import config as C
import data_prep as D

TOP_DESTINATIONS = 10
TOP_PRODUCTS = 5


def alberta_exports(year=C.TARGET_YEAR):
    """Alberta domestic exports by destination x HS4 (CAD)."""
    x = D.cimt_exports(year)
    x = x[x["prov"] == "AB"].copy()
    x["hs4"] = x["hs6"].str[:4]
    x = x.groupby(["cty", "hs4"], as_index=False)["value"].sum()
    x = x.merge(D.cimt_countries(year), on="cty", how="left")
    x["country"] = x["country"].fillna(x["cty"])
    x["iso3"] = x["cty"].map(D.cimt_iso3())
    return x


def top_tables(flows, value_col, n_dest=TOP_DESTINATIONS, n_prod=TOP_PRODUCTS):
    """Rank destinations by total `value_col`, then products within each.

    `flows` has one row per destination x HS4 with columns country, hs4 and
    `value_col`. Returns (destinations, products) data frames.
    """
    names = D.hs_names(4)
    total = flows[value_col].sum()
    dest = (flows.groupby("country", as_index=False)[value_col].sum()
            .sort_values(value_col, ascending=False).head(n_dest)
            .reset_index(drop=True))
    dest.insert(0, "rank", dest.index + 1)
    dest["share_of_total_pct"] = 100 * dest[value_col] / total

    prod = flows[flows["country"].isin(dest["country"])].copy()
    prod = prod.sort_values(value_col, ascending=False).groupby("country").head(n_prod)
    prod = prod.merge(dest[["country", "rank"]].rename(columns={"rank": "dest_rank"}),
                      on="country")
    prod["product_rank"] = prod.groupby("country")[value_col].rank(
        ascending=False, method="first").astype(int)
    prod["product"] = prod["hs4"].map(names).fillna("Special transactions")
    prod["share_of_destination_pct"] = (
        100 * prod[value_col] / prod["country"].map(dest.set_index("country")[value_col]))
    prod = prod.sort_values(["dest_rank", "product_rank"]).reset_index(drop=True)
    return dest, prod


def main():
    flows = alberta_exports()
    dest, prod = top_tables(flows, "value")
    dest = dest.rename(columns={"value": "exports_cad"})
    prod = prod.rename(columns={"value": "exports_cad"})[
        ["dest_rank", "country", "product_rank", "hs4", "product", "exports_cad",
         "share_of_destination_pct"]]
    dest.to_csv(C.OUT_Q1 / "observed_top10_destinations.csv", index=False)
    prod.to_csv(C.OUT_Q1 / "observed_top10_top5_hs4.csv", index=False)

    total = flows["value"].sum()
    print("Alberta domestic exports {}: C${:.1f} B to {} destinations".format(
        C.TARGET_YEAR, total / 1e9, flows["country"].nunique()))
    print(dest.assign(exports_cad_b=dest["exports_cad"] / 1e9)[
        ["rank", "country", "exports_cad_b", "share_of_total_pct"]].round(2).to_string(index=False))
    return dest, prod


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    main()
