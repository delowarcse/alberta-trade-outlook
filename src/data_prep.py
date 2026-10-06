"""Loaders that turn the raw downloads into tidy analytical tables.

Heavy inputs (CIMT, BACI) are aggregated once and cached as parquet in
data/processed; delete that folder to force a rebuild.

Units: CIMT values are Canadian dollars; BACI values are converted from
thousands of US dollars to US dollars.
"""
import io
import json
import re
import zipfile

import numpy as np
import pandas as pd

import config as C


def _cached(name, builder):
    path = C.PROCESSED / name
    if path.exists():
        return pd.read_parquet(path)
    df = builder()
    df.to_parquet(path, index=False)
    return df


# --------------------------------------------------------------------------
# Statistics Canada - CIMT domestic exports
# --------------------------------------------------------------------------
def _cimt_zip(year):
    return zipfile.ZipFile(str(C.RAW / "CIMT-CICM_Dom_Exp_{}.zip".format(year)))


def cimt_exports(year):
    """Annual domestic exports by HS6 x destination x province of origin (CAD)."""
    def build():
        z = _cimt_zip(year)
        # The HS6 file is the csv whose second column is "HS6".
        for name in z.namelist():
            if not name.lower().endswith(".csv"):
                continue
            header = z.open(name).readline().decode("latin-1")
            if header.split(",")[1].strip('"') == "HS6":
                break
        else:
            raise ValueError("no HS6 file in the {} CIMT archive".format(year))
        df = pd.read_csv(z.open(name), header=0,
                         names=["ym", "hs6", "cty", "prov", "state", "value", "qty", "uom"],
                         usecols=["ym", "hs6", "cty", "prov", "value"],
                         dtype={"ym": str, "hs6": str, "cty": str, "prov": str},
                         keep_default_na=False, encoding="latin-1")
        months = df["ym"].nunique()
        if months != 12:
            raise ValueError("{} CIMT file holds {} months, expected 12".format(year, months))
        out = df.groupby(["hs6", "cty", "prov"], as_index=False)["value"].sum()
        out["hs6"] = out["hs6"].str.zfill(6)
        return out
    return _cached("cimt_dom_exports_{}.parquet".format(year), build)


_COUNTRY_DISPLAY = {
    "United States of America": "United States",
    "Korea, South": "South Korea",
    "Korea, North": "North Korea",
    "Congo, Democratic Republic of the": "DR Congo",
    "Congo, Republic of the": "Congo",
    "Tanzania, United Republic of": "Tanzania",
    "Moldova, Republic of": "Moldova",
    "Macedonia, North": "North Macedonia",
    "Micronesia, Federated States of": "Micronesia",
}


def cimt_countries(year=C.TARGET_YEAR):
    """CIMT 2-letter partner codes with their current English names."""
    z = _cimt_zip(year)
    name = [n for n in z.namelist() if n.endswith("CtyDesc.TXT")][0]
    rows = []
    for line in z.open(name).read().decode("latin-1").splitlines():
        m = re.match(r"^(\S{2})\s+\d+\s+(\d{6})\s+(\d{6})\s+(.+)$", line)
        if m and m.group(3) == "999912":
            name = re.split(r"\s{2,}", m.group(4).strip())[0]
            rows.append((m.group(1), _COUNTRY_DISPLAY.get(name, name)))
    return pd.DataFrame(rows, columns=["cty", "country"]).drop_duplicates("cty")


# CIMT partner codes that are not the ISO 3166 alpha-2 code of the same economy.
_CIMT_ISO3_OVERRIDES = {"TW": "TWN", "RS": "SRB", "ME": "MNE", "XK": "XKX",
                        "PS": "PSE", "CD": "COD", "TL": "TLS", "RO": "ROU"}


def cimt_iso3():
    """Map CIMT partner codes to ISO3 (via World Bank and CEPII country lists)."""
    wb = pd.read_csv(C.RAW / "wb_countries.csv", keep_default_na=False)
    mapping = dict(zip(wb["iso2"], wb["iso3"]))
    geo = pd.read_excel(C.RAW / "geo_cepii.xls")
    for iso2, iso3 in zip(geo["iso2"], geo["iso3"]):
        mapping.setdefault(str(iso2), _CEPII_ISO_FIX.get(iso3, iso3))
    mapping.update(_CIMT_ISO3_OVERRIDES)
    return mapping


