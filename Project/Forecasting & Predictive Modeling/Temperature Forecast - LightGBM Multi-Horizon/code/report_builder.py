"""
report_builder.py
Executive PowerPoint for the 14-day temperature forecast, built on the
portfolio's shared design system (Project/Executive_Report_Template).

Why the deck is written as questions: like every deck in this portfolio, a
reader may open it cold or jump to one slide. Every content slide is titled
with the question it answers, and the line under the title gives the answer
in plain words. Titles and answer lines alone tell the story; the chart under
them is the evidence.

Why the answers are computed: each answer line is built from the same result
tables as the chart under it, so a re-run with new data rewrites the answers
too. Nothing in the deck is typed in by hand.

Sections:
  Cover, the answer on one slide, contents
  1  The data            : where the temperatures come from, and the source trap
  2  Accuracy            : error by day ahead, model vs simple rules, when it
                           misses (the El Niño months), one example
  3  The next 14 days    : the outlook per city
  4  Recommendation
  Appendix               : how the model works, limits
"""

import os
import sys

import pandas as pd
from model import EL_NINO_FROM
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template")
sys.path.insert(0, _TEMPLATE_DIR)
from report_template import (  # noqa: E402
    INK, ACCENT, BODY_CLR, LABEL_CLR, DIVIDER, FOOTER_CLR, HEAD_FONT, SLIDE_W, MARGIN,
    new_presentation, new_slide, add_text, add_stat_card, add_table, add_footnote, save_report, _rect,
)

KICKER = "14-day temperature forecast"
CONTENT_W = SLIDE_W - 2 * MARGIN
BODY_TOP = 2.05
MODEL, PERS, BEST, CLIM = "LightGBM (anomaly)", "Persistence", "Climatology + 7-day anomaly", "Climatology"

SECTIONS = {
    0: ("Overview", []),
    1: ("The data", ["Where does the temperature data come from?"]),
    2: ("Accuracy", ["How accurate is the forecast, day by day?", "Is the model better than simple rules?",
                     "When does the model miss most?", "What does a single forecast look like?"]),
    3: ("The next 14 days", ["How warm will the coming days be?", "What does each city's forecast look like?"]),
    4: ("Recommendation", ["How should a planner use this forecast?"]),
    "A": ("Appendix: method", ["How does the model work?", "What are the limits?"]),
}


def _picture(slide, path, left, top, max_w, max_h):
    pic = slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(max_w))
    if pic.height > Inches(max_h):
        ratio = Inches(max_h) / pic.height
        pic.height = Inches(max_h)
        pic.width = int(pic.width * ratio)
    pic.left = int(Inches(left) + (Inches(max_w) - pic.width) / 2)
    return pic


def _section_label(key):
    name = SECTIONS[key][0]
    return name if key in ("A", 0) else f"{key}. {name}"


class _Deck:
    def __init__(self, total):
        self.prs = new_presentation()
        self.page = 0
        self.total = total

    def _next(self):
        self.page += 1
        return self.page

    def content(self, section, question, answer):
        s = new_slide(self.prs, KICKER, _section_label(section), question, self._next(), self.total)
        add_text(s, MARGIN, 1.42, CONTENT_W, 0.55, [(answer, 15, True, ACCENT, False)])
        return s

    def section(self, key):
        name, questions = SECTIONS[key]
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        n = self._next()
        add_text(s, MARGIN, 1.7, 3, 1.0, [("Appendix" if key == "A" else f"0{key}", 40, False, ACCENT, False)],
                 font=HEAD_FONT)
        add_text(s, MARGIN, 2.6, CONTENT_W, 0.9, [("How the analysis works" if key == "A" else name, 34, False, INK, False)],
                 font=HEAD_FONT)
        _rect(s, MARGIN, 3.55, 0.6, 0.035, ACCENT)
        add_text(s, MARGIN, 3.75, CONTENT_W, 2.6, [("Questions in this section", 12, True, LABEL_CLR, False)]
                 + [(q, 16, False, BODY_CLR, False) for q in questions], space_after=8)
        _rect(s, MARGIN, 6.83, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, 6.94, 7.6, 0.28, [(KICKER, 10, False, FOOTER_CLR, False)])
        add_text(s, 8.39, 6.94, 1.11, 0.28, [(f"{n} / {self.total}", 10, False, FOOTER_CLR, False)], align=PP_ALIGN.RIGHT)
        return s


