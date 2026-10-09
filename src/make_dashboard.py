"""Build the interactive dashboard from the result tables and show it.

Embeds the result tables (outputs/q1, outputs/q2), a world map projected from
Alberta and the fonts into src/dashboard_template.html, writes one
self-contained page (outputs/dashboard.html) and opens it in its own desktop
window. No web browser is launched and the page needs no internet connection.

Usage:  python src/make_dashboard.py [--no-window] [--fragment PATH]
  --no-window      only write the file (for servers and automated runs)
  --fragment PATH  also write the page without the <html>/<head>/<body>
                   wrapper, for hosts that supply their own document skeleton
"""
import datetime
import json
import sys
import time

import pandas as pd

import app_icon
import config as C
import dashboard_map
import data_prep as D
import local_webview

TEMPLATE = C.ROOT / "src" / "dashboard_template.html"
OUTPUT = C.ROOT / "outputs" / "dashboard.html"
HEAD_MARK, DATA_MARK, FONT_MARK = "<!--BODY-->", "/*__DATA__*/", "<!--FONTS-->"
FONT_FALLBACK = '<link rel="stylesheet" href="{}">'.format(C.DASHBOARD_FONTS_URL)
WINDOW_TITLE = "Alberta Trade Outlook"
WINDOW_SIZE = (1360, 900)
MARKETS_ON_MAP = 60        # destinations embedded for the map and explorer

# Plain-language names for the HS4 headings shown on the dashboard. They are
# paraphrases for a general audience; the official heading text is kept
# alongside and shown on hover and in the table views.
PLAIN_NAMES = {
    "0102": "Live cattle", "0104": "Live sheep and goats",
    "0201": "Beef, fresh or chilled", "0202": "Beef, frozen", "0203": "Pork",
    "0206": "Edible offal (beef and pork)", "0511": "Animal by-products",
    "0713": "Dried peas, lentils and beans", "1001": "Wheat", "1003": "Barley",
    "1205": "Canola seed", "1211": "Medicinal and aromatic plants",
    "1214": "Hay and forage crops", "1514": "Canola oil",
    "2208": "Spirits and liquor", "2301": "Meat and fish meal",
    "2306": "Oilseed meal (animal feed)", "2309": "Animal feed preparations",
    "2503": "Sulphur", "2523": "Cement", "2701": "Coal", "2709": "Crude oil",
    "2710": "Refined petroleum products", "2711": "Natural gas and petroleum gases",
    "2713": "Petroleum coke and bitumen", "2803": "Carbon black",
    "2905": "Industrial alcohols (methanol, glycols)", "2939": "Alkaloids (pharmaceutical inputs)",
    "3207": "Prepared pigments and glazes", "3824": "Industrial chemical preparations",
    "3901": "Polyethylene (plastic resin)", "3902": "Polypropylene (plastic resin)",
    "3923": "Plastic packaging", "3926": "Other plastic articles",
    "4411": "Wood fibreboard", "4703": "Chemical wood pulp",
    "4705": "Semi-chemical wood pulp", "4707": "Waste paper",
    "4811": "Coated paper and paperboard", "4819": "Paper and cardboard packaging",
    "7204": "Iron and steel scrap", "7304": "Seamless steel pipe",
    "7310": "Steel tanks and drums", "7502": "Unwrought nickel",
    "7504": "Nickel powder", "7602": "Aluminium scrap", "8105": "Cobalt",
    "8411": "Gas turbines and jet engines", "8412": "Hydraulic and pneumatic engines",
    "8413": "Liquid pumps", "8414": "Pumps, compressors and fans",
    "8415": "Air conditioning equipment", "8419": "Industrial heating and cooling equipment",
    "8421": "Filtering and purifying machinery", "8429": "Bulldozers and excavators",
    "8431": "Parts for lifting and earth-moving machinery", "8436": "Farm and forestry machinery",
    "8479": "Special-purpose machinery", "8481": "Valves and taps",
    "8516": "Electric heaters and appliances", "8517": "Phones and network equipment",
    "8526": "Radar and radio navigation equipment", "8529": "Parts for broadcast and radar equipment",
    "8537": "Electrical control panels", "8703": "Passenger cars",
    "8705": "Special-purpose vehicles", "8807": "Aircraft parts",
    "9015": "Surveying instruments", "9019": "Therapy and breathing equipment",
    "9026": "Flow and pressure instruments", "9027": "Laboratory analysis instruments",
    "9403": "Furniture", "9508": "Amusement rides", "9617": "Vacuum flasks",
    "9703": "Sculptures",
}


def _plain(hs4, official):
    return PLAIN_NAMES.get(hs4, D.short_name(official, 44))


