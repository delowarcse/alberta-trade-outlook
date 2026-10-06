# Data sources

This file describes every database used in the analysis: what it is, who
publishes it, which part was used, and what it was used for. All of it is
public, and `src/download_data.py` fetches it into `data/raw`. Figures quoted
here are from the files downloaded on 2 October 2026.

## Summary

| # | Database | Publisher | Used in | Role |
|---|---|---|---|---|
| 1 | Canadian International Merchandise Trade (CIMT), domestic exports | Statistics Canada | Q1, Q2 | Alberta's and every province's actual exports |
| 2 | BACI, HS 2022 | CEPII | Q1 | Trade between countries, used to train the model |
| 3 | World Development Indicators (WDI) | World Bank | Q1 | Economic and social indicators for each country |
| 4 | GeoDist | CEPII | Q1 | Distance, borders, language, coordinates |
| 5 | Provincial GDP and population | Statistics Canada | Q1, Q2 | Alberta's size; exposure as a share of GDP |
| 6 | Annual exchange rate | Bank of Canada | Q1 | Converting between Canadian and U.S. dollars |
| 7 | HS 2022 product descriptions | UN Comtrade | Q1, Q2 | Product names for HS codes |
| 8 | Section 338 and Section 232 product lists | Budget Lab at Yale | Q2 | Which products the U.S. tariff covers |
| 9 | Country outlines and fonts | Natural Earth, Google Fonts | Dashboard | Map and typefaces only |

Q1 is the export-potential question; Q2 is the Section 338 exposure question.

## 1. Statistics Canada: CIMT domestic exports

- **What it is.** Canada's customs-based record of merchandise exports, by
  month, product, destination country, province of origin and U.S. state.
- **Link.** https://open.canada.ca/data/dataset/2909a648-5753-4924-878a-b069392d9cde
- **Files.** `CIMT-CICM_Dom_Exp_2024.zip` and `CIMT-CICM_Dom_Exp_2025.zip`
  (about 23 MB each). Each archive holds the same data at three levels of
  detail (HS2, HS6 and HS8) plus description files.
- **What was used.** The HS6 file, with these fields: year and month, HS6 code,
  destination country, province, value. Quantity, unit and U.S. state were not
  used.
- **Unit.** Canadian dollars.
- **Size.** The 2025 file has 1,212,795 monthly rows covering all twelve months.
  Total domestic exports were C$720.8 billion in 2025, of which Alberta
  C$178.0 billion.
- **Preparation.** Monthly rows are summed to one row per HS6, destination and
  province for the year. HS4 is the first four digits of the HS6 code.
- **Used for.**
  - Q1: Alberta's observed 2025 exports by destination and product; Alberta's
    supply of each product in the model (2025); Alberta's own 2024 shipments,
    which are subtracted from each market's demand.
  - Q2: every province's 2025 exports to the United States by HS6, and total
    exports to all destinations.
- **Things to know.**
  - "Domestic exports" are goods grown, extracted or made in Canada. Re-exports
    of foreign goods are excluded, which suits Q2 because the tariff applies to
    products of Canada.
  - The province is the province of origin of the goods, not where they left
    the country.
  - Chapters 98 and 99 are Canadian special-transaction codes (for example
    low-value shipments). They count in export totals but are not products the
    model can predict.
  - Destination codes are two-letter codes close to ISO; a handful are mapped
    by hand in `src/data_prep.py`.
  - Statistics Canada revises recent years; the 2025 file used was last updated
    on 4 August 2026.

## 2. CEPII: BACI

- **What it is.** A harmonized database of trade between every pair of
  countries at the HS6 product level. CEPII reconciles what the exporter and the
  importer each reported to the United Nations, so each flow appears once.
- **Link.** https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- **File.** `BACI_HS22_V202601.zip` (301 MB), the HS 2022 edition released in
  January 2026. It contains 2022, 2023 and 2024.
- **What was used.** The 2024 file only, the latest year available. Fields:
  exporter, importer, HS6 product, value.
