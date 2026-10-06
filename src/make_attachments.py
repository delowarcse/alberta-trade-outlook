"""Render the report attachments: one table or chart per US-Letter page.

Reads the CSV outputs of q1_observed.py, q1_model.py and q2_exposure.py and
writes attachment_<question>_<n>_*.pdf / .png into outputs/q1 and outputs/q2.
Each page carries its label ("Attachment 1.1 ...") so it can be cited from the
one-page report.
"""
import json
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

import config as C  # noqa: E402
import data_prep as D  # noqa: E402
import q2_exposure  # noqa: E402

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "pdf.fonttype": 42,
    "axes.unicode_minus": False,
})

# Ink and chart chrome
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, BAND = "#e1e0d9", "#c3c2b7", "#f1f0ec"
# Categorical series colours, always assigned in this fixed order
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
NEUTRAL = "#b9b8b0"     # de-emphasised marks and the "other" category

PAGE = (8.5, 11.0)
LEFT, RIGHT = 0.07, 0.93


# --------------------------------------------------------------------------
# Page furniture
# --------------------------------------------------------------------------
def new_page(label, title, subtitle):
    """Start a page; returns (figure, y below which content can be placed)."""
    fig = plt.figure(figsize=PAGE)
    fig.patch.set_facecolor("white")
    title_lines = textwrap.wrap(title, 74)
    sub_lines = textwrap.wrap(subtitle, 118)
    fig.text(LEFT, 0.955, label, fontsize=10, weight="bold", color=INK2)
    fig.text(LEFT, 0.943, "\n".join(title_lines), fontsize=13, weight="bold",
             color=INK, va="top", linespacing=1.2)
    y = 0.943 - 0.0205 * len(title_lines) - 0.006
    fig.text(LEFT, y, "\n".join(sub_lines), fontsize=9, color=INK2, va="top",
             linespacing=1.35)
    return fig, y - 0.0155 * len(sub_lines) - 0.012


def footnote(fig, text, y=0.035):
    lines = []
    for para in text.split("\n"):
        lines.extend(textwrap.wrap(para, 140) or [""])
    fig.text(LEFT, y, "\n".join(lines), fontsize=7.5, color=INK2, va="bottom",
             linespacing=1.4)


def save(fig, folder, stem):
    for ext in ("pdf", "png"):
        fig.savefig(folder / "{}.{}".format(stem, ext), dpi=200, facecolor="white")
    plt.close(fig)
    print("  wrote {}".format(stem))


def style_axes(ax, grid_axis="x"):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom" if grid_axis == "x" else "left"].set_visible(True)
    ax.spines["bottom" if grid_axis == "x" else "left"].set_color(AXIS)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8.5, length=0)


def draw_table(fig, columns, rows, top, bottom=0.11, fontsize=7.6, max_row_h=0.03):
    """columns: [(header, x in 0-1, 'left'|'right')];
    rows: [(cells, kind)] with kind in {'item', 'group', 'total'}."""
    ax = fig.add_axes([LEFT, bottom, RIGHT - LEFT, top - bottom])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    h = min(1.0 / (len(rows) + 2.4), max_row_h / (top - bottom))
    y = 1 - 2.4 * h
    for header, x, align in columns:
        ax.text(x, y + 0.35 * h, header, ha=align, va="bottom", fontsize=fontsize,
                weight="bold", color=INK, linespacing=1.15)
    ax.plot([0, 1], [y, y], color=INK2, linewidth=0.8)
    for cells, kind in rows:
        if kind in ("group", "total"):
            ax.add_patch(Rectangle((0, y - h), 1, h, facecolor=BAND, edgecolor="none"))
        for (header, x, align), cell in zip(columns, cells):
            ax.text(x, y - h / 2, cell, ha=align, va="center", fontsize=fontsize,
                    color=INK, weight="bold" if kind != "item" else "normal")
        y -= h
    ax.plot([0, 1], [y, y], color=AXIS, linewidth=0.8)
    return ax


