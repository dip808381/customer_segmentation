"""
Customer-Level Aggregated Dataset Generator
============================================
Produces ONE flat table with CustomerID as the primary key.

Column groups (in order):
  A. Identity          — CustomerID, LoyaltyCardID
  B. Brand (Dove)      — Sales ₹, Units, Trips, Avg Basket ₹, Avg Unit Price ₹
  C. Category          — Shampoo: Sales ₹, Units, Trips, Avg Basket ₹, Avg Unit Price ₹
  D. Brand Share       — Dove % of Category (₹, Units)
  E. Promo / Discount  — Brand & Category promo flags, discount ₹ saved, % bought on promo
  F. Demographics      — Age Group, Income Bracket, State, Zip, HH Size, Children, Education

Design rules
  • Target brand  : Dove  (HUL | Wellness Beauty | Shampoo)
  • Category      : Shampoo  (all brands: Dove, Clinic Plus, Sunsilk, Meera, TRESemmé, Pantene)
  • Non-buyers    : ~20 % of customers have zero Dove purchases (brand_trips = 0)
  • Promo logic   : trip is "on promo" when promo_per_unit > 0; discount = promo_per_unit × units
  • Total Amount  : (unit_price − promo_per_unit) × quantity  (consistent with source schema)

Requirements: pip install pandas openpyxl
Output      : Customer_Aggregated_Dataset.xlsx
"""

import random
import string
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ══════════════════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════════════════

SEED        = 42
N_CUSTOMERS = 10_000
OUTPUT_FILE = "Customer_Aggregated_Dataset.xlsx"

random.seed(SEED)
np.random.seed(SEED)

# ══════════════════════════════════════════════════════════════════════════════
# PRODUCT CATALOGUE  — Shampoo category (HUL universe + competitors)
# ══════════════════════════════════════════════════════════════════════════════

# (brand, size_ml, base_price_₹, is_dove)
SHAMPOO_SKUS = [
    # ── Dove (target brand) ──────────────────────────────────────────
    ("Dove", "Intense Repair",   180,  165, True),
    ("Dove", "Intense Repair",   340,  290, True),
    ("Dove", "Dryness Care",     180,  165, True),
    ("Dove", "Dryness Care",     340,  290, True),
    ("Dove", "Hair Fall Rescue", 180,  175, True),
    ("Dove", "Hair Fall Rescue", 340,  310, True),
    ("Dove", "Oxygen Moisture",  180,  170, True),
    # ── Clinic Plus ──────────────────────────────────────────────────
    ("Clinic Plus", "Milk Protein",  340, 180, False),
    ("Clinic Plus", "Milk Protein",  175,  99, False),
    ("Clinic Plus", "Strength&Shine",340, 185, False),
    # ── Sunsilk ──────────────────────────────────────────────────────
    ("Sunsilk", "Black Shine",   340, 190, False),
    ("Sunsilk", "Soft & Smooth", 340, 185, False),
    ("Sunsilk", "Anti-Dandruff", 340, 195, False),
    # ── Meera ────────────────────────────────────────────────────────
    ("Meera",   "Herbal",        180,  95, False),
    ("Meera",   "Herbal",        340, 165, False),
    # ── TRESemmé ─────────────────────────────────────────────────────
    ("TRESemmé","Keratin Smooth",340, 349, False),
    ("TRESemmé","Hair Fall",     340, 349, False),
    # ── Pantene ──────────────────────────────────────────────────────
    ("Pantene", "Silky Smooth",  340, 310, False),
    ("Pantene", "Hair Fall",     340, 310, False),
]

PROMO_TYPES   = ["BOGO", "Discount", "Bundle", "Cashback", "Flat-Off", "None"]
STATES        = ["IL","CA","GA","NY","TX","FL","WA","OH","PA","NC",
                 "AZ","CO","MA","MI","NV","OR","VA","NJ","MN","WI"]
AGE_GROUPS    = ["18-24","25-34","35-44","45-54","55-64","65+"]
INCOME_BKTS   = ["<$30k","$30k-$50k","$50k-$75k","$75k-$100k","$100k+"]
EDU_LEVELS    = ["High School","Some College","Bachelor's","Master's","Doctorate"]
DATA_SOURCES  = ["Loyalty Card","Third-Party","Survey"]


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def make_lcy():
    return "LCY-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=4))