- **Unit.** Thousands of U.S. dollars, converted to U.S. dollars.
- **Preparation.** The file is read from the archive in pieces and summed to
  HS4 (1,228 product groups) into three tables: each country's exports by
  product, each country's imports by product, and flows between the seven model
  economies.
- **Used for (Q1).**
  - The model's target: 2024 trade among the United States, Canada, Mexico,
    China, South Korea, Japan and the United Kingdom (42 directed pairs, 51,576
    rows once products with no trade are included).
  - Each exporter's supply and each importer's demand for every product.
  - Import demand of all 197 destinations scored for Alberta.
- **Things to know.**
  - There is no 2025 edition yet, so 2024 import demand stands in for 2025 when
    estimating Alberta's potential.
  - BACI lists Taiwan as "Other Asia, not elsewhere specified"; it is relabelled
    as Taiwan.
  - Values differ slightly from national customs figures because of the
    reconciliation between exporter and importer reports.

## 3. World Bank: World Development Indicators

- **What it is.** The World Bank's main collection of country-level economic and
  social statistics.
- **Link.** https://databank.worldbank.org/source/world-development-indicators
  (read through the public API at `api.worldbank.org`).
- **What was used.** Ten indicators for 217 economies, 2015 to 2025:

| Code | Indicator | Role in the model |
|---|---|---|
| NY.GDP.MKTP.CD | GDP, current US$ | Economic size |
| NY.GDP.PCAP.CD | GDP per capita, current US$ | Income level |
| SP.POP.TOTL | Population | Market size |
| NE.TRD.GNFS.ZS | Trade, % of GDP | Openness |
| TM.TAX.MRCH.WM.AR.ZS | Applied tariff, weighted mean, % | Trade barriers |
| LP.LPI.OVRL.XQ | Logistics performance index | Logistics quality |
| SP.URB.TOTL.IN.ZS | Urban population, % | Development |
| IT.NET.USER.ZS | Internet users, % | Development |
| SP.DYN.LE00.IN | Life expectancy at birth | Development |
| NV.IND.MANF.ZS | Manufacturing value added, % of GDP | Economic structure |

- **Preparation.** For each country and indicator the latest available value up
  to the reference year is used (2024 for training, 2025 for Alberta's
  estimates). Regional aggregates are removed.
- **Things to know.**
  - Not every indicator is published every year. The logistics index and the
    tariff measure were last available for 2022.
  - Some economies lack indicators. Taiwan is not in the database at all, so the
    model cannot score it.

## 4. CEPII: GeoDist

- **What it is.** Geographic and cultural links between countries, built for
  gravity models of trade.
- **Link.** https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=6
- **Files.** `dist_cepii.zip` (one row per country pair, 50,176 rows) and
  `geo_cepii.xls` (one row per country and city).
- **What was used.** Distance between the most populated cities, shared land
  border, common official language, landlocked status, and city coordinates.
- **Used for (Q1).** Distance, border and language between the seven model
  economies. For Alberta, distance is calculated from Calgary to each partner's
  largest city with the same great-circle formula; the only land border is the
  United States; language is taken from Canada's values. The coordinates also
  place markets on the dashboard map.
- **Things to know.** The files were compiled in the 2000s (the distance file
  is dated 2004) and use some older country codes (for example ROM for Romania), which are updated in the code. A few
  newer states, such as South Sudan, are missing.

## 5. Statistics Canada: provincial GDP and population

- **Tables.** 36-10-0222-01 (gross domestic product, expenditure-based,
  provincial and territorial) and 17-10-0005-01 (population estimates on
  July 1).
- **Link.** https://www150.statcan.gc.ca/n1/tbl/csv/36100222-eng.zip and
  `.../17100005-eng.zip`
- **What was used.** GDP at market prices in current dollars, and total
  population, for each province and territory.
- **Used for.**
  - Q1: Alberta's own size in the model. GDP is the 2024 figure (C$473.9
    billion), the latest published; population is the 1 July 2025 estimate
    (5.02 million).
  - Q2: exposed exports as a share of provincial GDP.
- **Things to know.** Provincial GDP for 2025 had not been published when the
  analysis was run.

## 6. Bank of Canada: annual exchange rate

- **What it is.** The annual average value of the U.S. dollar in Canadian
  dollars (series FXAUSDCAD).