# --------------------------------------------------------------------------
# HS 2022 product descriptions (UN Comtrade reference table)
# --------------------------------------------------------------------------
def hs_names(digits=4):
    """{code: description} for HS 2022 codes with the given number of digits."""
    ref = json.load(open(C.RAW / "hs2022_descriptions.json", encoding="utf-8-sig"))
    out = {}
    for r in ref["results"]:
        if len(r["id"]) == digits and r["id"].isdigit():
            out[r["id"]] = r["text"].split(" - ", 1)[-1].strip()
    if digits == 4:   # Canadian special-transaction headings (not in the HS)
        out.setdefault("9901", "Low-value and confidential transactions")
        out.setdefault("9802", "Goods exported after repair or alteration")
    return out


def short_name(text, width=58):
    """Trim a long HS description at a word boundary for tables and charts."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    if len(text) <= width:
        return text
    return text[:width].rsplit(" ", 1)[0].rstrip(",;:") + "..."


# --------------------------------------------------------------------------
# CEPII - BACI (HS 2022) aggregated to HS4
# --------------------------------------------------------------------------
_BACI_ISO_FIX = {"S19": "TWN"}   # BACI reports Taiwan as "Other Asia, nes"


def _build_baci():
    z = zipfile.ZipFile(str(C.RAW / "BACI_HS22_{}.zip".format(C.BACI_VERSION)))
    names = z.namelist()
    codes = pd.read_csv(z.open([n for n in names if "country_codes" in n][0]))
    iso = dict(zip(codes["country_code"], codes["country_iso3"]))
    iso = {c: _BACI_ISO_FIX.get(i, i) for c, i in iso.items()}
    data = [n for n in names if "Y{}".format(C.TRAIN_YEAR) in n][0]
    model_codes = {c for c, i in iso.items() if i in C.MODEL_COUNTRIES}

    exp, imp, flows = [], [], []
    reader = pd.read_csv(z.open(data), usecols=["i", "j", "k", "v"],
                         dtype={"i": "int32", "j": "int32", "k": str, "v": "float64"},
                         chunksize=2000000)
    for chunk in reader:
        chunk["hs4"] = chunk["k"].str.zfill(6).str[:4]
        exp.append(chunk.groupby(["i", "hs4"])["v"].sum())
        imp.append(chunk.groupby(["j", "hs4"])["v"].sum())
        both = chunk[chunk["i"].isin(model_codes) & chunk["j"].isin(model_codes)]
        flows.append(both.groupby(["i", "j", "hs4"])["v"].sum())

    def finish(parts, keys):
        s = pd.concat(parts).groupby(level=list(range(len(keys)))).sum() * 1000.0
        df = s.rename("value_usd").reset_index()
        for k in keys:
            if k != "hs4":
                df[k] = df[k].map(iso)
        return df

    return (finish(exp, ["i", "hs4"]).rename(columns={"i": "iso3"}),
            finish(imp, ["j", "hs4"]).rename(columns={"j": "iso3"}),
            finish(flows, ["i", "j", "hs4"]).rename(columns={"i": "iso_o", "j": "iso_d"}))


def baci():
    """World exports and imports by country x HS4, and flows among the model
    countries by exporter x importer x HS4 (US dollars, TRAIN_YEAR)."""
    files = ["baci_exports_hs4.parquet", "baci_imports_hs4.parquet",
             "baci_model_flows_hs4.parquet"]
    paths = [C.PROCESSED / f for f in files]
    if not all(p.exists() for p in paths):
        for df, p in zip(_build_baci(), paths):
            df.to_parquet(p, index=False)
    return tuple(pd.read_parquet(p) for p in paths)


# --------------------------------------------------------------------------
# World Bank - World Development Indicators
# --------------------------------------------------------------------------
def wdi(year):
    """One row per economy: each indicator's latest value up to `year`."""
    raw = pd.read_csv(C.RAW / "wdi_indicators.csv")
    wb = pd.read_csv(C.RAW / "wb_countries.csv", keep_default_na=False)
    economies = wb.loc[wb["region"] != "Aggregates", "iso3"]
    raw = raw[raw["iso3"].isin(economies) & (raw["year"] <= year)]
    latest = raw.sort_values("year").groupby(["iso3", "indicator"]).tail(1)
    wide = latest.pivot(index="iso3", columns="indicator", values="value")
    wide.columns.name = None
    return wide.reset_index()


