"""
report_template.py
Shared executive-report design system for this portfolio's PPTX decks --
colors, layout constants, and the primitive building blocks (rectangles,
text boxes, the slide header/footer band, stat cards, eyebrows, panels,
tables, footnotes).

Every project's own report_builder.py imports this module for the shared
look, then adds only the slide content and layout specific to that
project's story (which stats, which charts, how many slides). Keeping the
design system in one place means a visual tweak here propagates to every
project's report instead of needing to be hunted down across N
near-identical copies of the same helper functions.

Usage from a project's code/report_builder.py:

    import os, sys
    _TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
    sys.path.insert(0, _TEMPLATE_DIR)
    from report_template import (
        INK, ACCENT, BG_LIGHT, BG_ALT, DIVIDER, LABEL_CLR,
        BODY_CLR, FOOTER_CLR, WHITE, HEAD_FONT, BODY_FONT, SLIDE_W, SLIDE_H, MARGIN,
        new_presentation, new_slide, add_text, add_stat_card, add_eyebrow,
        add_panel, add_table, add_footnote, save_report,
    )

    KICKER = "<Project name>"
    FOOTER = "<Method>, <one-line tagline>"

    def build_executive_report(..., output_dir):
        prs = new_presentation()
        s1 = new_slide(prs, KICKER, FOOTER, "Executive Summary", 1, total_pages)
        ...
        return save_report(prs, output_dir, "Executive_<Project>_Report")

The "../../../Executive_Report_Template" path assumes the standard project
layout: Project/<Category>/<Project Name>/code/report_builder.py -- three
levels up from code/ reaches Project/, where this folder lives as a sibling
of every category folder.

Design notes (why the deck looks the way it does):
- One ink color for text and structure, ONE accent color for the single
  thing a slide wants the eye to land on. No second "brand" color.
- Plain white slides. Separation comes from whitespace and hairline rules,
  not from filled boxes, so stat cards and panels have no background fill.
- Georgia for slide titles, Calibri for everything else. Georgia ships with
  Office, macOS and Google Slides. Calibri is kept for body text on purpose:
  every layout in the project builders was sized for its narrow width, and
  a wider face (Arial, Segoe UI) makes bullets and table headers overflow.
  Numbers stay in Calibri because Georgia's old-style figures drop below
  the line.
- Slide titles are meant to be the slide's conclusion as a sentence
  ("Overtime doubles resignation risk"), not a topic label ("Drivers").
- Section labels (add_eyebrow) are sentence case, not ALL CAPS.
"""

import os
from datetime import datetime

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# --- Design tokens -----------------------------------------------------
INK, ACCENT = "1E2328", "2F6F73"          # near-black ink, muted teal accent
BG_LIGHT, BG_ALT, DIVIDER = "F7F6F3", "EFEDE8", "D8D5CE"   # warm greys
LABEL_CLR, BODY_CLR = "6F6B64", "33363A"
FOOTER_CLR, WHITE = "8E8A83", "FFFFFF"
HEAD_FONT, BODY_FONT = "Georgia", "Calibri"

SLIDE_W, SLIDE_H, MARGIN = 10.0, 7.5, 0.5


def new_presentation():
    return Presentation()


def _rgb(hexstr):
    return RGBColor.from_string(hexstr)


def _rect(slide, left, top, width, height, color):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    shp.fill.solid()
    shp.fill.fore_color.rgb = _rgb(color)
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_text(slide, left, top, width, height, runs, align=PP_ALIGN.LEFT, font=None, anchor=None, space_after=None):
    """
    runs : list of (line, size, bold, color_hex, italic) tuples, one per paragraph.
    font   : typeface for every run; defaults to BODY_FONT.
    anchor : optional MSO_ANCHOR (e.g. MSO_ANCHOR.BOTTOM) for vertical alignment.
    space_after : optional gap after each paragraph, in points. Use it to stack
                  bullets in ONE text box so long ones push the rest down
                  instead of overlapping a fixed y position.
    """
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    if anchor is not None:
        tf.vertical_anchor = anchor
    for i, (line, size, bold, color, italic) in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        if space_after is not None:
            p.space_after = Pt(space_after)
        run = p.runs[0]
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = _rgb(color)
        run.font.name = font or BODY_FONT
    return box