- **Link.** https://www.bankofcanada.ca/valet/observations/FXAUSDCAD/json
- **Values used.** 1.3698 for 2024 and 1.3978 for 2025.
- **Used for (Q1).** CIMT is in Canadian dollars and BACI in U.S. dollars.
  Alberta's exports are converted to U.S. dollars before entering the model,
  and the model's estimates are converted back to Canadian dollars for
  reporting.

## 7. UN Comtrade: HS 2022 product descriptions

- **What it is.** The reference list of Harmonized System codes and their
  official descriptions.
- **Link.** https://comtradeapi.un.org/files/v1/app/reference/H6.json
- **Used for.** Product names at the four-digit level in every table. Two
  Canadian special codes that are not in the international list (9901 and
  9802) are named in the code.
- **Things to know.** The dashboard also shows shorter everyday names (for
  example "Crude oil" for heading 2709). Those are paraphrases written for this
  project, listed in `src/make_dashboard.py`; the official text is always
  available on hover and in the table views.

## 8. Budget Lab at Yale: tariff product lists

- **What it is.** A public repository that tracks U.S. tariff measures and
  holds machine-readable copies of the product lists in the official
  proclamations.
- **Link.** https://github.com/Budget-Lab-Yale/tariff-rate-tracker (folder
  `resources`)
- **Files used.**

| File | Content | Use |
|---|---|---|
| `s338_products.csv` | 554 U.S. tariff lines (HTS8) on the three Section 338 lists: alcohol (63), dairy (52), motor vehicles (439) | Defines what is exposed |
| `s338_gn6_exempt_products.csv` | Tariff lines covered by the civil-aircraft exemption | Overlap check |
| `s232_*.csv`, `s232_*.txt` (five files) | Products subject to Section 232 tariffs (steel, aluminium, copper, auto parts and others) | Overlap check |
| `usmca_product_shares_2025.csv` | U.S. tariff lines with imports from Canada in 2025 | Tells whether a product group is fully or only partly covered |

- **Preparation.** U.S. eight-digit codes do not match Canadian eight-digit
  codes, so the 554 lines are reduced to their first six digits, giving 373 HS6
  product groups. In 217 of those every traded U.S. line is listed; in the other
  156 only some are.
- **Things to know.**
  - The repository's records state that the three proclamations were signed on
    20 July 2026, set a 50% tariff on listed products of Canada, and take effect
    on 19 August 2026.
  - This is a third-party transcription of the proclamation annexes, not the
    official legal text.
  - The Section 232 and aircraft overlap is matched on code prefixes. It is an
    indication of what may be exempt, not a legal ruling.

## 9. Dashboard assets

These affect only how the dashboard looks, not any result.

- **Natural Earth country outlines** (1:110 million scale), through the
  `world-atlas` package:
  https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json. Public domain.
- **Typefaces** from Google Fonts: Bricolage Grotesque, IBM Plex Sans and IBM
  Plex Mono, under the SIL Open Font License. They are embedded in the page so
  the dashboard works offline.

## How the databases fit together

- **Country codes.** CIMT uses two-letter codes, BACI its own numeric codes, and
  the World Bank and CEPII three-letter ISO codes. Everything is converted to
  three-letter ISO codes; the mappings are in `src/data_prep.py`.
- **Products.** CIMT, BACI and the U.S. tariff schedule all follow the 2022
  edition of the Harmonized System, which is identical across countries up to
  six digits. Q1 works at four digits and Q2 matches at six.
- **Currency.** Results are reported in Canadian dollars. The model works in
  U.S. dollars internally because BACI does.
- **Years.** The model is trained on 2024 (the latest BACI year). Observed
  exports and exposure use 2025, the last full year before the tariff took
  effect.

## Files on disk

| Folder | Content | In the repository |
|---|---|---|
| `data/raw` | Downloads exactly as published (about 345 MB) | No, re-downloaded by the code |
| `data/processed` | Yearly and HS4 summaries built from the raw files | No, rebuilt by the code |
| `outputs/q1`, `outputs/q2` | Result tables, attachment pages | Yes |
