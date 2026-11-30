"""Generate a SYNTHETIC AdventureWorks-style sample that mirrors the Kaggle file layout.

This is NOT the Kaggle data. It is a seeded stand-in so every SQL / Python file in the repo
runs end to end without a Kaggle login. Schema assumed - verify after download: column names
follow the widely circulated "AdventureWorks analytics" CSV set (Sales per year, Products,
Product_Subcategories, Product_Categories, Territories, Returns, Calendar, Customers).

Shape choices that mimic the public data so the analytics are non-trivial:
  * three yearly sales files; 2015 sells bikes only, accessories/clothing start in 2016
  * the last file stops at 2017-06-30 (partial year -> like-for-like YoY + forecast needed)
  * dates are written as M/D/YYYY text (the SQL layer must parse them)
  * returns are recorded at date x territory x product level, not per order line
  * customer names/emails are obvious placeholders; the data model drops them anyway

Usage:  python data/generate_sample.py [--seed 7]
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent / "sample"

CATEGORIES = [(1, "Bikes"), (2, "Components"), (3, "Clothing"), (4, "Accessories")]
SUBCATEGORIES = [  # key, name, category key
    (1, "Mountain Bikes", 1), (2, "Road Bikes", 1), (3, "Touring Bikes", 1),
    (4, "Handlebars", 2),
    (5, "Jerseys", 3), (6, "Shorts", 3), (7, "Gloves", 3), (8, "Caps", 3),
    (9, "Helmets", 4), (10, "Tires and Tubes", 4), (11, "Bottles and Cages", 4),
]
# key, subcat, sku, name, model, colour, size, style, cost, price
PRODUCTS = [
    (310, 2, "BK-R93R-62", "Road-150 Red, 62", "Road-150", "Red", "62", "U", 2171.29, 3578.27),
    (311, 2, "BK-R93R-44", "Road-150 Red, 44", "Road-150", "Red", "44", "U", 2171.29, 3578.27),
    (320, 2, "BK-R50B-58", "Road-650 Black, 58", "Road-650", "Black", "58", "U", 486.71, 782.99),
    (321, 2, "BK-R50R-52", "Road-650 Red, 52", "Road-650", "Red", "52", "U", 486.71, 782.99),
    (330, 2, "BK-R64Y-48", "Road-550-W Yellow, 48", "Road-550-W", "Yellow", "48", "W", 713.08, 1120.49),
    (340, 1, "BK-M82B-44", "Mountain-100 Black, 44", "Mountain-100", "Black", "44", "U", 1898.09, 3374.99),
    (341, 1, "BK-M82S-38", "Mountain-100 Silver, 38", "Mountain-100", "Silver", "38", "U", 1912.15, 3399.99),
    (350, 1, "BK-M68B-42", "Mountain-200 Black, 42", "Mountain-200", "Black", "42", "U", 1251.98, 2294.99),
    (351, 1, "BK-M68S-38", "Mountain-200 Silver, 38", "Mountain-200", "Silver", "38", "U", 1265.62, 2319.99),
    (360, 1, "BK-M18B-44", "Mountain-500 Black, 44", "Mountain-500", "Black", "44", "U", 294.58, 539.99),
    (370, 3, "BK-T79Y-46", "Touring-1000 Yellow, 46", "Touring-1000", "Yellow", "46", "U", 1481.94, 2384.07),
    (371, 3, "BK-T79U-50", "Touring-1000 Blue, 50", "Touring-1000", "Blue", "50", "U", 1481.94, 2384.07),
    (380, 3, "BK-T18U-54", "Touring-3000 Blue, 54", "Touring-3000", "Blue", "54", "U", 461.44, 742.35),
    (400, 4, "HB-T928", "HL Touring Handlebars", "HL Touring Handlebars", "NA", "NA", "NA", 40.66, 91.57),
    (410, 5, "LJ-0192-M", "Long-Sleeve Logo Jersey, M", "Long-Sleeve Logo Jersey", "Multi", "M", "U", 38.49, 49.99),
    (411, 5, "SJ-0194-L", "Short-Sleeve Classic Jersey, L", "Short-Sleeve Classic Jersey", "Yellow", "L", "U", 41.57, 53.99),
    (420, 6, "SH-M897-M", "Women's Mountain Shorts, M", "Women's Mountain Shorts", "Black", "M", "W", 26.18, 69.99),
    (430, 7, "GL-H102-L", "Half-Finger Gloves, L", "Half-Finger Gloves", "Black", "L", "U", 9.16, 24.49),
    (440, 8, "CA-1098", "AWC Logo Cap", "Cycling Cap", "Multi", "NA", "U", 6.92, 8.99),
    (450, 9, "HL-U509-R", "Sport-100 Helmet, Red", "Sport-100", "Red", "NA", "NA", 13.09, 34.99),
    (451, 9, "HL-U509-B", "Sport-100 Helmet, Black", "Sport-100", "Black", "NA", "NA", 13.09, 34.99),
    (460, 10, "TT-M928", "Mountain Tire Tube", "Mountain Tire Tube", "NA", "NA", "NA", 1.87, 4.99),
    (461, 10, "TI-M823", "HL Mountain Tire", "HL Mountain Tire", "NA", "NA", "NA", 13.09, 34.99),
    (470, 11, "WB-H098", "Water Bottle - 30 oz.", "Water Bottle", "NA", "NA", "NA", 1.87, 4.99),
    (471, 11, "BC-M005", "Mountain Bottle Cage", "Mountain Bottle Cage", "NA", "NA", "NA", 3.74, 9.99),
]
TERRITORIES = [  # key, region, country, continent, weight
    (1, "Northwest", "United States", "North America", 0.17),
    (2, "Northeast", "United States", "North America", 0.02),
    (3, "Central", "United States", "North America", 0.02),
    (4, "Southwest", "United States", "North America", 0.20),
    (5, "Southeast", "United States", "North America", 0.03),
    (6, "Canada", "Canada", "North America", 0.10),
    (7, "France", "France", "Europe", 0.08),
    (8, "Germany", "Germany", "Europe", 0.08),
    (9, "Australia", "Australia", "Pacific", 0.21),
    (10, "United Kingdom", "United Kingdom", "Europe", 0.09),
]
START, END = date(2015, 1, 1), date(2017, 6, 30)


def mdy(d: date) -> str:
    return f"{d.month}/{d.day}/{d.year}"


def write(name: str, header: list[str], rows: list) -> None:
    with (OUT / name).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name:38s} {len(rows):5d} rows")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"writing synthetic AdventureWorks-style sample (seed {args.seed}) -> {OUT}")

    write("AdventureWorks_Product_Categories.csv", ["ProductCategoryKey", "CategoryName"], CATEGORIES)
    write("AdventureWorks_Product_Subcategories.csv",
          ["ProductSubcategoryKey", "SubcategoryName", "ProductCategoryKey"], SUBCATEGORIES)
    write("AdventureWorks_Products.csv",
          ["ProductKey", "ProductSubcategoryKey", "ProductSKU", "ProductName", "ModelName",
           "ProductDescription", "ProductColor", "ProductSize", "ProductStyle", "ProductCost", "ProductPrice"],
          [(k, s, sku, n, m, f"Synthetic description for {m}", c, sz, st, f"{cost:.4f}", f"{price:.4f}")
           for k, s, sku, n, m, c, sz, st, cost, price in PRODUCTS])
    write("AdventureWorks_Territories.csv", ["SalesTerritoryKey", "Region", "Country", "Continent"],
          [t[:4] for t in TERRITORIES])

    customers = []
    for i in range(150):
        key = 11000 + i
        bd = date(1940, 1, 1) + timedelta(days=rng.randint(0, 365 * 58))
        customers.append((key, rng.choice(["MR.", "MRS.", "MS."]), "Customer", f"C{key}", mdy(bd),
                          rng.choice(["M", "S"]), rng.choice(["M", "F"]), f"customer{key}@example.com",
                          f"${rng.choice([10, 30, 40, 60, 70, 80, 90, 100, 130, 150]) * 1000:,}",
                          rng.randint(0, 5),
                          rng.choice(["Bachelors", "Partial College", "High School", "Graduate Degree"]),
                          rng.choice(["Professional", "Skilled Manual", "Management", "Clerical", "Manual"]),
                          rng.choice(["Y", "N"])))
    write("AdventureWorks_Customers.csv",
          ["CustomerKey", "Prefix", "FirstName", "LastName", "BirthDate", "MaritalStatus", "Gender",
           "EmailAddress", "AnnualIncome", "TotalChildren", "EducationLevel", "Occupation", "HomeOwner"],
          customers)

    cal = []
    d = date(2015, 1, 1)
    while d <= date(2017, 12, 31):
        cal.append((mdy(d),))
        d += timedelta(days=1)
    write("AdventureWorks_Calendar.csv", ["Date"], cal)

    bikes = [p for p in PRODUCTS if p[1] in (1, 2, 3)]
    non_bikes = [p for p in PRODUCTS if p[1] >= 5]           # Components (Handlebars) never sell, as in the public data
    t_keys = [t[0] for t in TERRITORIES]
    t_wts = [t[4] for t in TERRITORIES]

    sales = {2015: [], 2016: [], 2017: []}
    order_no = 43700
    m_idx = 0
    month = date(2015, 1, 1)
    sold_pairs = []
    while month <= END:
        # trend + seasonality (peak in late spring / December) + noise
        orders = 5 + 0.28 * m_idx + 1.5 * math.sin(2 * math.pi * (month.month - 3) / 12)
        orders = max(3, int(round(orders + rng.uniform(-1.2, 1.2))))
        days_in_month = ((month.replace(day=28) + timedelta(days=4)).replace(day=1) - month).days
        for _ in range(orders):
            od = month + timedelta(days=rng.randint(0, days_in_month - 1))
            cust = rng.choice(customers)[0]
            terr = rng.choices(t_keys, t_wts)[0]
            order_no += 1
            lines = [rng.choice(bikes)]
            if od.year >= 2016:
                lines += rng.sample(non_bikes, k=rng.choice([0, 1, 1, 2]))
            for ln, prod in enumerate(lines, start=1):
                qty = 1 if prod[1] <= 3 else rng.choice([1, 1, 1, 2, 3])
                sd = od - timedelta(days=rng.randint(5, 40))
                sales[od.year].append((mdy(od), mdy(sd), f"SO{order_no}", prod[0], cust, terr, ln, qty))
                sold_pairs.append((od, terr, prod[0], qty))
        m_idx += 1
        month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)

    sales_hdr = ["OrderDate", "StockDate", "OrderNumber", "ProductKey", "CustomerKey", "TerritoryKey",
                 "OrderLineItem", "OrderQuantity"]
    for y, rows in sales.items():
        write(f"AdventureWorks_Sales_{y}.csv", sales_hdr, rows)

    returns = []
    for od, terr, pk, qty in sold_pairs:
        if rng.random() < 0.07:
            rd = min(END, od + timedelta(days=rng.randint(3, 45)))
            returns.append((mdy(rd), terr, pk, 1))
    write("AdventureWorks_Returns.csv", ["ReturnDate", "TerritoryKey", "ProductKey", "ReturnQuantity"], returns)


if __name__ == "__main__":
    main()
