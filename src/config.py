"""Project configuration: paths, data-source URLs and analytical constants.

Everything that is an assumption (country sets, trade agreements, reference
years, Alberta's location) lives here so it can be reviewed in one place.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_URL = "https://github.com/delowarcse/alberta-trade-outlook"
# Shown at the top of each report and at the foot of the dashboard.
AUTHOR = "Delowar Hossain, PhD"
AUTHOR_TITLE = "AI/ML Research Lead and Senior Data Scientist"
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUT_Q1 = ROOT / "outputs" / "q1"
OUT_Q2 = ROOT / "outputs" / "q2"
for _p in (RAW, PROCESSED, OUT_Q1, OUT_Q2):
    _p.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------
# Reference years
# --------------------------------------------------------------------------
TRAIN_YEAR = 2024      # BACI bilateral flows used to train the model
TARGET_YEAR = 2025     # observed Alberta exports / model-estimated potential
EXPOSURE_YEAR = 2025   # last full calendar year before Section 338 took effect

# --------------------------------------------------------------------------
# Data sources
# --------------------------------------------------------------------------
CIMT_URL = ("https://www150.statcan.gc.ca/n1/pub/71-607-x/2021004/zip/"
            "CIMT-CICM_Dom_Exp_{year}.zip")
BACI_VERSION = "V202601"
BACI_URL = ("https://www.cepii.fr/DATA_DOWNLOAD/baci/data/"
            "BACI_HS22_{v}.zip".format(v=BACI_VERSION))
GEODIST_URLS = {
    "dist_cepii.zip": "https://www.cepii.fr/distance/dist_cepii.zip",
    "geo_cepii.xls": "https://www.cepii.fr/distance/geo_cepii.xls",
}
HS_NAMES_URL = "https://comtradeapi.un.org/files/v1/app/reference/H6.json"
WB_API = "https://api.worldbank.org/v2"
STATCAN_TABLE_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/{pid}-eng.zip"
STATCAN_TABLES = {"gdp": "36100222", "population": "17100005"}
BOC_FX_URL = ("https://www.bankofcanada.ca/valet/observations/FXAUSDCAD/json"
              "?start_date=2020-01-01")
# Frozen copy of every raw input as downloaded on 2 October 2026, published as
# a release of this repository. `download_data.py --snapshot` restores it.
SNAPSHOT_URL = REPOSITORY_URL + "/releases/download/data-2026-10-02/raw_data_2026-10-02.zip"

# Dashboard assets: country outlines (Natural Earth 1:110m) and typefaces.
WORLD_MAP_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json"
DASHBOARD_FONTS_URL = ("https://fonts.googleapis.com/css2"
                       "?family=Bricolage+Grotesque:opsz,wght@12..96,400..800"
                       "&family=IBM+Plex+Sans:wght@400..600"
                       "&family=IBM+Plex+Mono:wght@400;500&display=swap")
# Pinned to the repository revision of 31 August 2026 so the lists cannot change
# underneath the analysis.
TARIFF_REPO = ("https://raw.githubusercontent.com/Budget-Lab-Yale/tariff-rate-tracker/"
               "ebb8963452bb0edd173eb799b61869ad65c027ee/resources/")
TARIFF_FILES = [
    "s338_products.csv",             # the three Section 338 HTS8 lists
    "s338_gn6_exempt_products.csv",  # civil-aircraft (General Note 6) carve-out
    "usmca_product_shares_2025.csv",  # universe of HTS10 lines imported from Canada
    # Section 232 scopes: articles subject to s.232 are excluded from s.338
    "s232_annex_products.csv",
    "s232_derivative_products.csv",
    "s232_metal_chapter_products.csv",
    "s232_copper_products.csv",
    "s232_auto_parts.txt",
    "s232_mhd_parts.txt",
]

# World Development Indicators used as explanatory variables.
WDI_INDICATORS = {
    "NY.GDP.MKTP.CD": "gdp",              # GDP, current US$
    "NY.GDP.PCAP.CD": "gdp_pc",           # GDP per capita, current US$
    "SP.POP.TOTL": "pop",                 # population
    "NE.TRD.GNFS.ZS": "openness",         # trade, % of GDP
    "TM.TAX.MRCH.WM.AR.ZS": "tariff",     # applied tariff, weighted mean, %
    "LP.LPI.OVRL.XQ": "lpi",              # logistics performance index (1-5)
    "SP.URB.TOTL.IN.ZS": "urban",         # urban population, %
    "IT.NET.USER.ZS": "internet",         # individuals using the internet, %
    "SP.DYN.LE00.IN": "life_exp",         # life expectancy at birth, years
    "NV.IND.MANF.ZS": "manuf_share",      # manufacturing value added, % of GDP
}
WDI_START_YEAR = 2015   # carry forward the latest value back to this year

# --------------------------------------------------------------------------
# Question 1: model set-up
# --------------------------------------------------------------------------
MODEL_COUNTRIES = ["USA", "CAN", "MEX", "CHN", "KOR", "JPN", "GBR"]

# Free-trade agreements in force in 2024 between the seven training economies.
FTA_PAIRS_TRAIN = {
    frozenset(p) for p in [
        ("USA", "CAN"), ("USA", "MEX"), ("CAN", "MEX"),   # CUSMA / USMCA
        ("USA", "KOR"),                                   # KORUS
        ("CAN", "KOR"),                                   # CKFTA
        ("CAN", "JPN"), ("MEX", "JPN"),                   # CPTPP
        ("CAN", "GBR"),                                   # Canada-UK TCA
        ("MEX", "GBR"),                                   # UK-Mexico continuity
        ("CHN", "KOR"), ("CHN", "JPN"), ("KOR", "JPN"),   # RCEP (+ China-Korea)
        ("KOR", "GBR"),                                   # UK-Korea FTA
        ("JPN", "GBR"),                                   # UK-Japan CEPA
    ]
}

EU27 = ["AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA",
        "DEU", "GRC", "HUN", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD",
        "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE"]
# Canada's free-trade agreements in force (Global Affairs Canada). Trade
# agreements are national, so Alberta inherits Canada's.
CANADA_FTA_PARTNERS = set(
    ["USA", "MEX"]                                              # CUSMA
    + EU27                                                      # CETA
    + ["GBR"]                                                   # Canada-UK TCA
    + ["JPN", "AUS", "NZL", "SGP", "VNM", "MYS", "BRN", "CHL", "PER"]  # CPTPP
    + ["KOR"]                                                   # CKFTA
    + ["CHE", "NOR", "ISL", "LIE"]                              # Canada-EFTA
    + ["COL", "CRI", "HND", "PAN", "ISR", "JOR", "UKR"]         # bilateral
)

ALBERTA = "ALB_AB"            # pseudo ISO code for Alberta as an exporter
ALBERTA_CITY = ("Calgary", 51.0447, -114.0719)   # most populous city
ALBERTA_CONTIGUOUS = {"USA"}  # Alberta's only international land border

# --------------------------------------------------------------------------
# Question 2
# --------------------------------------------------------------------------
PROVINCES = {
    "NL": "Newfoundland and Labrador", "PE": "Prince Edward Island",
    "NS": "Nova Scotia", "NB": "New Brunswick", "QC": "Quebec",
    "ON": "Ontario", "MB": "Manitoba", "SK": "Saskatchewan", "AB": "Alberta",
    "BC": "British Columbia", "YT": "Yukon", "NT": "Northwest Territories",
    "NU": "Nunavut",
}
MAJOR_PROVINCES = ["ON", "QC", "AB", "BC", "SK", "MB"]
S338_PROGRAM_LABELS = {
    "alcohol": "Alcohol list (9903.03.12)",
    "dairy": "Dairy list (9903.03.13)",
    "motor_vehicles": "Motor-vehicle list (9903.03.14)",
}
