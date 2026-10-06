"""Download every raw input into data/raw (idempotent: existing files are kept).

Usage:  python src/download_data.py [--force | --snapshot]

By default every file comes from its original publisher, so later revisions by
Statistics Canada or the World Bank can change results slightly. `--snapshot`
instead restores the exact files used for the reported figures.
"""
import base64
import json
import re
import sys
import time
import zipfile

import pandas as pd
import requests

import config as C

HEADERS = {"User-Agent": "trade-data-scientist-assessment/1.0"}


def fetch(url, dest, force=False, retries=3):
    """Stream `url` to `dest`, writing to a .part file first."""
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print("  have  {}".format(dest.name))
        return dest
    part = dest.with_name(dest.name + ".part")
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=120, headers=HEADERS) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            part.replace(dest)
            print("  saved {} ({:.1f} MB)".format(dest.name, dest.stat().st_size / 1e6))
            return dest
        except requests.RequestException as exc:
            print("  attempt {}/{} failed for {}: {}".format(attempt, retries, url, exc))
            time.sleep(5 * attempt)
    raise RuntimeError("could not download " + url)


def wb_get(path, **params):
    """Read every page of a World Bank API endpoint."""
    params = dict(params, format="json", per_page=20000)
    rows, page = [], 1
    while True:
        for attempt in range(1, 4):
            try:
                r = requests.get("{}/{}".format(C.WB_API, path), timeout=120,
                                 params=dict(params, page=page), headers=HEADERS)
                r.raise_for_status()
                meta, data = r.json()
                break
            except (requests.RequestException, ValueError) as exc:
                if attempt == 3:
                    raise RuntimeError("World Bank API failed: {}".format(exc))
                time.sleep(5 * attempt)
        rows.extend(data or [])
        if page >= meta["pages"]:
            return rows
        page += 1


def download_world_bank(force=False):
    dest = C.RAW / "wb_countries.csv"
    if not dest.exists() or force:
        rows = [{
            "iso3": c["id"], "iso2": c["iso2Code"], "name": c["name"],
            "region": c["region"]["value"].strip(),
            "income": c["incomeLevel"]["value"],
        } for c in wb_get("country")]
        pd.DataFrame(rows).to_csv(dest, index=False)
        print("  saved {}".format(dest.name))
    else:
        print("  have  {}".format(dest.name))

    dest = C.RAW / "wdi_indicators.csv"
    if dest.exists() and not force:
        print("  have  {}".format(dest.name))
        return
    frames = []
    for code, name in C.WDI_INDICATORS.items():
        rows = wb_get("country/all/indicator/" + code,
                      date="{}:{}".format(C.WDI_START_YEAR, C.TARGET_YEAR))
        frames.append(pd.DataFrame({
            "iso3": [r["countryiso3code"] for r in rows],
            "year": [int(r["date"]) for r in rows],
            "indicator": name,
            "value": [r["value"] for r in rows],
        }))
        print("  WDI {} ({}): {} rows".format(code, name, len(rows)))
    wdi = pd.concat(frames, ignore_index=True).dropna(subset=["value"])
    wdi[wdi["iso3"] != ""].to_csv(dest, index=False)
    print("  saved {}".format(dest.name))


def download_fx(force=False):
    dest = C.RAW / "boc_usdcad_annual.csv"
    if dest.exists() and not force:
        print("  have  {}".format(dest.name))
        return
    obs = requests.get(C.BOC_FX_URL, timeout=60, headers=HEADERS).json()["observations"]
    fx = pd.DataFrame({"year": [int(o["d"][:4]) for o in obs],
                       "cad_per_usd": [float(o["FXAUSDCAD"]["v"]) for o in obs]})
    fx.to_csv(dest, index=False)
    print("  saved {}".format(dest.name))


def download_fonts(force=False):
    """Save the dashboard typefaces as one CSS file with the font files
    embedded, so the dashboard also renders correctly without internet."""
    dest = C.RAW / "dashboard_fonts.css"
    if dest.exists() and not force:
        print("  have  {}".format(dest.name))
        return
    # A browser user agent makes Google Fonts answer with compact woff2 files.
    browser = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                             "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
    css = requests.get(C.DASHBOARD_FONTS_URL, timeout=60, headers=browser).text
    faces = []
    for subset, block in re.findall(r"/\* ([\w-]+) \*/\s*(@font-face\s*{.*?})", css, re.S):
        if subset != "latin":          # the dashboard is in English
            continue
        url = re.search(r"url\((https://[^)]+)\)", block).group(1)
        font = base64.b64encode(requests.get(url, timeout=60, headers=browser).content)
        faces.append(block.replace(url, "data:font/woff2;base64," + font.decode("ascii")))
    if not faces:
        raise RuntimeError("no font faces found at " + C.DASHBOARD_FONTS_URL)
    dest.write_text("\n".join(faces) + "\n", encoding="utf-8")
    print("  saved {} ({} faces, {:.0f} KB)".format(dest.name, len(faces), dest.stat().st_size / 1e3))


def restore_snapshot():
    """Replace data/raw with the frozen inputs behind the reported results."""
    archive = fetch(C.SNAPSHOT_URL, C.RAW / "_snapshot.zip", force=True)
    with zipfile.ZipFile(str(archive)) as z:
        z.extractall(str(C.RAW))
    archive.unlink()
    print("Restored the 2 October 2026 snapshot into {}".format(C.RAW))
    # BACI is not in the snapshot: CEPII publishes it as a dated, unchanging
    # release, so it is fetched from the source like any file still missing.
    main()


def main(force=False):
    print("Statistics Canada - CIMT domestic exports")
    for year in sorted({C.TRAIN_YEAR, C.TARGET_YEAR, C.EXPOSURE_YEAR}):
        fetch(C.CIMT_URL.format(year=year),
              C.RAW / "CIMT-CICM_Dom_Exp_{}.zip".format(year), force)
    print("Statistics Canada - provincial GDP and population")
    for pid in C.STATCAN_TABLES.values():
        fetch(C.STATCAN_TABLE_URL.format(pid=pid),
              C.RAW / "statcan_{}.zip".format(pid), force)
    print("CEPII - BACI and GeoDist")
    fetch(C.BACI_URL, C.RAW / "BACI_HS22_{}.zip".format(C.BACI_VERSION), force)
    for name, url in C.GEODIST_URLS.items():
        fetch(url, C.RAW / name, force)
    print("World Bank - World Development Indicators")
    download_world_bank(force)
    print("Bank of Canada - annual average USD/CAD")
    download_fx(force)
    print("UN Comtrade - HS 2022 product descriptions")
    fetch(C.HS_NAMES_URL, C.RAW / "hs2022_descriptions.json", force)
    json.load(open(C.RAW / "hs2022_descriptions.json", encoding="utf-8-sig"))
    print("Budget Lab at Yale - Section 338 / Section 232 product lists")
    for name in C.TARIFF_FILES:
        fetch(C.TARIFF_REPO + name, C.RAW / name, force)
    print("Dashboard assets - world map (Natural Earth) and fonts (Google Fonts)")
    fetch(C.WORLD_MAP_URL, C.RAW / "world_countries_110m.json", force)
    download_fonts(force)
    print("All raw inputs are in {}".format(C.RAW))


if __name__ == "__main__":
    if "--snapshot" in sys.argv:
        restore_snapshot()
    else:
        main(force="--force" in sys.argv)