# --------------------------------------------------------------------------
# Question 1
# --------------------------------------------------------------------------
def _markets():
    """Destinations for the map: totals, position, and top products."""
    every = pd.read_csv(C.OUT_Q1 / "potential_by_destination.csv")
    products = pd.read_csv(C.OUT_Q1 / "market_products.csv", dtype={"hs4": str})
    cities = D.geo_cities().set_index("iso3")
    every = every[every["iso_d"].isin(cities.index)].copy()
    x, y, km = dashboard_map.project(cities.loc[every["iso_d"], "lat"].values,
                                     cities.loc[every["iso_d"], "lon"].values)
    every["x"], every["y"], every["km"] = x, y, km
    every["size"] = every[["potential_cad", "observed_cad"]].max(axis=1)
    every = every[every["km"] <= dashboard_map.CLIP_KM].nlargest(MARKETS_ON_MAP, "size")

    def top(iso, basis):
        rows = products[(products["iso_d"] == iso) & (products["basis"] == basis)]
        return [{"hs4": r.hs4, "name": _plain(r.hs4, r.product), "official": r.product,
                 "sold": r.observed_cad, "potential": r.potential_cad}
                for r in rows.itertuples()]

    return [{"iso": r.iso_d, "name": r.country, "x": round(r.x, 1), "y": round(r.y, 1),
             "km": int(round(r.km, -1)), "sold": r.observed_cad, "potential": r.potential_cad,
             "low": r.potential_low_cad, "high": r.potential_high_cad,
             "soldProducts": top(r.iso_d, "observed"),
             "potentialProducts": top(r.iso_d, "potential")}
            for r in every.itertuples()]


def _q1():
    obs_d = pd.read_csv(C.OUT_Q1 / "observed_top10_destinations.csv")
    sens = pd.read_csv(C.OUT_Q1 / "potential_sensitivity.csv")
    pot_d = pd.read_csv(C.OUT_Q1 / "predicted_top10_destinations.csv")
    cv = pd.read_csv(C.OUT_Q1 / "model_cv_metrics.csv")
    summary = json.load(open(C.OUT_Q1 / "model_summary.json", encoding="utf-8"))

    total = float(obs_d["exports_cad"].iloc[0] / obs_d["share_of_total_pct"].iloc[0] * 100)
    specs = [c for c in sens.columns if c.startswith(("PPML", "Hybrid"))]
    top10 = [set(sens.nlargest(10, c)["country"]) for c in specs]
    top4 = [set(sens.nlargest(4, c)["country"]) for c in specs]
    loeo = cv[cv["scheme"] == "leave-one-exporter-out"]
    chosen = loeo[loeo["selected"]].iloc[0]
    bench = loeo[loeo["model"].str.startswith("PPML")].iloc[0]
    half_range = ((pot_d["potential_high_cad"] - pot_d["potential_low_cad"])
                  / 2 / pot_d["potential_cad"]).median()
    return {
        "total": total,
        "soldTop": [{"name": d.country, "value": d.exports_cad, "share": d.share_of_total_pct}
                    for d in obs_d.itertuples()],
        "potentialTop": pot_d["country"].tolist(),
        "markets": _markets(),
        "destinationsScored": int(summary["destinations_scored"]),
        "trainingRows": int(summary["training_rows"]),
        "alwaysTop4": sorted(set.intersection(*top4)),
        "alwaysTop10": sorted(set.intersection(*top10)),
        "specifications": len(specs),
        "validation": {
            "explained": float(chosen["deviance_explained"]),
            "explainedBenchmark": float(bench["deviance_explained"]),
            "top20": float(chosen["top20_products_hit"]),
            "halfRangePct": float(100 * half_range),
        },
    }


