"""Build the stakeholder deliverables from the analysis results.

Run AFTER the three notebooks (they create data/pesapap.db and reports/key_numbers.json):

    python src/build_reports.py

Creates in reports/:  executive_summary.md, visual_report.pdf, slides.pptx, slides.pdf,
                      stakeholder_summary.xlsx, figures/slide_*.png
and in dashboard/:    pesapap_dashboard_data.csv, pesapap_cohort_retention.csv

Every number comes from the database or from reports/key_numbers.json, so nothing is typed in by hand.
Only aggregated figures are published: no user IDs, user keys or phone numbers appear in any output.
"""

import json
import sqlite3
import subprocess
import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, DataBarRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config
import sqlutil

INK, MUTED, GREY, ACCENT, ALERT = config.INK, config.MUTED, config.GREY, config.ACCENT, config.ALERT
SOURCE = "Source: PesaPap synthetic data, Jan to Oct 2026 (cleaned). Fee rates and cost per sign-up are assumptions."
MIN_GROUP = 30          # groups smaller than this are suppressed in published tables

plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#999999", "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "figure.facecolor": "white"})


# ======================================================================== data
def load():
    key = json.loads((config.REPORTS_DIR / "key_numbers.json").read_text())
    con = sqlite3.connect(config.DB_PATH)
    results = sqlutil.run_all(con)
    channels = pd.DataFrame(key["channels"]).set_index("channel")
    counties = pd.DataFrame(key["counties"])
    monthly = pd.DataFrame(key["monthly"])
    return key, results, channels, counties, monthly


def pretty_month(text):
    return pd.to_datetime(text + "-01").strftime("%b %Y")


def pfmt(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def wrap(text, width):
    return textwrap.fill(text, width)


TITLE_WRAP = 50


def title(ax, text, width=None, size=11):
    ax.set_title(wrap(text, width or TITLE_WRAP), loc="left", fontweight="bold", fontsize=size, color=INK, pad=8)


def tidy(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(False)


# ======================================================================== charts (each draws on an axis)
def chart_channel(ax, ch, size=11):
    from matplotlib.patches import Patch
    order = list(ch.index)
    best = order[0]
    x = np.arange(len(order))
    ax.bar(x - 0.2, ch["net_revenue_per_signup_kes"], 0.38, color=[ACCENT if c == best else GREY for c in order])
    ax.bar(x + 0.2, ch["cost_per_signup_kes"], 0.38, color="#E8EAED", edgecolor=GREY)
    for i, c in enumerate(order):
        ax.text(i - 0.2, ch.loc[c, "net_revenue_per_signup_kes"] + 6, f"{ch.loc[c, 'net_revenue_per_signup_kes']:,.0f}", ha="center", fontsize=8.5, color=INK)
        ax.text(i + 0.2, ch.loc[c, "cost_per_signup_kes"] + 6, f"{ch.loc[c, 'cost_per_signup_kes']:,.0f}", ha="center", fontsize=8.5, color=MUTED)
    ax.set_xticks(x, [f"{c}\n{ch.loc[c, 'payback_ratio']:.1f}x" for c in order], fontsize=9)
    ax.set_xlabel("number under each name = payback (revenue / cost)", fontsize=8)
    for label, c in zip(ax.get_xticklabels(), order):
        label.set_color(ALERT if ch.loc[c, "payback_ratio"] < 1 else INK)
    ax.set_ylim(0, max(ch["net_revenue_per_signup_kes"].max(), ch["cost_per_signup_kes"].max()) * 1.34)
    ax.set_ylabel("KES per sign-up")
    ax.legend(handles=[Patch(facecolor=GREY, label="Net revenue earned"), Patch(facecolor="#E8EAED", edgecolor=GREY, label="Cost to acquire")],
              frameon=False, fontsize=8, loc="upper right")
    tidy(ax)
    worst = ch["net_revenue_per_signup_kes"].idxmin()
    agent_loss = ch["payback_ratio"].idxmin()
    title(ax, f"{best} sign-ups earn {ch.loc[best, 'net_revenue_per_signup_kes'] / ch.loc[worst, 'net_revenue_per_signup_kes']:.1f}x what {worst} sign-ups earn, and {agent_loss} has not paid back", None, size)


def chart_retention(ax, ch, size=11):
    data = ch["day90_retention_pct"].sort_values()
    best, worst = data.index[-1], data.index[0]
    bars = ax.barh(data.index, data.values, color=[ACCENT if c == best else (ALERT if c == worst else GREY) for c in data.index], height=0.6)
    ax.bar_label(bars, labels=[f"{v:.0f}%" for v in data.values], padding=4, fontsize=9.5, color=INK)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Paying 61 to 90 days after sign-up (% of sign-ups)")
    tidy(ax)
    title(ax, f"Only {data[worst]:.0f}% of {worst} users are still paying at day 90, against {data[best]:.0f}% of {best} users", None, size)


def chart_county(ax, counties, size=11):
    data = counties.sort_values("churn_rate_pct")
    worst = data["county"].iloc[-1]
    bars = ax.barh(data["county"], data["churn_rate_pct"], color=[ALERT if c == worst else GREY for c in data["county"]], height=0.6)
    ax.bar_label(bars, labels=[f"{v:.0f}%" for v in data["churn_rate_pct"]], padding=4, fontsize=9, color=INK)
    ax.set_xlim(0, data["churn_rate_pct"].max() * 1.2)
    ax.set_xlabel("Activated users with no payment in the last 30 days (%)")
    tidy(ax)
    title(ax, f"{worst} loses the most users: {data['churn_rate_pct'].iloc[-1]:.0f}% have gone quiet, against {data['churn_rate_pct'].iloc[0]:.0f}% in {data['county'].iloc[0]}", None, size)


def chart_mau(ax, monthly, totals, size=11):
    full = monthly[monthly["coverage"] == "Full month"].reset_index(drop=True)
    labels = [pretty_month(m)[:3] for m in full["month"]]
    ax.plot(range(len(full)), full["active_users"], color=ACCENT, linewidth=2.5, marker="o", markersize=5)
    peak_i = int(full["active_users"].idxmax())
    ax.annotate(f"{full['active_users'].max():,.0f}", (peak_i, full["active_users"].max()), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=9.5, fontweight="bold", color=INK)
    ax.annotate(f"{full['active_users'].iloc[-1]:,.0f}", (len(full) - 1, full["active_users"].iloc[-1]), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=9.5, fontweight="bold", color=ALERT)
    ax.axvline(5.5, color=GREY, linestyle=":", linewidth=1.2)
    ax.text(5.55, full["active_users"].max() * 0.12, "no new sign-ups\nafter June", fontsize=8, color=MUTED)
    ax.set_xticks(range(len(full)), labels)
    ax.set_ylim(0, full["active_users"].max() * 1.18)
    ax.set_ylabel("Monthly active users")
    tidy(ax)
    title(ax, f"Active users peaked in {pretty_month(totals['peak_month'])} at {totals['peak_mau']:,} and are now {totals['mau_drop_pct']:.0f}% lower", None, size)


def chart_cohort(ax, q8, size=11):
    table = q8.pivot(index="cohort_month", columns="month_offset", values="retention_pct")
    status = q8.pivot(index="cohort_month", columns="month_offset", values="cell_status")
    ax.set_xlim(-0.5, table.shape[1] - 0.5)
    ax.set_ylim(table.shape[0] - 0.5, -0.5)
    cmap = plt.get_cmap("Reds")
    for i, cohort in enumerate(table.index):
        for j, offset in enumerate(table.columns):
            st = status.loc[cohort, offset]
            value = table.loc[cohort, offset]
            if st == "Not observed":
                continue
            if str(st).startswith("Incomplete"):
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor="#E5E7EB", edgecolor="white", linewidth=1.5))
                ax.text(j, i, f"{value:.0f}*", ha="center", va="center", fontsize=8.5, color=MUTED)
            else:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor=cmap(value / 100 * 0.95 + 0.05), edgecolor="white", linewidth=1.5))
                ax.text(j, i, f"{value:.0f}", ha="center", va="center", fontsize=8.5, color="white" if value > 55 else INK)
    ax.set_xticks(range(table.shape[1]), [str(c) for c in table.columns])
    ax.set_yticks(range(table.shape[0]), [pretty_month(c) for c in table.index])
    ax.set_xlabel("Months since signup month (grey * = incomplete month)")
    ax.set_ylabel("Signup cohort")
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    complete_m1 = q8[(q8["month_offset"] == 1) & (q8["cell_status"] == "Complete")]["retention_pct"]
    jan = q8[q8["cohort_month"] == q8["cohort_month"].min()].set_index("month_offset")["retention_pct"]
    title(ax, f"About {complete_m1.mean():.0f}% of users pay in their second month, but only {jan[8]:.0f}% of the January cohort are still paying after eight months", 56, size)


