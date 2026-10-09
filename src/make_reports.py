"""Write the two one-page reports and assemble the submission files.

Every figure in the text is read from the result tables, so the reports always
match the analysis. For each question this writes, into outputs/submission:

  Question_N_report.pdf    the one-page report (Arial 12, single spacing)
                           with the author's name and title in the page header
  Question_N_report.docx   the same text, editable in Word
  Question_N_<topic>.pdf   the report followed by its four attachments

The script stops with an error if a report runs past one page.
"""
import io
import json
import os
import sys

import pandas as pd
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

import config as C

OUT = C.ROOT / "outputs" / "submission"
MARGIN = 1.0           # inches, all sides
HEADER = 0.62          # inches from the top edge to the author line
BYLINE = "{} | {}".format(C.AUTHOR, C.AUTHOR_TITLE)
SIZE, LEADING = 12, 13.8   # Arial 12 with single line spacing

ATTACHMENTS = {
    1: ["attachment_1_1_observed_top10", "attachment_1_2_potential_top10",
        "attachment_1_3_observed_vs_potential", "attachment_1_4_model_validation"],
    2: ["attachment_2_1_province_exposure", "attachment_2_2_alberta_products",
        "attachment_2_3_exposure_intensity", "attachment_2_4_product_mix"],
}
TOPIC = {1: "Alberta_export_potential", 2: "Section_338_exposure"}


WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def b(v):
    """Dollars as 'C$12.3 B' or 'C$456 M'."""
    return "C${:.1f} B".format(v / 1e9) if v >= 1e9 else "C${:,.0f} M".format(v / 1e6)


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------
def question_1():
    od = pd.read_csv(C.OUT_Q1 / "observed_top10_destinations.csv")
    op = pd.read_csv(C.OUT_Q1 / "observed_top10_top5_hs4.csv", dtype={"hs4": str})
    pdst = pd.read_csv(C.OUT_Q1 / "predicted_top10_destinations.csv")
    cv = pd.read_csv(C.OUT_Q1 / "model_cv_metrics.csv")
    sens = pd.read_csv(C.OUT_Q1 / "potential_sensitivity.csv")
    summary = json.load(open(C.OUT_Q1 / "model_summary.json", encoding="utf-8"))

    total = od["exports_cad"].iloc[0] / od["share_of_total_pct"].iloc[0] * 100
    us, o = od.iloc[0], od.set_index("country")["exports_cad"]
    crude = op[(op["dest_rank"] == 1) & (op["product_rank"] == 1)].iloc[0]
    crude_first = int((op[op["product_rank"] == 1]["hs4"] == crude["hs4"]).sum())
    loeo = cv[cv["scheme"] == "leave-one-exporter-out"]
    chosen = loeo[loeo["selected"]].iloc[0]
    bench = loeo[loeo["model"].str.startswith("PPML")].iloc[0]
    p = pdst.set_index("country")
    us_p = p.loc[us["country"]]
    rest = pdst[pdst["country"] != us["country"]]
    gaps = rest.sort_values("gap_cad", ascending=False).head(3)
    above = int((rest["gap_cad"] > 0).sum())
    half = ((pdst["potential_high_cad"] - pdst["potential_low_cad"]) / 2 / pdst["potential_cad"]).median()
    specs = [c for c in sens.columns if c.startswith(("PPML", "Hybrid"))]
    top4 = set.intersection(*[set(sens.nlargest(4, c)["country"]) for c in specs])
    stable = [c for c in pdst["country"] if c in top4]
    near = [c for c in ("Japan", "South Korea") if c in p.index]

    methodology = [
        "Data: Statistics Canada CIMT {y} domestic exports by province of origin (HS6 summed to "
        "HS4) for observed trade; CEPII BACI {t} HS4 flows among the United States, Canada, Mexico, "
        "China, South Korea, Japan and the United Kingdom ({n:,} exporter-importer-product rows, "
        "zeros included); World Bank WDI; CEPII GeoDist.".format(
            y=C.TARGET_YEAR, t=C.TRAIN_YEAR, n=summary["training_rows"]),
        "Features: the exporter's supply of each product to its other markets and the importer's "
        "demand from its other suppliers (the flow being predicted is excluded to prevent leakage); "
        "GDP, income, population, tariffs, openness, logistics, urbanisation, internet use, life "
        "expectancy; distance, shared border, language and trade agreements.",
        "Model and validation: a Poisson gravity equation with a gradient-boosting correction. "
        "Tested on exporters held out of training, it explains {:.1f}% of deviance (gravity "
        "equation alone: {:.1f}%) and finds {:.0f} of each pair's 20 largest products.".format(
            100 * chosen["deviance_explained"], 100 * bench["deviance_explained"],
            chosen["top20_products_hit"]),
        "Alberta is treated as a separate economy with its own GDP, population, HS4 exports, "
        "distance from Calgary and U.S. border. Assumption: Canadian values are used as proxies for "
        "trade agreements, official language and logistics performance. Potential is a model "
        "estimate for {} across {} markets, in Canadian dollars. It is not a forecast.".format(
            C.TARGET_YEAR, summary["destinations_scored"]),
    ]
    analysis = [
        "Observed {y}: Alberta exported {tot}, of which {s:.1f}% ({usv}) went to the United States, "
        "followed by China ({cn}) and Japan ({jp}). Crude oil is the largest product in {k} of the "
        "ten largest markets and {c:.0f}% of U.S. sales (Attachment 1.1).".format(
            y=C.TARGET_YEAR, tot=b(total), s=us["share_of_total_pct"], usv=b(us["exports_cad"]),
            cn=b(o["China"]), jp=b(o["Japan"]), k=WORDS[crude_first],
            c=crude["share_of_destination_pct"]),
        "Model-estimated {} potential, largest ten markets: {} (Attachment 1.2). These are "
        "estimates, shown separately from observed trade throughout.".format(
            C.TARGET_YEAR, ", ".join("{} {:.1f}".format(r.country, r.potential_cad / 1e9)
                                     for r in pdst.itertuples()) + " (C$ billions)"),
        "Diversification: estimated potential exceeds {} sales in {} of the {} largest markets "
        "after the United States. The widest gaps are {} (Attachment 1.3).".format(
            C.TARGET_YEAR, "all" if above == len(rest) else WORDS[above], WORDS[len(rest)],
            ", ".join("{} (+{})".format(r.country, b(r.gap_cad)) for r in gaps.itertuples())),
        "Concentration: U.S. sales are {:.1f} times the model estimate ({}). This measures "
        "reliance on one customer; it does not predict a decline.".format(
            us_p["observed_cad"] / us_p["potential_cad"], b(us_p["potential_cad"])),
        "Nearest-term opportunities: {} already buy from Alberta and show potential about {:.1f} "
        "times current sales.".format(
            " and ".join(near), sum(p.loc[c, "potential_cad"] for c in near)
            / sum(p.loc[c, "observed_cad"] for c in near)),
        "Reliability: estimates move by about {:.0f}% up or down across the {} model settings "
        "tested, but the {} are the four largest markets in every one (Attachment 1.4). The model "
        "does not account for pipeline or port capacity, and crude oil leads the estimated "
        "potential in Europe and India, so the ranking of markets is more dependable than the "
        "dollar values.".format(100 * half, WORDS[len(specs)],
                                ", ".join(stable[:-1]) + " and " + stable[-1]),
    ]
    return "Question 1: Alberta's Export Growth and Diversification Potential", methodology, analysis