def simulate_customer_purchases(is_dove_buyer: bool):
    """
    Simulate individual transactions for one customer over a year.
    Returns two lists of trip dicts: dove_trips, category_trips.
    Each trip dict: {units, unit_price, promo_per_unit, promo_type}
    """
    # Category trips per year: 2–18
    cat_trips_n = random.randint(2, 18)

    dove_trips_list = []
    cat_trips_list  = []

    for _ in range(cat_trips_n):
        # Pick a SKU for this trip
        if is_dove_buyer and random.random() < 0.55:
            sku_pool = [s for s in SHAMPOO_SKUS if s[4]]      # Dove SKUs
        else:
            sku_pool = [s for s in SHAMPOO_SKUS if not s[4]]  # Other brands

        brand, variant, size_ml, base_price, is_dove = random.choice(sku_pool)

        units      = random.randint(1, 4)
        unit_price = round(base_price * random.uniform(0.95, 1.05), 2)  # slight shelf-price noise

        # Promo: 40 % chance of promotional purchase
        if random.random() < 0.40:
            pct         = random.choice([0.05, 0.10, 0.15, 0.20, 0.25, 0.30])
            promo_unit  = round(unit_price * pct, 2)
            promo_type  = random.choice([t for t in PROMO_TYPES if t != "None"])
        else:
            promo_unit  = 0.0
            promo_type  = "None"

        trip = {
            "brand":          brand,
            "units":          units,
            "unit_price":     unit_price,
            "promo_per_unit": promo_unit,
            "promo_type":     promo_type,
            "total_paid":     round((unit_price - promo_unit) * units, 2),
            "discount_saved": round(promo_unit * units, 2),
            "is_dove":        is_dove,
        }

        cat_trips_list.append(trip)
        if is_dove:
            dove_trips_list.append(trip)

    return dove_trips_list, cat_trips_list


def aggregate_trips(trips: list):
    """Roll up a list of trip dicts into scalar KPIs."""
    if not trips:
        return dict(sales=0.0, units=0, trips=0,
                    avg_basket=0.0, avg_unit_price=0.0,
                    promo_trips=0, promo_units=0,
                    discount_saved=0.0, pct_trips_on_promo=0.0,
                    pct_units_on_promo=0.0, avg_discount_depth=0.0,
                    dominant_promo_type="None")

    sales         = round(sum(t["total_paid"]     for t in trips), 2)
    units         = sum(t["units"]                for t in trips)
    n_trips       = len(trips)
    discount_saved= round(sum(t["discount_saved"] for t in trips), 2)
    promo_trips   = sum(1 for t in trips if t["promo_per_unit"] > 0)
    promo_units   = sum(t["units"] for t in trips if t["promo_per_unit"] > 0)

    avg_basket     = round(sales / n_trips, 2)
    avg_unit_price = round(sum(t["unit_price"] for t in trips) / n_trips, 2)
    pct_trips_promo= round(promo_trips / n_trips * 100, 1)
    pct_units_promo= round(promo_units / units * 100, 1) if units else 0.0

    # Average discount depth = avg promo_per_unit / avg_unit_price among promo trips
    promo_only = [t for t in trips if t["promo_per_unit"] > 0]
    if promo_only:
        avg_depth = round(
            sum(t["promo_per_unit"] / t["unit_price"] for t in promo_only)
            / len(promo_only) * 100, 1
        )
    else:
        avg_depth = 0.0

    # Most frequent promo mechanic
    from collections import Counter
    promo_types_used = [t["promo_type"] for t in trips if t["promo_type"] != "None"]
    dom_promo = Counter(promo_types_used).most_common(1)[0][0] if promo_types_used else "None"

    return dict(
        sales              = sales,
        units              = units,
        trips              = n_trips,
        avg_basket         = avg_basket,
        avg_unit_price     = avg_unit_price,
        promo_trips        = promo_trips,
        promo_units        = promo_units,
        discount_saved     = discount_saved,
        pct_trips_on_promo = pct_trips_promo,
        pct_units_on_promo = pct_units_promo,
        avg_discount_depth = avg_depth,
        dominant_promo_type= dom_promo,
    )


