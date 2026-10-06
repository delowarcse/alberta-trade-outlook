"""Question 2: Canada's export exposure to U.S. Section 338 tariffs.

Method
  1. Collapse the three U.S. Section 338 lists (HTS8) to HS6, the most detailed
     level that is harmonized between the U.S. and Canadian classifications.
  2. Exposure = EXPOSURE_YEAR Canadian domestic exports to the United States in
     those HS6 subheadings, by province/territory of origin (Statistics Canada
     CIMT, customs basis, CAD).
  3. Exposure intensity = exposed exports / total domestic exports to all
     destinations (province level and HS4 product level alike). Two further
     ratios are reported for context: share of U.S.-bound exports and share of
     provincial GDP.

Because an HS6 subheading can contain U.S. tariff lines that are not listed,
and the proclamations exempt articles subject to Section 232 and civil-aircraft
articles, the HS6 figure is an upper bound. Three diagnostics quantify that:
`coverage` (are all U.S. HTS8 lines traded with Canada in the HS6 listed?),
`s232_overlap` and `gn6_overlap`.

Outputs (outputs/q2):
  s338_hs6_list.csv            province_exposure.csv
  alberta_hs4_exposure.csv     province_comparison.csv
  province_hs4_exposure.csv    province_group_mix.csv
"""
import numpy as np
import pandas as pd

import config as C
import data_prep as D

PROGRAM_ORDER = ["alcohol", "dairy", "motor_vehicles"]

# Broad product groups (by HS chapter) used to compare provincial profiles.
PRODUCT_GROUPS = [
    ("Agri-food and beverages", range(1, 25)),
    ("Chemicals and plastics", range(28, 41)),
    ("Wood, pulp and paper", range(44, 50)),
    ("Machinery and electronics", range(84, 86)),
    ("Furniture and other manufactures", range(94, 97)),
]
OTHER_GROUP = "Other products"


def product_group(hs2):
    hs2 = int(hs2)
    for name, chapters in PRODUCT_GROUPS:
        if hs2 in chapters:
            return name
    return OTHER_GROUP


# --------------------------------------------------------------------------
# Section 338 list at HS6
# --------------------------------------------------------------------------
def _prefixes(filename, column=None):
    """Tariff-code prefixes (digits only) from one of the Section 232 lists."""
    path = C.RAW / filename
    if filename.endswith(".txt"):
        codes = pd.read_csv(path, header=None, dtype=str, comment="#")[0]
    else:
        df = pd.read_csv(path, dtype=str, comment="#")
        codes = df[column or df.columns[0]]
    return set(codes.dropna().str.replace(".", "", regex=False).str.strip())


def _overlaps(hts8, prefixes):
    """True if the HTS8 line falls inside, or contains, any listed prefix."""
    return any(hts8.startswith(p[:8]) for p in prefixes)


def s338_hs6():
    """One row per HS6 touched by the Section 338 lists."""
    lines = pd.read_csv(C.RAW / "s338_products.csv", dtype=str)
    lines["hs6"] = lines["hts8"].str[:6]

    s232 = set()
    for name in C.TARIFF_FILES:
        if name.startswith("s232_"):
            s232 |= _prefixes(name)
    gn6 = set(pd.read_csv(C.RAW / "s338_gn6_exempt_products.csv", dtype=str)["hts8"])
    lines["s232"] = lines["hts8"].apply(lambda h: _overlaps(h, s232))
    lines["gn6"] = lines["hts8"].isin(gn6)

    # U.S. HTS8 lines with imports from Canada (Census country code 1220).
    traded = pd.read_csv(C.RAW / "usmca_product_shares_2025.csv", dtype=str)
    traded = traded[traded["cty_code"] == "1220"]
    traded = traded.assign(hts8=traded["hts10"].str[:8]).drop_duplicates("hts8")
    traded["hs6"] = traded["hts8"].str[:6]
    traded["listed"] = traded["hts8"].isin(lines["hts8"])
    universe = traded.groupby("hs6")["listed"].agg(lines_traded="size", lines_listed="sum")

    rank = {p: i for i, p in enumerate(PROGRAM_ORDER)}
    hs6 = lines.groupby("hs6").agg(
        program=("program", lambda s: min(s, key=rank.get)),
        programs=("program", lambda s: "|".join(sorted(set(s), key=rank.get))),
        hts8_listed=("hts8", "nunique"),
        s232_overlap=("s232", "any"),
        gn6_overlap=("gn6", "any"),
    ).reset_index()
    hs6 = hs6.merge(universe.reset_index(), on="hs6", how="left")
    full = hs6["lines_listed"] >= hs6["lines_traded"]
    hs6["coverage"] = np.where(hs6["lines_traded"].isna(), "no traded lines",
                               np.where(full, "full", "partial"))
    return hs6