def question_2():
    prov = pd.read_csv(C.OUT_Q2 / "province_exposure.csv").set_index("prov")
    ab_p = pd.read_csv(C.OUT_Q2 / "alberta_hs4_exposure.csv", dtype={"hs4": str})
    comp = pd.read_csv(C.OUT_Q2 / "province_comparison.csv").set_index("prov")
    mix = pd.read_csv(C.OUT_Q2 / "province_group_mix.csv").set_index("prov")
    listed = pd.read_csv(C.OUT_Q2 / "s338_hs6_list.csv", dtype={"hs6": str})
    ca, ab = prov.loc["CA"], prov.loc["AB"]
    rank = int(prov.drop("CA")["exposed"].rank(ascending=False)["AB"])
    top3 = ab_p.head(3)
    machinery = "Machinery and electronics"
    partial = int((listed["coverage"] != "full").sum())

    def share(code):
        return "{} {:.1f}%".format(prov.loc[code, "name"], prov.loc[code, "intensity_pct"])

    methodology = [
        "Data: the three U.S. Section 338 lists ({} HTS8 lines; 50% tariff on products of Canada "
        "from August 19, 2026) from the Budget Lab at Yale, and Statistics Canada CIMT {} domestic "
        "exports to the United States by province and HS6. {} is the last full year before the "
        "measure.".format(int(listed["hts8_listed"].sum()), C.EXPOSURE_YEAR, C.EXPOSURE_YEAR),
        "Exposure: U.S. lines are reduced to {} HS6 subheadings, and exposure is exports to the "
        "United States in those subheadings. In {} of them only some U.S. lines are listed, so the "
        "result is an upper bound.".format(len(listed), partial),
        "Exposure intensity = exposed exports divided by total domestic exports to all "
        "destinations, for a province or an HS4 product. Shares of exports to the United States "
        "and of GDP are also reported.",
        "Assumptions: domestic exports are used because the tariff applies to products of Canada. "
        "The proclamations exclude goods under Section 232 and civil aircraft; a second estimate "
        "removes subheadings overlapping those lists. It is indicative, not a legal ruling. "
        "Exposure is trade covered, not tariff cost.",
    ]
    analysis = [
        "Canada: {} of {} exports are exposed, {:.1f}% of exports to the United States and {:.1f}% "
        "of all exports ({} after likely exemptions). Ontario holds {:.0f}%, Quebec {:.0f}% and "
        "British Columbia {:.0f}% (Attachment 2.1).".format(
            b(ca["exposed"]), C.EXPOSURE_YEAR, ca["intensity_us_pct"], ca["intensity_pct"],
            b(ca["exposed_excl_s232_gn6"]), prov.loc["ON", "share_of_canada_pct"],
            prov.loc["QC", "share_of_canada_pct"], prov.loc["BC", "share_of_canada_pct"]),
        "Alberta: {} exposed, ranked {} by value ({:.1f}% of the national total) but with an "
        "intensity of {:.1f}%, against {}, {} and {} (Attachment 2.3). Energy products, which "
        "dominate Alberta's exports, are not on the lists.".format(
            b(ab["exposed"]), {1: "first", 2: "second", 3: "third", 4: "fourth"}.get(rank, str(rank)),
            ab["share_of_canada_pct"], ab["intensity_pct"], share("QC"), share("BC"), share("ON")),
        "Alberta's main exposed products are {} (Attachment 2.2). For each, {:.0f}% to {:.0f}% of "
        "the product's total exports are exposed.".format(
            "; ".join("{} ({}, {})".format(n, r.hs4, b(r.exposed)) for n, r in
                      zip(["pumps and compressors", "electrical control panels",
                           "chemical preparations"], top3.itertuples())),
            top3["intensity_pct"].min(), top3["intensity_pct"].max()),
        "Comparison: like British Columbia and Saskatchewan, Alberta's exposure is led by "
        "machinery and electronics ({:.0f}% of its exposure, against {:.0f}% in Ontario and {:.0f}% "
        "in Quebec, where it is spread across plastics, furniture, paper and food). It is more "
        "concentrated: the top three products are {:.0f}% of Alberta's exposure, {:.0f}% of "
        "Ontario's and {:.0f}% of Quebec's (Attachment 2.4).".format(
            mix.loc["AB", machinery], mix.loc["ON", machinery], mix.loc["QC", machinery],
            comp.loc["AB", "top3_share_pct"], comp.loc["ON", "top3_share_pct"],
            comp.loc["QC", "top3_share_pct"]),
        "Implications for Alberta: (1) the provincial impact is small, but most export sales of "
        "the affected products are exposed, so support should be targeted at those producers; "
        "(2) only {:.0f}% of Alberta's exposure ({}) remains after likely exemptions, "
        "against {:.0f}% nationally, so confirming the tariff status of its largest products is the "
        "first priority; (3) low exposure depends on energy staying off the lists, while {:.0f}% of "
        "Alberta's exports go to the United States.".format(
            100 * ab["exposed_excl_s232_gn6"] / ab["exposed"], b(ab["exposed_excl_s232_gn6"]),
            100 * ca["exposed_excl_s232_gn6"] / ca["exposed"], ab["us_share_of_exports_pct"]),
    ]
    return "Question 2: Canada's Exposure to U.S. Section 338 Trade Measures", methodology, analysis


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def _register_arial():
    """Use the system's Arial; Helvetica has identical metrics if it is absent."""
    folders = ["/System/Library/Fonts/Supplemental", "/Library/Fonts",
               os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
               "/usr/share/fonts/truetype/msttcorefonts"]
    for folder in folders:
        for regular, bold in (("Arial.ttf", "Arial Bold.ttf"), ("arial.ttf", "arialbd.ttf")):
            r, bd = os.path.join(folder, regular), os.path.join(folder, bold)
            if os.path.exists(r) and os.path.exists(bd):
                pdfmetrics.registerFont(TTFont("Arial", r))
                pdfmetrics.registerFont(TTFont("Arial-Bold", bd))
                return "Arial", "Arial-Bold"
    return "Helvetica", "Helvetica-Bold"