def chart_quality(ax, dq, size=11):
    labels = ["Raw payments received", "after removing duplicates", "after quarantining unusable rows"]
    values = [dq["raw_transactions"], dq["raw_transactions"] - dq["duplicates_removed"], dq["clean_transactions"]]
    bars = ax.barh(labels[::-1], values[::-1], color=[ACCENT, GREY, GREY], height=0.55)
    ax.bar_label(bars, labels=[f"{v:,}" for v in values[::-1]], padding=5, fontsize=10, color=INK)
    ax.set_xlim(0, dq["raw_transactions"] * 1.2)
    ax.set_xlabel("Payment records")
    tidy(ax)
    kept = dq["clean_transactions"] / dq["raw_transactions"] * 100
    title(ax, f"{kept:.0f}% of payment records were usable; the other {100 - kept:.0f}% were duplicates or impossible", None, size)


def source(ax_or_fig, text=SOURCE, y=-0.2, x=0.0, size=7.5):
    if hasattr(ax_or_fig, "transAxes"):
        ax_or_fig.text(x, y, text, transform=ax_or_fig.transAxes, fontsize=size, color=MUTED, va="top")
    else:
        ax_or_fig.text(x, y, text, fontsize=size, color=MUTED)


def save_single(draw, name, size=(7.2, 4.2), **kwargs):
    fig, ax = plt.subplots(figsize=size)
    draw(ax, **kwargs)
    fig.text(0.0, -0.04, SOURCE, fontsize=7.5, color=MUTED)
    fig.savefig(config.FIGURES_DIR / name, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return config.FIGURES_DIR / name


# ======================================================================== visual report (PDF)
def build_visual_report(key, results, ch, counties, monthly):
    t = key["totals"]
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(0.06, 0.965, "PesaPap growth: where users pay, stay and leave", fontsize=19, fontweight="bold", color=INK, va="top")
    fig.text(0.06, 0.935, f"Visual report for the Head of Growth  |  data to {pretty_month(key['as_of_date'][:7])} (synthetic)", fontsize=10.5, color=MUTED, va="top")

    kpis = [(f"KES {t['net_revenue_kes'] / 1e6:.2f}M", "net revenue to date"),
            (f"{t['activated'] / t['sign_ups']:.0%}", "of sign-ups ever paid"),
            (f"{t['day90_retention_pct']:.0f}%", "still paying at day 90"),
            (f"{t['churn_rate_pct']:.0f}%", "of paying users gone quiet")]
    for i, (big, small) in enumerate(kpis):
        x = 0.06 + i * 0.235
        fig.text(x, 0.895, big, fontsize=17, fontweight="bold", color=ACCENT, va="top")
        fig.text(x, 0.872, small, fontsize=8.5, color=MUTED, va="top")

    gs = fig.add_gridspec(2, 2, left=0.14, right=0.94, top=0.775, bottom=0.375, hspace=0.78, wspace=0.50)
    ax1, ax2, ax3, ax4 = (fig.add_subplot(gs[i, j]) for i in range(2) for j in range(2))
    global TITLE_WRAP
    TITLE_WRAP = 38
    chart_channel(ax1, ch, 9)
    chart_retention(ax2, ch, 9)
    chart_county(ax3, counties, 9)
    chart_mau(ax4, monthly, t, 9)
    TITLE_WRAP = 50
    fig.text(0.06, 0.293, "Source: PesaPap synthetic data, Jan to Oct 2026 (cleaned). Fee rates and cost per sign-up are assumptions.", fontsize=7, color=MUTED)

    # recommendations box
    s = key["scenarios"]
    box = fig.add_axes([0.05, 0.075, 0.9, 0.2])
    box.axis("off")
    box.add_patch(plt.Rectangle((0, 0), 1, 1, transform=box.transAxes, color="#EEF3FA", zorder=0))
    box.text(0.025, 0.94, "What we recommend", fontsize=13, fontweight="bold", color=INK, va="top", transform=box.transAxes)
    recs = [
        ("1. Move acquisition spend from Agent to Referral.", f"Every 1,000 sign-ups moved adds about KES {s['profit_gain_per_1000_agent_to_referral']:,.0f} of profit."),
        ("2. Fix early retention for Social users and Mombasa.", f"A 10-point gain for Social is worth about KES {s['social_gain_kes']:,.0f}; Mombasa at the other counties' level, about KES {s['mombasa_gain_kes']:,.0f}."),
        ("3. Win back the \"Loyal, cooling\" users.", f"{s['cooling_users']:,} users hold KES {s['cooling_revenue_kes']:,.0f} of net revenue; each 10% reactivated protects about KES {s['cooling_per_10pct_kes']:,.0f}."),
    ]
    y = 0.75
    for head, body in recs:
        box.text(0.025, y, head, fontsize=10, fontweight="bold", color=ACCENT, va="top", transform=box.transAxes)
        box.text(0.025, y - 0.105, wrap(body, 118), fontsize=9, color=INK, va="top", transform=box.transAxes)
        y -= 0.245
    fig.text(0.06, 0.012, wrap("Synthetic data: the method matters, not the exact numbers. Scenarios assume today's patterns continue. "
                               "Fee rates and cost per sign-up are assumptions. All figures are aggregated: no individual users can be identified.", 150),
             fontsize=7, color=MUTED, style="italic", va="bottom")
    with PdfPages(config.REPORTS_DIR / "visual_report.pdf") as pdf:
        pdf.savefig(fig)
    fig.savefig(config.FIGURES_DIR / "visual_report_preview.png", dpi=110)
    plt.close(fig)


# ======================================================================== executive summary (Markdown)
def build_exec_summary(key, ch, counties):
    t, s, tests, dq = key["totals"], key["scenarios"], key["tests"], key["data_quality"]
    rfm = {r["segment"]: r for r in key["rfm"]}
    conc = key["concentration"]
    best, worst = ch.index[0], ch["net_revenue_per_signup_kes"].idxmin()
    mombasa = tests["mombasa_vs_rest"]
    pair = {p["comparison"]: p for p in tests["pairwise"]}["Referral vs Social"]
    text = f"""# PesaPap growth analytics: executive summary

**Prepared for:** the Head of Growth, PesaPap  |  **Data to:** 24 October 2026 (extract date; synthetic data)  |  **Track B: Fintech and Mobile Money**

## Big Idea

**PesaPap is paying to acquire the wrong mix of users and then losing them too early.** {best} sign-ups earn about {ch.loc[best, 'net_revenue_per_signup_kes'] / ch.loc[worst, 'net_revenue_per_signup_kes']:.1f} times what {worst} sign-ups earn and stay far longer, while the Agent channel costs more than it returns. Moving money toward the channels that keep their users, and fixing early retention where users leak away, would raise profit without raising total acquisition spend.

## Key findings

1. **Acquisition pays for itself overall, but not everywhere.** PesaPap earned KES {t['net_revenue_kes'] / 1e6:.2f}M in net revenue from KES {t['gpv_kes'] / 1e6:,.0f}M of payments, {t['payback_ratio']:.1f} times what it spent acquiring users. By channel the payback ranges from **{ch['payback_ratio'].max():.1f}x ({ch['payback_ratio'].idxmax()}) to {ch['payback_ratio'].min():.2f}x ({ch['payback_ratio'].idxmin()})**: Agent has lost about KES {abs(s['agent_loss_total']):,.0f} on {int(ch.loc['Agent', 'signups']):,} sign-ups.
2. **Retention differs enormously by channel.** {ch.loc[best, 'day90_retention_pct']:.0f}% of {best} users are still paying 61 to 90 days after signing up against {ch.loc[worst, 'day90_retention_pct']:.0f}% of {worst} users, a gap of {pair['difference (pp)']:.0f} percentage points (95% CI {pair['95% CI low']:.0f} to {pair['95% CI high']:.0f}). The channel effect on retention is large and statistically clear (chi-square p < 0.001, Cramer's V = {tests['channel_retention']['cramers_v']:.2f}).
3. **Churn is concentrated in Social and in Mombasa.** Overall {t['churn_rate_pct']:.0f}% of paying users have gone quiet for 30+ days. Mombasa's churn is {mombasa['mombasa_pct']:.0f}% against {mombasa['rest_pct']:.0f}% in the other counties (difference {mombasa['diff_pp']:.1f} points, 95% CI {mombasa['ci_low']:.1f} to {mombasa['ci_high']:.1f}), and the gap holds within every channel.
4. **Revenue depends on a core of loyal users.** "Champions" are {rfm['Champions']['pct_of_users']:.0f}% of users and earn {rfm['Champions']['pct_of_net_revenue']:.0f}% of net revenue; the top 10% of users earn {conc[0]['pct_of_net_revenue']:.0f}%. {rfm['Never transacted']['pct_of_users']:.0f}% of sign-ups never paid at all.
5. **Activity has fallen since {pretty_month(t['peak_month'])}.** Monthly active users went from a peak of {t['peak_mau']:,} to {t['latest_mau']:,} in {pretty_month(t['latest_full_month'])} ({t['mau_drop_pct']:.0f}% lower). There are no sign-ups after June in the data, so this shows how fast existing users leave, not a drop in acquisition performance.

## Recommendations

| # | Recommendation | Quantified impact | How to test it |
|---|---|---|---|
| 1 | **Shift acquisition spend from Agent to Referral** (in stages) | About **KES {s['profit_gain_per_1000_agent_to_referral']:,.0f}** more profit for every 1,000 sign-ups moved | Raise the referral reward for one month in two counties and compare payback with a control |
| 2 | **Fix the first months for Social users and for Mombasa** | A 10-point gain in Social day-90 retention is worth about **KES {s['social_gain_kes']:,.0f}**; bringing Mombasa to the other counties' churn level about **KES {s['mombasa_gain_kes']:,.0f}** | Randomly offer an onboarding nudge sequence to half of new Social users and compare day-90 retention |
| 3 | **Win back the {s['cooling_users']:,} "Loyal, cooling" users before they become "At risk"** | They hold KES {s['cooling_revenue_kes']:,.0f} of net revenue; each 10% reactivated protects about **KES {s['cooling_per_10pct_kes']:,.0f}** | Send an offer to half of them and compare reactivation after 30 days |

## Business impact

- **Recommendation 1 is the one with a clear profit figure:** about **KES {s['profit_gain_per_1000_agent_to_referral']:,.0f}** of extra profit (net revenue minus acquisition cost) for every 1,000 sign-ups moved from Agent to Referral, and it needs no extra budget because Referral also costs less per sign-up (KES {ch.loc['Referral', 'cost_per_signup_kes']:,.0f} against KES {ch.loc['Agent', 'cost_per_signup_kes']:,.0f}).
- **Recommendations 2 and 3 protect revenue from users already acquired.** Together they put about **KES {s['social_gain_kes'] + s['mombasa_gain_kes'] + 2 * s['cooling_per_10pct_kes']:,.0f}** of net revenue at stake in a first round (a 10-point Social retention gain, Mombasa at the other counties' churn level, and 20% of cooling users won back). These are revenue, not profit, and they overlap (Mombasa has many Social users), so they should be read as the size of each opportunity and not added to recommendation 1.
- **Scale:** all figures are for this sample of {t['sign_ups']:,} sign-ups, so they are best read as the size of the prize per 1,000 users, not a forecast.

## Limitations

- **Synthetic data.** The data was generated with behaviour that differs by channel and county, so the analysis demonstrates the method; the findings must be re-checked on real PesaPap data before money moves.
- **Assumptions.** Fee percentages by product and cost per sign-up by channel are assumptions. They change the money figures (for example Agent's loss) but not the retention and churn findings.
- **Association, not causation.** Users were not randomly assigned to channels or counties, so differences may reflect who each channel attracts. Each recommendation therefore comes with a controlled test.
- **Cleaning.** {dq['quarantined']:,} payment records ({dq['quarantined'] / dq['raw_transactions']:.1%}) were quarantined and {dq['duplicates_removed']:,} duplicates removed; reported values are conservative.
- **Definitions.** "Churn" means no successful payment in 30 days, which can overstate churn for users who pay monthly. {dq['shared_phone_accounts']:,} accounts share a phone number and are counted as separate users.

*Privacy: phone numbers were replaced by a keyed hash before analysis, and all published outputs are aggregated; see `data/README.md`.*
"""
    (config.REPORTS_DIR / "executive_summary.md").write_text(text)
    return text


# ======================================================================== Excel (filterable summary)
def suppress_small(frame, count_col, metric_cols):
    """Hide metrics for groups smaller than MIN_GROUP (none here, but the rule protects future data)."""
    frame = frame.copy()
    small = frame[count_col] < MIN_GROUP
    frame.loc[small, metric_cols] = np.nan
    return frame, int(small.sum())


def add_table(wb, name, frame, formats=None, widths=None, bars=None, red_below=None, note=None):
    ws = wb.create_sheet(name)
    start = 3 if note else 1
    if note:
        ws["A1"] = note
        ws["A1"].font = Font(italic=True, color="555555")
    for c, col in enumerate(frame.columns, start=1):
        ws.cell(row=start, column=c, value=col)
    for r, row in enumerate(frame.itertuples(index=False), start=start + 1):
        for c, value in enumerate(row, start=1):
            if isinstance(value, (np.integer,)):
                value = int(value)
            elif isinstance(value, (np.floating,)):
                value = None if np.isnan(value) else float(value)
            ws.cell(row=r, column=c, value=value)
    last_col, last_row = get_column_letter(len(frame.columns)), start + len(frame)
    table = Table(displayName=name.replace(" ", "_").replace("x", "x"), ref=f"A{start}:{last_col}{last_row}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(table)
    for col_letter, fmt in (formats or {}).items():
        for r in range(start + 1, last_row + 1):
            ws[f"{col_letter}{r}"].number_format = fmt
    for c, col in enumerate(frame.columns, start=1):
        ws.column_dimensions[get_column_letter(c)].width = (widths or {}).get(get_column_letter(c), max(12, min(34, len(str(col)) + 4)))
    for col_letter in (bars or []):
        ws.conditional_formatting.add(f"{col_letter}{start + 1}:{col_letter}{last_row}", DataBarRule(start_type="min", end_type="max", color="9DC3E6"))
    for col_letter in (red_below or []):
        ws.conditional_formatting.add(f"{col_letter}{start + 1}:{col_letter}{last_row}",
                                      CellIsRule(operator="lessThan", formula=["1"], font=Font(color="C00000", bold=True)))
    ws.freeze_panes = ws.cell(row=start + 1, column=1)
    return ws


def build_excel(key, results, ch, counties):
    wb = Workbook()
    ws = wb.active
    ws.title = "About"
    lines = [
        ("PesaPap growth analytics: stakeholder summary", True),
        (f"Data to {key['as_of_date']} (24 October 2026 extract). SYNTHETIC data: the method matters more than the exact figures.", False),
        ("", False),
        ("How to use: every sheet is an Excel table. Use the arrows in the header row to filter and sort.", False),
        ("Privacy: aggregated figures only. No user IDs, phone numbers or other personal data appear in this file.", False),
        (f"Small groups: any group with fewer than {MIN_GROUP} users would be blanked out; none are affected here.", False),
        ("", False),
        ("Key definitions", True),
    ]
    for r, (text, bold) in enumerate(lines, start=1):
        ws.cell(row=r, column=1, value=text).font = Font(bold=bold, size=14 if r == 1 else 11)
    defs = [("Net revenue", "Payment amount x the product's fee % (fee rates are assumptions)."),
            ("Payback ratio", "Net revenue per sign-up / cost per sign-up (cost is an assumption). Below 1 means the channel has not paid for itself."),
            ("Activated user", "A user with at least one successful payment."),
            ("Day-90 retention", "Share of sign-ups with a successful payment 61 to 90 days after signing up."),
            ("Churn rate", "Share of activated users with no successful payment in the 30 days before the as-of date."),
            ("RFM segment", "Users grouped by how recently (R), how often (F) and how much (M) they pay.")]
    for i, (term, meaning) in enumerate(defs, start=len(lines) + 1):
        ws.cell(row=i, column=1, value=f"{term}: {meaning}")
    ws.column_dimensions["A"].width = 130

    c = ch.reset_index()
    c = c[["channel", "signups", "activation_rate_pct", "day90_retention_pct", "net_revenue_per_signup_kes", "cost_per_signup_kes", "profit_per_signup_kes", "payback_ratio"]]
    c.columns = ["Channel", "Sign-ups", "Activation rate (%)", "Day-90 retention (%)", "Net revenue per sign-up (KES)", "Cost per sign-up (KES)", "Profit per sign-up (KES)", "Payback ratio"]
    c, _ = suppress_small(c, "Sign-ups", list(c.columns[2:]))
    add_table(wb, "Channels", c, {"C": "0.0", "D": "0.0", "E": "#,##0", "F": "#,##0", "G": "#,##0;[Red]-#,##0", "H": "0.00"}, red_below=["H"], bars=["D"])

    k = counties.copy()
    k = k[["county", "signups", "activated_users", "activation_rate_pct", "net_revenue_per_signup_kes", "churn_rate_pct"]]
    k.columns = ["County", "Sign-ups", "Activated users", "Activation rate (%)", "Net revenue per sign-up (KES)", "Churn rate (%)"]
    k, _ = suppress_small(k, "Sign-ups", list(k.columns[3:]))
    add_table(wb, "Counties", k, {"D": "0.0", "E": "#,##0", "F": "0.0"}, bars=["F"],
              note="Counties with at least 500 sign-ups (the 'Unknown' county group is excluded).")

    q7 = results["q7"][["county", "channel", "activated_users", "churned_users", "churn_rate_pct", "share_of_all_churn_pct"]].copy()
    q7.columns = ["County", "Channel", "Activated users", "Churned users", "Churn rate (%)", "Share of all churn (%)"]
    q7, _ = suppress_small(q7, "Activated users", ["Churned users", "Churn rate (%)", "Share of all churn (%)"])
    add_table(wb, "County x Channel churn", q7, {"E": "0.0", "F": "0.0"}, bars=["E"],
              note="Groups with at least 60 activated users. Filter by county or channel.")

    seg = pd.DataFrame(key["rfm"])[["segment", "users", "pct_of_users", "avg_recency_days", "avg_transactions", "net_revenue_kes", "pct_of_net_revenue"]]
    seg.columns = ["Segment", "Users", "% of users", "Avg days since last payment", "Avg payments", "Net revenue (KES)", "% of net revenue"]
    seg, _ = suppress_small(seg, "Users", list(seg.columns[2:]))
    add_table(wb, "Segments", seg, {"C": "0.0", "D": "0", "E": "0.0", "F": "#,##0", "G": "0.0"}, bars=["G"])

    prod = pd.DataFrame(key["products"])[["product", "category", "fee_pct", "transactions", "gpv_kes", "pct_of_gpv", "net_revenue_kes", "pct_of_net_revenue", "avg_txn_value_kes"]]
    prod.columns = ["Product", "Category", "Fee % (assumed)", "Successful payments", "Payment value (KES)", "% of payment value", "Net revenue (KES)", "% of net revenue", "Average payment (KES)"]
    add_table(wb, "Products", prod, {"E": "#,##0", "F": "0.0", "G": "#,##0", "H": "0.0", "I": "#,##0"})

    mon = pd.DataFrame(key["monthly"])[["month", "coverage", "active_users", "transactions", "gpv_kes", "net_revenue_kes", "revenue_per_day_kes", "mom_growth_pct", "trend"]]
    mon.columns = ["Month", "Coverage", "Active users", "Successful payments", "Payment value (KES)", "Net revenue (KES)", "Net revenue per day (KES)", "Growth vs previous month (%)", "Trend"]
    add_table(wb, "Monthly trend", mon, {"E": "#,##0", "F": "#,##0", "G": "#,##0", "H": "0.0"},
              note="The last month is partial (the data stops on the as-of date), so growth uses revenue per day.")
    wb.save(config.REPORTS_DIR / "stakeholder_summary.xlsx")


# ======================================================================== slides
def build_slides(key, results, ch, counties, monthly, fig_paths):
    t, s, tests, dq = key["totals"], key["scenarios"], key["tests"], key["data_quality"]
    rfm = {r["segment"]: r for r in key["rfm"]}
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    NAVY, TEXT, GREYTXT = RGBColor(0x1F, 0x5F, 0xA8), RGBColor(0x22, 0x22, 0x22), RGBColor(0x6B, 0x72, 0x80)

    def add_text(slide, left, top, width, height, text, size=18, bold=False, color=TEXT, bullets=False):
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = box.text_frame
        tf.word_wrap = True
        items = text if isinstance(text, list) else [text]
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = ("• " + item) if bullets else item
            p.font.size, p.font.bold, p.font.color.rgb = Pt(size), bold, color
            p.space_after = Pt(10)
        return box

    def slide(title_text, notes, number):
        sl = prs.slides.add_slide(blank)
        add_text(sl, 0.6, 0.35, 12.1, 1.2, title_text, size=28, bold=True)
        add_text(sl, 12.2, 7.0, 0.9, 0.4, str(number), size=11, color=GREYTXT)
        sl.notes_slide.notes_text_frame.text = notes
        return sl

    def picture(sl, path, left, top, width):
        sl.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))

    def footer(sl, text=SOURCE):
        add_text(sl, 0.6, 7.0, 11.5, 0.4, text, size=10, color=GREYTXT)

    # 1 title
    sl = prs.slides.add_slide(blank)
    add_text(sl, 0.9, 2.2, 11.5, 1.6, "Where PesaPap users pay, stay and leave", size=44, bold=True, color=NAVY)
    add_text(sl, 0.9, 3.9, 11.5, 1, "Growth analytics for the Head of Growth | Capstone, Track B: Fintech and Mobile Money", size=22, color=GREYTXT)
    add_text(sl, 0.9, 5.3, 11.5, 1, "Jackline Nyambura Macharia", size=20)
    sl.notes_slide.notes_text_frame.text = "Introduce yourself and the one-sentence answer: PesaPap is paying to acquire the wrong mix of users and losing them too early. 20 seconds."

    # 2 problem
    sl = slide("The question: where should PesaPap put its next shilling of growth effort?", "Stakeholder: Head of Growth. Decision: acquisition budget and retention effort. Four questions. 35 seconds.", 2)
    add_text(sl, 0.6, 1.7, 12, 5, [
        "Decision: which acquisition channels to fund, and where to fix retention",
        "Q1  Which channels bring users who are worth what they cost?",
        "Q2  Where is churn concentrated (county, channel)?",
        "Q3  How loyal are users over time, and is activity growing?",
        "Q4  Which users matter most, and who is slipping away?",
        "Success: a clear channel ranking, tested differences, and recommendations with a quantified impact"], size=20, bullets=True)

    # 3 data and ethics
    sl = slide(f"The data: {t['sign_ups']:,} users, {dq['raw_transactions']:,} payment records, four related tables, all synthetic", "Say clearly that the data is synthetic and that phone numbers are pseudonymised before any analysis. 35 seconds.", 3)
    add_text(sl, 0.6, 1.7, 12, 5, [
        "Tables: users, transactions, products (fee %), channels (cost per sign-up); Jan to Oct 2026",
        "Fee percentages and cost per sign-up are assumptions, stated in the repository",
        "Personal data: phone numbers replaced by a keyed hash (HMAC-SHA256) and dropped before analysis",
        "Published outputs are aggregated only: no user IDs, phone numbers or small groups",
        "Synthetic data: the method is demonstrated, and findings need re-checking on real data"], size=20, bullets=True)

    # 4 data quality
    sl = slide(f"Data quality: {dq['clean_transactions'] / dq['raw_transactions']:.0%} of payment records were usable", "Six-dimension audit found problems in every dimension. Duplicates removed, impossible rows quarantined with a reason, nothing silently deleted. 40 seconds.", 4)
    picture(sl, fig_paths["quality"], 0.6, 1.5, 7.4)
    add_text(sl, 8.3, 1.7, 4.6, 5, [
        "Audit: completeness, uniqueness, consistency, validity, accuracy, timeliness",
        f"{dq['duplicates_removed']:,} duplicates removed",
        f"{dq['quarantined']:,} impossible rows quarantined (before signup, future dates, no amount, broken links)",
        "Reusable cleaning function with a log"], size=16, bullets=True)
    footer(sl)

    # 5 scorecard
    sl = slide("The scorecard: profitable overall, but with a leak", "Walk through the four tiles. Overall acquisition pays back, but half of paying users have gone quiet. 35 seconds.", 5)
    tiles = [(f"KES {t['net_revenue_kes'] / 1e6:.2f}M", "net revenue to date"), (f"{t['payback_ratio']:.1f}x", "earned back on acquisition spend"),
             (f"{t['day90_retention_pct']:.0f}%", "of sign-ups still paying at day 90"), (f"{t['churn_rate_pct']:.0f}%", "of paying users gone quiet 30+ days"),
             (f"{t['activated'] / t['sign_ups']:.0%}", "of sign-ups ever paid"), (f"{t['mau_drop_pct']:.0f}%", f"fewer active users than the {pretty_month(t['peak_month'])} peak")]
    for i, (big, small) in enumerate(tiles):
        left, top = 0.7 + (i % 3) * 4.1, 1.9 + (i // 3) * 2.4
        add_text(sl, left, top, 3.8, 1.2, big, size=44, bold=True, color=NAVY)
        add_text(sl, left, top + 1.1, 3.8, 1, small, size=16, color=GREYTXT)
    footer(sl, "Definitions for every KPI are in notebooks/03_analysis.ipynb. Activity decline reflects no sign-ups after June.")

    # 6 channels
    best, worst = ch.index[0], ch["net_revenue_per_signup_kes"].idxmin()
    sl = slide(f"{best} users earn {ch.loc[best, 'net_revenue_per_signup_kes'] / ch.loc[worst, 'net_revenue_per_signup_kes']:.1f} times what {worst} users earn; Agent has not paid back", "Channel economics. Referral best, Agent loses money because of its cost, Social is cheap but users leave. 55 seconds.", 6)
    picture(sl, fig_paths["channel"], 0.5, 1.5, 7.6)
    add_text(sl, 8.4, 1.8, 4.5, 5, [
        f"Referral: KES {ch.loc['Referral', 'profit_per_signup_kes']:,.0f} profit per sign-up",
        f"Agent: loses KES {abs(ch.loc['Agent', 'profit_per_signup_kes']):,.0f} per sign-up ({ch.loc['Agent', 'payback_ratio']:.2f}x)",
        f"Revenue per sign-up differs by channel (Kruskal-Wallis, {pfmt(tests['channel_revenue_kruskal']['p'])})"], size=17, bullets=True)
    footer(sl)

    # 7 retention
    sl = slide(f"Referral users stay: {ch.loc[best, 'day90_retention_pct']:.0f}% still pay at day 90, against {ch.loc[worst, 'day90_retention_pct']:.0f}% of Social users", "Tested with a chi-square test, large effect. Cohort table: users decay steadily, incomplete cells are flagged and not read as churn. 55 seconds.", 7)
    picture(sl, fig_paths["retention"], 0.5, 1.5, 6.2)
    picture(sl, fig_paths["cohort"], 6.8, 1.5, 6.2)
    add_text(sl, 0.6, 6.0, 12.2, 1, f"Chi-square {pfmt(tests['channel_retention']['p'])}, Cramer's V = {tests['channel_retention']['cramers_v']:.2f} (large). Differences show that channels differ, not why.", size=16, color=GREYTXT)
    footer(sl)

    # 8 churn
    mb = tests["mombasa_vs_rest"]
    q7 = results["q7"].groupby("channel")[["activated_users", "churned_users"]].sum()
    social_active_share = q7.loc["Social", "activated_users"] / q7["activated_users"].sum() * 100
    social_churn_share = q7.loc["Social", "churned_users"] / q7["churned_users"].sum() * 100
    sl = slide(f"Churn is highest in Mombasa ({mb['mombasa_pct']:.0f}% against {mb['rest_pct']:.0f}%), and Social users leave everywhere", "Omnibus test across counties first, then Mombasa vs the rest, and the gap holds within every channel. 45 seconds.", 8)
    picture(sl, fig_paths["county"], 0.5, 1.5, 7.2)
    add_text(sl, 8.0, 1.8, 4.9, 5, [
        f"Gap: {mb['diff_pp']:.1f} points (95% CI {mb['ci_low']:.1f} to {mb['ci_high']:.1f})",
        "The gap is positive within every acquisition channel",
        f"Social users make up {social_active_share:.0f}% of activated users but {social_churn_share:.0f}% of churn",
        "Cause is not in the data: needs follow-up in Mombasa"], size=17, bullets=True)
    footer(sl)

    # 9 recommendations
    sl = slide("Three recommendations, each with a quantified impact and a test", "Money figures are scenarios that assume today's patterns hold. Each comes with a controlled test. 60 seconds.", 9)
    recs = [(f"1  Shift acquisition from Agent to Referral", f"About KES {s['profit_gain_per_1000_agent_to_referral']:,.0f} more profit per 1,000 sign-ups moved"),
            (f"2  Fix early retention for Social users and Mombasa", f"Social +10 points ≈ KES {s['social_gain_kes']:,.0f}; Mombasa to national level ≈ KES {s['mombasa_gain_kes']:,.0f}"),
            (f"3  Win back {s['cooling_users']:,} 'Loyal, cooling' users", f"Each 10% reactivated protects ≈ KES {s['cooling_per_10pct_kes']:,.0f}")]
    for i, (head, body) in enumerate(recs):
        add_text(sl, 0.8, 1.8 + i * 1.65, 11.8, 0.7, head, size=24, bold=True, color=NAVY)
        add_text(sl, 0.8, 2.45 + i * 1.65, 11.8, 0.7, body, size=19)
    footer(sl, "Scenario assumptions are listed in notebooks/03_analysis.ipynb, section 8.")

    # 10 limitations
    sl = slide("Limitations and next steps", "Be honest about limitations; invite questions. 25 seconds.", 10)
    add_text(sl, 0.6, 1.7, 12, 5, [
        "Synthetic data: re-run the pipeline on real PesaPap data before moving money",
        "Fee rates and cost per sign-up are assumptions; they change money figures, not retention findings",
        "Association, not causation: validate each recommendation with a controlled test",
        "No sign-ups after June: the activity decline shows leakage, not weaker acquisition",
        "Next: run the referral and onboarding tests, then rebuild the dashboard monthly",
        "Questions?"], size=20, bullets=True)
    assert len(prs.slides) <= 10, "the brief allows at most ten slides"
    prs.save(config.REPORTS_DIR / "slides.pptx")
    # Convert to PDF with LibreOffice
    try:
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(config.REPORTS_DIR), str(config.REPORTS_DIR / "slides.pptx")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    except (FileNotFoundError, subprocess.SubprocessError):
        print("LibreOffice (soffice) not found: slides.pptx was created but slides.pdf was not. Open the .pptx and export to PDF.")


# ======================================================================== dashboard data
def build_dashboard_data(results):
    out = config.ROOT / "dashboard"
    out.mkdir(exist_ok=True)
    d1 = results["d1"]
    assert (d1.groupby(["month", "county", "channel"]).size() == 1).all()
    d1.to_csv(out / "pesapap_dashboard_data.csv", index=False)
    q8 = results["q8"]
    q8[["cohort_month", "cohort_size", "month_offset", "retained_users", "retention_pct", "cell_status"]].to_csv(out / "pesapap_cohort_retention.csv", index=False)


# ======================================================================== main
def main():
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    key, results, ch, counties, monthly = load()
    paths = {
        "channel": save_single(chart_channel, "slide_channel.png", ch=ch),
        "retention": save_single(chart_retention, "slide_retention.png", size=(6.2, 3.8), ch=ch),
        "county": save_single(chart_county, "slide_county.png", counties=counties),
        "mau": save_single(chart_mau, "slide_mau.png", monthly=monthly, totals=key["totals"]),
        "cohort": save_single(chart_cohort, "slide_cohort.png", size=(6.6, 3.8), q8=results["q8"]),
        "quality": save_single(chart_quality, "slide_quality.png", size=(7.2, 3.4), dq=key["data_quality"]),
    }
    build_visual_report(key, results, ch, counties, monthly)
    build_exec_summary(key, ch, counties)
    build_excel(key, results, ch, counties)
    build_slides(key, results, ch, counties, monthly, paths)
    build_dashboard_data(results)
    print("Built: visual_report.pdf, executive_summary.md, stakeholder_summary.xlsx, slides.pptx/.pdf, dashboard data")


if __name__ == "__main__":
    main()