def money(value, unit=1e6, decimals=0):
    if decimals == 0 and 0 < value / unit < 0.5:
        return "<1"
    return "{:,.{d}f}".format(value / unit, d=decimals)


def pct(value, decimals=1):
    return "{:.{d}f}".format(value, d=decimals)


# --------------------------------------------------------------------------
# Question 1
# --------------------------------------------------------------------------
def q1_observed_table():
    dest = pd.read_csv(C.OUT_Q1 / "observed_top10_destinations.csv")
    prod = pd.read_csv(C.OUT_Q1 / "observed_top10_top5_hs4.csv", dtype={"hs4": str})
    fig, top = new_page(
        "Attachment 1.1",
        "Observed {}: Alberta's top ten export destinations and top five HS4 products".format(C.TARGET_YEAR),
        "Domestic exports by province of origin, customs basis, millions of Canadian dollars. "
        "Shaded rows are destination totals (share of Alberta's total exports); product rows "
        "show the share of exports to that destination.")
    cols = [("Rank", 0.0, "left"), ("HS4", 0.055, "left"),
            ("Destination / product", 0.125, "left"),
            ("Exports (C$ M)", 0.88, "right"), ("Share (%)", 1.0, "right")]
    rows = []
    for d in dest.itertuples():
        rows.append(([str(d.rank), "", d.country, money(d.exports_cad),
                      pct(d.share_of_total_pct)], "group"))
        for p in prod[prod["dest_rank"] == d.rank].itertuples():
            rows.append((["", p.hs4, D.short_name(p.product, 78), money(p.exports_cad),
                          pct(p.share_of_destination_pct)], "item"))
    draw_table(fig, cols, rows, top)
    footnote(fig, "Source: Statistics Canada, Canadian International Merchandise Trade (CIMT) "
                  "database, {} domestic exports; HS 2022 heading descriptions from UN Comtrade. "
                  "Total Alberta domestic exports: C${:.1f} billion.".format(
                      C.TARGET_YEAR, dest["exports_cad"].sum() / dest["share_of_total_pct"].sum() * 100 / 1e9))
    save(fig, C.OUT_Q1, "attachment_1_1_observed_top10")


def q1_potential_table():
    dest = pd.read_csv(C.OUT_Q1 / "predicted_top10_destinations.csv")
    prod = pd.read_csv(C.OUT_Q1 / "predicted_top10_top5_hs4.csv", dtype={"hs4": str})
    fig, top = new_page(
        "Attachment 1.2",
        "Model-estimated {} export potential: Alberta's predicted top ten destinations "
        "and top five HS4 products".format(C.TARGET_YEAR),
        "Model estimates, not observed trade: predictions of a gravity-based machine-learning "
        "model trained on {} bilateral HS4 flows among seven economies. Observed {} exports are "
        "shown alongside for comparison. Millions of Canadian dollars.".format(
            C.TRAIN_YEAR, C.TARGET_YEAR))
    cols = [("Rank", 0.0, "left"), ("HS4", 0.055, "left"),
            ("Destination / product", 0.125, "left"),
            ("Model-estimated\npotential (C$ M)", 0.80, "right"),
            ("Observed {}\n(C$ M)".format(C.TARGET_YEAR), 1.0, "right")]
    rows = []
    for d in dest.itertuples():
        rows.append(([str(d.rank), "", d.country, money(d.potential_cad),
                      money(d.observed_cad)], "group"))
        for p in prod[prod["dest_rank"] == d.rank].itertuples():
            rows.append((["", p.hs4, D.short_name(p.product, 68), money(p.potential_cad),
                          money(p.observed_cad)], "item"))
    draw_table(fig, cols, rows, top)
    half_range = (dest["potential_high_cad"] - dest["potential_low_cad"]) / 2 / dest["potential_cad"]
    footnote(fig, "Potential is what the model expects Alberta to export to a market given "
                  "Alberta's supply of each product to its other markets, the market's import "
                  "demand, size, income, distance, border and trade-agreement status. It does not "
                  "account for infrastructure limits such as pipeline or port access. Destination "
                  "totals depend on model settings: across the five specifications compared they "
                  "vary by a median of plus or minus {:.0f}% (outputs/q1/potential_sensitivity.csv).\n"
                  "Sources: CEPII BACI (HS 2022, {}); Statistics Canada CIMT; World Bank WDI; "
                  "CEPII GeoDist; author's model.".format(100 * half_range.median(), C.TRAIN_YEAR))
    save(fig, C.OUT_Q1, "attachment_1_2_potential_top10")


