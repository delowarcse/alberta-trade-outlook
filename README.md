# Trade Data Scientist written assessment: supporting code

Reproducible analysis behind two one-page reports:

1. **Question 1** - Alberta's export growth and diversification potential
2. **Question 2** - Canada's exposure to U.S. Section 338 trade measures

Everything, including the reports themselves, is rebuilt from public data by one
command. The data is described in [DATA_SOURCES.md](DATA_SOURCES.md). To run it
by double-clicking instead of typing commands, use the files in the `Windows`
or `Mac` folder; each has a short guide ([Windows](Windows/WINDOWS.md),
[Mac](Mac/MAC.md)). Figures quoted below are
from the run of 2 October 2026 with the package versions pinned in
`requirements.txt`.

## Run it

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python src/run_all.py                  # download (~345 MB) + analysis + attachments + reports + dashboard
.venv/bin/python src/run_all.py --skip-download  # re-run on data already in data/raw
.venv/bin/python src/make_dashboard.py           # only rebuild and show the dashboard
```

The run ends by opening the dashboard in its own desktop window (no web browser
is launched); the script finishes when that window is closed. Add `--no-window`
to either command to skip the window, for example on a server. The window uses
the operating system's built-in web view through `pywebview`; on Linux that
needs the GTK or Qt extras (`pip install "pywebview[qt]"`). On Windows, if
Python's packages are on a network drive, `src/local_webview.py` copies the two
window packages to the local temporary folder first, because .NET will not load
them from a network location.

The analysis takes about four minutes after the download. It was run on Python
3.13 with the pinned versions, on macOS. Other scikit-learn releases change the
Question 1 model figures (see "Sensitivity" below).

## Reproducing the reported figures exactly

Three things are fixed so that a fresh copy gives the same numbers:

- **Package versions** are pinned in `requirements.txt` (Python 3.13). The
  gradient-boosting stage is not identical across scikit-learn releases.
- **The tariff lists** are read from a fixed revision of the Budget Lab
  repository (31 August 2026), and BACI from its dated release (`V202601`).
- **A snapshot of the raw inputs** as downloaded on 2 October 2026 is attached
  to this repository's releases (everything except BACI, which CEPII already
  publishes as a fixed, dated file). Statistics Canada and the World Bank revise
  their data, so a live download made later may differ slightly. To use the
  snapshot instead:

```bash
.venv/bin/python src/download_data.py --snapshot
.venv/bin/python src/run_all.py --skip-download
```

All random steps use a fixed seed.

## Submission files

`src/make_reports.py` writes the two one-page reports from the result tables,
so their figures always match the analysis, and stops with an error if either
runs past one page. In `outputs/submission`:

| File | Content |
|---|---|
| `Question_1_Alberta_export_potential.pdf` | One-page report followed by Attachments 1.1 to 1.4 |
| `Question_2_Section_338_exposure.pdf` | One-page report followed by Attachments 2.1 to 2.4 |
| `Question_N_report.pdf`, `Question_N_report.docx` | The report page alone, as PDF and as an editable Word file |

## Sharing the dashboard with people who do not have Python

- **Any computer, nothing to install:** send `outputs/dashboard.html`. It is one
  self-contained file (data, map and fonts included, no internet needed) and
  opens in any current browser on Windows or macOS.
- **As a desktop app, in its own window:** `packaging/build_desktop_app.py`
  wraps the finished page in a small viewer with PyInstaller. Only the build
  machine needs Python (`pip install pywebview==6.2.1 pyinstaller==6.22.3`), and
  each system must build its own app:
  - macOS: produces `dist/Alberta Trade Outlook.app` and a zip to send.
  - Windows: produces `dist\AlbertaTradeOutlook.exe`. Without a Windows PC, push
    the repository to GitHub and run the "Desktop app" workflow
    (`.github/workflows/desktop-app.yml`), which builds both versions.

The apps are not code-signed, so the first launch shows a warning: on macOS,
open System Settings > Privacy & Security and choose "Open Anyway"; on Windows,
choose "More info" then "Run anyway". The app shows the dashboard as it was when
the app was built; rebuild it after re-running the analysis.

## Layout

| Path | Purpose |
|---|---|
| `src/config.py` | Paths, source URLs, years, country sets, trade agreements - every assumption in one place |
| `src/download_data.py` | Fetches all raw inputs into `data/raw` |
| `src/data_prep.py` | Loaders and cached aggregations (CIMT, BACI, WDI, GeoDist, StatCan) |
| `src/q1_observed.py` | Observed 2025 top-10 destinations and top-5 HS4 products |
| `src/q1_features.py` | Feature construction, shared by training and Alberta prediction |
| `src/q1_model.py` | Model, cross-validation, Alberta export potential |
| `src/q2_exposure.py` | Section 338 exposure by province, product and intensity |
| `src/make_attachments.py` | Renders one table or chart per page (PDF and PNG) |
| `src/make_reports.py` | Writes the two one-page reports and joins them with their attachments |
| `src/make_dashboard.py`, `src/dashboard_template.html`, `src/dashboard_map.py` | Builds `outputs/dashboard.html`, a single-file interactive dashboard for a general audience (map projected from Alberta, fonts embedded, works offline), and shows it in a desktop window |
| `outputs/q1`, `outputs/q2` | Result tables (CSV) and attachment pages |
| `requirements.txt` | Exact package versions behind the reported figures |

## Data sources

| Source | Used for |
|---|---|
| Statistics Canada, CIMT domestic exports 2024 and 2025 (HS6 × country × province) | Observed Alberta exports; Alberta's product supply; provincial exports to the U.S. |
| CEPII BACI, HS 2022, 2024 | Bilateral HS4 flows among the seven model economies; every country's exports and imports by HS4 |
| World Bank WDI (API) | GDP, GDP per capita, population, openness, applied tariff, logistics index, urbanisation, internet use, life expectancy, manufacturing share |
| CEPII GeoDist | Distance, contiguity, common official language, landlocked status, city coordinates |
| Statistics Canada tables 36-10-0222-01 and 17-10-0005-01 | Provincial GDP and population |
| Bank of Canada | Annual average USD/CAD (2024: 1.3698; 2025: 1.3978) |
| Budget Lab at Yale, tariff-rate-tracker | Section 338 HTS8 lists; Section 232 and civil-aircraft lists for the overlap check |
| UN Comtrade reference table | HS 2022 heading descriptions |

## Question 1

### Observed exports

Alberta domestic exports in 2025 (CIMT, province of origin, C$) are summed by
destination and HS4. Total: C$178.0 B, of which 85.4% went to the United States.

### Model

Unit of observation: exporter × importer × HS4 product, 2024, for all 42
directed pairs among the United States, Canada, Mexico, China, South Korea,
Japan and the United Kingdom (51,576 rows, zeros included). Target: bilateral
export value.

**Features**

- Product: the exporter's supply of the product to its *other* markets; the
  importer's demand for it from its *other* suppliers; world trade in the
  product; product shares of the exporter's exports and the importer's imports;
  revealed comparative advantage; HS chapter and section.
- Pair: distance, shared land border, common official language, free-trade
  agreement in force, income gap.
- Exporter and importer: GDP, GDP per capita, population, logistics
  performance; for the importer also applied tariff, trade openness,
  urbanisation, internet use, life expectancy, manufacturing share and
  landlocked status.

Supply and demand always exclude the flow being predicted, so the target never
leaks into its own features.

**Estimator** - a two-stage hybrid:

1. A PPML gravity equation on the core drivers, with theory-consistent sign
   restrictions (a wrongly signed coefficient is dropped and the equation
   re-estimated; this removed common language).
2. Histogram gradient boosting (scikit-learn) that learns a multiplicative
   correction to stage 1 from all features, with monotonic constraints on
   supply, demand, distance, border, language and trade agreement.

The log-linear first stage is what lets the model extrapolate to an economy of
Alberta's size, which is smaller than any of the seven training economies;
tree models cannot extrapolate beyond the range they were trained on.

**Validation** - grouped cross-validation only, never random row splits:

| Scheme | Model | Poisson deviance explained | Rank correlation | True top-20 products found per pair |
|---|---|---|---|---|
| Leave-one-exporter-out | Hybrid (selected) | 0.815 | 0.80 | 11.1 |
| Leave-one-exporter-out | PPML benchmark | 0.813 | 0.80 | 10.9 |
| Country-pair folds | Hybrid (selected) | 0.796 | 0.81 | 11.4 |
| Country-pair folds | PPML benchmark | 0.792 | 0.81 | 11.0 |

The boosting settings are chosen on the leave-one-exporter-out score, the
scheme closest to predicting for a new exporter. The machine-learning stage
improves only marginally on the gravity benchmark, which is expected with
seven economies. All candidates are in `outputs/q1/model_cv_metrics.csv`.

### Alberta as a separate economic entity

| Variable | Treatment |
|---|---|
| Product supply by HS4 | Alberta-specific: 2025 CIMT exports to all other markets, converted to US$ |
| GDP, GDP per capita | Alberta-specific: Statistics Canada, 2024 (latest published), converted to US$ |
| Population | Alberta-specific: 1 July 2025 estimate |
| Distance | Alberta-specific: great-circle distance from Calgary to each partner's largest city |
| Land border | Alberta-specific: United States only |
| Trade agreements | **Canadian proxy** - agreements are national |
| Common official language | **Canadian proxy** |
| Logistics performance index | **Canadian proxy** - not published for provinces |

The model scores Alberta against 197 destinations. Importer demand comes from
2024 BACI (the latest year), net of Alberta's own 2024 shipments; importer
macro indicators use 2025 where published, otherwise the latest year.
Predictions are converted to C$ at the 2025 average rate.

**Model-estimated 2025 potential** (top five, observed 2025 in brackets, C$ B):
United States 35.3 (152.0), China 13.0 (10.2), Germany 5.5 (0.1), Japan 5.1
(2.4), India 3.6 (0.3).

### Sensitivity

The five specifications compared (the PPML benchmark and four boosting
settings) score almost equally in cross-validation but give different estimates
for Alberta. `outputs/q1/potential_sensitivity.csv` reports every destination
under each of them.

- Destination totals in the predicted top ten vary by a median of plus or minus
  15% across specifications (for example China C$8.7 B to C$13.0 B, United
  Kingdom C$1.5 B to C$4.0 B).
- The United States, China, Germany and Japan are the top four under every
  specification. India, South Korea and Italy are also in every top ten; the
  remaining places rotate among the United Kingdom, the Netherlands, France and
  Spain.
- The boosting stage also changes with the scikit-learn release. Under
  scikit-learn 1.0.2 a different setting was selected and China's estimate was
  C$8.8 B. The pinned versions make the reported figures reproducible.

The ranking of markets is therefore more reliable than any single dollar value.

### Limitations

- Potential is a cross-sectional model estimate, not a forecast. It measures
  what an economy with Alberta's supply would be expected to sell to a market,
  and ignores infrastructure limits such as pipeline and port access, which
  matter for crude oil.
- Seven training economies give little variation in country-level variables;
  out-of-sample accuracy for individual product flows is modest.
- Taiwan and a few small economies lack World Bank indicators and are not
  scored. HS chapters 98-99 (special transactions) are outside the model.

## Question 2

**Exposure** is 2025 Canadian domestic exports to the United States, by
province or territory of origin, in HS6 subheadings that contain at least one
tariff line on the three Section 338 lists (554 HTS8 lines to 373 HS6
subheadings). Domestic exports are used because the tariff applies to products
of Canada, not re-exports.

**Exposure intensity** = exposed exports ÷ total domestic exports to all
destinations, for a province and for an HS4 product alike. Two further ratios
are reported: exposed exports as a share of exports to the U.S. and as a share
of provincial GDP (2024, latest).

The HS6 figure is an upper bound, and three diagnostics show by how much:

- `coverage` - whether every U.S. HTS8 line traded with Canada in the HS6 is
  listed (217 of 373 subheadings are fully covered);
- `s232_overlap`, `gn6_overlap` - whether listed lines overlap Section 232
  product lists or the civil-aircraft exemption, both of which the
  proclamations exclude from the tariff.

| | Exposed exports | Share of Canada | Intensity | Net of s.232 / aircraft overlap |
|---|---|---|---|---|
| Canada | C$33.2 B | 100% | 4.6% | C$22.6 B |
| Ontario | C$17.2 B | 51.8% | 6.5% | C$12.3 B |
| Quebec | C$9.1 B | 27.4% | 7.7% | C$6.0 B |
| British Columbia | C$3.8 B | 11.5% | 6.9% | C$2.4 B |
| Alberta | C$1.6 B | 4.8% | 0.9% | C$0.7 B |

The provincial comparison (`outputs/q2/province_comparison.csv`) adds the
product mix, a Herfindahl concentration index across HS4 products and a
Finger-Kreinin similarity index against Alberta's exposure profile.

### Limitations

- The Section 232 and aircraft overlap is matched on tariff-code prefixes and
  is indicative only; it is not a legal determination of scope.
- Exposure is the value of trade covered, not the cost of the tariff: no
  demand response, pass-through or rerouting is modelled.
- 2025 is used as the last full calendar year before the measures took effect
  on 19 August 2026.

## Attachments

| File | Content |
|---|---|
| `outputs/q1/attachment_1_1_observed_top10` | Observed 2025 top-10 destinations and top-5 HS4 products |
| `outputs/q1/attachment_1_2_potential_top10` | Model-estimated potential: top-10 destinations and top-5 HS4 products |
| `outputs/q1/attachment_1_3_observed_vs_potential` | Observed versus potential by destination |
| `outputs/q1/attachment_1_4_model_validation` | Out-of-sample validation |
| `outputs/q2/attachment_2_1_province_exposure` | Exposure by province and territory |
| `outputs/q2/attachment_2_2_alberta_products` | Alberta's major exposed HS4 products |
| `outputs/q2/attachment_2_3_exposure_intensity` | Exposure intensity by province |
| `outputs/q2/attachment_2_4_product_mix` | Product composition, major exporting provinces |