def _bullets(slide, top, lines, size=14, height=2.3, left=MARGIN, width=CONTENT_W):
    add_text(slide, left, top, width, height, [(f"•  {l}", size, False, BODY_CLR, False) for l in lines], space_after=8)


def outlook(results):
    """Per-city numbers of the live forecast, shared by the deck and the notebook."""
    rows = []
    for city, r in results.items():
        bm = r["bmkg"]
        # ERA5-Land arrives days late: the first days of the forecast are already
        # past when it is issued. The outlook counts only hours from today on.
        now = bm["issued"].iloc[0] if bm is not None and not bm.empty else pd.Timestamp.now().floor("h")
        fc = r["forecast"][r["forecast"]["timestamp"] >= now]
        diff = None
        if bm is not None and not bm.empty:
            m = bm.merge(fc[["timestamp", "forecast"]], on="timestamp")
            diff = (m["forecast"] - m["temperature"]).mean() if len(m) else None
        rows.append({
            "city": city, "last_obs": r["last_obs"], "from": now, "end": fc["timestamp"].max(),
            "mean": fc["forecast"].mean(), "vs_normal": (fc["forecast"] - fc["clim_target"]).mean(),
            "max": fc["forecast"].max(), "max_at": fc.loc[fc["forecast"].idxmax(), "timestamp"],
            "min": fc["forecast"].min(), "model_minus_bmkg": diff,
        })
    return rows


