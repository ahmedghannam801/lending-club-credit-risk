"""
05 - Render the report pages.

The Power BI report is built from the same warehouse, with the same measures
(see powerbi/measures.dax). Because Power BI Desktop cannot run in this
environment, the two report pages are rendered here with matplotlib from the
exact query results, so the numbers on the page are the numbers in the data.

Output: report/lending_club_report.pdf  (2 pages, A3 landscape)
        report/page1_portfolio_overview.png
        report/page2_risk_and_pricing.png
"""
import pathlib
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "lending_club.duckdb"
OUT = ROOT / "report"
OUT.mkdir(exist_ok=True)

NAVY = "#12263A"
TEAL = "#1F7A8C"
AMBER = "#D98324"
RED = "#B3392B"
GREY = "#6B7280"
LIGHT = "#EEF2F5"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5DC",
    "axes.labelcolor": NAVY,
    "text.color": NAVY,
    "xtick.color": GREY,
    "ytick.color": GREY,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "figure.facecolor": "white",
})


def q(con, sql):
    return con.execute(sql).df()


def kpi(ax, value, label, sub=""):
    ax.axis("off")
    box = FancyBboxPatch((0.02, 0.06), 0.96, 0.88, boxstyle="round,pad=0.02,rounding_size=0.06",
                         linewidth=0, facecolor=LIGHT, transform=ax.transAxes)
    ax.add_patch(box)
    ax.text(0.5, 0.58, value, ha="center", va="center", fontsize=21, fontweight="bold", color=NAVY,
            transform=ax.transAxes)
    ax.text(0.5, 0.27, label, ha="center", va="center", fontsize=9.5, color=GREY, transform=ax.transAxes)
    if sub:
        ax.text(0.5, 0.12, sub, ha="center", va="center", fontsize=8, color=TEAL, transform=ax.transAxes)


def header(fig, title, subtitle):
    fig.text(0.035, 0.955, title, fontsize=19, fontweight="bold", color=NAVY)
    fig.text(0.035, 0.925, subtitle, fontsize=10, color=GREY)
    fig.text(0.965, 0.955, "Lending Club 2016-2018  |  1,373,228 loans", fontsize=9,
             color=GREY, ha="right")
    fig.lines.append(plt.Line2D([0.035, 0.965], [0.912, 0.912], color="#CBD5DC", lw=0.8,
                                transform=fig.transFigure))