# --------------------------------------------------------------------------
# Question 2
# --------------------------------------------------------------------------
def _q2():
    prov = pd.read_csv(C.OUT_Q2 / "province_exposure.csv")
    ab = pd.read_csv(C.OUT_Q2 / "alberta_hs4_exposure.csv", dtype={"hs4": str})
    mix = pd.read_csv(C.OUT_Q2 / "province_group_mix.csv")
    listed = pd.read_csv(C.OUT_Q2 / "s338_hs6_list.csv", dtype={"hs6": str})

    def province(r):
        return {"code": r.prov, "name": r.name, "exposed": r.exposed,
                "shareOfCanada": r.share_of_canada_pct, "intensity": r.intensity_pct,
                "intensityUs": r.intensity_us_pct, "net": r.exposed_excl_s232_gn6}

    rows = [province(r) for r in prov.itertuples()]
    groups = [c for c in mix.columns if c != "prov"]
    exposed = prov.set_index("prov")["exposed"]
    return {
        "provinces": [r for r in rows if r["code"] != "CA"],
        "canada": [r for r in rows if r["code"] == "CA"][0],
        "albertaProducts": [{
            "hs4": r.hs4, "name": _plain(r.hs4, r.product), "official": r.product,
            "exposed": r.exposed, "share": r.share_of_province_exposure_pct,
            "intensity": r.intensity_pct, "coverage": r.coverage_of_us_exports_pct,
            "mayBeExempt": bool(r.s232_overlap or r.gn6_overlap),
        } for r in ab.head(10).itertuples()],
        "albertaOtherExposed": float(ab["exposed"].iloc[10:].sum()),
        "albertaHeadings": int(len(ab)),
        "mixGroups": groups,
        "mix": [{"code": r["prov"], "name": C.PROVINCES[r["prov"]],
                 "exposed": float(exposed[r["prov"]]),
                 "shares": [float(r[g]) for g in groups]}
                for r in mix.sort_values(
                    "prov", key=lambda s: -s.map(exposed)).to_dict("records")],
        "list": {"hts8": int(listed["hts8_listed"].sum()), "hs6": int(len(listed)),
                 "fullyCovered": int((listed["coverage"] == "full").sum())},
    }


def build_data():
    return {
        "year": C.TARGET_YEAR, "trainYear": C.TRAIN_YEAR, "exposureYear": C.EXPOSURE_YEAR,
        "generated": datetime.date.today().strftime("%B %d, %Y").replace(" 0", " "),
        "author": C.AUTHOR, "authorTitle": C.AUTHOR_TITLE,
        "map": dict(dashboard_map.frame(), land=dashboard_map.land_paths()),
        "q1": _q1(), "q2": _q2(),
    }


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------
def _fonts():
    """Embedded fonts if download_data.py fetched them, else a web link."""
    path = C.RAW / "dashboard_fonts.css"
    if path.exists():
        return "<style>\n{}</style>".format(path.read_text(encoding="utf-8"))
    return FONT_FALLBACK


def render(fragment=False):
    head, body = TEMPLATE.read_text(encoding="utf-8").split(HEAD_MARK)
    head = head.replace(FONT_MARK, _fonts())
    data = json.dumps(build_data(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    body = body.replace(DATA_MARK, data)
    if fragment:
        return head + body
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            + head + "</head>\n<body>\n" + body + "</body>\n</html>\n")


def show(html, close_after=None):
    """Display the dashboard in a native desktop window and wait until it is
    closed. `close_after` (seconds) closes it automatically, for smoke tests."""
    local_webview.prepare()
    try:
        import webview   # pywebview: the operating system's own web view
    except ImportError:
        print("  The dashboard window needs the pywebview package "
              "(pip install -r requirements.txt). The page is saved at {}.".format(OUTPUT))
        return False

    window = webview.create_window(WINDOW_TITLE, html=html, width=WINDOW_SIZE[0],
                                   height=WINDOW_SIZE[1], min_size=(420, 560),
                                   text_select=True)

    def smoke_test():
        time.sleep(close_after)
        report = window.evaluate_js(
            "JSON.stringify({flows: document.querySelectorAll('.flow').length,"
            " land: document.querySelectorAll('.land').length,"
            " errors: window.__errors || []})")
        print("  window check: title '{}', {}".format(window.title, report))
        window.destroy()

    print("  dashboard window open; close it to finish")
    try:
        app_icon.apply()
        webview.start(smoke_test if close_after else None)
    except Exception as exc:   # no display available, e.g. a remote server
        print("  Could not open a window ({}). The page is saved at {}.".format(exc, OUTPUT))
        return False
    return True


def main(fragment_path=None, window=True, close_after=None):
    try:
        html = render()
    except FileNotFoundError as exc:
        # Rebuilding needs the downloaded map and country files. Without them,
        # show the dashboard that is already there.
        if not OUTPUT.exists():
            raise
        print("  {} has not been downloaded, so the page was not rebuilt; showing the "
              "existing {}".format(getattr(exc, "filename", None) or exc, OUTPUT.relative_to(C.ROOT)))
        html = OUTPUT.read_text(encoding="utf-8")
    else:
        OUTPUT.write_text(html, encoding="utf-8")
        print("  wrote {} ({:.0f} KB)".format(OUTPUT.relative_to(C.ROOT), len(html) / 1024))
    if fragment_path:
        with open(fragment_path, "w", encoding="utf-8") as f:
            f.write(render(fragment=True))
        print("  wrote {}".format(fragment_path))
    if window:
        show(html, close_after)


if __name__ == "__main__":
    args = sys.argv[1:]

    def option(name):
        return args[args.index(name) + 1] if name in args else None

    main(fragment_path=option("--fragment"), window="--no-window" not in args,
         close_after=float(option("--close-after")) if option("--close-after") else None)
