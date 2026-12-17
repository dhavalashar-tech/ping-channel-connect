"""PDF channel report for Ping Channel Connect (fpdf2 + matplotlib)."""
import datetime as dt
import io
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import pandas as pd  # noqa: E402
from fpdf import FPDF  # noqa: E402

try:
    import pycountry  # noqa: E402
except ImportError:      # names fall back to the short list below
    pycountry = None

_HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(_HERE, "fonts") if os.path.isdir(os.path.join(_HERE, "fonts")) else _HERE

NAVY = (22, 44, 145)      # Kaaching / PING navy
ACCENT = (239, 114, 86)   # Kaaching coral
GREY = (110, 117, 128)
LIGHT = (236, 245, 253)
LINE = (227, 233, 243)

TRAFFIC_NAMES = {
    "YT_SEARCH": "YouTube search", "RELATED_VIDEO": "Suggested videos", "SUBSCRIBER": "Browse features (home, subscriptions)",
    "EXT_URL": "External websites & apps", "NO_LINK_OTHER": "Direct or unknown", "PLAYLIST": "Playlists",
    "YT_CHANNEL": "Channel pages", "YT_OTHER_PAGE": "Other YouTube features", "NOTIFICATION": "Notifications",
    "SHORTS": "Shorts feed", "END_SCREEN": "End screens", "ADVERTISING": "YouTube advertising",
    "HASHTAGS": "Hashtag pages", "LIVE_REDIRECT": "Live redirects", "PRODUCT_PAGE": "Product pages",
    "SOUND_PAGE": "Sound pages", "CAMPAIGN_CARD": "Campaign cards", "VIDEO_REMIXES": "Remixes",
    "ANNOTATION": "Annotations", "NO_LINK_EMBEDDED": "Embedded players", "IMMERSIVE_LIVE": "Immersive live",
}
COUNTRY_NAMES = {
    "IN": "India", "US": "United States", "AE": "UAE", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia",
    "SA": "Saudi Arabia", "PK": "Pakistan", "BD": "Bangladesh", "NP": "Nepal", "LK": "Sri Lanka", "SG": "Singapore",
    "MY": "Malaysia", "QA": "Qatar", "KW": "Kuwait", "OM": "Oman", "BH": "Bahrain", "DE": "Germany", "FR": "France",
    "IT": "Italy", "ES": "Spain", "NL": "Netherlands", "NZ": "New Zealand", "ZA": "South Africa", "NG": "Nigeria",
    "KE": "Kenya", "ID": "Indonesia", "PH": "Philippines", "VN": "Vietnam", "TH": "Thailand", "JP": "Japan",
    "KR": "South Korea", "BR": "Brazil", "MX": "Mexico", "AR": "Argentina", "CO": "Colombia", "PE": "Peru",
    "CL": "Chile", "PL": "Poland", "TR": "Turkey", "EG": "Egypt", "RU": "Russia", "UA": "Ukraine", "IE": "Ireland",
    "SE": "Sweden", "NO": "Norway", "CH": "Switzerland", "BE": "Belgium", "PT": "Portugal", "IL": "Israel",
    "HK": "Hong Kong", "TW": "Taiwan", "FJ": "Fiji", "MU": "Mauritius", "TT": "Trinidad & Tobago", "GY": "Guyana",
}


def _country(code):
    if code in COUNTRY_NAMES:
        return COUNTRY_NAMES[code]
    if pycountry:
        c = pycountry.countries.get(alpha_2=str(code))
        if c:
            return getattr(c, "common_name", None) or c.name
    return str(code)


def _n(v):
    try:
        return f"{int(round(float(v))):,}"
    except (TypeError, ValueError):
        return "–"