def page1(con):
    fig = plt.figure(figsize=(16.5, 11.7))
    header(fig, "Portfolio overview",
           "Origination, pricing and realised credit performance of 1.37M loans issued 2016-2018 "
           "(default rate measured on resolved loans)")

    k = q(con, """
        SELECT count(*) AS loans, sum(funded_amnt) / 1e6 AS funded_mm,
               avg(loan_amnt) AS avg_loan, avg(int_rate_pct) AS avg_rate,
               avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100 AS def_rate,
               sum(resolved_flag) * 100.0 / count(*) AS resolved_pct
        FROM warehouse.v_loans""").iloc[0]

    cards = [(f"{k.loans/1e6:.2f}M", "loans funded", "2016 Q1 - 2018 Q4"),
             (f"${k.funded_mm/1000:.1f}bn", "funded amount", f"avg ${k.avg_loan:,.0f} per loan"),
             (f"{k.avg_rate:.2f}%", "average interest rate", "weighted by loan count"),
             (f"{k.def_rate:.1f}%", "default rate", f"on {k.resolved_pct:.1f}% resolved loans"),
             ("12", "quarterly vintages", "no pre-2016 file served")]
    for i, (v, l, s) in enumerate(cards):
        kpi(fig.add_axes([0.035 + i * 0.188, 0.80, 0.172, 0.09]), v, l, s)

    vint = q(con, """
        SELECT year_quarter, funded_mm, default_rate_pct, avg_rate_pct
        FROM (SELECT year_quarter, sum(funded_amnt)/1e6 AS funded_mm,
                     avg(CASE WHEN resolved_flag = 1 THEN default_flag END)*100 AS default_rate_pct,
                     avg(int_rate_pct) AS avg_rate_pct
              FROM warehouse.v_loans GROUP BY 1) ORDER BY 1""")

    ax = fig.add_axes([0.06, 0.52, 0.40, 0.22])
    ax.bar(vint.year_quarter, vint.funded_mm, color=TEAL, width=0.68)
    ax.set_title("Funded amount by vintage quarter ($m)")
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5EAEE", lw=0.7)
    ax.set_axisbelow(True)

    ax = fig.add_axes([0.55, 0.52, 0.40, 0.22])
    ax.plot(vint.year_quarter, vint.default_rate_pct, marker="o", color=RED, lw=2)
    ax.set_title("Realised default rate by vintage (%)")
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5EAEE", lw=0.7)
    ax.set_axisbelow(True)
    for x, y in zip(range(len(vint)), vint.default_rate_pct):
        ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=7.5, color=RED)

    months = q(con, """
        WITH m AS (SELECT year_month, sum(funded_amnt)/1e6 AS funded FROM warehouse.v_loans GROUP BY 1)
        SELECT year_month, funded,
               avg(funded) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS roll3
        FROM m ORDER BY 1""")
    ax = fig.add_axes([0.06, 0.20, 0.40, 0.22])
    ax.plot(months.year_month, months.funded, color="#9DB4C0", lw=1, label="monthly")
    ax.plot(months.year_month, months.roll3, color=NAVY, lw=2, label="3-month rolling")
    ax.set_title("Monthly origination ($m) and 3-month rolling average")
    ax.set_xticks(months.year_month[::3])
    ax.tick_params(axis="x", rotation=45, labelsize=7.5)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5EAEE", lw=0.7)
    ax.set_axisbelow(True)

    term = q(con, """
        SELECT term_label, count(*) AS loans,
               avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100 AS def_rate
        FROM warehouse.v_loans GROUP BY 1 ORDER BY 1""")
    ax = fig.add_axes([0.55, 0.20, 0.18, 0.22])
    ax.bar(term.term_label, term.loans / 1e3, color=[TEAL, AMBER], width=0.55)
    ax.set_ylim(0, term.loans.max() / 1e3 * 1.22)
    ax.set_title("Loans by term (thousands)")
    ax.spines[["top", "right"]].set_visible(False)
    for i, r in term.iterrows():
        ax.annotate(f"{r.loans/1e3:,.0f}k\n{r.def_rate:.1f}% default", (i, r.loans / 1e3),
                    textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8, color=NAVY)

    st = q(con, """
        SELECT state, sum(funded_amnt)/1e6 AS funded_mm,
               avg(CASE WHEN resolved_flag = 1 THEN default_flag END)*100 AS def_rate
        FROM warehouse.v_loans GROUP BY 1 ORDER BY funded_mm DESC LIMIT 10""")
    ax = fig.add_axes([0.80, 0.20, 0.15, 0.22])
    ax.barh(st.state[::-1], st.funded_mm[::-1], color=TEAL)
    ax.set_title("Top 10 states ($m)")
    ax.tick_params(labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.035, 0.035,
             "Source: Lending Club public loan statistics, LoanStats_2016Q1-2018Q4 "
             "(resources.lendingclub.com). Default = Charged Off or Default. "
             "Post-2017 vintages are partly open, so their realised default rate is a floor, not a final figure.",
             fontsize=8, color=GREY)
    return fig