# ══════════════════════════════════════════════════════════════════════════════
# MAIN BUILD
# ══════════════════════════════════════════════════════════════════════════════

def build_dataset() -> pd.DataFrame:
    # Pre-generate unique loyalty cards (fewer cards than customers → Many-to-One)
    n_cards   = int(N_CUSTOMERS * 0.88)
    raw_cards = [make_lcy() for _ in range(n_cards * 3)]
    lcy_pool  = list(dict.fromkeys(raw_cards))[:n_cards]

    state_zips = {s: [str(random.randint(10000, 99999)) for _ in range(15)] for s in STATES}

    rows = []
    for i in range(N_CUSTOMERS):
        cust_id = 1001 + i
        lcy_id  = random.choice(lcy_pool)

        # ~80 % of customers are Dove buyers
        is_dove_buyer = (random.random() < 0.80)
        dove_trips, cat_trips = simulate_customer_purchases(is_dove_buyer)

        b  = aggregate_trips(dove_trips)   # brand (Dove) KPIs
        c  = aggregate_trips(cat_trips)    # category (Shampoo) KPIs

        # Brand share of category
        brand_sov_sales = round(b["sales"]  / c["sales"]  * 100, 1) if c["sales"]  else 0.0
        brand_sov_units = round(b["units"]  / c["units"]  * 100, 1) if c["units"]  else 0.0

        # Demographics
        state = random.choice(STATES)
        age   = random.choice(AGE_GROUPS)
        inc   = random.choice(INCOME_BKTS)

        rows.append({
            # ── A. Identity ──────────────────────────────────────────
            "Customer ID":                    cust_id,
            "Loyalty Card ID":                lcy_id,

            # ── B. Brand — Dove ──────────────────────────────────────
            "Brand":                          "Dove",
            "Brand_Sales_INR":                b["sales"],
            "Brand_Units":                    b["units"],
            "Brand_Trips":                    b["trips"],
            "Brand_Avg_Basket_INR":           b["avg_basket"],
            "Brand_Avg_Unit_Price_INR":       b["avg_unit_price"],

            # ── C. Category — Shampoo ────────────────────────────────
            "Category":                       "Shampoo",
            "Category_Sales_INR":             c["sales"],
            "Category_Units":                 c["units"],
            "Category_Trips":                 c["trips"],
            "Category_Avg_Basket_INR":        c["avg_basket"],
            "Category_Avg_Unit_Price_INR":    c["avg_unit_price"],

            # ── D. Brand Share of Category ───────────────────────────
            "Brand_Share_of_Category_Sales_%":  brand_sov_sales,
            "Brand_Share_of_Category_Units_%":  brand_sov_units,

            # ── E. Promo & Discount — Brand (Dove) ───────────────────
            "Brand_Promo_Trips":              b["promo_trips"],
            "Brand_Promo_Units":              b["promo_units"],
            "Brand_Discount_Saved_INR":       b["discount_saved"],
            "Brand_Pct_Trips_On_Promo":       b["pct_trips_on_promo"],
            "Brand_Pct_Units_On_Promo":       b["pct_units_on_promo"],
            "Brand_Avg_Discount_Depth_%":     b["avg_discount_depth"],
            "Brand_Dominant_Promo_Mechanic":  b["dominant_promo_type"],

            # ── F. Promo & Discount — Category (Shampoo) ─────────────
            "Category_Promo_Trips":           c["promo_trips"],
            "Category_Promo_Units":           c["promo_units"],
            "Category_Discount_Saved_INR":    c["discount_saved"],
            "Category_Pct_Trips_On_Promo":    c["pct_trips_on_promo"],
            "Category_Pct_Units_On_Promo":    c["pct_units_on_promo"],
            "Category_Avg_Discount_Depth_%":  c["avg_discount_depth"],
            "Category_Dominant_Promo_Mechanic": c["dominant_promo_type"],

            # ── G. Demographics ──────────────────────────────────────
            "State":                          state,
            "Zip_Code":                       random.choice(state_zips[state]),
            "Age_Group":                      age,
            "Income_Bracket":                 inc,
            "Household_Size":                 random.randint(1, 6),
            "Num_Children":                   random.randint(0, 4),
            "Education_Level":                random.choice(EDU_LEVELS),
            "Data_Source":                    random.choice(DATA_SOURCES),
        })

    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# EXCEL STYLING & WRITE