def _pl(n, word, plural=None):
    """1 like / 2 likes."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 0
    return f"{n:,} {word if n == 1 else (plural or word + 's')}"


def _age(label):
    """'age65-' -> '65+', 'age25-34' -> '25-34'."""
    t = str(label).replace("age", "")
    return t[:-1] + "+" if t.endswith("-") else t


FORMAT_NAMES = {"shorts": "Shorts", "videoondemand": "Long-form", "livestream": "Live streams", "story": "Stories"}


def _format_name(v):
    """creatorContentType value -> readable name (older uploads come back as 'unspecified')."""
    k = str(v).lower().replace("_", "").replace(" ", "")
    return FORMAT_NAMES.get(k, "Other / older uploads")


def _dur(v):
    try:
        v = int(v)
        return f"{v // 60}:{v % 60:02d}"
    except (TypeError, ValueError):
        return "–"


def _money(v):
    try:
        return f"${float(v):,.2f}"
    except (TypeError, ValueError):
        return "–"


class Report(FPDF):
    footer_text = ""

    def footer(self):
        self.set_y(-12)
        self.set_font("Noto", size=7.5)
        self.set_text_color(*GREY)
        self.cell(0, 5, self.footer_text, align="L")
        self.cell(0, 5, f"Page {self.page_no()}/{{nb}}", align="R")


def _setup():
    pdf = Report(format="A4", unit="mm")
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("Noto", "", os.path.join(FONT_DIR, "NotoSans-Regular.ttf"))
    pdf.add_font("Noto", "B", os.path.join(FONT_DIR, "NotoSans-Bold.ttf"))
    pdf.add_font("NotoDeva", "", os.path.join(FONT_DIR, "NotoSansDevanagari-Regular.ttf"))
    pdf.set_fallback_fonts(["NotoDeva"], exact_match=False)
    try:
        pdf.set_text_shaping(True)   # proper Hindi rendering when uharfbuzz is installed
    except Exception:
        pass
    return pdf


def _section(pdf, title):
    if pdf.get_y() > 250:
        pdf.add_page()
    pdf.ln(4)
    pdf.set_font("Noto", "B", 12)
    pdf.set_text_color(*NAVY)
    pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.6)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 18, pdf.get_y())
    pdf.ln(3)


def _tiles(pdf, items, per_row=4):
    w = (pdf.w - pdf.l_margin - pdf.r_margin - (per_row - 1) * 3) / per_row
    h = 17
    for i, (label, value) in enumerate(items):
        col = i % per_row
        if col == 0 and i:
            pdf.ln(h + 3)
        x = pdf.l_margin + col * (w + 3)
        y = pdf.get_y()
        pdf.set_fill_color(*LIGHT)
        pdf.rect(x, y, w, h, style="F")
        pdf.set_xy(x + 3, y + 2.5)
        pdf.set_font("Noto", size=7.5)
        pdf.set_text_color(*GREY)
        pdf.cell(w - 6, 4, label.upper())
        pdf.set_xy(x + 3, y + 7.5)
        pdf.set_font("Noto", "B", 13)
        pdf.set_text_color(*NAVY)
        pdf.cell(w - 6, 7, value)
        pdf.set_xy(pdf.l_margin, y)
    pdf.ln(h + 2)


def _fit(pdf, text, width):
    text = str(text)
    if pdf.get_string_width(text) <= width:
        return text
    while text and pdf.get_string_width(text + "…") > width:
        text = text[:-1]
    return text + "…"


def _table_head(pdf, headers, widths, aligns):
    pdf.set_font("Noto", "B", 8)
    pdf.set_fill_color(*NAVY)
    pdf.set_text_color(255, 255, 255)
    for h, w, a in zip(headers, widths, aligns):
        pdf.cell(w, 7, " " + h + " ", fill=True, align=a)
    pdf.ln()
    pdf.set_font("Noto", size=8)
    pdf.set_text_color(40, 40, 40)


def _table(pdf, headers, rows, widths, aligns, wrap=()):
    """Table with zebra rows. Columns listed in `wrap` (by index) wrap onto several lines; others are clipped."""
    _table_head(pdf, headers, widths, aligns)
    line_h = 4.4
    for i, row in enumerate(rows):
        lines = 1
        for j in wrap:
            n = len(pdf.multi_cell(widths[j] - 3, line_h, str(row[j]), dry_run=True, output="LINES"))
            lines = max(lines, n)
        h = max(6.5, lines * line_h + 2.2)
        if pdf.get_y() + h > 272:
            pdf.add_page()
            _table_head(pdf, headers, widths, aligns)
        x0, y0 = pdf.l_margin, pdf.get_y()
        if i % 2 == 1:
            pdf.set_fill_color(*LIGHT)
            pdf.rect(x0, y0, sum(widths), h, style="F")
        x = x0
        for j, (val, w, a) in enumerate(zip(row, widths, aligns)):
            if j in wrap:
                pdf.set_xy(x + 1.5, y0 + 1.1)
                pdf.multi_cell(w - 3, line_h, str(val), align="L", new_x="RIGHT", new_y="TOP")
            else:
                pdf.set_xy(x, y0 + (h - 6.5) / 2)
                pdf.cell(w, 6.5, " " + _fit(pdf, val, w - 3) + " ", align=a)
            x += w
        pdf.set_xy(x0, y0 + h)


def _chart(daily, column, title, color, money=False):
    fig, ax = plt.subplots(figsize=(8, 2.6), dpi=160)
    x = pd.to_datetime(daily["day"])
    y = daily[column]
    ax.plot(x, y, color=[c / 255 for c in color], linewidth=1.8)
    ax.fill_between(x, y, color=[c / 255 for c in color], alpha=0.12)
    ax.set_title(title, loc="left", fontsize=10, color="#1D318A", fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#cccccc")
    ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(labelsize=7.5, colors="#555555")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: (f"${v:,.0f}" if money else f"{v:,.0f}")))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _bullets(pdf, title, items):
    if not items:
        return
    if pdf.get_y() > 255:
        pdf.add_page()
    pdf.set_font("Noto", "B", 9.5)
    pdf.set_text_color(*NAVY)
    pdf.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Noto", size=8.5)
    pdf.set_text_color(40, 40, 40)
    for it in items:
        pdf.set_x(pdf.l_margin + 2)
        pdf.multi_cell(0, 4.6, "•  " + str(it), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.6)
    pdf.ln(1.5)


def _voice(pdf, v, label="", pitch=False):
    pdf.add_page()
    _section(pdf, "Audience Voice: what viewers are saying" + (f" ({label})" if label else ""))
    st = v.get("stats", {})
    pdf.set_font("Noto", size=8)
    pdf.set_text_color(*GREY)
    basis = (f"Based on {st.get('comments_read', 0):,} of the most relevant comments across "
             f"{_pl(st.get('videos', 0), 'top video')} in this period.")
    if not pitch:
        basis += f" The channel replied to {st.get('reply_rate', 0)}% of them."
    pdf.multi_cell(0, 4.5, f"{basis} {v.get('languages', '')}".strip(), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Noto", size=9.5)
    pdf.set_text_color(30, 30, 30)
    pdf.multi_cell(0, 5.2, v.get("summary", ""), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    sent = v.get("sentiment", {})
    _tiles(pdf, [("Positive", f"{sent.get('positive', 0)}%"), ("Neutral", f"{sent.get('neutral', 0)}%"),
                 ("Negative", f"{sent.get('negative', 0)}%")], per_row=3)

    themes = v.get("themes", [])
    if themes:
        pdf.ln(2)
        full = pdf.w - pdf.l_margin - pdf.r_margin
        _table(pdf, ["Theme", "Share", "What people say"],
               [(t.get("theme", ""), f"{t.get('share_pct', '')}%", t.get("summary", "")) for t in themes],
               [full * .26, full * .1, full * .64], ["L", "R", "L"], wrap=(0, 2))
        pdf.ln(3)
    _bullets(pdf, "Questions viewers ask", v.get("questions", []))
    _bullets(pdf, "Videos viewers are asking for", v.get("content_requests", []))
    if not pitch:
        _bullets(pdf, "Complaints", v.get("complaints", []))
    _bullets(pdf, "Brand signals (products and buying intent)", v.get("brand_signals", []))
    if not pitch:
        _bullets(pdf, "Unanswered comments worth replying to",
                 [f"\u201c{u.get('comment', '')}\u201d ({_pl(u.get('likes', 0), 'like')}). {u.get('why', '')}"
                  for u in v.get("unanswered_highlights", [])])
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Quotes are translated into English; percentages are approximate.",
                   new_x="LMARGIN", new_y="NEXT")


SECTION_KEYS = {
    "Performance in this period": ["totals"],
    "Engaged views & loyalty": ["engaged", "subs_split"],
    "New, casual & regular viewers": ["studio_viewers"],
    "Impressions & click-through rate": ["reach"],
    "Revenue": ["revenue", "revenue_daily"],
    "Daily trends": ["daily"],
    "12-month trend": ["yearly"],
    "Traffic sources": ["traffic"],
    "Top countries": ["geo"],
    "Top cities": ["cities"],
    "Audience age & gender": ["demo", "demo_in"],
    "Shorts vs long-form": ["formats", "videos"],
    "Last 10 uploads": ["recent", "recent_decode"],
    "Creator USP (lifetime)": ["lifetime", "usp"],
}


def _usp(pdf, life, u, pitch=False):
    full = pdf.w - pdf.l_margin - pdf.r_margin
    _section(pdf, f"Creator USP (lifetime, since {life.get('since', '')[:4]})")
    if u and u.get("usp"):
        y = pdf.get_y()
        pdf.set_fill_color(*LIGHT)
        pdf.set_draw_color(*ACCENT)
        pdf.set_line_width(0.8)
        pdf.set_font("Noto", "B", 11)
        pdf.set_text_color(*NAVY)
        pdf.set_x(pdf.l_margin + 4)
        pdf.multi_cell(full - 6, 6, u["usp"], fill=True, align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.line(pdf.l_margin, y, pdf.l_margin, pdf.get_y())
        pdf.ln(3)
    fm = life.get("formats")
    if fm is not None and not fm.empty:
        total = fm["views"].sum() or 1
        _tiles(pdf, [(f"Lifetime {_format_name(r.iloc[0])} views",
                      f"{_n(r['views'])} ({r['views'] / total:.0%})") for _, r in fm.head(4).iterrows()],
               per_row=min(4, len(fm)))
    if u:
        _bullets(pdf, "Strengths", [f"{x.get('title', '')}: {x.get('evidence', '')}" for x in u.get("strengths", [])])
        cw = u.get("content_that_works", [])
        if cw:
            if pdf.get_y() > 235:
                pdf.add_page()
            pdf.set_font("Noto", "B", 9.5)
            pdf.set_text_color(*NAVY)
            pdf.cell(0, 6, "What content works best", new_x="LMARGIN", new_y="NEXT")
            for c in cw:
                pdf.set_font("Noto", "B", 8.5)
                pdf.set_text_color(40, 40, 40)
                pdf.set_x(pdf.l_margin + 2)
                pdf.multi_cell(0, 4.6, f"\u2022  {c.get('category', '')} ({c.get('share_of_top_views_pct', '')}% of top-50 views)",
                               new_x="LMARGIN", new_y="NEXT")
                pdf.set_font("Noto", size=8.5)
                pdf.set_x(pdf.l_margin + 6)
                ex = "; ".join(c.get("examples", []))
                pdf.multi_cell(0, 4.6, c.get("why", "") + (f" e.g. {ex}" if ex else ""), new_x="LMARGIN", new_y="NEXT")
                pdf.ln(0.8)
            pdf.ln(1.5)
        if u.get("formats"):
            _bullets(pdf, "Shorts vs long-form", [u["formats"]])
        _bullets(pdf, "Best fit for brands", u.get("best_for_brands", []))
        if not pitch:
            _bullets(pdf, "Watch-outs", u.get("watch_outs", []))
    top = life.get("top")
    if top is not None and not top.empty:
        if pdf.get_y() > 215:
            pdf.add_page()
        pdf.set_font("Noto", "B", 9.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, "Top 10 videos of all time", new_x="LMARGIN", new_y="NEXT")
        rows = [(i + 1, r["title"], "Short" if r["format"] == "Short" else "Long", str(r["published"])[:7],
                 _n(r["views"]), f"{r['averageViewPercentage']:.0f}%", f"{r['engagement_rate']:.2f}%",
                 _n(r["subscribersGained"])) for i, (_, r) in enumerate(top.head(10).iterrows())]
        _table(pdf, ["#", "Video", "Type", "Posted", "Views", "% viewed", "Engage.", "Subs +"], rows,
               [full * .05, full * .43, full * .07, full * .09, full * .12, full * .08, full * .08, full * .08],
               ["L", "L", "L", "L", "R", "R", "R", "R"])
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Lifetime figures from YouTube Analytics.", new_x="LMARGIN", new_y="NEXT")


def _recent(pdf, df, dec, pitch=False):
    """Diagnosis: latest 10 uploads, very new ones labelled 'Processing' and left out of averages.
    Pitch: the last 10 uploads older than 3 days, so no rows of zeros."""
    import recent as _rc
    df = (_rc.settled(df) if pitch else _rc.latest(df)).reset_index(drop=True)
    if df.empty:
        return
    proc = df["processing"] if "processing" in df else pd.Series(False, index=df.index)
    ready = df[~proc] if (~proc).any() else df
    if pdf.get_y() > 70:
        pdf.add_page()
    _section(pdf, f"Last {len(df)} uploads: performance")
    full = pdf.w - pdf.l_margin - pdf.r_margin
    best_v = ready.loc[ready["views"].idxmax()]
    best_e = ready.loc[ready["engagement_rate"].idxmax()]
    _tiles(pdf, [("Avg engagement rate", f"{ready['engagement_rate'].mean():.2f}%"),
                 ("Avg % of video watched", f"{ready['averageViewPercentage'].mean():.0f}%"),
                 ("Total views", _n(df["views"].sum())),
                 ("Subscribers gained", _n(df["subscribersGained"].sum()))])
    pdf.set_font("Noto", size=8.5)
    pdf.set_text_color(30, 30, 30)
    pdf.multi_cell(0, 4.6, f"Most views: {best_v['title']} ({_n(best_v['views'])}). "
                           f"Best engagement: {best_e['title']} ({best_e['engagement_rate']:.2f}%).",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    def cells(r, p):
        if p:
            return ["Processing", "–", "–", "–", "–", "–"]
        return [_n(r["views"]), f"{r['averageViewPercentage']:.0f}%", _n(r["likes"]), _n(r["comments"]),
                _n(r["shares"]), f"{r['engagement_rate']:.2f}%"]
    rows = [[i + 1, r["title"], str(r["published"])[5:], "Short" if r["format"] == "Short" else "Long"] + cells(r, p)
            for i, ((_, r), p) in enumerate(zip(df.iterrows(), proc))]
    _table(pdf, ["#", "Video", "Posted", "Type", "Views", "% viewed", "Likes", "Cmts", "Shares", "Engage."], rows,
           [full * .04, full * .34, full * .07, full * .06, full * .1, full * .08, full * .08, full * .07, full * .07,
            full * .09], ["L", "L", "L", "L", "R", "R", "R", "R", "R", "R"])
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    note = "Totals from upload until today. Engagement = (likes + comments + shares) / views."
    if proc.any():
        note += (" 'Processing' = uploaded in the last 3 days; YouTube Analytics hasn't caught up yet, "
                 "so these are left out of the averages.")
    elif pitch:
        note += " Uploads from the last 3 days are not shown while YouTube Analytics catches up."
    pdf.multi_cell(0, 4, note, new_x="LMARGIN", new_y="NEXT")
    if not dec:
        return
    shown = set(df["video"])
    vids = [v for v in dec.get("videos", []) if v.get("video") in shown]
    takeaways = (dec.get("brand_takeaways") or []) if pitch else dec.get("takeaways", [])
    if not vids and not takeaways:
        return
    _section(pdf, f"Last {len(df)} uploads: what viewers say")
    _bullets(pdf, "Highlights" if pitch else "Takeaways", takeaways)
    titles = dict(zip(df["video"], df["title"]))
    for v in vids:
        if pdf.get_y() > 245:
            pdf.add_page()
        sent = v.get("sentiment") or {}
        head = titles.get(v.get("video"), v.get("video", ""))
        if sent:
            head += (f"   ({sent.get('positive', 0)}% positive)" if pitch else
                     f"   ({sent.get('positive', 0)}% positive, {sent.get('negative', 0)}% negative)")
        pdf.set_font("Noto", "B", 9)
        pdf.set_text_color(*NAVY)
        pdf.multi_cell(0, 5, head, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Noto", size=8.5)
        pdf.set_text_color(40, 40, 40)
        parts = [v.get("summary", "")]
        if v.get("themes"):
            parts.append("Themes: " + ", ".join(v["themes"]) + ".")
        if v.get("questions"):
            parts.append("Viewers ask: " + " / ".join(v["questions"]))
        if v.get("standout_comment"):
            parts.append(f"\u201c{v['standout_comment']}\u201d")
        pdf.multi_cell(0, 4.6, " ".join(p for p in parts if p), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.5)
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, f"From {_pl(dec.get('comments_read', 0), 'top comment')}; quotes translated into English; "
                         "percentages are approximate.", new_x="LMARGIN", new_y="NEXT")


def _yearly_chart(y):
    x = pd.to_datetime(y["month"])
    hrs = y["watch_hours"]
    top3 = set(hrs.nlargest(3).index)
    colors = [[c / 255 for c in (ACCENT if i in top3 else NAVY)] for i in y.index]
    fig, ax = plt.subplots(figsize=(8, 2.8), dpi=160)
    ax.bar(x.dt.strftime("%b %y"), hrs, color=colors, width=0.7)
    ax.set_title("Monthly watch time (hours) — peak months highlighted", loc="left", fontsize=10,
                 color="#1D318A", fontweight="bold")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.spines["left"].set_color("#cccccc")
    ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(labelsize=7.5, colors="#555555")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def loyalty(data):
    """Engaged views and subscriber vs non-subscriber split, as plain numbers (empty dict if unavailable)."""
    out = {}
    e = data.get("engaged")
    if e is not None and not e.empty and "engagedViews" in e and e["views"].iloc[0] > 0:
        out["engaged"] = float(e["engagedViews"].iloc[0])
        out["engaged_rate"] = out["engaged"] / float(e["views"].iloc[0])
    ss = data.get("subs_split")
    if ss is not None and not ss.empty and "subscribedStatus" in ss:
        st = ss.set_index(ss["subscribedStatus"].astype(str).str.upper())
        if "SUBSCRIBED" in st.index and st["views"].sum() > 0:
            sub = st.loc["SUBSCRIBED"]
            non = st.loc["UNSUBSCRIBED"] if "UNSUBSCRIBED" in st.index else None
            out["sub_views"] = float(sub["views"]) / float(st["views"].sum())
            out["sub_watch"] = float(sub["estimatedMinutesWatched"]) / max(float(st["estimatedMinutesWatched"].sum()), 1)
            out["sub_avd"] = float(sub["averageViewDuration"])
            out["non_avd"] = float(non["averageViewDuration"]) if non is not None else 0
    return out


def _reach(pdf, data):
    import reach as _r
    df = data.get("reach")
    t = _r.totals(df)
    if not t:
        return
    if pdf.get_y() > 200:
        pdf.add_page()
    _section(pdf, "Impressions & click-through rate")
    _tiles(pdf, [("Thumbnail impressions", _n(t["impressions"])), ("Click-through rate", f"{t['ctr']:.1f}%"),
                 ("Videos shown", _n(len(df)))])
    full = pdf.w - pdf.l_margin - pdf.r_margin
    _table(pdf, ["Video", "Impressions", "CTR"],
           [[r["title"], _n(r["impressions"]), f"{r['ctr']:.1f}%"] for _, r in df.head(10).iterrows()],
           [full * .66, full * .19, full * .15], ["L", "R", "R"])
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Impressions = times YouTube showed a video's thumbnail (over 1 second, at least half visible). "
                         "CTR = share of impressions that turned into a view.", new_x="LMARGIN", new_y="NEXT")


def _viewer_mix(pdf, data):
    import studio_import
    sm = studio_import.summary(data.get("studio_viewers") or {})
    if not sm:
        return
    if pdf.get_y() > 200:
        pdf.add_page()
    _section(pdf, "New, casual & regular viewers")
    t = sm["total"]
    _tiles(pdf, [("New viewers", f"{_n(t.get('new'))} ({sm['new_share']:.0%})"),
                 ("Casual viewers", f"{_n(t.get('casual'))} ({sm['casual_share']:.1%})"),
                 ("Regular viewers", f"{_n(t.get('regular'))} ({sm['regular_share']:.1%})")])
    pdf.set_font("Noto", size=8.5)
    pdf.set_text_color(30, 30, 30)
    lines = [f"{sm['new_share']:.0%} of the people who watched were new to the channel - fresh reach for a brand, "
             "not the same audience every time."]
    if sm.get("most_loyal"):
        lines.append(f"Loyal fans' favourite: {sm['most_loyal']['title']} "
                     f"({sm['most_loyal']['returning_share']:.0%} returning viewers).")
    if sm.get("most_new"):
        lines.append(f"Biggest new reach: {sm['most_new']['title']} ({_n(sm['most_new'].get('new'))} new viewers).")
    pdf.multi_cell(0, 4.6, " ".join(lines), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    vids = sm.get("videos", [])[:10]
    if vids:
        full = pdf.w - pdf.l_margin - pdf.r_margin
        _table(pdf, ["Video", "Regular", "Casual", "New", "Returning share"],
               [[v["title"], _n(v.get("regular")), _n(v.get("casual")), _n(v.get("new")),
                 f"{v['returning_share']:.0%}"] for v in vids],
               [full * .52, full * .11, full * .11, full * .11, full * .15], ["L", "R", "R", "R", "R"])
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    per = (data.get("studio_viewers") or {}).get("period")
    pdf.multi_cell(0, 4, "From YouTube Studio" + (f" ({per})" if per else "") + ". New = first time watching in the "
                         "period; casual = watched in 1-5 of the last 12 months; regular = 6 or more months.",
                   new_x="LMARGIN", new_y="NEXT")


def _loyalty(pdf, data):
    lo = loyalty(data)
    if not lo:
        return
    _section(pdf, "Engaged views & audience loyalty")
    tiles = []
    if "engaged" in lo:
        tiles += [("Engaged views", _n(lo["engaged"])), ("Engaged share of views", f"{lo['engaged_rate']:.0%}")]
    if "sub_views" in lo:
        tiles += [("Views from subscribers", f"{lo['sub_views']:.0%}"),
                  ("Watch time from subs", f"{lo['sub_watch']:.0%}")]
    _tiles(pdf, tiles, per_row=min(4, len(tiles)))
    pdf.set_font("Noto", size=8.5)
    pdf.set_text_color(30, 30, 30)
    if "sub_views" in lo:
        pdf.multi_cell(0, 4.6, f"Subscribers watch {_dur(lo['sub_avd'])} per view on average, other viewers "
                               f"{_dur(lo['non_avd'])}. {1 - lo['sub_views']:.0%} of views come from people who "
                               "don't subscribe yet - the channel's reach beyond its loyal base.",
                       new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Engaged views = views that continued past the first few seconds, as counted by YouTube.",
                   new_x="LMARGIN", new_y="NEXT")


def summary_points(data, start, end, voice=None, pitch=False):
    """Plain-language summary built only from the report's own numbers: (tiles, bullets)."""
    tiles, pts = [], []
    stats = (data.get("info") or {}).get("statistics", {})
    period = f"{start:%d %b}–{end:%d %b %Y}"
    u = data.get("usp") or {}
    if u.get("usp"):
        pts.append(("Positioning", u["usp"]))

    t = data.get("totals")
    if t is not None and not t.empty:
        r = t.iloc[0]
        views = r["views"] or 0
        eng = (max(r["likes"], 0) + r["comments"] + r["shares"]) / views * 100 if views else 0
        net = int(r["subscribersGained"] - r["subscribersLost"])
        tiles += [("Views (period)", _n(views)), ("Watch hours", _n(r["estimatedMinutesWatched"] / 60)),
                  ("Engagement rate", f"{eng:.2f}%")]
        pts.append(("Reach", f"{_n(views)} views and {_n(r['estimatedMinutesWatched'] / 60)} watch hours in {period}; "
                             f"{net:+,} net subscribers. Viewers watch {_dur(r['averageViewDuration'])} per view on average."))
        pts.append(("Engagement", f"{eng:.2f}% of views led to a like, comment or share "
                                  f"({_n(max(r['likes'], 0))} likes, {_n(r['comments'])} comments, {_n(r['shares'])} shares)."))
    lo = loyalty(data)
    if lo:
        bits = []
        if "engaged" in lo:
            bits.append(f"{lo['engaged_rate']:.0%} of views were engaged views (watched past the first few seconds)")
        if "sub_views" in lo:
            bits.append(f"subscribers bring {lo['sub_views']:.0%} of views and {lo['sub_watch']:.0%} of watch time")
        txt = "; ".join(bits)
        pts.append(("Loyalty", txt[:1].upper() + txt[1:] + "."))
    if data.get("reach") is not None:
        import reach as _r
        rt = _r.totals(data["reach"])
        if rt:
            pts.append(("Impressions", f"YouTube showed the videos {_n(rt['impressions'])} times; "
                                 f"{rt['ctr']:.1f}% of those impressions turned into a view."))
    if data.get("studio_viewers"):
        import studio_import
        sm = studio_import.summary(data["studio_viewers"])
        if sm:
            pts.append(("Audience mix", f"{sm['new_share']:.0%} of viewers were new to the channel, "
                                        f"{sm['casual_share']:.0%} casual and {sm['regular_share']:.1%} regular."))

    tr = data.get("traffic")
    if tr is not None and not tr.empty:
        total = tr["views"].sum() or 1
        src = dict(zip(tr.iloc[:, 0], tr["views"]))
        ads = src.get("ADVERTISING", 0)
        top_src = tr.iloc[0, 0]
        if ads / total >= 0.10:
            pts.append(("Paid vs organic", f"{ads / total:.0%} of views came from YouTube ads (paid promotion); "
                                           f"about {_n(total - ads)} views were organic."))
        else:
            pts.append(("Discovery", f"Most views come from {TRAFFIC_NAMES.get(top_src, str(top_src).title()).lower()} "
                                     f"({src.get(top_src, 0) / total:.0%}); YouTube ads bring {ads / total:.0%}."))

    demo = data.get("demo_in") if data.get("demo_in") is not None and not data.get("demo_in").empty else data.get("demo")
    geo = data.get("geo")
    if demo is not None and not demo.empty:
        g = demo.groupby("gender")["viewerPercentage"].sum()
        a = demo.groupby("ageGroup")["viewerPercentage"].sum().sort_values(ascending=False)
        lead = "women" if g.get("female", 0) >= g.get("male", 0) else "men"
        share = max(g.get("female", 0), g.get("male", 0))
        ages = a.head(2)
        where = " in India" if demo is data.get("demo_in") else ""
        age_txt = " and ".join(_age(x) for x in ages.index)
        line = (f"Mostly {lead} ({share:.0f}%{where}), aged {age_txt} "
                f"({ages.sum():.0f}%{' together' if len(ages) > 1 else ''}).")
        tiles.append((f"{lead.title()} viewers", f"{share:.0f}%"))
        if geo is not None and not geo.empty:
            gt = geo["views"].sum() or 1
            line += f" {geo['views'].iloc[0] / gt:.0%} of views come from {_country(geo['country'].iloc[0])}."
        pts.append(("Audience", line))
    cities = data.get("cities")
    if cities is not None and not cities.empty:
        ct = cities["views"].sum() or 1
        tiles.append(("Top city", str(cities["city"].iloc[0])))
        pts.append(("Top cities", ", ".join(f"{c} ({v / ct:.0%})" for c, v in
                                             zip(cities["city"].head(4), cities["views"].head(4)))
                    + " of views from the top 25 cities."))

    fm = data.get("formats")
    if fm is not None and not fm.empty:
        ft = fm["views"].sum() or 1
        wt = fm["estimatedMinutesWatched"].sum() or 1
        sh = fm[fm.iloc[:, 0].astype(str).str.upper() == "SHORTS"]
        if not sh.empty:
            sv, sw = sh["views"].iloc[0] / ft, sh["estimatedMinutesWatched"].iloc[0] / wt
            tiles.append(("Views from Shorts", f"{sv:.0%}"))
            pts.append(("Shorts vs long-form", f"Shorts bring {sv:.0%} of views and {sw:.0%} of watch time; "
                                               f"long-form brings the other {1 - sw:.0%} of watch time."))

    y = data.get("yearly")
    if y is not None and not y.empty:
        top = y.nlargest(3, "watch_hours")
        months = ", ".join(pd.to_datetime(top["month"]).dt.strftime("%b %Y"))
        pts.append(("Best time to pitch", f"Watch time peaks in {months} (last 12 months)."))

    cw = u.get("content_that_works") or []
    if cw:
        pts.append(("What works best", "; ".join(f"{c.get('category')} ({c.get('share_of_top_views_pct')}% of top views)"
                                                 for c in cw[:3]) + "."))
    rec = data.get("recent")
    if rec is not None and not rec.empty:
        import recent as _rc
        rec = _rc.settled(rec)          # leave out uploads YouTube hasn't finished counting
        if not rec.empty:
            best = rec.loc[rec["engagement_rate"].idxmax()]
            pts.append(("Latest uploads", f"Last {len(rec)} settled uploads average {rec['engagement_rate'].mean():.2f}% "
                                          f"engagement; best: \u201c{best['title']}\u201d ({best['engagement_rate']:.2f}%)."))

    if voice:
        vs = voice if "summary" not in voice else {"": voice}
        moods = [f"{v.get('sentiment', {}).get('positive', 0)}% positive{' on ' + (k if k == 'Shorts' else k.lower()) if k else ''}"
                 for k, v in vs.items() if v.get("sentiment")]
        signals = [x for v in vs.values() for x in v.get("brand_signals", [])][:2]
        line = "Comments are " + " and ".join(moods) + "." if moods else ""
        if signals:
            line += " Brand signals: " + "; ".join(signals) + "."
        if line:
            pts.append(("What viewers say", line.strip()))

    rev = data.get("revenue")
    if rev is not None and not rev.empty:
        pts.append(("Revenue", f"Estimated {_money(rev.iloc[0]['estimatedRevenue'])} in the period at a "
                               f"{_money(rev.iloc[0]['cpm'])} CPM."))
    return tiles[:6], pts