def q1_gap_chart():
    obs = pd.read_csv(C.OUT_Q1 / "observed_top10_destinations.csv")
    pred = pd.read_csv(C.OUT_Q1 / "predicted_top10_destinations.csv")
    every = pd.read_csv(C.OUT_Q1 / "potential_by_destination.csv")
    keep = set(obs["country"]) | set(pred["country"])
    d = every[every["country"].isin(keep)].sort_values("potential_cad")
    missing = sorted(set(obs["country"]) - set(every["country"]))
    y = np.arange(len(d))
    o, p = d["observed_cad"].values / 1e9, d["potential_cad"].values / 1e9

    fig, top = new_page(
        "Attachment 1.3",
        "Observed {0} exports versus model-estimated {0} potential, by destination".format(C.TARGET_YEAR),
        "Destinations in Alberta's observed or predicted top ten, ordered by estimated potential. "
        "Billions of Canadian dollars, logarithmic scale. The right-hand column is potential "
        "divided by observed exports: above 1 means the market is under-served relative to the model.")
    ax = fig.add_axes([0.21, 0.20, 0.60, top - 0.075 - 0.20])
    style_axes(ax)
    ax.hlines(y, np.minimum(o, p), np.maximum(o, p), color=AXIS, linewidth=2, zorder=2)
    ax.scatter(o, y, s=64, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    ax.scatter(p, y, s=64, color=ORANGE, marker="D", edgecolor="white", linewidth=1.5, zorder=3)
    ax.set_xscale("log")
    ax.set_xlim(0.05, 300)
    ax.set_xticks([0.1, 1, 10, 100])
    ax.set_xticklabels(["0.1", "1", "10", "100"])
    ax.set_yticks(y)
    ax.set_yticklabels(d["country"], color=INK, fontsize=9.5)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xlabel("C$ billions (log scale)", color=INK2, fontsize=9)
    ax.minorticks_off()
    for yi, ratio in zip(y, p / o):
        text = "{:.1f}x".format(ratio) if ratio < 10 else "{:.0f}x".format(ratio)
        ax.text(1.04, yi, text, transform=ax.get_yaxis_transform(), va="center",
                fontsize=9, color=INK)
    ax.text(1.04, len(d) - 0.25, "Potential /\nobserved", transform=ax.get_yaxis_transform(),
            va="bottom", fontsize=8.5, color=INK2, weight="bold")
    ax.legend(handles=[
        Line2D([], [], marker="o", color="none", markerfacecolor=BLUE,
               markeredgecolor="white", markersize=9, label="Observed {} exports".format(C.TARGET_YEAR)),
        Line2D([], [], marker="D", color="none", markerfacecolor=ORANGE,
               markeredgecolor="white", markersize=8,
               label="Model-estimated {} potential".format(C.TARGET_YEAR))],
        loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False,
        fontsize=9, labelcolor=INK, handletextpad=0.3, columnspacing=1.5)
    note = ("Potential is a model estimate (see Attachment 1.2), not a forecast; it ignores "
            "infrastructure limits such as pipeline and port access.")
    if missing:
        note += (" Not scored by the model for lack of World Bank indicators: {}."
                 .format(", ".join(missing)))
    footnote(fig, note + "\nSources: Statistics Canada CIMT; CEPII BACI; World Bank WDI; "
                         "author's model.", y=0.10)
    save(fig, C.OUT_Q1, "attachment_1_3_observed_vs_potential")


def q1_validation_chart():
    pairs = pd.read_csv(C.OUT_Q1 / "model_cv_pair_totals.csv")
    cv = pd.read_csv(C.OUT_Q1 / "model_cv_metrics.csv")
    loeo = cv[cv["scheme"] == "leave-one-exporter-out"]
    chosen = loeo[loeo["selected"]].iloc[0]
    bench = loeo[loeo["model"].str.startswith("PPML")].iloc[0]
    a, p = pairs["actual_usd_m"] / 1e3, pairs["predicted_usd_m"] / 1e3
    canada = pairs["iso_o"] == "CAN"

    fig, top = new_page(
        "Attachment 1.4",
        "Model validation: out-of-sample predictions for exporters the model has not seen",
        "Each point is one exporter-importer pair ({} total trade, US$ billions, logarithmic "
        "scales). Predictions come from a model trained without any flows of that exporter "
        "(leave-one-exporter-out), the test closest to predicting for Alberta.".format(C.TRAIN_YEAR))
    ax = fig.add_axes([0.14, 0.33, 0.72, top - 0.02 - 0.33])
    style_axes(ax, "both")
    ax.spines["left"].set_visible(True)
    ax.spines["left"].set_color(AXIS)
    lim = (min(a.min(), p.min()) * 0.6, max(a.max(), p.max()) * 1.6)
    ax.plot(lim, lim, color=AXIS, linewidth=1, zorder=1)
    ax.scatter(a[~canada], p[~canada], s=56, color=NEUTRAL, edgecolor="white",
               linewidth=1.5, zorder=2)
    ax.scatter(a[canada], p[canada], s=64, color=BLUE, edgecolor="white",
               linewidth=1.5, zorder=3)
    for r in pairs[canada].itertuples():
        ax.annotate(r.iso_d, (r.actual_usd_m / 1e3, r.predicted_usd_m / 1e3),
                    xytext=(6, -3), textcoords="offset points", fontsize=8, color=INK)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ticks = [t for t in (1, 10, 100, 1000) if lim[0] <= t <= lim[1]]
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels(["{:,}".format(t) for t in ticks])
    ax.set_yticklabels(["{:,}".format(t) for t in ticks])
    ax.minorticks_off()
    ax.set_xlabel("Actual trade (US$ B)", color=INK2, fontsize=9)
    ax.set_ylabel("Predicted trade, out of sample (US$ B)", color=INK2, fontsize=9)
    ax.text(lim[1] * 0.75, lim[1] * 0.9, "predicted = actual", fontsize=8, color=MUTED,
            ha="right", va="top", rotation=0)
    ax.legend(handles=[
        Line2D([], [], marker="o", color="none", markerfacecolor=BLUE,
               markeredgecolor="white", markersize=9,
               label="Canada as exporter (labelled by importer)"),
        Line2D([], [], marker="o", color="none", markerfacecolor=NEUTRAL,
               markeredgecolor="white", markersize=9, label="Other exporters")],
        loc="upper left", frameon=False, fontsize=9, labelcolor=INK)

    lines = [
        "Out-of-sample accuracy at the exporter-importer-HS4 level ({:,} rows, leave-one-exporter-out)".format(
            json.load(open(C.OUT_Q1 / "model_summary.json", encoding="utf-8"))["training_rows"]),
        "    Selected model - {}".format(chosen["model"]),
        "        Poisson deviance explained {:.2f}   |   rank correlation {:.2f}   |   "
        "true top-20 products found per pair {:.1f}   |   true top-5 found {:.1f}".format(
            chosen["deviance_explained"], chosen["spearman"],
            chosen["top20_products_hit"], chosen["top5_products_hit"]),
        "    Benchmark - PPML gravity equation without the machine-learning stage",
        "        Poisson deviance explained {:.2f}   |   rank correlation {:.2f}   |   "
        "true top-20 products found per pair {:.1f}   |   true top-5 found {:.1f}".format(
            bench["deviance_explained"], bench["spearman"],
            bench["top20_products_hit"], bench["top5_products_hit"]),
    ]
    fig.text(LEFT, 0.26, "\n".join(lines), fontsize=8.5, color=INK, va="top", linespacing=1.6)
    footnote(fig, "Deviance explained is the Poisson analogue of R-squared (1 = perfect). "
                  "Country-pair-fold results and all candidate models are in "
                  "outputs/q1/model_cv_metrics.csv.\n"
                  "Sources: CEPII BACI (HS 2022, {}); World Bank WDI; CEPII GeoDist; "
                  "author's calculations.".format(C.TRAIN_YEAR), y=0.10)
    save(fig, C.OUT_Q1, "attachment_1_4_model_validation")


# --------------------------------------------------------------------------
# Question 2
# --------------------------------------------------------------------------
def q2_province_table():
    prov = pd.read_csv(C.OUT_Q2 / "province_exposure.csv")
    body = prov[prov["prov"] != "CA"].sort_values("exposed", ascending=False)
    total = prov[prov["prov"] == "CA"]
    fig, top = new_page(
        "Attachment 2.1",
        "Export exposure to U.S. Section 338 tariffs by province and territory, {}".format(C.EXPOSURE_YEAR),
        "Exposure = domestic exports to the United States in HS6 subheadings that contain a "
        "Section 338-listed tariff line. Exposure intensity = exposed exports as a share of the "
        "jurisdiction's total domestic exports to all destinations.")
    cols = [("Province / territory", 0.0, "left"),
            ("Exposed\nexports (C$ M)", 0.35, "right"),
            ("Share of\nCanada (%)", 0.47, "right"),
            ("Exposure\nintensity (%)", 0.60, "right"),
            ("% of exports\nto U.S.", 0.72, "right"),
            ("% of\nGDP", 0.80, "right"),
            ("Net of s.232 / aircraft\noverlap (C$ M)", 1.0, "right")]
    rows = []
    for r in list(body.itertuples()) + list(total.itertuples()):
        rows.append(([r.name, money(r.exposed), pct(r.share_of_canada_pct),
                      pct(r.intensity_pct, 2), pct(r.intensity_us_pct, 2),
                      pct(r.intensity_gdp_pct, 2), money(r.exposed_excl_s232_gn6)],
                     "total" if r.prov == "CA" else "item"))
    draw_table(fig, cols, rows, top - 0.01, bottom=0.42, fontsize=8.5)
    footnote(fig, "HS6 aggregation overstates exposure where only some U.S. tariff lines in a "
                  "subheading are listed, so the headline is an upper bound. The last column "
                  "removes subheadings whose listed lines overlap Section 232 product lists or "
                  "the civil-aircraft exemption, which the proclamations exclude from the tariff.\n"
                  "Sources: Statistics Canada CIMT ({} domestic exports) and table 36-10-0222-01 "
                  "(GDP, latest year); Section 338 and Section 232 lists from the Budget Lab at "
                  "Yale tariff-rate-tracker.".format(C.EXPOSURE_YEAR), y=0.33)
    save(fig, C.OUT_Q2, "attachment_2_1_province_exposure")


def q2_alberta_table(n=15):
    ab = pd.read_csv(C.OUT_Q2 / "alberta_hs4_exposure.csv", dtype={"hs4": str})
    head, rest = ab.head(n), ab.iloc[n:]
    fig, top = new_page(
        "Attachment 2.2",
        "Alberta: major products exposed to U.S. Section 338 tariffs (HS4), {}".format(C.EXPOSURE_YEAR),
        "Exposure intensity = exposed exports as a share of Alberta's exports of the product to "
        "all destinations. U.S. coverage = exposed exports as a share of Alberta's exports of the "
        "product to the United States.")
    cols = [("HS4", 0.0, "left"), ("Product", 0.065, "left"),
            ("Exposed\nexports (C$ M)", 0.57, "right"),
            ("Share of\nexposure (%)", 0.69, "right"),
            ("Exposure\nintensity (%)", 0.81, "right"),
            ("U.S.\ncoverage (%)", 0.93, "right"), ("Note", 1.0, "right")]
    rows = []
    for r in head.itertuples():
        flags = ("a" if r.partial_coverage else "") + ("b" if r.s232_overlap or r.gn6_overlap else "")
        rows.append(([r.hs4, D.short_name(r.product, 48), money(r.exposed, decimals=1),
                      pct(r.share_of_province_exposure_pct), pct(r.intensity_pct),
                      pct(r.coverage_of_us_exports_pct), flags], "item"))
    rows.append((["", "Other exposed products ({} headings)".format(len(rest)),
                  money(rest["exposed"].sum(), decimals=1),
                  pct(rest["share_of_province_exposure_pct"].sum()), "", "", ""], "item"))
    rows.append((["", "Alberta total", money(ab["exposed"].sum(), decimals=1), "100.0",
                  "", "", ""], "total"))
    draw_table(fig, cols, rows, top - 0.01, bottom=0.38, fontsize=8.5)
    footnote(fig, "a  At least one HS6 subheading in the heading is only partly covered by listed "
                  "U.S. tariff lines, so exposure is an upper bound.\n"
                  "b  Listed lines overlap Section 232 product lists or the civil-aircraft "
                  "exemption and may be excluded from the Section 338 tariff.\n"
                  "Sources: Statistics Canada CIMT ({} domestic exports); Section 338 lists from "
                  "the Budget Lab at Yale tariff-rate-tracker; HS descriptions from UN Comtrade."
             .format(C.EXPOSURE_YEAR), y=0.28)
    save(fig, C.OUT_Q2, "attachment_2_2_alberta_products")


def q2_intensity_chart():
    prov = pd.read_csv(C.OUT_Q2 / "province_exposure.csv")
    d = prov.sort_values("intensity_pct")           # includes the Canada total
    y = np.arange(len(d))
    fig, top = new_page(
        "Attachment 2.3",
        "Section 338 exposure intensity by province and territory, {}".format(C.EXPOSURE_YEAR),
        "Exposed exports as a share of each jurisdiction's total domestic exports (%). Labels "
        "give the intensity and, in brackets, the exposed value. Alberta is highlighted; the "
        "darker bar is the national figure.")
    ax = fig.add_axes([0.28, 0.30, 0.56, top - 0.03 - 0.30])
    style_axes(ax)
    colour = {"AB": BLUE, "CA": INK2}
    ax.barh(y, d["intensity_pct"], height=0.55, zorder=2,
            color=[colour.get(p, NEUTRAL) for p in d["prov"]])
    for yi, r in zip(y, d.itertuples()):
        if r.exposed >= 1e8:
            value = "C${:.1f} B".format(r.exposed / 1e9)
        elif r.exposed >= 1e6:
            value = "C${:.0f} M".format(r.exposed / 1e6)
        else:
            value = "under C$1 M"
        ax.text(r.intensity_pct + 0.12, yi, "{:.1f}%  ({})".format(r.intensity_pct, value),
                va="center", fontsize=8.5, color=INK,
                weight="bold" if r.prov in colour else "normal")
    ax.set_yticks(y)
    ax.set_yticklabels(d["name"], color=INK, fontsize=9.5)
    for label, p in zip(ax.get_yticklabels(), d["prov"]):
        label.set_weight("bold" if p in colour else "normal")
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.set_xlim(0, d["intensity_pct"].max() * 1.32)
    ax.set_xlabel("Exposed exports as % of total domestic exports", color=INK2, fontsize=9)
    footnote(fig, "Exposure = {} domestic exports to the United States in HS6 subheadings "
                  "containing a Section 338-listed tariff line (upper bound; see Attachment 2.1).\n"
                  "Sources: Statistics Canada CIMT; Section 338 lists from the Budget Lab at Yale "
                  "tariff-rate-tracker.".format(C.EXPOSURE_YEAR), y=0.20)
    save(fig, C.OUT_Q2, "attachment_2_3_exposure_intensity")


def q2_mix_chart():
    mix = pd.read_csv(C.OUT_Q2 / "province_group_mix.csv").set_index("prov")
    prov = pd.read_csv(C.OUT_Q2 / "province_exposure.csv").set_index("prov")
    order = prov.loc[mix.index, "exposed"].sort_values().index      # largest at the top
    groups = [g for g, _ in q2_exposure.PRODUCT_GROUPS] + [q2_exposure.OTHER_GROUP]
    colours = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, NEUTRAL]
    dark_text = {AQUA, YELLOW, MAGENTA, NEUTRAL}

    fig, top = new_page(
        "Attachment 2.4",
        "Product composition of Section 338 exposure, major exporting provinces, {}".format(C.EXPOSURE_YEAR),
        "Share of each province's exposed exports by product group (%). Provinces are ordered by "
        "exposed value, shown at right.")
    ax = fig.add_axes([0.22, 0.40, 0.60, top - 0.08 - 0.40])
    for side in ax.spines.values():
        side.set_visible(False)
    y = np.arange(len(order))
    left = np.zeros(len(order))
    for g, colour in zip(groups, colours):
        vals = mix.loc[order, g].values
        ax.barh(y, vals, left=left, height=0.5, color=colour, edgecolor="white", linewidth=2)
        for yi, (l, v) in enumerate(zip(left, vals)):
            if v >= 7:
                ax.text(l + v / 2, yi, "{:.0f}".format(v), ha="center", va="center",
                        fontsize=8.5, color=INK if colour in dark_text else "white")
        left += vals
    ax.tick_params(colors=MUTED, labelsize=8.5, length=0)
    ax.set_yticks(y)
    ax.set_yticklabels([C.PROVINCES[p] for p in order], color=INK, fontsize=9.5)
    for label, p in zip(ax.get_yticklabels(), order):
        label.set_weight("bold" if p == "AB" else "normal")
    for yi, p in zip(y, order):
        ax.text(101.5, yi, "C${:.1f} B".format(prov.loc[p, "exposed"] / 1e9), va="center",
                fontsize=9, color=INK)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("% of the province's exposed exports", color=INK2, fontsize=9)
    ax.legend(handles=[Patch(facecolor=c, label=g) for g, c in zip(groups, colours)],
              loc="lower left", bbox_to_anchor=(-0.02, 1.02), ncol=3, frameon=False,
              fontsize=8.5, labelcolor=INK, handlelength=1.2, columnspacing=1.4)
    footnote(fig, "Product groups by HS chapter: agri-food and beverages 01-24; chemicals and "
                  "plastics 28-40; wood, pulp and paper 44-49; machinery and electronics 84-85; "
                  "furniture and other manufactures 94-96. Segments under 7% are unlabelled; all "
                  "values are in outputs/q2/province_group_mix.csv.\n"
                  "Sources: Statistics Canada CIMT ({} domestic exports); Section 338 lists from "
                  "the Budget Lab at Yale tariff-rate-tracker.".format(C.EXPOSURE_YEAR), y=0.29)
    save(fig, C.OUT_Q2, "attachment_2_4_product_mix")


def main():
    print("Question 1 attachments")
    q1_observed_table()
    q1_potential_table()
    q1_gap_chart()
    q1_validation_chart()
    print("Question 2 attachments")
    q2_province_table()
    q2_alberta_table()
    q2_intensity_chart()
    q2_mix_chart()


if __name__ == "__main__":
    main()