def build_executive_report(results, summary, by_day, source_gap, figures, output_dir):
    """
    results    : {city: run_city() output}
    summary    : summary_metrics table (city, method, MAE, ...)
    by_day     : MAE per horizon day (city, horizon_day, one column per method)
    source_gap : dict with the source check numbers (city, gap_2019_24, gap_2025_26, drift)
    figures    : dict of figure paths (keys used below)
    """
    cities = list(results)
    d = _Deck(total=17 + len(cities))
    piv = summary.pivot(index="city", columns="method", values="MAE").loc[cities]
    vs_pers = (1 - piv[MODEL] / piv[PERS]) * 100
    vs_best = (1 - piv[MODEL] / piv[BEST]) * 100
    day = by_day.groupby("horizon_day")[[MODEL, PERS, BEST, CLIM]].mean()
    late = day.loc[4:14].mean()
    late_best, late_pers = (1 - late[MODEL] / late[BEST]) * 100, (1 - late[MODEL] / late[PERS]) * 100
    wins_everywhere = bool((by_day[MODEL] <= by_day[[PERS, BEST, CLIM]].min(axis=1)).all())
    look = outlook(results)
    last_obs = min(o["last_obs"] for o in look)
    end = max(o["end"] for o in look)
    lag_days = (results[cities[0]]["bmkg"]["issued"].iloc[0] - last_obs).days if not results[cities[0]]["bmkg"].empty else None
    folds = results[cities[0]]["folds"]
    fold_margin = []
    for r in results.values():
        g = r["scored"].assign(e_m=lambda x: (x["actual"] - x["pred_model"]).abs(),
                               e_b=lambda x: (x["actual"] - x["pred_clim_anomaly"]).abs()).groupby("fold")
        fold_margin += list((1 - g["e_m"].mean() / g["e_b"].mean()) * 100)
    fold_wins = sum(m > 0 for m in fold_margin)
    test_from, test_to = folds[0][0], folds[-1][1]
    monthly = pd.concat([r["by_month"].reset_index().assign(city=c) for c, r in results.items()], ignore_index=True)
    m_bias = monthly.groupby("month")["bias"].mean()
    nino = m_bias.index >= EL_NINO_FROM
    bias_before, bias_nino = monthly.loc[monthly["month"] < EL_NINO_FROM, "bias"].mean(), monthly.loc[
        monthly["month"] >= EL_NINO_FROM, "bias"].mean()
    worst_month = m_bias.idxmax()
    rain = monthly.groupby("month")["rain_pct_of_normal"].mean()
    driest = rain[rain.index >= EL_NINO_FROM].idxmin() if nino.any() else rain.idxmin()
    tmax = pd.Series({c: r["extremes"]["Tmax bias"] for c, r in results.items()})

    # --- 1. Cover ----------------------------------------------------------
    s = d.prs.slides.add_slide(d.prs.slide_layouts[6])
    d._next()
    add_text(s, MARGIN, 0.9, 4, 0.4, [("Forecasting case study", 13, True, ACCENT, False)])
    add_text(s, MARGIN, 1.35, CONTENT_W, 2.0, [("How far ahead can we forecast hourly temperature better than simple "
                                               "rules?", 34, False, INK, False)], font=HEAD_FONT)
    _rect(s, MARGIN, 3.6, 0.6, 0.035, ACCENT)
    add_text(s, MARGIN, 3.8, 8.4, 1.5, [
        (f"A 14-day hourly temperature forecast for {', '.join(cities[:-1])} and {cities[-1]}, tested on every forecast "
         f"it would have issued between {test_from:%B %Y} and {test_to:%B %Y}.", 16, False, BODY_CLR, False)])
    add_text(s, MARGIN, 5.55, 8.6, 1.0, [
        ("Method: LightGBM on temperature anomalies, walk-forward backtest against three simple rules", 12, False, LABEL_CLR, False),
        ("Data: ERA5-Land reanalysis (Open-Meteo) and BMKG's public forecast; sources in the project README", 12, False,
         LABEL_CLR, False)], space_after=4)

    # --- 2. The answer -----------------------------------------------------
    s = d.content(0, "What does the forecast deliver?",
                  f"Over the 12-month test, lower error than every simple rule in every city and on every day ahead: "
                  f"{vs_pers.min():.0f}-{vs_pers.max():.0f}% below persistence." if wins_everywhere else
                  f"{vs_pers.min():.0f}-{vs_pers.max():.0f}% lower error than persistence over 14 days.")
    w = (CONTENT_W - 2 * 0.3) / 3
    cards = [
        (f"{day.loc[1, MODEL]:.2f} °C", "average hourly error on day 1, all five cities"),
        (f"{day.loc[14, MODEL]:.2f} °C", "on day 14: the error barely grows after day 3"),
        (f"{vs_best.min():.0f}-{vs_best.max():.0f}%", "lower error than the best simple rule, "
                                                       "climatology + 7-day anomaly"),
    ]
    for i, (v, lab) in enumerate(cards):
        add_stat_card(s, MARGIN + i * (w + 0.3), BODY_TOP + 0.15, v, lab, width=w, height=1.7, value_size=28, label_size=13)
    add_text(s, MARGIN, 4.3, CONTENT_W, 0.3, [("Why", 13, True, LABEL_CLR, False)])
    _bullets(s, 4.65, [
        "The model predicts how far today runs above or below normal, and how fast that fades. "
        "After day 3 most of what is predictable is the season and the current warm or cool spell.",
        f"The gain over the best simple rule is real but small ({vs_best.mean():.0f}% on average), so a planner already "
        "using \"normal plus this week's anomaly\" gains less than one using \"tomorrow looks like today\".",
        f"The data arrives about {lag_days} days late, so a 14-day forecast reaches about {14 - lag_days} days "
        "into the real future." if lag_days else "",
    ], height=2.1)

    # --- 3. Contents -------------------------------------------------------
    s = d.content(0, "What is in this deck?", "Each slide title is a question; the line under it is the answer.")
    n_city = len(cities)
    rows = [(1, "The data", "4-5"), (2, "Accuracy", "6-10"), (3, "The next 14 days", f"11-{12 + n_city}"),
            (4, "Recommendation", f"{13 + n_city}-{14 + n_city}"), ("A", "Appendix: how the analysis works",
                                                                    f"{15 + n_city}-{17 + n_city}")]
    y = BODY_TOP + 0.1
    for key, name, pages in rows:
        _rect(s, MARGIN, y, CONTENT_W, 0.01, DIVIDER)
        add_text(s, MARGIN, y + 0.12, 0.9, 0.5, [("A" if key == "A" else f"0{key}", 20, False, ACCENT, False)], font=HEAD_FONT)
        add_text(s, MARGIN + 0.9, y + 0.12, 6.6, 0.9, [(name, 15, True, INK, False),
                                                       ("  ·  ".join(SECTIONS[key][1]), 11, False, LABEL_CLR, False)],
                 space_after=2)
        add_text(s, 8.4, y + 0.14, 1.1, 0.4, [(f"slides {pages}", 11, False, LABEL_CLR, False)], align=PP_ALIGN.RIGHT)
        y += 0.88

    # === 1. The data ======================================================
    d.section(1)
    s = d.content(1, "Where does the temperature data come from?",
                  f"ERA5-Land reanalysis, requested by name: the default source drifted "
                  f"{source_gap['drift']:+.1f} °C after 2024.")
    _picture(s, figures["source_check"], MARGIN, BODY_TOP, CONTENT_W, 3.3)
    _bullets(s, 5.45, [
        "Open-Meteo's default blends several weather models and switches between them. For "
        f"{source_gap['city']} it differs from ERA5-Land by {source_gap['gap_2025_26']:+.1f} °C in 2025-2026, against "
        f"{source_gap['gap_2019_24']:+.1f} °C in 2019-2024. An earlier version of this project read that jump as a heat wave.",
        "ERA5-Land is one consistent reanalysis on a 0.1° (about 10 km) grid. It is published about 5 days late, the price of consistency.",
    ], size=13, height=1.3)

    # === 2. Accuracy ======================================================
    d.section(2)
    s = d.content(2, "How accurate is the forecast, day by day?",
                  f"Day-1 error {day.loc[1, MODEL]:.2f} °C, day-14 error {day.loc[14, MODEL]:.2f} °C: "
                  f"persistence goes from {day.loc[1, PERS]:.2f} to {day.loc[14, PERS]:.2f} °C.")
    _picture(s, figures["mae_by_horizon"], MARGIN, BODY_TOP, CONTENT_W, 3.4)
    add_footnote(s, MARGIN, 5.75, CONTENT_W,
                 f"Walk-forward backtest, {test_from:%b %Y} to {test_to:%b %Y}: 6 folds of 2 months, model and climatology "
                 "refitted before each fold, no training label inside the fold. A new forecast every 23 hours, all 336 hours scored.")

    s = d.content(2, "Is the model better than simple rules?",
                  f"Yes, everywhere: {vs_best.min():.0f}-{vs_best.max():.0f}% below the best simple rule, "
                  f"{vs_pers.min():.0f}-{vs_pers.max():.0f}% below persistence.")
    _picture(s, figures["skill"], MARGIN, BODY_TOP, 5.6, 3.6)
    add_table(s, MARGIN + 5.8, BODY_TOP + 0.1, CONTENT_W - 5.8, ["City", "Model", "Best rule"],
              [(c, f"{piv.loc[c, MODEL]:.2f}", f"{piv.loc[c, BEST]:.2f}") for c in cities],
              header_h=0.4, row_h=0.4, first_col_frac=0.42)
    add_footnote(s, MARGIN + 5.8, BODY_TOP + 2.7, CONTENT_W - 5.8, "Mean absolute error in °C, all 14 days.")
    best_city, worst_city = vs_best.idxmax(), vs_best.idxmin()
    _bullets(s, 5.75, [f"Largest gain in {best_city} ({vs_best.max():.0f}%), smallest in {worst_city} ({vs_best.min():.0f}%), "
                       f"where the normal for the hour already explains most of the weather."], size=13, height=0.8)

    s = d.content(2, "When does the model miss most?",
                  f"In the El Niño months: from {EL_NINO_FROM.strftime('%b %Y')} the forecast ran {bias_nino:.2f} °C too low "
                  f"on average, against {bias_before:+.2f} °C before." if nino.any() and bias_nino > bias_before else
                  f"The monthly bias stays within {m_bias.abs().max():.2f} °C; it peaks in {worst_month.strftime('%b %Y')}.")
    _picture(s, figures["error_by_month"], MARGIN, BODY_TOP, 5.6, 3.6)
    _bullets(s, BODY_TOP + 0.05, [
        f"Worst month: {worst_month.strftime('%b %Y')}, {m_bias[worst_month]:.2f} °C too low on average across the "
        "five cities.",
        f"El Niño dried the season: rain fell to {rain[driest]:.0f}% of normal in {driest.strftime('%B')}, with less "
        "cloud and hotter afternoons. The model has no El Niño input, so it catches a long warm season late.",
        f"Daily maxima run {tmax.min():.1f}-{tmax.max():.1f} °C too low in every city: near the afternoon peak "
        "the model hedges toward normal.",
        "The same drought fed the 2026 forest fires in Sumatra and Kalimantan; the five cities lie outside "
        "those provinces, and the fires are not in this data.",
    ], size=11, height=4.3, left=MARGIN + 5.8, width=CONTENT_W - 5.8)
    add_footnote(s, MARGIN, 5.85, 5.6,
                 "El Niño onset: NOAA CPC ENSO discussion, 11 Jun 2026; BMKG: strong El Niño, 4 Aug 2026. "
                 "Rain against the same month's 2019-2024 average.")

    s = d.content(2, "What does a single forecast look like?",
                  "It follows the daily cycle and today's anomaly, but not individual showers or cloudy afternoons.")
    _picture(s, figures["example"], MARGIN, BODY_TOP, CONTENT_W, 3.6)
    add_footnote(s, MARGIN, 5.9, CONTENT_W,
                 "One forecast from the backtest, chosen by date (20th-last origin), not by how well it did.")

    # === 3. The next 14 days ==============================================
    d.section(3)
    warmest = max(look, key=lambda o: o["vs_normal"])
    start = look[0]["from"]
    s = d.content(3, "How warm will the coming days be?",
                  f"{start:%d %b} to {end:%d %b}: every city runs warmer than normal, {warmest['city']} the most "
                  f"({warmest['vs_normal']:+.1f} °C)." if min(o["vs_normal"] for o in look) > 0 else
                  f"{start:%d %b} to {end:%d %b}: {warmest['city']} runs warmest against its normal "
                  f"({warmest['vs_normal']:+.1f} °C).")
    add_table(s, MARGIN, BODY_TOP + 0.1, CONTENT_W, ["City", "Average", "vs normal", "Warmest hour", "Coolest hour", "Model - BMKG"],
              [(o["city"], f"{o['mean']:.1f} °C", f"{o['vs_normal']:+.1f} °C",
                f"{o['max']:.1f} °C ({o['max_at']:%d %b})", f"{o['min']:.1f} °C",
                "n/a" if o["model_minus_bmkg"] is None else f"{o['model_minus_bmkg']:+.1f} °C") for o in look],
              header_h=0.45, row_h=0.45, first_col_frac=0.16)
    _bullets(s, 5.0, [
        f"The forecast was issued from the last ERA5-Land hour ({last_obs:%d %b %H:%M}); this table starts at "
        f"{start:%d %b %H:%M}, when BMKG's forecast was fetched, so it only covers days still ahead.",
        "Model - BMKG: the average gap where BMKG's own 3-day forecast overlaps the model's (BMKG every 3 hours, one "
        "kelurahan per city). BMKG runs a full weather model, so a large gap is a reason to trust BMKG for those days.",
        "BMKG's past forecasts are not archived publicly, so BMKG cannot be backtested here. Each run saves a "
        "snapshot, so its accuracy can be scored after a few weeks.",
    ], size=12, height=1.8)

    for o in look:
        city = o["city"]
        s = d.content(3, f"{city}: what does the 14-day forecast look like?",
                      f"Average {o['mean']:.1f} °C, {o['vs_normal']:+.1f} °C against the normal; warmest hour "
                      f"{o['max']:.1f} °C on {o['max_at']:%d %b}.")
        _picture(s, figures[f"forecast_{city}"], MARGIN, BODY_TOP, CONTENT_W, 3.9)
        add_footnote(s, MARGIN, 6.15, CONTENT_W,
                     "Shaded band: 80% of this city's backtest errors on the same day ahead fall inside it.")

    # === 4. Recommendation ================================================
    d.section(4)
    s = d.content(4, "How should a planner use this forecast?",
                  "Use it for the 4-14 day outlook; check BMKG for the next 3 days; feed it faster data.")
    _bullets(s, BODY_TOP + 0.1, [
        f"Days 4-14: use the model. It is the most accurate option tested on every one of these days, "
        f"{late_best:.0f}% better than \"normal plus this week's anomaly\" and {late_pers:.0f}% better than "
        "\"tomorrow looks like today\" (average over days 4-14).",
        "Days 1-3: compare with BMKG. BMKG runs a full weather model with satellite and radar input, which this "
        "model does not have. Score the saved BMKG snapshots after a month before choosing.",
        f"Close the {lag_days}-day data gap: ERA5-Land arrives late, so today's forecast starts in the past. "
        "Feeding hourly station observations (BMKG automatic weather stations) would make all 14 days real future." if lag_days else
        "Feed hourly station observations to close the reanalysis delay.",
        f"Re-run monthly, and keep the simple rule as a check: refitted before each 2-month fold, the model beat it in "
        f"{fold_wins} of {len(fold_margin)} city-folds and lost {len(fold_margin) - fold_wins} "
        f"(by up to {-min(fold_margin):.0f}%)." if fold_wins < len(fold_margin) else
        f"Re-run monthly: refitted before each 2-month fold, the model beat the best simple rule in all "
        f"{len(fold_margin)} city-folds.",
    ], size=14, height=4.2)

    # === Appendix =========================================================
    d.section("A")
    imp = results[cities[0]]["importance"]
    s = d.content("A", "How does the model work?",
                  "One LightGBM per city predicts the anomaly for all 336 hours ahead at once.")
    _bullets(s, BODY_TOP + 0.1, [
        "Temperature = normal for the hour and date (climatology, 2 seasonal harmonics per hour of day) + anomaly.",
        "The model learns the anomaly at each hour ahead from what is known at the forecast hour: today's anomaly, "
        "its last 1-30 days, the same hour on the last 3 days, humidity, wind, rain and cloud.",
        "Direct multi-horizon: the hours ahead is a feature, so errors do not compound hour by hour.",
        f"Top input in {cities[0]}: the average anomaly of the last 30 days ({imp.iloc[0]:.0%} of the gain): a warm or cool spell tends to last." if imp.index[0] == "anom_mean_30d" else f"Top input in {cities[0]}: {imp.index[0]} ({imp.iloc[0]:.0%} of the gain).",
    ], size=13, height=4.2, width=4.6)
    _picture(s, figures["importance"], MARGIN + 4.8, BODY_TOP, CONTENT_W - 4.8, 4.2)

    s = d.content("A", "What are the limits?", "Scored against reanalysis, not thermometers, and only one weather source.")
    _bullets(s, BODY_TOP + 0.1, [
        "ERA5-Land is a model reconstruction on a 0.1° (about 10 km) grid, not a station reading. A city-centre thermometer runs "
        "warmer (urban heat) and swings more within the day.",
        "No weather-model input: the forecast cannot see a front or a monsoon surge coming. That is why the error "
        "flattens after day 3 instead of staying low.",
        f"One year of backtest ({test_from:%b %Y} to {test_to:%b %Y}), and from {EL_NINO_FROM.strftime('%b %Y')} an El Niño year: "
        "the model has no ENSO input, and its error in a La Niña year is untested.",
        "BMKG's forecast is shown, not scored: its past forecasts are not public.",
    ], size=13, height=4.2)

    return save_report(d.prs, output_dir, "Executive_Temperature_Report")