def page2(con):
    fig = plt.figure(figsize=(16.5, 11.7))
    header(fig, "Risk and pricing",
           "Where the loss comes from, and whether the interest charged at each grade covers it")

    g = q(con, """
        SELECT grade, avg(int_rate_pct) AS rate,
               avg(CASE WHEN resolved_flag = 1 THEN default_flag END)*100 AS def_rate,
               avg(CASE WHEN resolved_flag = 1 THEN net_return/funded_amnt*100 END) AS net_ret,
               count(*) AS loans
        FROM warehouse.v_loans GROUP BY 1 ORDER BY 1""")

    ax = fig.add_axes([0.06, 0.55, 0.42, 0.30])
    ax.bar(g.grade, g.def_rate, color=RED, alpha=0.85, width=0.6, label="default rate %")
    ax2 = ax.twinx()
    ax2.plot(g.grade, g.rate, color=NAVY, marker="o", lw=2, label="avg interest rate %")
    ax.set_title("Default rate vs interest rate by grade")
    ax.set_ylim(0, g.def_rate.max() * 1.18)
    ax.set_ylabel("default rate (%)", color=RED)
    ax2.set_ylabel("interest rate (%)", color=NAVY)
    ax.spines[["top"]].set_visible(False)
    ax2.spines[["top"]].set_visible(False)
    for i, r in g.iterrows():
        ax.annotate(f"{r.def_rate:.0f}%", (i, r.def_rate * 0.5), ha="center", va="center",
                    fontsize=8.5, color="white", fontweight="bold")

    ax = fig.add_axes([0.56, 0.55, 0.40, 0.30])
    colors = [TEAL if v >= 6 else (AMBER if v >= 4 else RED) for v in g.net_ret]
    ax.bar(g.grade, g.net_ret, color=colors, width=0.6)
    ax.set_title("Net return per funded dollar, by grade (%)")
    ax.axhline(0, color=GREY, lw=0.8)
    for i, r in g.iterrows():
        ax.annotate(f"{r.net_ret:.1f}%", (i, r.net_ret), textcoords="offset points", xytext=(0, 4),
                    ha="center", fontsize=8, color=NAVY)
    ax.spines[["top", "right"]].set_visible(False)

    p = q(con, """
        SELECT purpose_group, count(*) AS loans,
               avg(CASE WHEN resolved_flag = 1 THEN default_flag END)*100 AS def_rate
        FROM warehouse.v_loans GROUP BY 1 HAVING count(*) >= 5000 ORDER BY def_rate""")
    ax = fig.add_axes([0.06, 0.13, 0.42, 0.30])
    ax.barh(p.purpose_group, p.def_rate, color=[TEAL if v < 15 else (AMBER if v < 20 else RED) for v in p.def_rate])
    ax.set_title("Default rate by purpose (%)")
    ax.tick_params(labelsize=8.5)
    for i, r in enumerate(p.def_rate):
        ax.annotate(f"{r:.1f}%", (r, i), textcoords="offset points", xytext=(4, 0), va="center", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    mat = q(con, """
        SELECT income_band,
               avg(CASE WHEN dti_band = '1. <10'  THEN default_flag END)*100 AS a,
               avg(CASE WHEN dti_band = '2. 10-20' THEN default_flag END)*100 AS b,
               avg(CASE WHEN dti_band = '3. 20-30' THEN default_flag END)*100 AS c,
               avg(CASE WHEN dti_band = '4. 30-40' THEN default_flag END)*100 AS d,
               avg(CASE WHEN dti_band = '5. 40+'   THEN default_flag END)*100 AS e
        FROM warehouse.v_loans WHERE resolved_flag = 1 GROUP BY 1 ORDER BY 1""")
    ax = fig.add_axes([0.56, 0.13, 0.40, 0.30])
    im = ax.imshow(mat[["a", "b", "c", "d", "e"]].values, cmap="RdYlGn_r", aspect="auto", vmin=10, vmax=24)
    ax.set_xticks(range(5), ["<10", "10-20", "20-30", "30-40", "40+"], fontsize=8)
    ax.set_yticks(range(len(mat)), [b.split(". ")[-1] for b in mat.income_band], fontsize=8)
    ax.set_xlabel("DTI band (%)", fontsize=8.5)
    ax.set_ylabel("annual income", fontsize=8.5)
    ax.set_title("Default rate (%) by income and DTI")
    for i in range(len(mat)):
        for j in range(5):
            ax.text(j, i, f"{mat.iloc[i, j+1]:.0f}", ha="center", va="center", fontsize=8, color="white")
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cb.ax.tick_params(labelsize=7)
    cb.set_label("default rate (%)", fontsize=7.5)

    fig.text(0.035, 0.035,
             "Net return = (total payments received - funded amount) / funded amount, on resolved loans only. "
             "F and G grades charge 27.8-30.1% but return 5.5% and 2.7%, below every other grade.",
             fontsize=8, color=GREY)
    return fig


def main() -> None:
    con = duckdb.connect(str(DB), read_only=True)
    f1, f2 = page1(con), page2(con)
    f1.savefig(OUT / "page1_portfolio_overview.png", dpi=150, bbox_inches="tight")
    f2.savefig(OUT / "page2_risk_and_pricing.png", dpi=150, bbox_inches="tight")
    with PdfPages(OUT / "lending_club_report.pdf") as pdf:
        for f in (f1, f2):
            pdf.savefig(f, bbox_inches="tight")
    print("wrote report/lending_club_report.pdf and the two page PNGs")


if __name__ == "__main__":
    main()