# ══════════════════════════════════════════════════════════════════════════════

# Column group → header fill colour
GROUP_COLORS = {
    "Identity":        "1F4E79",   # dark blue
    "Brand":           "1A5276",   # navy
    "Category":        "1E8449",   # green
    "Brand Share":     "6C3483",   # purple
    "Promo Brand":     "B7770D",   # amber
    "Promo Category":  "A04000",   # burnt orange
    "Demographics":    "2E4053",   # charcoal
}

# Map every column name → group key
def col_group(col: str) -> str:
    if col in ("Customer ID", "Loyalty Card ID"):
        return "Identity"
    if col in ("Brand", "Category"):
        return "Identity"
    if col.startswith("Brand_Share"):
        return "Brand Share"
    if col.startswith("Brand_Promo") or col.startswith("Brand_Discount") or \
       col.startswith("Brand_Pct")   or col.startswith("Brand_Avg_Discount") or \
       col.startswith("Brand_Dominant"):
        return "Promo Brand"
    if col.startswith("Brand_"):
        return "Brand"
    if col.startswith("Category_Promo") or col.startswith("Category_Discount") or \
       col.startswith("Category_Pct")   or col.startswith("Category_Avg_Discount") or \
       col.startswith("Category_Dominant"):
        return "Promo Category"
    if col.startswith("Category_"):
        return "Category"
    return "Demographics"


def _thin(color="D5D8DC"):
    return Side(style="thin", color=color)