def usd_cad(year):
    """Bank of Canada annual average exchange rate (CAD per USD)."""
    fx = pd.read_csv(C.RAW / "boc_usdcad_annual.csv").set_index("year")
    return float(fx.loc[year, "cad_per_usd"])


# --------------------------------------------------------------------------
# CEPII - GeoDist
# --------------------------------------------------------------------------
_CEPII_ISO_FIX = {"ROM": "ROU", "ZAR": "COD", "TMP": "TLS", "YUG": "SRB", "PAL": "PSE"}


def geo_pairs():
    """Bilateral distance (km, most populous cities), contiguity and common
    official language for every country pair."""
    def build():
        with zipfile.ZipFile(str(C.RAW / "dist_cepii.zip")) as z:
            d = pd.read_excel(io.BytesIO(z.read("dist_cepii.xls")))
        d = d[["iso_o", "iso_d", "contig", "comlang_off", "dist"]].copy()
        for col in ("iso_o", "iso_d"):
            d[col] = d[col].replace(_CEPII_ISO_FIX)
        return d
    return _cached("geo_pairs.parquet", build)


def geo_cities():
    """Coordinates of each country's most populous city, plus landlocked flag."""
    g = pd.read_excel(C.RAW / "geo_cepii.xls")
    g["iso3"] = g["iso3"].replace(_CEPII_ISO_FIX)
    g = g.sort_values(["iso3", "maincity", "cap"], ascending=[True, False, False])
    g = g.drop_duplicates("iso3")
    return g[["iso3", "lat", "lon", "landlocked"]].reset_index(drop=True)


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance, the formula behind CEPII's `dist`."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


# --------------------------------------------------------------------------
# Statistics Canada - provincial GDP and population
# --------------------------------------------------------------------------
def _statcan_table(pid):
    with zipfile.ZipFile(str(C.RAW / "statcan_{}.zip".format(pid))) as z:
        return pd.read_csv(z.open("{}.csv".format(pid)), low_memory=False)


def provincial_macro():
    """GDP at market prices (current CAD) and July 1 population by province
    and year, from Statistics Canada tables 36-10-0222-01 and 17-10-0005-01."""
    def build():
        gdp = _statcan_table(C.STATCAN_TABLES["gdp"])
        gdp = gdp[(gdp["Prices"] == "Current prices")
                  & (gdp["Estimates"] == "Gross domestic product at market prices")]
        scale = gdp["SCALAR_FACTOR"].str.lower().map({"millions": 1e6, "thousands": 1e3,
                                                      "units": 1.0})
        gdp = pd.DataFrame({"geo": gdp["GEO"], "year": gdp["REF_DATE"].astype(int),
                            "gdp_cad": gdp["VALUE"] * scale})

        pop = _statcan_table(C.STATCAN_TABLES["population"])
        sex_col = "Gender" if "Gender" in pop.columns else "Sex"
        total = pop[sex_col].iloc[0]          # first member is the all-persons total
        pop = pop[(pop[sex_col] == total) & (pop["Age group"] == "All ages")]
        pop = pd.DataFrame({"geo": pop["GEO"], "year": pop["REF_DATE"].astype(int),
                            "pop": pop["VALUE"]})
        out = gdp.merge(pop, on=["geo", "year"], how="outer")
        names = {v: k for k, v in C.PROVINCES.items()}
        names["Canada"] = "CA"
        out["prov"] = out["geo"].map(names)
        return out.dropna(subset=["prov"])[["prov", "year", "gdp_cad", "pop"]]
    return _cached("provincial_macro.parquet", build)


def latest_provincial(column, year):
    """Latest available value of `column` per province up to `year`.
    Returns (Series indexed by province code, reference year)."""
    m = provincial_macro().dropna(subset=[column])
    m = m[m["year"] <= year]
    ref_year = int(m["year"].max())
    return m[m["year"] == ref_year].set_index("prov")[column], ref_year
