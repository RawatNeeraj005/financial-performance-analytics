"""Render dashboard DESIGN MOCKUPS (PNG) for financial-performance-analytics.

These are design mockups, not Power BI or Tableau screenshots. Every number is computed here from
the synthetic AdventureWorks-style sample (data/sample/*.csv) by running the repo's own SQL layer
(sql/01..06) in an in-memory SQLite database and the back-test logic in python/forecast_baseline.py.

    python screenshots/mockups/generate_mockups.py

Needs matplotlib, pandas, numpy. Deterministic (no randomness; seed fixed anyway).
Layout follows DashboardDesign.md. Opex is an ASSUMPTION (cfg_assumptions), labelled on every visual.
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pandas as pd

# ============================================================================
# Mockup kit (shared across portfolio repos; copied verbatim into each
# generate_mockups.py so every repo stays self-contained).
# Neutral dashboard canvas: title bar, filter pills, KPI cards, chart panels,
# footer watermark. Deliberately NOT styled like any BI product's UI.
# Layout units are logical pixels on a 1600 x 900 canvas, saved at 2x.
# ============================================================================
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402

W, H = 1600, 900
SCALE = 2  # saved at 2x -> 3200 x 1800 px
NL = chr(10)  # newline for multi-line tick labels

# Palette (validated reference categorical order; light mode)
PAGE, SURFACE = "#f5f6f8", "#ffffff"
INK, INK2, INK3 = "#191919", "#5f6368", "#8a9097"
GRID, BASE, BORDER = "#e7e7e7", "#c2c2c2", "#e1e4e8"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
MAGENTA, GREEN, VIOLET, RED = "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
NEUTRAL = "#aab0b8"          # de-emphasis / "everything else"
BLUE_LIGHT = "#84b9f3"       # forecast tint (ordinal-safe step 250)
DARK_RED, AMBER = "#b3261e", "#f2a600"
GOOD_TXT, BAD_TXT = "#006c10", "#b3261e"
SEQ = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ_CMAP = LinearSegmentedColormap.from_list("seq_blue", SEQ)
DIV_CMAP = LinearSegmentedColormap.from_list("div", ["#c0392b", "#f1948a", "#efefef", "#84b9f3", "#1757ac"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": BASE,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "axes.titlesize": 10,
    "text.parse_math": False,  # "$" is currency here, never mathtext
})


# ---------------------------------------------------------------- formatting
def money(v, cur="$", dec=None):
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e6:
        return f"{sign}{cur}{a / 1e6:.{2 if dec is None else dec}f}M"
    if a >= 1e4 or (a >= 1e3 and dec is not None and dec > 0):
        return f"{sign}{cur}{a / 1e3:.{1 if dec is None else dec}f}K"
    return f"{sign}{cur}{a:,.{0 if dec is not None else 2}f}"


def num(v, dec=0):
    a = abs(v)
    if a >= 1e6:
        return f"{v / 1e6:.2f}M"
    if a >= 1e4:
        return f"{v / 1e3:.1f}K"
    return f"{v:,.{dec}f}"


def pct(v, dec=1):
    return f"{v * 100:.{dec}f}%"


def signed_pct(v, dec=1):
    return f"{'+' if v >= 0 else ''}{v * 100:.{dec}f}%"


def k_axis(ax, axis="y", cur=""):
    from matplotlib.ticker import FuncFormatter

    def f(v, _):
        lim = max(abs(x) for x in (ax.get_ylim() if axis == "y" else ax.get_xlim()))
        sg, a = ("-" if v < 0 else ""), abs(v)
        if a < 1e-9:
            return f"{cur}0"
        if lim >= 2e6:
            return f"{sg}{cur}{a / 1e6:.1f}M"
        if lim >= 1e4:
            return f"{sg}{cur}{a / 1e3:.0f}K"
        return f"{sg}{cur}{a:,.0f}"
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(f))


def pct_axis(ax, axis="y", dec=0):
    from matplotlib.ticker import FuncFormatter
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.{dec}f}%"))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, title, subtitle, watermark_tool, source_note):
        self.fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        self.fig.patch.set_facecolor(PAGE)
        bg = self.fig.add_axes([0, 0, 1, 1])
        bg.set_xlim(0, W)
        bg.set_ylim(H, 0)
        bg.axis("off")
        bg.set_zorder(-10)
        self.bg = bg
        # title bar
        self.box(0, 0, W, 58, fc=SURFACE, ec="none", r=0)
        bg.plot([0, W], [58, 58], color=BORDER, lw=1)
        bg.add_patch(FancyBboxPatch((24, 19), 6, 20, boxstyle="round,pad=0,rounding_size=2", fc=BLUE, ec="none"))
        self.text(40, 29, title, size=15.5, weight="bold", va="center")
        self.text(W - 24, 29, subtitle, size=9, color=INK2, ha="right", va="center")
        # footer
        self.text(24, H - 14, source_note, size=7.5, color=INK3, va="center")
        self.text(W - 24, H - 14,
                  f"Design mockup - synthetic sample data - not a {watermark_tool} screenshot",
                  size=7.5, color=INK3, ha="right", va="center", style="italic")

    # primitives (logical px, origin top-left)
    def box(self, x, y, w, h, fc=SURFACE, ec=BORDER, r=8, lw=1, z=0):
        p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}" if r else "square,pad=0",
                           fc=fc, ec=ec, lw=lw, zorder=z)
        self.bg.add_patch(p)
        return p

    def text(self, x, y, s, size=9, color=INK, ha="left", va="baseline", weight="normal", **kw):
        return self.bg.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, **kw)

    def measure(self, t):
        """Rendered width of a text artist in logical px (figure dpi 100 = 1 px per logical px)."""
        r = self.fig.canvas.get_renderer()
        return t.get_window_extent(renderer=r).width * 100 / self.fig.dpi

    def pills(self, x, y, items, h=26, gap=8):
        """Filter controls as plain pills: [(label, value), ...]. Returns end x."""
        for label, value in items:
            t1 = self.text(x + 12, y + h / 2, f"{label}:", size=8.5, color=INK2, va="center", zorder=2)
            lw = self.measure(t1)
            t2 = self.text(x + 17 + lw, y + h / 2, value, size=8.5, color=INK, va="center", weight="bold", zorder=2)
            w = 29 + lw + self.measure(t2)
            self.box(x, y, w, h, fc=SURFACE, ec=BORDER, r=h / 2, z=1)
            x += w + gap
        return x

    def rail(self, x, y, w, h, groups):
        """Left filter rail: [(label, value), ...] stacked."""
        self.box(x, y, w, h)
        self.text(x + 14, y + 24, "Filters", size=10, weight="bold", va="center")
        cy = y + 48
        for label, value in groups:
            self.text(x + 14, cy, label, size=8, color=INK2, va="center")
            self.box(x + 12, cy + 9, w - 24, 24, fc=PAGE, ec=BORDER, r=12)
            self.text(x + 24, cy + 21, value, size=8.5, va="center")
            self.text(x + w - 24, cy + 21, "v", size=7, color=INK3, va="center", ha="right")
            cy += 58

    def kpi(self, x, y, w, h, label, value, sub=None, sub_color=INK2, value_size=19, note=None):
        self.box(x, y, w, h)
        self.text(x + 14, y + 22, label, size=8.5, color=INK2, va="center")
        self.text(x + 14, y + 22 + (h - 22) * 0.45, value, size=value_size, weight="bold", va="center")
        if sub:
            self.text(x + 14, y + h - 14, sub, size=8, color=sub_color, va="center")
        if note:
            self.text(x + w - 12, y + 22, note, size=7, color=INK3, va="center", ha="right", style="italic")

    def panel(self, x, y, w, h, title, subtitle=None, pad=(60, 56, 20, 34), axes=True):
        """Card with a message title; returns a matplotlib axes inside it (or None)."""
        self.box(x, y, w, h)
        self.text(x + 14, y + 22, title, size=10.5, weight="bold", va="center")
        if subtitle:
            self.text(x + 14, y + 39, subtitle, size=8, color=INK2, va="center")
        if not axes:
            return None
        l, t, r, b = pad
        ax = self.fig.add_axes([(x + l) / W, 1 - (y + h - b) / H, (w - l - r) / W, (h - t - b) / H])
        style_ax(ax)
        return ax

    def legend(self, x, y, items, kind="sq", gap=18):
        for label, color in items:
            if kind == "line":
                self.bg.plot([x, x + 16], [y, y], color=color, lw=2, solid_capstyle="round")
                x += 22
            elif kind == "dash":
                self.bg.plot([x, x + 16], [y, y], color=color, lw=2, ls=(0, (3, 2)))
                x += 22
            else:
                self.bg.add_patch(FancyBboxPatch((x, y - 5), 10, 10, boxstyle="round,pad=0,rounding_size=2",
                                                 fc=color, ec="none"))
                x += 15
            t = self.text(x, y, label, size=8, color=INK2, va="center")
            x += 6.0 * len(label) + gap
        return x

    def table(self, x, y, w, cols, rows, widths, aligns=None, row_h=24, hdr_h=26, size=8.5, cell_style=None):
        """Plain table. cell_style(ri, ci, value) -> dict(color=, weight=, bg=) or None."""
        aligns = aligns or ["left"] * len(cols)
        tot = sum(widths)
        xs = [x]
        for wd in widths[:-1]:
            xs.append(xs[-1] + w * wd / tot)
        cw = [w * wd / tot for wd in widths]
        for ci, c in enumerate(cols):
            tx = xs[ci] + (cw[ci] - 6 if aligns[ci] == "right" else 6)
            self.text(tx, y + hdr_h / 2, c, size=size - 0.5, color=INK2, weight="bold", va="center", ha=aligns[ci])
        self.bg.plot([x, x + w], [y + hdr_h, y + hdr_h], color=BASE, lw=1)
        cy = y + hdr_h
        for ri, row in enumerate(rows):
            for ci, v in enumerate(row):
                st = (cell_style(ri, ci, v) if cell_style else None) or {}
                if st.get("bg"):
                    self.box(xs[ci] + 2, cy + 3, cw[ci] - 4, row_h - 6, fc=st["bg"], ec="none", r=3)
                tx = xs[ci] + (cw[ci] - 6 if aligns[ci] == "right" else 6)
                self.text(tx, cy + row_h / 2, str(v), size=size, color=st.get("color", INK), va="center",
                          ha=aligns[ci], weight=st.get("weight", "normal"))
            cy += row_h
            self.bg.plot([x, x + w], [cy, cy], color=GRID, lw=0.8)
        return cy

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(path, dpi=100 * SCALE, facecolor=PAGE)
        plt.close(self.fig)
        print(f"wrote {path.name}")


def style_ax(ax, grid="y"):
    ax.set_facecolor("none")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.tick_params(length=0, pad=4)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.8)
        ax.set_axisbelow(True)


def _px_to_data(ax, px):
    """Return (dx, dy) data units equal to px logical pixels (limits must be final)."""
    inv = ax.transData.inverted()
    a = inv.transform((0, 0))
    b = inv.transform((px, px))
    return abs(b[0] - a[0]), abs(b[1] - a[1])


def rbar(ax, pos, base, end, thick, color, orient="v", r_px=4, z=3, alpha=1.0):
    """Bar with 4px rounded data-end, square at the baseline. thick in data units."""
    if end == base:
        return
    rx, ry = _px_to_data(ax, r_px)
    if orient == "v":
        x0, x1 = pos - thick / 2, pos + thick / 2
        s = 1 if end > base else -1
        rx = min(rx, thick / 2)
        ry = min(ry, abs(end - base))
        verts = [(x0, base), (x0, end - s * ry), (x0, end), (x0 + rx, end), (x1 - rx, end), (x1, end),
                 (x1, end - s * ry), (x1, base), (x0, base)]
    else:
        y0, y1 = pos - thick / 2, pos + thick / 2
        s = 1 if end > base else -1
        ry = min(ry, thick / 2)
        rx = min(rx, abs(end - base))
        verts = [(base, y0), (end - s * rx, y0), (end, y0), (end, y0 + ry), (end, y1 - ry), (end, y1),
                 (end - s * rx, y1), (base, y1), (base, y0)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), fc=color, ec="none", zorder=z, alpha=alpha))


def thick_px(ax, px, orient="v"):
    dx, dy = _px_to_data(ax, px)
    return dx if orient == "v" else dy


def bars(ax, cats, vals, color=BLUE, orient="v", max_px=24, slot_frac=0.6, colors=None, labels=None,
         label_fmt=None, label_size=8.5, lim=None):
    """Simple bar chart with capped thickness, rounded ends and selective labels."""
    n = len(cats)
    pos = np.arange(n)
    vmin = min(0, min(vals))
    vmax = max(0, max(vals))
    span = vmax - vmin if vmax > vmin else 1
    if orient == "v":
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(*(lim or (vmin - (0.08 * span if vmin < 0 else 0), vmax + 0.14 * span)))
        ax.set_xticks(pos, cats)
    else:
        ax.set_ylim(n - 0.4, -0.6)
        ax.set_xlim(*(lim or (vmin - (0.12 * span if vmin < 0 else 0), vmax + 0.18 * span)))
        ax.set_yticks(pos, cats)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=GRID, lw=0.8)
    t = min(slot_frac, thick_px(ax, max_px, orient))
    for i, v in enumerate(vals):
        c = colors[i] if colors else color
        rbar(ax, i, 0, v, t, c, orient)
        if label_fmt and (labels is None or labels[i]):
            s = label_fmt(v)
            if orient == "v":
                ax.text(i, v + (0.02 * span if v >= 0 else -0.02 * span), s, ha="center",
                        va="bottom" if v >= 0 else "top", fontsize=label_size, color=INK)
            else:
                ax.text(v + (0.015 * span if v >= 0 else -0.015 * span), i, s, va="center",
                        ha="left" if v >= 0 else "right", fontsize=label_size, color=INK)
    return t


def end_dot(ax, x, y, color):
    ax.plot([x], [y], "o", ms=8.5, mfc=color, mec=SURFACE, mew=2, zorder=5)


def line(ax, x, y, color=BLUE, ls="-", lw=2, z=4, label=None):
    return ax.plot(x, y, color=color, lw=lw, ls=ls, solid_capstyle="round", solid_joinstyle="round", zorder=z,
                   label=label)


def heat(ax, data, row_labels, col_labels, cmap=SEQ_CMAP, vmin=None, vmax=None, fmt=None, size=7.5, gap=2,
         mask=None):
    """Heatmap with 2px surface gaps; text ink chosen by cell luminance."""
    data = np.asarray(data, dtype=float)
    m = np.ma.masked_invalid(data)
    vmin = np.nanmin(data) if vmin is None else vmin
    vmax = np.nanmax(data) if vmax is None else vmax
    ax.pcolormesh(m, cmap=cmap, vmin=vmin, vmax=vmax, edgecolors=SURFACE, linewidth=gap)
    ax.set_xlim(0, data.shape[1])
    ax.set_ylim(data.shape[0], 0)
    ax.set_xticks(np.arange(data.shape[1]) + 0.5, col_labels)
    ax.set_yticks(np.arange(data.shape[0]) + 0.5, row_labels)
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    if fmt:
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                v = data[i, j]
                if np.isnan(v):
                    continue
                frac = (v - vmin) / (vmax - vmin) if vmax > vmin else 0
                ax.text(j + 0.5, i + 0.5, fmt(v), ha="center", va="center", fontsize=size,
                        color="#ffffff" if frac > 0.55 else INK)


def seg_bar(cv, x, y, w, h, parts, fmt=lambda v, s: f"{s * 100:.0f}%", gap=2):
    """Tall segmented bar (one whole split in parts): [(label, value, color), ...]."""
    tot = sum(p[1] for p in parts)
    cx = x
    for label, v, c in parts:
        pw = w * v / tot
        if pw <= 0:
            continue
        cv.box(cx, y, max(pw - gap, 1), h, fc=c, ec="none", r=4)
        s = fmt(v, v / tot)
        if pw > 7 * len(s) + 12:
            ink = "#0b0b0b" if c in (YELLOW, AMBER, "#fbb315") else "#ffffff"
            cv.text(cx + 8, y + h / 2, s, size=8.5, color=ink, va="center", weight="bold")
        cx += pw
# ============================================================================
# end of mockup kit
# ============================================================================

np.random.seed(42)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = "Source: synthetic AdventureWorks-style sample (data/sample/*.csv) -> repo SQL views (sql/01..06) + forecast back-test"
CATS = ["Bikes", "Clothing", "Accessories"]
CAT_COL = {"Bikes": BLUE, "Clothing": ORANGE, "Accessories": AQUA}
YEAR = 2017


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load():
    ra = _mod("run_all", ROOT / "sql" / "run_all.py")
    con = sqlite3.connect(":memory:")
    data = ROOT / "data" / "sample"
    for table, fname in ra.RAW_FILES.items():
        ra.load_table(con, table, *ra.read_csv(data / fname))
    header, rows = None, []
    for f in sorted(data.glob("AdventureWorks_Sales_*.csv")):
        h, r = ra.read_csv(f)
        header = h
        rows += [x + [f.name] for x in r]
    ra.load_table(con, "raw_sales", header + ["source_file"], rows)
    for s in ra.SCRIPTS:
        con.executescript((ROOT / "sql" / s).read_text(encoding="utf-8"))
    q = lambda sql: pd.read_sql_query(sql, con)  # noqa: E731
    d = {
        "pnl": q("SELECT * FROM vw_pnl_monthly ORDER BY month_start"),
        "series": q("SELECT * FROM vw_forecast_series ORDER BY t"),
        "fc": q("SELECT * FROM vw_revenue_forecast ORDER BY months_ahead"),
        "products": q("SELECT * FROM vw_product_performance"),
        "regions": q("SELECT * FROM vw_regional_performance"),
        "assume": q("SELECT name, value FROM cfg_assumptions").set_index("name").value,
        # YTD (Jan 1 - last sale date) net revenue / GP by territory and category for CY and PY
        "ytd": q(f"""
            WITH l AS (SELECT d.month AS m, d.full_date FROM dim_date d
                       WHERE d.date_key = (SELECT MAX(order_date_key) FROM fact_sales)),
            s AS (SELECT d.year, t.continent, t.country, t.region, p.category,
                         SUM(f.gross_revenue) AS gross, SUM(f.cogs) AS cogs
                  FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
                  JOIN dim_territory t ON t.territory_key = f.territory_key
                  JOIN dim_product p ON p.product_key = f.product_key, l
                  WHERE d.month <= l.m GROUP BY 1, 2, 3, 4, 5),
            r AS (SELECT d.year, t.continent, t.country, t.region, p.category, SUM(x.return_value) AS ret
                  FROM fact_returns x JOIN dim_date d ON d.date_key = x.return_date_key
                  JOIN dim_territory t ON t.territory_key = x.territory_key
                  JOIN dim_product p ON p.product_key = x.product_key, l
                  WHERE d.month <= l.m GROUP BY 1, 2, 3, 4, 5)
            SELECT s.*, COALESCE(r.ret, 0) AS ret, s.gross - COALESCE(r.ret, 0) AS net,
                   s.gross - COALESCE(r.ret, 0) - s.cogs AS gp
            FROM s LEFT JOIN r USING (year, continent, country, region, category)"""),
    }
    d["last_date"] = pd.to_datetime(q("SELECT MAX(d.full_date) AS x FROM fact_sales f JOIN dim_date d "
                                      "ON d.date_key = f.order_date_key").x[0])
    con.close()
    return d


def kpis(d):
    p = d["pnl"]
    lm = d["last_date"].month
    cy = p[(p.year == YEAR) & (p.month <= lm)]
    py = p[(p.year == YEAR - 1) & (p.month <= lm)]
    k = {
        "rev": cy.net_revenue.sum(), "rev_py": py.net_revenue.sum(),
        "gp": cy.gross_profit.sum(), "gp_py": py.gross_profit.sum(),
        "op": cy.operating_profit.sum(), "opex": cy.opex_assumed.sum(),
        "fc_rest": d["fc"].forecast_linear_trend.sum(),
    }
    k["gm"], k["gm_py"] = k["gp"] / k["rev"], k["gp_py"] / k["rev_py"]
    k["fy"] = k["rev"] + k["fc_rest"]
    return k


def top_bar(cv, page):
    cv.pills(24, 70, [("Year", str(YEAR)), ("Continent", "All"), ("Category", "All")])
    cv.text(W - 24, 83, f"Data through {d_global['last_date']:%d %b %Y}  |  Page {page} of 5", size=8.5,
            color=INK2, ha="right", va="center")


def kpi_row(cv, k):
    yoy = k["rev"] / k["rev_py"] - 1
    gyoy = k["gp"] / k["gp_py"] - 1
    pp = (k["gm"] - k["gm_py"]) * 100
    cards = [
        ("Revenue YTD (net of returns)", money(k["rev"], dec=1), f"{'▲' if yoy >= 0 else '▼'} {signed_pct(yoy)} YoY like-for-like",
         GOOD_TXT if yoy >= 0 else BAD_TXT, None),
        ("Gross profit YTD", money(k["gp"], dec=1), f"{'▲' if gyoy >= 0 else '▼'} {signed_pct(gyoy)} YoY",
         GOOD_TXT if gyoy >= 0 else BAD_TXT, None),
        ("Gross margin %", pct(k["gm"]), f"{'▲' if pp >= 0 else '▼'} {pp:+.1f} pp vs PY", GOOD_TXT if pp >= 0 else BAD_TXT, None),
        ("Operating profit YTD", money(k["op"], dec=1), f"after assumed opex {money(k['opex'], dec=1)}", INK2,
         "assumed opex"),
        ("Forecast full year", money(k["fy"], dec=1), f"actual YTD + {money(k['fc_rest'], dec=1)} linear trend", INK2,
         "baseline"),
    ]
    x, w = 24, (1552 - 4 * 12) / 5
    for lab, val, sub, col, note in cards:
        cv.kpi(x, 108, w, 92, lab, val, sub, sub_color=col, note=note)
        x += w + 12


def month_axis(ax, dates):
    ticks = [i for i, m in enumerate(dates) if m.month in (1, 7)]
    ax.set_xticks(ticks, [f"{dates[i]:%b %Y}" for i in ticks])


# ------------------------------------------------------------------ page 1
def pbi_exec(d, k):
    cv = Canvas("Financial Performance - Executive Summary", "", "Power BI", SRC)
    top_bar(cv, 1)
    kpi_row(cv, k)
    s, fc = d["series"], d["fc"]
    ax = cv.panel(24, 212, 1552, 316, "Revenue keeps growing; the linear baseline points to a higher second half",
                  "Monthly net revenue: actual, 3-month moving average, and 6-month forecast (linear trend) with "
                  "approximate 95% band", pad=(64, 58, 24, 52))
    dates = list(pd.to_datetime(s.month_start)) + list(pd.to_datetime(fc.month_start))
    n = len(s)
    xs = np.arange(n)
    xf = np.arange(n - 1, n + len(fc))
    band_lo = np.r_[s.actual_net_revenue.iloc[-1], fc.trend_lower_95_approx]
    band_hi = np.r_[s.actual_net_revenue.iloc[-1], fc.trend_upper_95_approx]
    ax.fill_between(xf, band_lo, band_hi, color=BLUE, alpha=0.10, lw=0)
    line(ax, xs, s.ma3, NEUTRAL)
    line(ax, xs, s.actual_net_revenue, BLUE)
    line(ax, xf, np.r_[s.actual_net_revenue.iloc[-1], fc.forecast_linear_trend], BLUE_LIGHT, ls=(0, (4, 3)))
    end_dot(ax, n - 1, s.actual_net_revenue.iloc[-1], BLUE)
    ax.text(n - 1, s.actual_net_revenue.iloc[-1] + 2500, money(s.actual_net_revenue.iloc[-1], dec=1), ha="center",
            fontsize=8, va="bottom")
    end_dot(ax, xf[-1], fc.forecast_linear_trend.iloc[-1], BLUE_LIGHT)
    ax.text(xf[-1] - 0.3, fc.forecast_linear_trend.iloc[-1] + 1800, f"{money(fc.forecast_linear_trend.iloc[-1], dec=1)} (Dec, forecast)",
            ha="right", fontsize=8, va="bottom")
    ax.set_xlim(-0.5, len(dates) - 0.5)
    ax.set_ylim(0, max(band_hi.max(), s.actual_net_revenue.max()) * 1.12)
    month_axis(ax, dates)
    k_axis(ax, cur="$")
    cv.legend(88, 212 + 316 - 16, [("Actual", BLUE), ("3-month moving average", NEUTRAL)], kind="line")
    cv.legend(410, 212 + 316 - 16, [("Forecast (linear trend)", BLUE_LIGHT)], kind="dash")
    cv.legend(640, 212 + 316 - 16, [("Approx. 95% band", "#dbe9fb")])
    # by country
    y = d["ytd"]
    cy, py = y[y.year == YEAR], y[y.year == YEAR - 1]
    by = cy.groupby("country").net.sum().sort_values(ascending=False)
    bpy = py.groupby("country").net.sum()
    ax = cv.panel(24, 540, 764, 330, f"{by.index[0]} and {by.index[1]} lead year-to-date revenue",
                  f"Net revenue YTD {YEAR} by country; label = revenue and like-for-like YoY", pad=(120, 56, 30, 30))
    bars(ax, list(by.index), list(by.values), color=BLUE, orient="h", max_px=24,
         label_fmt=None)
    for i, (c, v) in enumerate(by.items()):
        yoy = v / bpy.get(c, np.nan) - 1
        arrow = "▲" if yoy >= 0 else "▼"
        ax.text(v + by.max() * 0.015, i, f"{money(v, dec=1)}   {arrow} {signed_pct(yoy, 0)}", va="center", fontsize=8,
                color=INK)
    ax.set_xlim(0, by.max() * 1.35)
    k_axis(ax, "x", cur="$")
    # by category
    bc = cy.groupby("category")[["net", "gp"]].sum().reindex(CATS)
    ax = cv.panel(800, 540, 776, 330, "Bikes carry almost all revenue; accessories earn the best margin",
                  f"Net revenue and gross profit YTD {YEAR} by category; margin % in the label", pad=(100, 56, 30, 46))
    n = len(bc)
    ax.set_ylim(n - 0.4, -0.6)
    ax.set_xlim(0, bc.net.max() * 1.45)
    ax.set_yticks(range(n), bc.index)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    t = thick_px(ax, 18, "h")
    g = _px_to_data(ax, 2)[1]
    for i, (cat, r) in enumerate(bc.iterrows()):
        rbar(ax, i - t / 2 - g / 2, 0, r.net, t, BLUE, "h")
        rbar(ax, i + t / 2 + g / 2, 0, r.gp, t, AQUA, "h")
        ax.text(r.net + bc.net.max() * 0.015, i - t / 2, f"{money(r.net, dec=1)}", va="center", fontsize=8)
        ax.text(r.gp + bc.net.max() * 0.015, i + t / 2 + g, f"{money(r.gp, dec=1)}  |  margin {pct(r.gp / r.net)}",
                va="center", fontsize=8)
    k_axis(ax, "x", cur="$")
    cv.legend(900, 540 + 330 - 16, [("Net revenue", BLUE), ("Gross profit", AQUA)])
    cv.save(HERE / "pbi_mock_01_executive_summary.png")


# ------------------------------------------------------------------ page 2
def pbi_pnl(d, k):
    cv = Canvas("Financial Performance - P&L", "", "Power BI", SRC)
    top_bar(cv, 2)
    kpi_row(cv, k)
    p = d["pnl"].copy()
    p["q"] = (p.month - 1) // 3 + 1
    groups = [("FY 2015", p.year == 2015), ("FY 2016", p.year == 2016), ("2017 Q1", (p.year == 2017) & (p.q == 1)),
              ("2017 Q2", (p.year == 2017) & (p.q == 2)), ("2017 YTD", p.year == 2017)]
    lines = [("Gross revenue", "gross_revenue"), ("Returns", "returns_value"), ("Net revenue", "net_revenue"),
             ("COGS", "cogs"), ("Gross profit", "gross_profit"), ("Opex (assumed)", "opex_assumed"),
             ("Operating profit", "operating_profit")]
    rows = []
    for lab, col in lines:
        sign = -1 if col in ("returns_value", "cogs", "opex_assumed") else 1
        rows.append([lab] + [f"{sign * p[m][col].sum():,.0f}" for _, m in groups])
    for lab, num_, den in [("Gross margin %", "gross_profit", "net_revenue"),
                           ("Operating margin %", "operating_profit", "net_revenue")]:
        rows.append([lab] + [pct(p[m][num_].sum() / p[m][den].sum()) for _, m in groups])
    cv.panel(24, 212, 1552, 330, "P&L by period (USD)", "Rows = P&L lines; columns = year > quarter. Opex is an "
             "assumption: fixed monthly + variable % of net revenue", axes=False)
    bold = {"Net revenue", "Gross profit", "Operating profit"}

    def style(ri, ci, v):
        lab = rows[ri][0]
        st = {}
        if lab in bold:
            st["weight"] = "bold"
        if ci > 0 and isinstance(v, str) and v.startswith("-"):
            st["color"] = BAD_TXT
        if lab == "Opex (assumed)" and ci == 0:
            st["color"] = INK2
        return st
    cv.table(40, 262, 1520, ["P&L line"] + [g for g, _ in groups], rows, [2.2, 1, 1, 1, 1, 1],
             ["left"] + ["right"] * 5, row_h=28, size=9, cell_style=style)
    # waterfall 2017 YTD
    c = p[p.year == 2017]
    gross, ret, cogs, opex = c.gross_revenue.sum(), c.returns_value.sum(), c.cogs.sum(), c.opex_assumed.sum()
    op = gross - ret - cogs - opex
    ax = cv.panel(24, 554, 900, 316, "From gross revenue to operating profit, 2017 YTD",
                  "Waterfall; opex is assumed (cfg_assumptions), not actual", pad=(64, 56, 24, 34))
    steps = [("Gross revenue", gross, 0, BLUE), ("Returns", -ret, gross, RED), ("COGS", -cogs, gross - ret, RED),
             ("Opex (assumed)", -opex, gross - ret - cogs, RED), ("Operating profit", op, 0, BLUE)]
    ax.set_xlim(-0.6, len(steps) - 0.4)
    ax.set_ylim(0, gross * 1.15)
    ax.set_xticks(range(len(steps)), [s[0] for s in steps])
    t = thick_px(ax, 56)
    for i, (lab, v, base, col) in enumerate(steps):
        rbar(ax, i, base, base + v, t, col)
        top = max(base, base + v)
        ax.text(i, top + gross * 0.02, money(v, dec=1).replace("$-", "-$"), ha="center", va="bottom", fontsize=8.5)
        if i < len(steps) - 1:
            ax.plot([i + t / 2, i + 1 - t / 2], [base + v] * 2, color=BASE, lw=1, ls=(0, (2, 2)))
    k_axis(ax, cur="$")
    # opex what-if
    a = d["assume"]
    cv.panel(936, 554, 640, 316, "Opex assumptions change operating margin a lot",
             "What-if sliders (illustrative; replace with GL actuals)", axes=False)

    def slider(y, label, val, lo, hi, txt):
        cv.text(952, y, label, size=8.5, color=INK2, va="center")
        cv.box(952, y + 14, 300, 6, fc="#cce3fd", ec="none", r=3)
        cv.box(952, y + 14, 300 * (val - lo) / (hi - lo), 6, fc=BLUE, ec="none", r=3)
        cv.bg.plot([952 + 300 * (val - lo) / (hi - lo)], [y + 17], "o", ms=11, mfc=BLUE, mec=SURFACE, mew=2)
        cv.text(1266, y + 17, txt, size=10, weight="bold", va="center")
    fixed, var = a["opex_fixed_monthly"], a["opex_variable_pct"]
    slider(620, "Fixed opex per month", fixed, 0, 5000, money(fixed, dec=0))
    slider(672, "Variable opex % of net revenue", var, 0, 0.3, pct(var, 0))
    net = c.net_revenue.sum()
    gp = c.gross_profit.sum()
    months = len(c)

    def opm(fx, vr):
        return (gp - (fx * months + vr * net)) / net
    cv.kpi(952, 726, 290, 126, "Operating margin (defaults)", pct(opm(fixed, var)),
           f"{money(fixed, dec=0)}/mo fixed, {pct(var, 0)} variable", value_size=22)
    alt = 0.20
    cv.kpi(1258, 726, 302, 126, "Operating margin if variable = 20%", pct(opm(fixed, alt)),
           f"{(opm(fixed, alt) - opm(fixed, var)) * 100:+.1f} pp vs defaults", sub_color=BAD_TXT, value_size=22)
    cv.save(HERE / "pbi_mock_02_pnl_waterfall.png")


# ------------------------------------------------------------------ page 3
def pbi_product(d, k):
    cv = Canvas("Financial Performance - Product Performance", "", "Power BI", SRC)
    top_bar(cv, 3)
    pr = d["products"]
    cat = pr.groupby("category").agg(net=("net_revenue", "sum"), gp=("gross_profit", "sum"), units=("units_sold", "sum"))
    tot = cat.net.sum()
    x, w = 24, (1552 - 2 * 12) / 3
    for c in CATS:
        r = cat.loc[c]
        cv.kpi(x, 108, w, 92, f"{c}", f"{pct(r.net / tot)} of revenue",
               f"Margin {pct(r.gp / r.net)}  |  {money(r.net, dec=1)} net revenue  |  {int(r.units)} units",
               value_size=17)
        cv.box(x + w - 26, 120, 10, 10, fc=CAT_COL[c], ec="none", r=2)
        x += w + 12
    cv.text(24, 210, "All periods in the sample (2015-01 to 2017-06); returns allocated by product", size=8, color=INK3,
            va="center")
    # top 10 by GP
    top = pr.sort_values("gross_profit", ascending=False).head(10)
    ax = cv.panel(24, 222, 764, 330, "Ten bikes generate most gross profit", "Top 10 products by gross profit",
                  pad=(190, 56, 30, 28))
    bars(ax, list(top.product_name), list(top.gross_profit), orient="h", colors=[CAT_COL[c] for c in top.category],
         label_fmt=lambda v: money(v, dec=1), max_px=18)
    k_axis(ax, "x", cur="$")
    # pareto (single % axis)
    pp = pr.sort_values("net_revenue", ascending=False).reset_index(drop=True)
    share = pp.net_revenue / pp.net_revenue.sum()
    cum = share.cumsum()
    n80 = int((cum < 0.8).sum()) + 1
    ax = cv.panel(800, 222, 776, 330, f"{n80} of {len(pp)} products make 80% of revenue",
                  "Revenue share per product (columns) and cumulative share (line), one % axis", pad=(56, 56, 24, 40))
    xs = np.arange(len(pp))
    ax.set_xlim(-0.6, len(pp) - 0.4)
    ax.set_ylim(0, 1.08)
    t = min(0.7, thick_px(ax, 16))
    for i, v in enumerate(share):
        rbar(ax, i, 0, v, t, BLUE if i < n80 else NEUTRAL, r_px=3)
    line(ax, xs, cum, INK2, lw=1.6)
    ax.axhline(0.8, color=INK3, lw=1, ls=(0, (4, 3)))
    ax.text(len(pp) - 0.5, 0.82, "80%", ha="right", fontsize=8, color=INK2)
    end_dot(ax, n80 - 1, cum[n80 - 1], INK2)
    ax.set_xticks([0, n80 - 1, len(pp) - 1], ["#1", f"#{n80}", f"#{len(pp)}"])
    ax.set_xlabel("Products ranked by net revenue", fontsize=8)
    pct_axis(ax)
    # scatter
    ax = cv.panel(24, 564, 1552, 306, "Accessories and clothing are high-margin niches; bikes drive volume",
                  "Gross margin % (y) vs net revenue (x, log scale); size = units sold; colour = category. Quadrants "
                  "split at the median", pad=(64, 58, 200, 40))
    pr2 = pr[pr.net_revenue > 0]
    mx, my = pr2.net_revenue.median(), pr2.gross_margin_pct.median()
    for c in CATS:
        s = pr2[pr2.category == c]
        ax.scatter(s.net_revenue, s.gross_margin_pct, s=20 + s.units_sold * 6, color=CAT_COL[c], alpha=0.85,
                   edgecolors=SURFACE, linewidths=1.5, zorder=4)
    ax.set_xscale("log")
    ax.axvline(mx, color=BASE, lw=1)
    ax.axhline(my, color=BASE, lw=1)
    xl = ax.get_xlim()
    yl = (pr2.gross_margin_pct.min() - 0.05, pr2.gross_margin_pct.max() + 0.08)
    ax.set_ylim(*yl)
    ax.grid(axis="x", color=GRID, lw=0.8)
    for txt, xx, yy, ha in [("Niche (high margin, low revenue)", xl[0] * 1.1, yl[1] - 0.01, "left"),
                            ("Stars (high margin, high revenue)", xl[1] / 1.1, yl[1] - 0.01, "right"),
                            ("Review (low margin, low revenue)", 2500, yl[0] + 0.01, "left"),
                            ("Volume drivers (low margin, high revenue)", xl[1] / 1.1, yl[0] + 0.01, "right")]:
        ax.text(xx, yy, txt, ha=ha, va="top" if yy > my else "bottom", fontsize=8, color=INK3, style="italic")
    k_axis(ax, "x", cur="$")
    pct_axis(ax)
    cv.legend(1400, 650, [("Bikes", BLUE)])
    cv.legend(1400, 674, [("Clothing", ORANGE)])
    cv.legend(1400, 698, [("Accessories", AQUA)])
    cv.text(1400, 728, "Bubble size = units", size=8, color=INK2, va="center")
    cv.save(HERE / "pbi_mock_03_product_pareto.png")


# ------------------------------------------------------------------ page 4
def pbi_regional(d, k):
    cv = Canvas("Financial Performance - Regional Performance", "", "Power BI", SRC)
    top_bar(cv, 4)
    rg = d["regions"].sort_values("net_revenue", ascending=False).reset_index(drop=True)
    rg["label"] = np.where(rg.country == rg.region, rg.country, rg.country.str.replace("United States", "US") + " " + rg.region)
    comp_m = rg.gross_profit.sum() / rg.net_revenue.sum()
    grow = int((rg.ytd_yoy_pct > 0).sum())
    cards = [("Net revenue (all periods)", money(rg.net_revenue.sum(), dec=1), f"{len(rg)} sales regions"),
             ("Company gross margin", pct(comp_m), "Reference for the diverging chart"),
             ("Largest region share", pct(rg.revenue_share.max()), f"{rg.label[0]}"),
             ("Regions growing YTD", f"{grow} of {len(rg)}", f"Like-for-like Jan-{d['last_date']:%b} {YEAR} vs {YEAR - 1}")]
    x, w = 24, (1552 - 3 * 12) / 4
    for lab, val, sub in cards:
        cv.kpi(x, 108, w, 92, lab, val, sub)
        x += w + 12
    ax = cv.panel(24, 212, 764, 300, "Southwest US, Australia and Germany are the largest regions",
                  "Net revenue by region (map visual planned in the tool; bars shown here)", pad=(150, 56, 30, 26))
    bars(ax, list(rg.label), list(rg.net_revenue), orient="h", color=BLUE, label_fmt=lambda v: money(v, dec=1),
         max_px=16)
    k_axis(ax, "x", cur="$")
    yo = rg.sort_values("ytd_yoy_pct", ascending=False).reset_index(drop=True)
    ax = cv.panel(800, 212, 776, 300, "Growth is uneven: five regions shrank year-to-date" if grow == 5 else
                  f"Growth is uneven: {len(rg) - grow} regions shrank year-to-date",
                  f"YTD revenue YoY %, like-for-like Jan-{d['last_date']:%b}", pad=(150, 56, 40, 26))
    n = len(yo)
    ax.set_ylim(n - 0.4, -0.6)
    lim = max(abs(yo.ytd_yoy_pct.min()), yo.ytd_yoy_pct.max()) * 1.25
    ax.set_xlim(yo.ytd_yoy_pct.min() * 2.8, lim)
    ax.set_yticks(range(n), yo.label)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.axvline(0, color=BASE, lw=1)
    t = thick_px(ax, 16, "h")
    for i, r in yo.iterrows():
        v = r.ytd_yoy_pct
        rbar(ax, i, 0, v, t, BLUE if v >= 0 else RED, "h")
        ax.text(v + (0.04 if v >= 0 else -0.04), i, f"{'▲' if v >= 0 else '▼'} {signed_pct(v, 0)}", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    pct_axis(ax, "x")
    # table
    cv.panel(24, 524, 900, 346, "Region table", "All-period revenue and GP; YTD columns like-for-like", axes=False)
    rows = [[r.label, money(r.net_revenue, dec=1), pct(r.revenue_share), money(r.gross_profit, dec=1),
             pct(r.gross_margin_pct), money(r.ytd_gross_revenue_cy, dec=1), money(r.ytd_gross_revenue_py, dec=1),
             signed_pct(r.ytd_yoy_pct)] for r in rg.itertuples()]

    def st(ri, ci, v):
        if ci == 7:
            return {"color": GOOD_TXT if not v.startswith("-") else BAD_TXT}
        return None
    cv.table(40, 572, 868, ["Region", "Revenue", "Share", "GP", "Margin", "YTD CY", "YTD PY", "YoY"], rows,
             [1.6, 1, 0.8, 1, 0.8, 1, 1, 0.8], ["left"] + ["right"] * 7, row_h=26, cell_style=st)
    # margin vs company
    mg = rg.assign(pp=(rg.gross_margin_pct - comp_m) * 100).sort_values("pp", ascending=False).reset_index(drop=True)
    ax = cv.panel(936, 524, 640, 346, "UK and Southeast US margins sit far below company",
                  f"Region gross margin vs company ({pct(comp_m)}), pp", pad=(150, 56, 40, 30))
    n = len(mg)
    ax.set_ylim(n - 0.4, -0.6)
    ax.set_xlim(mg.pp.min() * 1.35, mg.pp.max() * 1.6)
    ax.set_yticks(range(n), mg.label)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.axvline(0, color=BASE, lw=1)
    t = thick_px(ax, 16, "h")
    for i, r in mg.iterrows():
        rbar(ax, i, 0, r.pp, t, BLUE if r.pp >= 0 else RED, "h")
        ax.text(r.pp + (0.4 if r.pp >= 0 else -0.4), i, f"{r.pp:+.1f} pp", va="center",
                ha="left" if r.pp >= 0 else "right", fontsize=8)
    cv.save(HERE / "pbi_mock_04_regional.png")


# ------------------------------------------------------------------ page 5
def pbi_forecast(d, k):
    fb = _mod("forecast_baseline", ROOT / "python" / "forecast_baseline.py")
    s = d["series"]
    series = pd.DataFrame({"month_start": pd.to_datetime(s.month_start), "month": s.month, "y": s.actual_net_revenue})
    hold = 6
    train, test = series.iloc[:-hold], series.iloc[-hold:]
    bt_fc = fb.forecast(train, hold)
    rows = []
    for m in ["naive", "ma3_flat", "linear_trend", "trend_seasonal"]:
        err = bt_fc[m].to_numpy() - test.y.to_numpy()
        rows.append((m, np.mean(np.abs(err)), np.mean(np.abs(err) / test.y.to_numpy()) * 100,
                     np.sum(err) / np.sum(test.y.to_numpy()) * 100))
    bt = pd.DataFrame(rows, columns=["method", "mae", "mape", "bias"]).sort_values("mape")
    fc = d["fc"]
    cv = Canvas("Financial Performance - Forecast Detail", "", "Power BI", SRC)
    top_bar(cv, 5)
    cards = [("Forecast full year (linear)", money(k["fy"], dec=1), f"Actual YTD {money(k['rev'], dec=1)} + H2 forecast"),
             ("Trend slope", f"+{money(s.slope_per_month[0], dec=0)}/mo", "OLS on month index, SQL = numpy"),
             ("Best hold-out MAPE", f"{bt.mape.iloc[0]:.1f}%", f"{bt.method.iloc[0].replace('_', ' ')}, last {hold} months"),
             ("Months of actuals", f"{len(s)}", f"{series.month_start.min():%b %Y} - {series.month_start.max():%b %Y}")]
    x, w = 24, (1552 - 3 * 12) / 4
    for lab, val, sub in cards:
        cv.kpi(x, 108, w, 92, lab, val, sub)
        x += w + 12
    ax = cv.panel(24, 212, 1552, 380, "The three baselines diverge in the second half; linear trend is the reference",
                  "Monthly net revenue: actuals and 6-month forecasts by method; band = linear trend +/- 1.96 x "
                  "residual SD (approx.)", pad=(64, 58, 24, 52))
    n = len(s)
    xs = np.arange(n)
    xf = np.arange(n - 1, n + len(fc))
    last = s.actual_net_revenue.iloc[-1]
    ax.fill_between(xf, np.r_[last, fc.trend_lower_95_approx], np.r_[last, fc.trend_upper_95_approx], color=BLUE,
                    alpha=0.10, lw=0)
    line(ax, xs, s.actual_net_revenue, INK)
    meths = [("MA3 flat", "forecast_ma3_flat", NEUTRAL), ("Linear trend (reference)", "forecast_linear_trend", BLUE),
             ("Trend x seasonal", "forecast_trend_seasonal", ORANGE)]
    for lab, col, c in meths:
        line(ax, xf, np.r_[last, fc[col]], c, ls=(0, (4, 3)))
        end_dot(ax, xf[-1], fc[col].iloc[-1], c)
        ax.text(xf[-1] + 0.4, fc[col].iloc[-1], money(fc[col].iloc[-1], dec=1), va="center", fontsize=8)
    dates = list(series.month_start) + list(pd.to_datetime(fc.month_start))
    ax.set_xlim(-0.5, len(dates) + 1.5)
    ax.set_ylim(0, max(fc.trend_upper_95_approx.max(), s.actual_net_revenue.max()) * 1.12)
    month_axis(ax, dates)
    k_axis(ax, cur="$")
    cv.legend(88, 212 + 380 - 16, [("Actual", INK)], kind="line")
    cv.legend(190, 212 + 380 - 16, [(m[0], m[2]) for m in meths], kind="dash")
    cv.legend(700, 212 + 380 - 16, [("Approx. 95% band (linear)", "#dbe9fb")])
    cv.panel(24, 604, 900, 266, f"Back-test on the last {hold} months (train {len(train)} months)",
             "Lower MAPE is better; bias < 0 = under-forecast. Synthetic sample - not real accuracy", axes=False)
    rows_t = [[m.replace("_", " "), f"${a:,.0f}", f"{p:.1f}%", f"{b:+.1f}%"] for m, a, p, b in bt.itertuples(index=False)]
    cv.table(40, 660, 868, ["Method", "MAE", "MAPE", "Bias"], rows_t, [2, 1, 1, 1], ["left", "right", "right", "right"],
             row_h=30, size=9.5, cell_style=lambda ri, ci, v: {"weight": "bold"} if ri == 0 else None)
    ax = cv.panel(936, 604, 640, 266, "Forecast table, H2 " + str(YEAR), "Linear trend with approximate band", axes=False)
    rows_f = [[f"{pd.Timestamp(r.month_start):%b %Y}", money(r.forecast_linear_trend, dec=1),
               money(r.trend_lower_95_approx, dec=1), money(r.trend_upper_95_approx, dec=1),
               money(r.forecast_trend_seasonal, dec=1)] for r in fc.itertuples()]
    cv.table(952, 650, 608, ["Month", "Linear", "Lower 95%", "Upper 95%", "Seasonal"], rows_f, [1, 1, 1, 1, 1],
             ["left"] + ["right"] * 4, row_h=28, size=9)
    cv.save(HERE / "pbi_mock_05_forecast_methods.png")


# ------------------------------------------------------------------ Tableau
def tableau_exec(d, k):
    cv = Canvas("Executive Overview", "Tableau dashboard  |  synthetic sample", "Tableau", SRC)
    cv.box(1352, 70, 224, 800)
    cv.text(1366, 94, "Controls", size=10, weight="bold", va="center")
    for i, (lab, val) in enumerate([("Year", str(YEAR)), ("p.Metric", "Net revenue"), ("Continent", "All"),
                                    ("Category", "All")]):
        y = 124 + i * 58
        cv.text(1366, y, lab, size=8, color=INK2, va="center")
        cv.box(1364, y + 9, 200, 24, fc=PAGE, ec=BORDER, r=12)
        cv.text(1376, y + 21, val, size=8.5, va="center")
    import textwrap
    y = 380
    cv.text(1366, y, "Interactions", size=9, weight="bold", va="center")
    for ln in textwrap.wrap("Click a region bar to filter every sheet (filter action). p.Metric swaps the trend "
                            "and region metric. Opex is an assumption.", 32):
        y += 18
        cv.text(1366, y, ln, size=8, color=INK2, va="center")
    yoy = k["rev"] / k["rev_py"] - 1
    bans = [("Revenue CYTD", money(k["rev"], dec=1)), ("YoY (like-for-like)", signed_pct(yoy)),
            ("Gross profit", money(k["gp"], dec=1)), ("Gross margin", pct(k["gm"])),
            ("Operating profit*", money(k["op"], dec=1))]
    x, w = 24, (1316 - 4 * 10) / 5
    for lab, val in bans:
        cv.box(x, 70, w, 92)
        cv.text(x + w / 2, 104, val, size=20, weight="bold", ha="center", va="center")
        cv.text(x + w / 2, 140, lab, size=8.5, color=INK2, ha="center", va="center")
        x += w + 10
    cv.text(24, 178, "* after assumed opex (fixed monthly + variable %); not from a general ledger", size=7.5,
            color=INK3, va="center")
    s, fc = d["series"], d["fc"]
    ax = cv.panel(24, 192, 1316, 330, "Net revenue trend with linear forecast",
                  "One axis: actual (solid) and forecast (dashed); the design doc's dual-axis line is drawn on a "
                  "single shared scale", pad=(64, 58, 24, 34))
    n = len(s)
    xs = np.arange(n)
    xf = np.arange(n - 1, n + len(fc))
    line(ax, xs, s.actual_net_revenue, BLUE)
    line(ax, xf, np.r_[s.actual_net_revenue.iloc[-1], fc.forecast_linear_trend], BLUE_LIGHT, ls=(0, (4, 3)))
    end_dot(ax, n - 1, s.actual_net_revenue.iloc[-1], BLUE)
    end_dot(ax, xf[-1], fc.forecast_linear_trend.iloc[-1], BLUE_LIGHT)
    dates = list(pd.to_datetime(s.month_start)) + list(pd.to_datetime(fc.month_start))
    ax.set_xlim(-0.5, len(dates) - 0.5)
    ax.set_ylim(0, s.actual_net_revenue.max() * 1.15)
    month_axis(ax, dates)
    k_axis(ax, cur="$")
    y = d["ytd"]
    cy = y[y.year == YEAR]
    bc = cy.groupby("category").net.sum().reindex(CATS)
    ax = cv.panel(24, 534, 520, 336, f"Category revenue, YTD {YEAR}", "Net revenue", pad=(100, 56, 30, 30))
    bars(ax, list(bc.index), list(bc.values), orient="h", colors=[CAT_COL[c] for c in bc.index],
         label_fmt=lambda v: money(v, dec=1), max_px=22)
    k_axis(ax, "x", cur="$")
    cy = cy.assign(label=np.where(cy.country == cy.region, cy.country,
                                  cy.country.str.replace("United States", "US") + " " + cy.region))
    br = cy.groupby("label").net.sum().sort_values(ascending=False)
    ax = cv.panel(556, 534, 784, 336, f"Region revenue, YTD {YEAR} (map planned; bars here)", "Net revenue; click to filter",
                  pad=(120, 56, 30, 30))
    bars(ax, list(br.index), list(br.values), orient="h", color=BLUE, label_fmt=lambda v: money(v, dec=1), max_px=16)
    k_axis(ax, "x", cur="$")
    cv.save(HERE / "tableau_mock_executive_overview.png")


def main():
    global d_global
    d = load()
    d_global = d
    k = kpis(d)
    pbi_exec(d, k)
    pbi_pnl(d, k)
    pbi_product(d, k)
    pbi_regional(d, k)
    pbi_forecast(d, k)
    tableau_exec(d, k)


d_global = None

if __name__ == "__main__":
    main()