def safe_summary(data, start, end, voice=None, pitch=False):
    try:
        return summary_points(data, start, end, voice, pitch)
    except Exception:
        return [], []


def _summary(pdf, data, start, end, voice, pitch=False):
    tiles, pts = safe_summary(data, start, end, voice, pitch)
    if not tiles and not pts:
        return
    _section(pdf, "Summary")
    if tiles:
        _tiles(pdf, tiles, per_row=3 if len(tiles) in (3, 5, 6) else 4)
    w_label = 38
    for label, text in pts:
        if pdf.get_y() > 262:
            pdf.add_page()
        y = pdf.get_y()
        pdf.set_font("Noto", "B", 9)
        pdf.set_text_color(*ACCENT)
        pdf.set_xy(pdf.l_margin, y)
        pdf.multi_cell(w_label, 5, label, new_x="RIGHT", new_y="TOP")
        y_label = pdf.get_y()
        pdf.set_font("Noto", size=9)
        pdf.set_text_color(30, 30, 30)
        pdf.set_xy(pdf.l_margin + w_label, y)
        pdf.multi_cell(0, 5, text, align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(max(pdf.get_y(), y_label) + 1.8)
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Details, charts and sources follow on the next pages.", new_x="LMARGIN", new_y="NEXT")


def _dedupe(items, limit):
    """Drop repeats, comparing only the category name before any ' - ' / ':' explanation."""
    import re as _re
    out, seen = [], set()
    for x in items:
        k = _re.split(r"\s[-–—]\s|:", str(x))[0].strip().lower()
        if x and k and k not in seen:
            seen.add(k)
            out.append(str(x).strip())
    return out[:limit]


def brand_fit(data, voice=None):
    """(categories, formats) for the pitch's closing page, built from the report's own data."""
    vs = [] if not voice else ([voice] if "summary" in voice else list(voice.values()))
    u = data.get("usp") or {}
    cats = _dedupe([c for v in vs for c in v.get("brand_categories", [])] + list(u.get("best_for_brands", [])), 6)

    formats = []
    fm = data.get("formats")
    sv = 0
    if fm is not None and not fm.empty:
        ft = fm["views"].sum() or 1
        sh = fm[fm.iloc[:, 0].astype(str).str.upper() == "SHORTS"]
        sv = sh["views"].iloc[0] / ft if not sh.empty else 0
    if sv >= 0.25:
        formats.append(("Dedicated Shorts", f"Shorts bring {sv:.0%} of the channel's views - a 30-60 second Short built "
                                            "around the product in use."))
    if sv < 0.9:
        formats.append(("Integration in a long-form video", "A 60-90 second segment inside a full video, where viewers "
                                                            "watch longest."))
    formats.append(("Pinned comment & description link", "A trackable link or code under the video, so the brand can "
                                                          "measure clicks and sales."))
    y = data.get("yearly")
    if y is not None and not y.empty:
        top = y.nlargest(3, "watch_hours")
        months = ", ".join(pd.to_datetime(top["month"]).dt.strftime("%B"))
        formats.append(("Seasonal series", f"A short series timed to the channel's peak months ({months})."))
    return cats, formats


def _closing(pdf, data, voice, title, contact_email, booking_link, prepared_by):
    pdf.add_page()
    _section(pdf, f"Partnering with {title}")
    tiles, _ = safe_summary(data, dt.date.today(), dt.date.today(), voice, True)
    keep = [t for t in tiles if not t[0].lower().startswith(("views (period)", "watch hours"))]
    if keep:
        _tiles(pdf, keep[:4], per_row=min(4, len(keep[:4])))
    cats, formats = brand_fit(data, voice)
    if cats:
        _bullets(pdf, "Recommended brand categories", cats)
    if formats:
        pdf.set_font("Noto", "B", 9.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, "Integration formats", new_x="LMARGIN", new_y="NEXT")
        for name, why in formats:
            pdf.set_x(pdf.l_margin + 2)
            pdf.set_font("Noto", "B", 8.5)
            pdf.set_text_color(40, 40, 40)
            pdf.multi_cell(0, 4.6, "\u2022  " + name, new_x="LMARGIN", new_y="NEXT")
            pdf.set_x(pdf.l_margin + 6)
            pdf.set_font("Noto", size=8.5)
            pdf.multi_cell(0, 4.6, why, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(0.8)
        pdf.ln(2)
    # call to action
    if pdf.get_y() > 235:
        pdf.add_page()
    pdf.ln(4)
    y = pdf.get_y()
    full = pdf.w - pdf.l_margin - pdf.r_margin
    pdf.set_fill_color(*NAVY)
    pdf.rect(pdf.l_margin, y, full, 34, style="F")
    pdf.set_fill_color(*ACCENT)
    pdf.rect(pdf.l_margin, y, 2.2, 34, style="F")
    pdf.set_xy(pdf.l_margin + 8, y + 5)
    pdf.set_font("Noto", "B", 13)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 7, "Let's plan your campaign", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(pdf.l_margin + 8)
    pdf.set_font("Noto", size=9.5)
    pdf.set_text_color(215, 224, 245)
    lines = []
    if contact_email:
        lines.append(f"Email: {contact_email}")
    if booking_link:
        lines.append(f"Book a call: {booking_link}")
    lines.append(f"Report prepared with {prepared_by}  ·  pingnetwork.in")
    pdf.multi_cell(full - 16, 5.2, "\n".join(lines), new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(y + 38)


def build_pdf(data, start, end, prepared_by="Ping Network", voice=None, sections=None, prepared_for="",
              mode="pitch", contact_email="", booking_link=""):
    """mode='pitch' -> brand-facing media kit; mode='diagnosis' -> full internal audit."""
    pitch = mode != "diagnosis"
    if sections is not None:
        dropped = {k for sec, keys in SECTION_KEYS.items() if sec not in sections for k in keys}
        data = {k: v for k, v in data.items() if k not in dropped}
        if "Audience Voice" not in sections:
            voice = None
    show_glance = sections is None or "Channel at a glance" in sections
    show_summary = sections is None or "Summary" in sections
    pdf = _setup()
    info = data.get("info") or {}
    title = info.get("snippet", {}).get("title", "YouTube channel")
    channel_id = info.get("id", "")
    stats = info.get("statistics", {})
    pdf.footer_text = (f"Ping Network · {title} · YouTube Analytics data, read-only access granted by the channel owner")
    pdf.add_page()

    # ---- header band
    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, pdf.w, 44, style="F")
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 44, pdf.w, 1.4, style="F")
    pdf.set_xy(15, 10)
    pdf.set_font("Noto", "B", 9)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5, "PING NETWORK  ·  " + ("BRAND PITCH" if pitch else "CHANNEL DIAGNOSIS"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Noto", "B", 20)
    pdf.cell(0, 11, _fit(pdf, title, pdf.w - 30), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Noto", size=9)
    pdf.set_text_color(210, 220, 235)
    pdf.cell(0, 5, f"Period: {start:%d %b %Y} – {end:%d %b %Y}     Channel ID: {channel_id}",
             new_x="LMARGIN", new_y="NEXT")
    who = f"Prepared for {prepared_for} by {prepared_by}" if prepared_for else f"Prepared by {prepared_by}"
    pdf.cell(0, 5, f"{who} on {dt.date.today():%d %b %Y}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(52)

    # ---- summary
    if show_summary:
        _summary(pdf, data, start, end, voice, pitch)
        if pdf.page_no() == 1 and pdf.get_y() > 150:
            pdf.add_page()

    # ---- channel at a glance
    if show_glance:
        _section(pdf, "Channel at a glance (lifetime)")
        _tiles(pdf, [("Subscribers", _n(stats.get("subscriberCount"))),
                     ("Total views", _n(stats.get("viewCount"))),
                     ("Videos", _n(stats.get("videoCount")))], per_row=3)

    # ---- creator USP (lifetime)
    life = data.get("lifetime")
    if life is not None:
        _usp(pdf, life, data.get("usp"), pitch)

    # ---- period performance
    t = data.get("totals")
    if t is not None and not t.empty:
        r = t.iloc[0]
        _section(pdf, "Performance in this period")
        _tiles(pdf, [
            ("Views", _n(r["views"])),
            ("Watch time (hours)", _n(r["estimatedMinutesWatched"] / 60)),
            ("Avg view duration", _dur(r["averageViewDuration"])),
            ("Net subscribers", f"{int(r['subscribersGained'] - r['subscribersLost']):+,}"),
            ("Subscribers gained", _n(r["subscribersGained"])),
            ("Likes", _n(r["likes"])),
            ("Comments", _n(r["comments"])),
            ("Shares", _n(r["shares"])),
        ])
    _loyalty(pdf, data)
    _viewer_mix(pdf, data)
    _reach(pdf, data)

    rev = data.get("revenue")
    if rev is not None and not rev.empty:
        r = rev.iloc[0]
        _section(pdf, "Revenue (estimated, USD)")
        _tiles(pdf, [("Estimated revenue", _money(r["estimatedRevenue"])),
                     ("Ad revenue", _money(r["estimatedAdRevenue"])),
                     ("CPM", _money(r["cpm"])),
                     ("Playback-based CPM", _money(r["playbackBasedCpm"]))])

    # ---- charts
    daily = data.get("daily")
    if daily is not None and not daily.empty:
        _section(pdf, "Trends")
        pdf.image(_chart(daily, "views", "Daily views", ACCENT), w=pdf.w - 30)
        pdf.ln(2)
        if pdf.get_y() > 215:
            pdf.add_page()
        daily = daily.copy()
        daily["watch_hours"] = daily["estimatedMinutesWatched"] / 60
        pdf.image(_chart(daily, "watch_hours", "Daily watch time (hours)", NAVY), w=pdf.w - 30)
    rd = data.get("revenue_daily")
    if rd is not None and not rd.empty:
        if pdf.get_y() > 215:
            pdf.add_page()
        pdf.ln(2)
        pdf.image(_chart(rd, "estimatedRevenue", "Daily estimated revenue (USD)", (46, 139, 87), money=True),
                  w=pdf.w - 30)

    # ---- 12-month trend
    y = data.get("yearly")
    if y is not None and not y.empty:
        y = y.reset_index(drop=True)
        if pdf.get_y() > 200:
            pdf.add_page()
        _section(pdf, "12-month trend (last 12 full months)")
        pdf.image(_yearly_chart(y), w=pdf.w - 30)
        months = pd.to_datetime(y["month"])
        top = y["watch_hours"].nlargest(3)
        avg = y["watch_hours"].mean() or 1
        low_i = y["watch_hours"].idxmin()
        pdf.set_font("Noto", size=9)
        pdf.set_text_color(30, 30, 30)
        peaks = ", ".join(f"{months[i]:%b %Y} ({y['watch_hours'][i] / avg - 1:+.0%})" for i in top.index)
        pdf.multi_cell(0, 5, f"Peak months by watch time: {peaks} vs the monthly average. "
                             f"Quietest month: {months[low_i]:%b %Y} ({y['watch_hours'][low_i] / avg - 1:+.0%}). "
                             f"Total over 12 months: {_n(y['views'].sum())} views, {_n(y['watch_hours'].sum())} watch hours.",
                       new_x="LMARGIN", new_y="NEXT")

    full = pdf.w - pdf.l_margin - pdf.r_margin

    # ---- traffic sources
    tr = data.get("traffic")
    if tr is not None and not tr.empty:
        _section(pdf, "Where viewers came from")
        total = tr["views"].sum() or 1
        rows = [(TRAFFIC_NAMES.get(s, str(s).replace("_", " ").title()), _n(v), f"{v / total:.1%}",
                 _n(m / 60)) for s, v, m in zip(tr.iloc[:, 0], tr["views"], tr["estimatedMinutesWatched"])][:10]
        _table(pdf, ["Traffic source", "Views", "Share", "Watch hours"], rows,
               [full * .5, full * .18, full * .14, full * .18], ["L", "R", "R", "R"])

    # ---- geography
    geo = data.get("geo")
    if geo is not None and not geo.empty:
        _section(pdf, "Top countries")
        total = geo["views"].sum() or 1
        rows = [(_country(c), _n(v), f"{v / total:.1%}", _n(m / 60))
                for c, v, m in zip(geo["country"], geo["views"], geo["estimatedMinutesWatched"])][:10]
        _table(pdf, ["Country", "Views", "Share of top 25", "Watch hours"], rows,
               [full * .5, full * .18, full * .14, full * .18], ["L", "R", "R", "R"])

    # ---- top cities
    cities = data.get("cities")
    if cities is not None and not cities.empty:
        _section(pdf, "Top cities")
        total = cities["views"].sum() or 1
        rows = [(c, _country(k), _n(v), f"{v / total:.1%}", _n(m / 60))
                for c, k, v, m in zip(cities["city"], cities["country"], cities["views"],
                                      cities["estimatedMinutesWatched"])][:15]
        _table(pdf, ["City", "Country", "Views", "Share of top 25", "Watch hours"], rows,
               [full * .32, full * .22, full * .15, full * .15, full * .16], ["L", "L", "R", "R", "R"])
        pdf.set_font("Noto", size=7.5)
        pdf.set_text_color(*GREY)
        pdf.cell(0, 5, "YouTube's estimated city of each view. YouTube does not report age or gender per city.",
                 new_x="LMARGIN", new_y="NEXT")

    # ---- audience
    for key, sec_title in (("demo", "Audience: all viewers (share of views)"),
                           ("demo_in", "Audience in India (share of India's views)")):
        demo = data.get(key)
        if demo is None or demo.empty:
            continue
        _section(pdf, sec_title)
        piv = demo.pivot_table(index="ageGroup", columns="gender", values="viewerPercentage",
                               aggfunc="sum").fillna(0)
        genders = [g for g in ("female", "male", "user_specified") if g in piv.columns]
        rows = []
        for age, r in piv.iterrows():
            rows.append([_age(age)] + [f"{r[g]:.1f}%" for g in genders] + [f"{r.sum():.1f}%"])
        rows.append(["All ages"] + [f"{piv[g].sum():.1f}%" for g in genders] + [f"{piv.values.sum():.0f}%"])
        labels = {"female": "Female", "male": "Male", "user_specified": "Other"}
        n = len(genders) + 2
        _table(pdf, ["Age group"] + [labels[g] for g in genders] + ["Total"], rows,
               [full / n] * n, ["L"] + ["R"] * (n - 1))

    # ---- shorts vs long-form
    fm = data.get("formats")
    if fm is not None and not fm.empty:
        _section(pdf, "Shorts vs long-form (share of views)")
        total = fm["views"].sum() or 1
        _tiles(pdf, [(f"{_format_name(r.iloc[0])} views",
                      f"{_n(r['views'])}  ({r['views'] / total:.0%})") for _, r in fm.head(4).iterrows()],
               per_row=min(4, len(fm)))

    vids = data.get("videos")
    if vids is not None and not vids.empty:
        fmt = vids["format"] if "format" in vids else pd.Series(["Long-form"] * len(vids), index=vids.index)
        groups = [("Top Shorts in this period", vids[fmt == "Short"]),
                  ("Top long-form videos in this period", vids[fmt != "Short"])]
        for title_, df in groups:
            if df.empty:
                continue
            _section(pdf, title_)
            rows = [(i + 1, r.get("title") or r["video"], _n(r["views"]), _n(r["estimatedMinutesWatched"] / 60),
                     _dur(r["averageViewDuration"]), _dur(r.get("length")), _n(max(0, r["likes"])),
                     _n(r["subscribersGained"]))
                    for i, (_, r) in enumerate(df.head(10).iterrows())]
            _table(pdf, ["#", "Video", "Views", "Watch hrs", "Avg view", "Length", "Likes", "Subs +"], rows,
                   [full * .05, full * .39, full * .11, full * .1, full * .08, full * .08, full * .09, full * .1],
                   ["L", "L", "R", "R", "R", "R", "R", "R"])
        pdf.set_font("Noto", size=7.5)
        pdf.set_text_color(*GREY)
        pdf.cell(0, 5, "Shorts = videos up to 3 minutes long.", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_auto_page_break(True, margin=8)       # let the short source note use the bottom margin
    pdf.set_font("Noto", size=7.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, "Source: YouTube Analytics API. Figures are YouTube's estimates for the period shown and "
                         "may differ slightly from YouTube Studio due to data processing delays (usually 2–3 days).")
    pdf.set_auto_page_break(True, margin=18)
    rec = data.get("recent")
    if rec is not None and not rec.empty:
        _recent(pdf, rec.reset_index(drop=True), data.get("recent_decode"), pitch)
    if voice:
        if "summary" in voice:            # a single analysis
            _voice(pdf, voice, pitch=pitch)
        else:                             # {"Shorts": ..., "Long-form videos": ...}
            for label, v in voice.items():
                _voice(pdf, v, label, pitch)
    if pitch:
        _closing(pdf, data, voice, title, contact_email, booking_link, prepared_by)
    return bytes(pdf.output())