# --------------------------------------------------------------------------
# Exposure
# --------------------------------------------------------------------------
def exposure_tables(year=C.EXPOSURE_YEAR):
    x = D.cimt_exports(year)
    listed = s338_hs6()

    total = x.groupby("prov")["value"].sum().rename("exports_total")
    us = x[x["cty"] == "US"].groupby(["prov", "hs6"], as_index=False)["value"].sum()
    us_total = us.groupby("prov")["value"].sum().rename("exports_us")
    exposed = us.merge(listed, on="hs6", how="inner").rename(columns={"value": "exposed"})
    exposed["hs4"] = exposed["hs6"].str[:4]
    exposed["group"] = exposed["hs6"].str[:2].map(product_group)

    # ---- provinces and territories -----------------------------------------
    prov = pd.concat([total, us_total], axis=1)
    prov["exposed"] = exposed.groupby("prov")["exposed"].sum()
    for prog in PROGRAM_ORDER:
        prov["exposed_" + prog] = exposed[exposed["program"] == prog].groupby("prov")["exposed"].sum()
    prov["exposed_full_coverage"] = (
        exposed[exposed["coverage"] == "full"].groupby("prov")["exposed"].sum())
    prov["exposed_excl_s232_gn6"] = (
        exposed[~(exposed["s232_overlap"] | exposed["gn6_overlap"])]
        .groupby("prov")["exposed"].sum())
    prov = prov.reindex(list(C.PROVINCES)).fillna(0.0)
    gdp, gdp_year = D.latest_provincial("gdp_cad", year)
    prov["gdp"] = gdp.reindex(prov.index)
    canada = prov.sum().rename("CA")
    canada["gdp"] = gdp["CA"]
    prov = pd.concat([prov, canada.to_frame().T])
    prov["share_of_canada_pct"] = 100 * prov["exposed"] / canada["exposed"]
    prov["intensity_pct"] = 100 * prov["exposed"] / prov["exports_total"]
    prov["intensity_us_pct"] = 100 * prov["exposed"] / prov["exports_us"]
    prov["intensity_gdp_pct"] = 100 * prov["exposed"] / prov["gdp"]
    prov["us_share_of_exports_pct"] = 100 * prov["exports_us"] / prov["exports_total"]
    prov.insert(0, "name", [C.PROVINCES.get(p, "Canada") for p in prov.index])
    prov.index.name = "prov"
    prov = prov.reset_index()

    # ---- province x HS4 ----------------------------------------------------
    names = D.hs_names(4)
    x["hs4"] = x["hs6"].str[:4]
    hs4_total = x.groupby(["prov", "hs4"])["value"].sum().rename("exports_total")
    hs4_us = x[x["cty"] == "US"].groupby(["prov", "hs4"])["value"].sum().rename("exports_us")
    hs4 = exposed.groupby(["prov", "hs4"]).agg(
        exposed=("exposed", "sum"),
        programs=("programs", lambda s: "|".join(sorted(set("|".join(s).split("|"))))),
        group=("group", "first"),
        partial_coverage=("coverage", lambda s: (s != "full").any()),
        s232_overlap=("s232_overlap", "any"),
        gn6_overlap=("gn6_overlap", "any"),
    )
    hs4 = hs4.join(hs4_us).join(hs4_total).reset_index()
    hs4 = hs4[hs4["exposed"] > 0]
    hs4["product"] = hs4["hs4"].map(names)
    prov_exposed = hs4.groupby("prov")["exposed"].transform("sum")
    hs4["share_of_province_exposure_pct"] = 100 * hs4["exposed"] / prov_exposed
    hs4["intensity_pct"] = 100 * hs4["exposed"] / hs4["exports_total"]
    hs4["coverage_of_us_exports_pct"] = 100 * hs4["exposed"] / hs4["exports_us"]
    hs4 = hs4.sort_values(["prov", "exposed"], ascending=[True, False]).reset_index(drop=True)

    # ---- comparison of major exporting provinces ---------------------------
    shares = hs4.pivot(index="hs4", columns="prov",
                       values="share_of_province_exposure_pct").fillna(0.0) / 100
    rows = []
    for p in C.MAJOR_PROVINCES:
        top = hs4[hs4["prov"] == p].head(3)
        rows.append({
            "prov": p,
            "hs4_products_exposed": int((shares[p] > 0).sum()),
            "top3_share_pct": top["share_of_province_exposure_pct"].sum(),
            # Herfindahl index of exposure across HS4 products (0-10,000)
            "concentration_hhi": 1e4 * (shares[p] ** 2).sum(),
            # Finger-Kreinin similarity of the HS4 exposure mix with Alberta's
            "similarity_to_alberta_pct": 100 * np.minimum(shares[p], shares["AB"]).sum(),
            "top3_products": "; ".join(
                "{} {} ({:.0f}%)".format(r.hs4, D.short_name(r.product, 32),
                                         r.share_of_province_exposure_pct)
                for r in top.itertuples()),
        })
    cols = ["prov", "name", "exposed", "share_of_canada_pct", "intensity_pct",
            "intensity_us_pct", "intensity_gdp_pct", "us_share_of_exports_pct"]
    comparison = prov[cols].merge(pd.DataFrame(rows), on="prov")

    mix = exposed[exposed["prov"].isin(C.MAJOR_PROVINCES)].pivot_table(
        index="prov", columns="group", values="exposed", aggfunc="sum", fill_value=0.0)
    mix = mix.reindex(index=C.MAJOR_PROVINCES,
                      columns=[g for g, _ in PRODUCT_GROUPS] + [OTHER_GROUP]).fillna(0.0)
    mix_pct = (100 * mix.div(mix.sum(axis=1), axis=0)).reset_index()

    meta = {"year": year, "gdp_year": gdp_year}
    return listed, prov, hs4, comparison, mix_pct, meta