def write_pdf(path, title, methodology, analysis, footer):
    regular, bold = _register_arial()
    body = ParagraphStyle("body", fontName=regular, fontSize=SIZE, leading=LEADING)
    head = ParagraphStyle("head", parent=body, fontName=bold, spaceBefore=5, spaceAfter=1)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=2,
                            bulletFontName=regular, bulletFontSize=SIZE)   # the bullet itself is Arial 12 too
    story = [Paragraph(title, ParagraphStyle("title", parent=body, fontName=bold)),
             Paragraph("Methodology", head)]
    story += [Paragraph(t, bullet, bulletText="\u2022") for t in methodology]
    story.append(Paragraph("Analysis", head))
    story += [Paragraph(t, bullet, bulletText="\u2022") for t in analysis]
    if footer:
        story += [Spacer(1, 4), Paragraph(footer, body)]
    def header(canvas, doc):
        # In the top margin, so it does not take space from the one-page body.
        canvas.setFont(regular, SIZE)
        canvas.drawString(MARGIN * inch + 6, letter[1] - HEADER * inch, BYLINE)   # 6 pt: the text frame's own padding

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=letter, leftMargin=MARGIN * inch, rightMargin=MARGIN * inch,
                      topMargin=MARGIN * inch, bottomMargin=MARGIN * inch, title=title,
                      author=C.AUTHOR).build(story, onFirstPage=header)
    pages = len(PdfReader(io.BytesIO(buffer.getvalue())).pages)
    if pages != 1:
        sys.exit("{} runs to {} pages; shorten the text in make_reports.py.".format(path.name, pages))
    path.write_bytes(buffer.getvalue())


def write_docx(path, title, methodology, analysis, footer):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Inches(MARGIN))
    for style in ("Normal", "List Bullet"):
        font = doc.styles[style].font
        font.name, font.size = "Arial", Pt(SIZE)
        doc.styles[style].element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
        fmt = doc.styles[style].paragraph_format
        fmt.space_before = fmt.space_after = Pt(0)
        fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE

    doc.core_properties.author = C.AUTHOR
    doc.core_properties.title = title
    section.header_distance = Inches(HEADER) - Pt(SIZE)
    section.header.paragraphs[0].text = BYLINE

    def heading(text, gap=0):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(gap)
        p.add_run(text).bold = True

    heading(title)
    heading("Methodology", 5)
    for t in methodology:
        doc.add_paragraph(t, style="List Bullet")
    heading("Analysis", 5)
    for t in analysis:
        doc.add_paragraph(t, style="List Bullet")
    if footer:
        doc.add_paragraph(footer).paragraph_format.space_before = Pt(4)
    doc.save(str(path))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    footer = "Code, data workflow and dashboard: {}".format(C.REPOSITORY_URL) if C.REPOSITORY_URL else ""
    for number, build in ((1, question_1), (2, question_2)):
        title, methodology, analysis = build()
        report = OUT / "Question_{}_report.pdf".format(number)
        write_pdf(report, title, methodology, analysis, footer)
        write_docx(report.with_suffix(".docx"), title, methodology, analysis, footer)
        combined = PdfWriter()
        folder = C.OUT_Q1 if number == 1 else C.OUT_Q2
        for part in [report] + [folder / (name + ".pdf") for name in ATTACHMENTS[number]]:
            for page in PdfReader(str(part)).pages:
                combined.add_page(page)
        target = OUT / "Question_{}_{}.pdf".format(number, TOPIC[number])
        with open(target, "wb") as f:
            combined.write(f)
        print("  wrote {} ({} pages) and the one-page report as PDF and Word".format(
            target.name, len(combined.pages)))


if __name__ == "__main__":
    main()