def new_slide(prs, kicker, footer, title_text, page_num, total_pages=None):
    """
    The shared header + footer every slide starts from: a serif title on
    plain white, one hairline under it, and a quiet footer line.

    kicker, footer : project-specific strings, e.g.
                      kicker = "Headcount attrition"
                      footer = "Cox proportional hazards on the IBM HR dataset"
                     The kicker is printed small in the footer (left), next
                     to the footer text, instead of as an ALL-CAPS banner.
    total_pages    : if given, the page number reads "3 / 7"; if None, just "3".
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, MARGIN, 0.38, SLIDE_W - 2 * MARGIN, 0.8,
             [(title_text, 26, False, INK, False)], font=HEAD_FONT)
    _rect(slide, MARGIN, 1.3, SLIDE_W - 2 * MARGIN, 0.012, DIVIDER)
    _rect(slide, MARGIN, 6.83, SLIDE_W - 2 * MARGIN, 0.01, DIVIDER)
    footer_line = f"{kicker}  \u00b7  {footer}" if kicker else footer
    add_text(slide, MARGIN, 6.94, 7.6, 0.28, [(footer_line, 10, False, FOOTER_CLR, False)])
    page_label = f"{page_num} / {total_pages}" if total_pages else f"{page_num}"
    add_text(slide, 8.39, 6.94, 1.11, 0.28, [(page_label, 10, False, FOOTER_CLR, False)], align=PP_ALIGN.RIGHT)
    return slide


def add_stat_card(slide, left, top, value, label, accent=ACCENT, bg=None, value_color=INK,
                   width=2.12, height=1.44, value_size=28, label_size=12):
    """
    A headline number with a short label under it. No filled box: a short
    rule in `accent` sits above the number instead. Pass bg to get a tinted
    background back for the rare case that needs one.
    """
    if bg:
        _rect(slide, left, top, width, height, bg)
    _rect(slide, left, top, 0.5, 0.035, accent)
    add_text(slide, left, top + 0.1, width - 0.1, height - 0.12,
          [(value, value_size, True, value_color, False), (label, label_size, False, LABEL_CLR, False)])


def add_eyebrow(slide, left, top, width, text, color=LABEL_CLR):
    """A small sentence-case section label above a chart or text block."""
    add_text(slide, left, top, width, 0.28, [(text, 12, True, color, False)])


def add_panel(slide, left, top, width, height, accent=INK, bg=None):
    """
    Marks out a text block with a hairline rule along its top edge (accent
    color). bg is optional and off by default: panels read as columns of
    text, not as cards.
    """
    if bg:
        _rect(slide, left, top, width, height, bg)
    _rect(slide, left, top, width, 0.015, accent)


def add_footnote(slide, left, top, width, text, color=FOOTER_CLR):
    add_text(slide, left, top, width, 0.56, [(text, 11, False, color, True)])


def add_table(slide, left, top, width, headers, rows, header_h=0.5, row_h=0.45, first_col_frac=0.24):
    """
    A grid styled to match the design system instead of pptx's default
    table look: bold ink header text over a single ink rule, hairline
    dividers between rows, no filled header band and no zebra stripes. The first column is wider, bold, and left-aligned (an
    entity label like "City" or "Scenario"); the rest are centered numeric/
    text columns. Pass first_col_frac=None for plain equal-width columns.

    headers : list of column labels.
    rows    : list of tuples, one per row, same length as headers.

    Returns the y-coordinate of the table's bottom edge (inches), so
    callers can position content below it without hardcoding a height.
    """
    n_cols = len(headers)
    if first_col_frac is not None:
        first_w = width * first_col_frac
        other_w = (width - first_w) / (n_cols - 1)
        col_widths = [first_w] + [other_w] * (n_cols - 1)
    else:
        col_widths = [width / n_cols] * n_cols

    x = left
    for i, (label, w) in enumerate(zip(headers, col_widths)):
        align = PP_ALIGN.LEFT if i == 0 else PP_ALIGN.CENTER
        pad = 0.2 if i == 0 else 0
        add_text(slide, x + pad, top, w - pad, header_h, [(label, 12, True, INK, False)], align=align,
                 anchor=MSO_ANCHOR.BOTTOM)
        x += w
    _rect(slide, left, top + header_h - 0.02, width, 0.02, INK)

    y = top + header_h
    for i, row_vals in enumerate(rows):
        x = left
        for j, (w, val) in enumerate(zip(col_widths, row_vals)):
            align = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            pad = 0.2 if j == 0 else 0
            bold = j == 0
            color = INK if j == 0 else BODY_CLR
            add_text(slide, x + pad, y, w - pad, row_h, [(str(val), 13, bold, color, False)], align=align)
            x += w
        y += row_h
        _rect(slide, left, y - 0.01, width, 0.01, DIVIDER)

    return y


def save_report(prs, output_dir, filename_prefix):
    """Save to output_dir/slides/<filename_prefix>_<YYYYMMDD>.pptx, creating the folder if needed. Returns the saved path."""
    slides_dir = os.path.join(output_dir, "slides")
    os.makedirs(slides_dir, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    report_path = os.path.join(slides_dir, f"{filename_prefix}_{date_str}.pptx")
    prs.save(report_path)
    return report_path