def main():
    listed, prov, hs4, comparison, mix, meta = exposure_tables()
    listed.to_csv(C.OUT_Q2 / "s338_hs6_list.csv", index=False)
    prov.to_csv(C.OUT_Q2 / "province_exposure.csv", index=False)
    hs4.to_csv(C.OUT_Q2 / "province_hs4_exposure.csv", index=False)
    hs4[hs4["prov"] == "AB"].drop(columns="prov").to_csv(
        C.OUT_Q2 / "alberta_hs4_exposure.csv", index=False)
    comparison.to_csv(C.OUT_Q2 / "province_comparison.csv", index=False)
    mix.to_csv(C.OUT_Q2 / "province_group_mix.csv", index=False)

    ca = prov[prov["prov"] == "CA"].iloc[0]
    print("Section 338 list: {} HTS8 lines -> {} HS6 subheadings ({} fully covered)".format(
        int(listed["hts8_listed"].sum()), len(listed), int((listed["coverage"] == "full").sum())))
    print("Canada {}: exposed exports C${:.1f} B = {:.1f}% of exports to the U.S., "
          "{:.1f}% of all exports".format(meta["year"], ca["exposed"] / 1e9,
                                          ca["intensity_us_pct"], ca["intensity_pct"]))
    show = prov.assign(exposed_b=prov["exposed"] / 1e9,
                       full_b=prov["exposed_full_coverage"] / 1e9,
                       net_b=prov["exposed_excl_s232_gn6"] / 1e9)
    print(show[["prov", "exposed_b", "share_of_canada_pct", "intensity_pct",
                "intensity_us_pct", "intensity_gdp_pct", "full_b", "net_b"]]
          .sort_values("exposed_b", ascending=False).round(2).to_string(index=False))
    ab = hs4[hs4["prov"] == "AB"].head(12)
    print("\nAlberta - largest exposed HS4 products")
    print(ab.assign(exposed_m=ab["exposed"] / 1e6, product=ab["product"].map(D.short_name))[
        ["hs4", "product", "exposed_m", "share_of_province_exposure_pct", "intensity_pct",
         "coverage_of_us_exports_pct", "s232_overlap"]].round(1).to_string(index=False))
    print("\nMajor exporting provinces")
    print(comparison.drop(columns=["name"]).round(1).to_string(index=False))
    print(mix.round(1).to_string(index=False))
    return prov, hs4, comparison, mix


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    main()
