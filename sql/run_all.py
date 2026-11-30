"""Build the financial analytics SQL layer on SQLite and print every reporting view.

Standard library only.

    python sql/run_all.py                         # synthetic sample in data/sample/
    python sql/run_all.py --data-dir path/to/kaggle_csvs   # full Kaggle download

Outputs
    data/output/finance.db            SQLite database (staging, star schema, views)
    data/output/gold/*.csv            star-schema tables + forecast for Power BI / Tableau
Exit code 1 if any 'error'-severity data-quality check fails.
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ["01_staging.sql", "02_star_schema.sql", "03_pnl_views.sql",
           "04_performance_views.sql", "05_forecast_baseline.sql", "06_data_quality_checks.sql"]
RAW_FILES = {
    "raw_products": "AdventureWorks_Products.csv",
    "raw_product_subcategories": "AdventureWorks_Product_Subcategories.csv",
    "raw_product_categories": "AdventureWorks_Product_Categories.csv",
    "raw_territories": "AdventureWorks_Territories.csv",
    "raw_customers": "AdventureWorks_Customers.csv",
    "raw_calendar": "AdventureWorks_Calendar.csv",
    "raw_returns": "AdventureWorks_Returns.csv",
}
GOLD = ["dim_date", "dim_product", "dim_territory", "dim_customer", "fact_sales", "fact_returns",
        "vw_pnl_monthly", "vw_revenue_forecast", "cfg_assumptions"]
REPORT_VIEWS = ["vw_pnl_annual", "vw_ytd_like_for_like", "vw_category_performance",
                "vw_regional_performance", "vw_forecast_series", "vw_revenue_forecast"]


def read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    # utf-8-sig tolerates a BOM; some public AdventureWorks CSVs are cp1252 -> fall back
    for enc in ("utf-8-sig", "cp1252"):
        try:
            with path.open(newline="", encoding=enc) as fh:
                rows = list(csv.reader(fh))
            return rows[0], rows[1:]
        except UnicodeDecodeError:
            continue
    raise ValueError(f"cannot decode {path}")


def load_table(con: sqlite3.Connection, table: str, header: list[str], rows: list[list[str]]) -> None:
    con.execute(f"DROP TABLE IF EXISTS {table}")
    con.execute(f"CREATE TABLE {table} ({', '.join(f'\"{h}\" TEXT' for h in header)})")
    con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(header))})", rows)


def show(con: sqlite3.Connection, title: str, sql: str, limit: int | None = None) -> list[tuple]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    rows = cur.fetchall()
    shown = rows if limit is None else rows[:limit]
    print(f"\n-- {title} ({len(rows)} rows{'' if limit is None or len(rows) <= limit else f', first {limit} shown'})")
    w = [max(len(n), *(len(str(r[i])) for r in shown)) if shown else len(n) for i, n in enumerate(names)]
    print("  ".join(n.ljust(x) for n, x in zip(names, w)))
    for r in shown:
        print("  ".join(str(v).ljust(x) for v, x in zip(r, w)))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=ROOT / "data" / "sample")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "output" / "finance.db")
    args = ap.parse_args()

    args.db.parent.mkdir(parents=True, exist_ok=True)
    if args.db.exists():
        args.db.unlink()
    con = sqlite3.connect(args.db)

    for table, fname in RAW_FILES.items():
        header, rows = read_csv(args.data_dir / fname)
        load_table(con, table, header, rows)
        print(f"loaded {table:28s} {len(rows):6d} rows")

    sales_files = sorted(args.data_dir.glob("AdventureWorks_Sales_*.csv"))
    all_rows, header = [], None
    for f in sales_files:
        h, rows = read_csv(f)
        if header is not None and h != header:
            raise ValueError(f"schema drift in {f.name}: {h} != {header}")
        header = h
        all_rows += [r + [f.name] for r in rows]
    load_table(con, "raw_sales", header + ["source_file"], all_rows)
    print(f"loaded raw_sales (UNION of {len(sales_files)} files) {len(all_rows):6d} rows")

    for s in SCRIPTS:
        con.executescript((ROOT / "sql" / s).read_text(encoding="utf-8"))
        print(f"ran {s}")
    con.commit()

    show(con, "vw_pnl_monthly", "SELECT * FROM vw_pnl_monthly", limit=6)
    for v in REPORT_VIEWS:
        show(con, v, f"SELECT * FROM {v}", limit=12)
    show(con, "vw_product_performance (top 8 by net revenue)",
         "SELECT * FROM vw_product_performance ORDER BY net_revenue DESC LIMIT 8")
    dq = show(con, "vw_dq_results", "SELECT * FROM vw_dq_results")

    out = ROOT / "data" / "output" / "gold"
    out.mkdir(parents=True, exist_ok=True)
    for t in GOLD:
        cur = con.execute(f"SELECT * FROM {t}")
        with (out / f"{t}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur.fetchall())
    print(f"\nexported {len(GOLD)} gold tables/views -> {out}")
    con.close()

    failed = [r[0] for r in dq if r[2] == "error" and r[1] > 0]
    if failed:
        print(f"DATA QUALITY FAILED: {failed}")
        return 1
    print("all error-severity data-quality checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