def write_excel(df: pd.DataFrame, filepath: str):
    wb = Workbook()

    # ── Sheet 1: Aggregated Data ──────────────────────────────────────────────
    ws = wb.active
    ws.title = "Customer_Aggregated"

    border = Border(left=_thin(), right=_thin(), top=_thin(), bottom=_thin())

    # Build contiguous run spans for the group banner row.
    col_groups_list = [col_group(col) for col in df.columns]
    runs = []
    run_start = 1
    for i in range(1, len(col_groups_list)):
        if col_groups_list[i] != col_groups_list[i - 1]:
            runs.append((col_groups_list[i - 1], run_start, i))
            run_start = i + 1
    runs.append((col_groups_list[-1], run_start, len(col_groups_list)))

    # Row 1 — group banners
    # CRITICAL: style ALL cells first, THEN call merge_cells().
    # merge_cells() converts non-top-left cells to read-only MergedCell objects.
    ws.row_dimensions[1].height = 22
    for g, start, end in runs:
        color = GROUP_COLORS.get(g, "1F4E79")
        for ci in range(start, end + 1):
            cell           = ws.cell(row=1, column=ci)
            cell.value     = g.upper() if ci == start else None
            cell.font      = Font(bold=True, color="FFFFFF", name="Arial", size=10)
            cell.fill      = PatternFill("solid", start_color=color)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = border
        if end > start:
            ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=end)

    # Row 2 — column headers
    ws.row_dimensions[2].height = 30
    for c_idx, col in enumerate(df.columns, 1):
        g     = col_group(col)
        color = GROUP_COLORS.get(g, "1F4E79")
        cell  = ws.cell(row=2, column=c_idx, value=col)
        cell.font      = Font(bold=True, color="FFFFFF", name="Arial", size=9)
        cell.fill      = PatternFill("solid", start_color=color)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = border

    # Rows 3+ — data
    alt_fills = {
        "Identity":       PatternFill("solid", start_color="D6EAF8"),
        "Brand":          PatternFill("solid", start_color="D5F5E3"),  # was EAF2FB
        "Category":       PatternFill("solid", start_color="E9F7EF"),
        "Brand Share":    PatternFill("solid", start_color="F5EEF8"),
        "Promo Brand":    PatternFill("solid", start_color="FEF9E7"),
        "Promo Category": PatternFill("solid", start_color="FDF2E9"),
        "Demographics":   PatternFill("solid", start_color="EAECEE"),
    }

    for r_idx, row in enumerate(df.itertuples(index=False), 3):
        ws.row_dimensions[r_idx].height = 15
        for c_idx, val in enumerate(row, 1):
            col_name = df.columns[c_idx - 1]
            g        = col_group(col_name)
            cell     = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font      = Font(name="Arial", size=9)
            cell.alignment = Alignment(horizontal="left", vertical="center")
            cell.border    = border
            if r_idx % 2 == 0:
                cell.fill = alt_fills.get(g, PatternFill("solid", start_color="F2F3F4"))

    # Column widths
    for c_idx, col in enumerate(df.columns, 1):
        max_data = df[col].astype(str).str.len().max()
        width    = min(max(len(col), max_data) + 2, 30)
        ws.column_dimensions[get_column_letter(c_idx)].width = width

    ws.freeze_panes = "C3"   # freeze identity cols, keep scrolling through metrics
    ws.auto_filter.ref = f"A2:{get_column_letter(len(df.columns))}2"

    # ── Sheet 2: Data Dictionary ──────────────────────────────────────────────
    ws2 = wb.create_sheet("Data_Dictionary")
    dict_rows = [
        ("Column Name",                        "Group",          "Description"),
        ("Customer ID",                        "Identity",       "Unique customer identifier (primary key)"),
        ("Loyalty Card ID",                    "Identity",       "Loyalty card linked to customer (Many-to-One via crosswalk)"),
        ("Brand",                              "Identity",       "Target brand analysed = Dove"),
        ("Category",                           "Identity",       "Product category analysed = Shampoo"),
        ("Brand_Sales_INR",                    "Brand",          "Total ₹ spend on Dove over the period (net of discounts)"),
        ("Brand_Units",                        "Brand",          "Total Dove units purchased"),
        ("Brand_Trips",                        "Brand",          "Number of shopping trips with at least one Dove purchase"),
        ("Brand_Avg_Basket_INR",               "Brand",          "Average ₹ spend per Dove trip"),
        ("Brand_Avg_Unit_Price_INR",           "Brand",          "Average shelf price per Dove unit (pre-discount)"),
        ("Category_Sales_INR",                 "Category",       "Total ₹ spend on Shampoo category (all brands, net of discounts)"),
        ("Category_Units",                     "Category",       "Total Shampoo units purchased across all brands"),
        ("Category_Trips",                     "Category",       "Number of shopping trips with any Shampoo purchase"),
        ("Category_Avg_Basket_INR",            "Category",       "Average ₹ spend per Shampoo trip"),
        ("Category_Avg_Unit_Price_INR",        "Category",       "Average shelf price per Shampoo unit (pre-discount)"),
        ("Brand_Share_of_Category_Sales_%",    "Brand Share",    "Dove ₹ sales ÷ Total Shampoo ₹ sales × 100"),
        ("Brand_Share_of_Category_Units_%",    "Brand Share",    "Dove units ÷ Total Shampoo units × 100"),
        ("Brand_Promo_Trips",                  "Promo Brand",    "# Dove trips where a promotion was applied"),
        ("Brand_Promo_Units",                  "Promo Brand",    "# Dove units purchased on promotion"),
        ("Brand_Discount_Saved_INR",           "Promo Brand",    "Total ₹ discount received on Dove (promo_per_unit × units)"),
        ("Brand_Pct_Trips_On_Promo",           "Promo Brand",    "% of Dove trips that had a promotional offer"),
        ("Brand_Pct_Units_On_Promo",           "Promo Brand",    "% of Dove units bought on promotion"),
        ("Brand_Avg_Discount_Depth_%",         "Promo Brand",    "Average % price reduction on promoted Dove purchases"),
        ("Brand_Dominant_Promo_Mechanic",      "Promo Brand",    "Most frequently used promo type for Dove (BOGO/Discount/Bundle/Cashback/Flat-Off)"),
        ("Category_Promo_Trips",               "Promo Category", "# Shampoo trips where a promotion was applied"),
        ("Category_Promo_Units",               "Promo Category", "# Shampoo units purchased on promotion"),
        ("Category_Discount_Saved_INR",        "Promo Category", "Total ₹ discount received on Shampoo category"),
        ("Category_Pct_Trips_On_Promo",        "Promo Category", "% of Shampoo trips that had a promotional offer"),
        ("Category_Pct_Units_On_Promo",        "Promo Category", "% of Shampoo units bought on promotion"),
        ("Category_Avg_Discount_Depth_%",      "Promo Category", "Average % price reduction on promoted Shampoo purchases"),
        ("Category_Dominant_Promo_Mechanic",   "Promo Category", "Most frequently used promo type across Shampoo category"),
        ("State",                              "Demographics",   "US state of residence"),
        ("Zip_Code",                           "Demographics",   "5-digit ZIP code"),
        ("Age_Group",                          "Demographics",   "Age band: 18-24 / 25-34 / 35-44 / 45-54 / 55-64 / 65+"),
        ("Income_Bracket",                     "Demographics",   "Annual household income band"),
        ("Household_Size",                     "Demographics",   "Number of people in the household"),
        ("Num_Children",                       "Demographics",   "Number of children in the household"),
        ("Education_Level",                    "Demographics",   "Highest education attained"),
        ("Data_Source",                        "Demographics",   "Source of demographic data: Loyalty Card / Third-Party / Survey"),
    ]

    col_widths2 = [38, 18, 70]
    hdr_cols    = ["1F4E79", "1F4E79", "1F4E79"]
    ws2.row_dimensions[1].height = 26
    for c_idx, (val, w) in enumerate(zip(dict_rows[0], col_widths2), 1):
        ws2.column_dimensions[get_column_letter(c_idx)].width = w
        cell = ws2.cell(row=1, column=c_idx, value=val)
        cell.font      = Font(bold=True, color="FFFFFF", name="Arial", size=10)
        cell.fill      = PatternFill("solid", start_color="1F4E79")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border    = border

    g_colors = {g: c for g, c in GROUP_COLORS.items()}
    for r_idx, (col_name, grp, desc) in enumerate(dict_rows[1:], 2):
        gc = g_colors.get(grp, "2E4053")
        for c_idx, val in enumerate([col_name, grp, desc], 1):
            cell = ws2.cell(row=r_idx, column=c_idx, value=val)
            cell.font      = Font(name="Arial", size=9)
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            cell.border    = border
            if c_idx == 2:
                cell.font = Font(bold=True, color="FFFFFF", name="Arial", size=9)
                cell.fill = PatternFill("solid", start_color=gc)
        ws2.row_dimensions[r_idx].height = 18

    ws2.freeze_panes = "A2"

    wb.save(filepath)


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("▶ Building customer-level aggregated dataset …")
    df = build_dataset()

    print(f"▶ Writing {OUTPUT_FILE} …")
    write_excel(df, OUTPUT_FILE)

    # Quick sanity stats
    buyers    = (df["Brand_Trips"] > 0).sum()
    non_buyers= (df["Brand_Trips"] == 0).sum()
    avg_sov   = df.loc[df["Brand_Trips"] > 0, "Brand_Share_of_Category_Sales_%"].mean()

    print(f"\n✅  Done!  {len(df):,} customer rows → {OUTPUT_FILE}")
    print(f"\n   Dove buyers      : {buyers:,}  ({buyers/len(df)*100:.1f}%)")
    print(f"   Non-buyers       : {non_buyers:,}  ({non_buyers/len(df)*100:.1f}%)")
    print(f"   Avg Dove SOV (buyers): {avg_sov:.1f}%  of Shampoo category spend")
    print(f"\n   Columns ({len(df.columns)} total):")
    groups = {}
    for col in df.columns:
        g = col_group(col)
        groups.setdefault(g, []).append(col)
    for g, cols in groups.items():
        print(f"     [{g}]  {len(cols)} cols: {', '.join(cols[:4])}{'…' if len(cols)>4 else ''}")


if __name__ == "__main__":
    main()
