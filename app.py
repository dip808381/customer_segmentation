"""
Synthetic Loyalty & Retail Data Generator  v2
===============================================
Generates 7 interrelated datasets per the updated Data Stitching Matrix:

  TABLE                        ROWS      JOIN KEY(S)               RELATIONSHIP
  ─────────────────────────────────────────────────────────────────────────────────
  1. Loyalty Card Data         10 000    LoyaltyCardID             Source (hub)
  2. Demographic Attributes     2 500    CustomerID                Many-to-One  ← Loyalty Card
  3. Store POS + Promotions    10 000    TransactionID & StoreID   One-to-Many  ← Loyalty Card
  4. Exposure to Campaign      10 000    CookieID                  Many-to-One  ← via Crosswalk
  5. Product Attributes           200    ProductID                 Lookup
  6. Crosswalk: LCY ↔ CustID   2 500    LoyaltyCardID/CustomerID  Bridge table
  7. Crosswalk: Cookie ↔ CustID 3 000   CookieID/CustomerID       Bridge table (Many cookies/user)

Key schema changes vs v1
  • Transaction Data  : CustomerID removed; Promo_Per_Unit added;
                        Total_Amount = (Unit_Price − Promo_Per_Unit) × Quantity
  • Demographic       : LoyaltyCardID removed (resolved via Crosswalk)
  • Exposure          : CustomerID replaced by CookieID (anonymous web identifier)
  • Product Attrs     : new table — Category, Department, Manufacturer, Brand, Size, Flavour, Price
  • Crosswalks        : two explicit lookup tables (LCY↔Cust, Cookie↔Cust)

Requirements: pip install pandas openpyxl
Output      : Synthetic_Data_v2.xlsx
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
# CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

SEED             = 42
N_CUSTOMERS      = 25_000  # unique customers
N_LOYALTY_CARDS  = 22_000  # < customers → multiple customers can share a card (Many-to-One)
N_COOKIES        = 30_000  # > customers → one customer may have multiple cookies (Many-to-One)
N_PRODUCTS       = 200
N_TRANSACTIONS   = 100_000
N_POS            = 100_000 # mirrors transactions (one POS line per transaction)
N_EXPOSURES      = 100_000
OUTPUT_FILE      = "Synthetic_Data_v2.xlsx"

random.seed(SEED)
np.random.seed(SEED)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def make_lcy_id() -> str:
    """Return a loyalty card ID like LCY-A1B2."""
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"LCY-{suffix}"


def make_cookie_id() -> str:
    """Return a random 5-char alphanumeric cookie identifier."""
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=5))


def seq_ids(prefix: str, n: int) -> list:
    """Zero-padded sequential IDs: PRD-00001 … PRD-00200."""
    return [f"{prefix}-{str(i).zfill(5)}" for i in range(1, n + 1)]


def rand_dt(start: str = "2025-01-01", end: str = "2026-03-28") -> datetime:
    """Uniform random datetime between two ISO date strings."""
    s = datetime.strptime(start, "%Y-%m-%d")
    e = datetime.strptime(end,   "%Y-%m-%d")
    return s + timedelta(seconds=random.randint(0, int((e - s).total_seconds())))


# ══════════════════════════════════════════════════════════════════════════════
# REFERENCE POOLS  (built once, shared by all generators)
# ══════════════════════════════════════════════════════════════════════════════

def build_pools() -> dict:
    # ── Unique loyalty card IDs ───────────────────────────────────────────────
    raw = [make_lcy_id() for _ in range(N_LOYALTY_CARDS * 3)]
    lcy_ids = list(dict.fromkeys(raw))[:N_LOYALTY_CARDS]

    # ── Customers ─────────────────────────────────────────────────────────────
    cust_ids = list(range(1001, 1001 + N_CUSTOMERS))

    # ── Crosswalk 1 : LoyaltyCardID ↔ CustomerID  (Many customers → one card)
    cust_to_lcy = {cid: random.choice(lcy_ids) for cid in cust_ids}

    # ── Crosswalk 2 : CookieID ↔ CustomerID  (Many cookies → one customer)
    raw_cookies = [make_cookie_id() for _ in range(N_COOKIES * 3)]
    cookie_ids  = list(dict.fromkeys(raw_cookies))[:N_COOKIES]
    # assign each cookie to a customer (one customer can have multiple cookies)
    cookie_to_cust = {ck: random.choice(cust_ids) for ck in cookie_ids}

    # ── Stores & Products ─────────────────────────────────────────────────────
    store_ids   = list(range(501, 531))          # 30 stores
    product_ids = seq_ids("PRD", N_PRODUCTS)

    # ── Product catalogue (realistic Indian FMCG — brand-level detail) ────────
    # Each brand carries its own manufacturer, sizes, flavours/variants,
    # and a realistic price range (min, max in $).  Within a category the
    # brand, size, flavour, and price are all dynamic — just like a real
    # retail shelf.
    #
    # Structure:  category → department → list-of-brand-dicts
    #   brand dict = {brand, manufacturer, sizes, flavours, price_range}

    PRODUCT_CATALOGUE_SPEC = {
        "Chips": {
            "department": "Food & Snacks",
            "brands": [
                {"brand": "Lay's",      "manufacturer": "PepsiCo",
                 "sizes": ["1 oz", "2.63 oz", "7.75 oz", "13 oz"],
                 "flavours": ["Classic", "Barbecue", "Sour Cream & Onion", "Salt & Vinegar", "Chile Limón"],
                 "price_range": (1.99, 6.49)},
                {"brand": "Doritos",    "manufacturer": "PepsiCo",
                 "sizes": ["1 oz", "2.75 oz", "9.25 oz", "14.5 oz"],
                 "flavours": ["Nacho Cheese", "Cool Ranch", "Spicy Sweet Chili", "Flamin' Hot"],
                 "price_range": (1.99, 6.99)},
                {"brand": "Ruffles",    "manufacturer": "PepsiCo",
                 "sizes": ["1 oz", "2.5 oz", "8 oz", "13 oz"],
                 "flavours": ["Original", "Cheddar & Sour Cream", "Queso", "Flamin' Hot"],
                 "price_range": (1.99, 6.49)},
                {"brand": "Tostitos",   "manufacturer": "PepsiCo",
                 "sizes": ["2 oz", "9 oz", "13 oz"],
                 "flavours": ["Scoops", "Cantina Thin & Crispy", "Hint of Lime", "Original Restaurant Style"],
                 "price_range": (2.49, 6.49)},
                {"brand": "Pringles",   "manufacturer": "Kellogg's",
                 "sizes": ["1.4 oz", "2.5 oz", "5.5 oz", "7.1 oz"],
                 "flavours": ["Original", "Sour Cream & Onion", "Cheddar Cheese", "BBQ", "Pizza"],
                 "price_range": (1.79, 5.99)},
                {"brand": "Kettle Brand", "manufacturer": "Campbell's",
                 "sizes": ["2 oz", "5 oz", "7.5 oz", "13 oz"],
                 "flavours": ["Sea Salt", "Sea Salt & Vinegar", "Backyard Barbecue", "Jalapeño"],
                 "price_range": (2.49, 7.49)},
                {"brand": "Cape Cod",   "manufacturer": "Campbell's",
                 "sizes": ["2.5 oz", "7.5 oz", "14 oz"],
                 "flavours": ["Original", "Sea Salt & Vinegar", "Sweet Mesquite Barbecue", "Wavy Cut"],
                 "price_range": (2.49, 6.99)},
                {"brand": "Utz",        "manufacturer": "Utz Brands",
                 "sizes": ["1 oz", "2.75 oz", "7.75 oz", "14.25 oz"],
                 "flavours": ["Original", "Salt & Vinegar", "Sour Cream & Onion", "Crab Chip"],
                 "price_range": (1.49, 5.99)},
            ],
        },
        "Shampoo": {
            "department": "Wellness Beauty",
            "brands": [
                {"brand": "Clinic Plus",  "manufacturer": "HUL",
                 "sizes": ["80 ml", "175 ml", "340 ml", "1 L"],
                 "flavours": ["Strong & Long", "Milk Protein", "Health Shampoo"],
                 "price_range": (30, 350)},
                {"brand": "Sunsilk",      "manufacturer": "HUL",
                 "sizes": ["80 ml", "180 ml", "340 ml"],
                 "flavours": ["Black Shine", "Lusciously Thick & Long", "Hairfall Solution", "Stunning Black Shine"],
                 "price_range": (40, 300)},
                {"brand": "Dove",         "manufacturer": "HUL",
                 "sizes": ["80 ml", "175 ml", "340 ml", "650 ml"],
                 "flavours": ["Intense Repair", "Daily Moisture", "Hair Fall Rescue", "Oxygen Moisture"],
                 "price_range": (60, 550)},
                {"brand": "Head & Shoulders", "manufacturer": "P&G",
                 "sizes": ["72 ml", "180 ml", "340 ml", "650 ml"],
                 "flavours": ["Cool Menthol", "Smooth & Silky", "Lemon Fresh", "Anti Dandruff"],
                 "price_range": (70, 600)},
                {"brand": "Pantene",      "manufacturer": "P&G",
                 "sizes": ["75 ml", "180 ml", "340 ml"],
                 "flavours": ["Total Damage Care", "Silky Smooth Care", "Long Black", "Hair Fall Control"],
                 "price_range": (55, 400)},
                {"brand": "TRESemmé",     "manufacturer": "HUL",
                 "sizes": ["185 ml", "340 ml", "580 ml"],
                 "flavours": ["Keratin Smooth", "Hair Fall Defense", "Nourish & Replenish"],
                 "price_range": (150, 650)},
            ],
        },
        "Face Wash": {
            "department": "Wellness Beauty",
            "brands": [
                {"brand": "Pond's",       "manufacturer": "HUL",
                 "sizes": ["50 g", "100 g", "150 g"],
                 "flavours": ["Brightening", "Oil Control", "Pure Detox"],
                 "price_range": (70, 250)},
                {"brand": "Himalaya Neem", "manufacturer": "Himalaya Wellness",
                 "sizes": ["50 ml", "100 ml", "150 ml", "200 ml"],
                 "flavours": ["Purifying Neem", "Oil Clear Lemon", "Moisturizing Aloe Vera"],
                 "price_range": (55, 220)},
                {"brand": "Garnier Men",  "manufacturer": "L'Oréal",
                 "sizes": ["50 g", "100 g", "150 g"],
                 "flavours": ["Oil Clear", "Power White", "Acno Fight"],
                 "price_range": (90, 280)},
                {"brand": "Cetaphil",     "manufacturer": "Galderma",
                 "sizes": ["125 ml", "250 ml"],
                 "flavours": ["Gentle Skin Cleanser", "Oily Skin Cleanser"],
                 "price_range": (250, 700)},
            ],
        },
        "Biscuits": {
            "department": "Food & Snacks",
            "brands": [
                {"brand": "Good Day",     "manufacturer": "Britannia",
                 "sizes": ["44 g", "100 g", "200 g", "600 g"],
                 "flavours": ["Butter", "Cashew", "Pista Badam", "Choco-Nut"],
                 "price_range": (10, 170)},
                {"brand": "Marie Gold",   "manufacturer": "Britannia",
                 "sizes": ["88 g", "176 g", "250 g"],
                 "flavours": ["Plain", "Vita Marie"],
                 "price_range": (15, 70)},
                {"brand": "Parle-G",      "manufacturer": "Parle",
                 "sizes": ["56 g", "100 g", "250 g", "800 g"],
                 "flavours": ["Original Glucose"],
                 "price_range": (5, 80)},
                {"brand": "Oreo",         "manufacturer": "Mondelēz",
                 "sizes": ["46.3 g", "120 g", "300 g"],
                 "flavours": ["Chocolate Crème", "Vanilla Crème", "Strawberry Crème"],
                 "price_range": (10, 120)},
                {"brand": "Dark Fantasy", "manufacturer": "Sunfeast (ITC)",
                 "sizes": ["45 g", "100 g", "200 g"],
                 "flavours": ["Choco Fills", "Choco Meltz", "Bourbon"],
                 "price_range": (20, 160)},
            ],
        },
        "Detergent": {
            "department": "Homecare",
            "brands": [
                {"brand": "Surf Excel",   "manufacturer": "HUL",
                 "sizes": ["500 g", "1 kg", "2 kg", "4 kg"],
                 "flavours": ["Easy Wash", "Matic Top Load", "Matic Front Load"],
                 "price_range": (50, 700)},
                {"brand": "Ariel",        "manufacturer": "P&G",
                 "sizes": ["500 g", "1 kg", "2 kg", "4 kg"],
                 "flavours": ["Original", "Matic Top Load", "Matic Front Load", "Colour"],
                 "price_range": (70, 800)},
                {"brand": "Tide",         "manufacturer": "P&G",
                 "sizes": ["500 g", "1 kg", "2 kg"],
                 "flavours": ["Plus Jasmine & Rose", "Double Power", "Original"],
                 "price_range": (40, 350)},
                {"brand": "Rin",          "manufacturer": "HUL",
                 "sizes": ["500 g", "1 kg", "2 kg"],
                 "flavours": ["Bright 17", "Detergent Bar"],
                 "price_range": (30, 250)},
            ],
        },
        "Tea": {
            "department": "Beverages",
            "brands": [
                {"brand": "Tata Tea Gold", "manufacturer": "Tata Consumer Products",
                 "sizes": ["100 g", "250 g", "500 g", "1 kg"],
                 "flavours": ["Assam", "Long Leaves"],
                 "price_range": (40, 500)},
                {"brand": "Red Label",     "manufacturer": "HUL",
                 "sizes": ["100 g", "250 g", "500 g", "1 kg"],
                 "flavours": ["Natural Care", "Dust Tea"],
                 "price_range": (30, 450)},
                {"brand": "Taj Mahal",     "manufacturer": "HUL",
                 "sizes": ["100 g", "250 g", "500 g"],
                 "flavours": ["Rich & Flavourful", "Darjeeling"],
                 "price_range": (50, 550)},
                {"brand": "Wagh Bakri",    "manufacturer": "Gujarat Tea Processors",
                 "sizes": ["100 g", "250 g", "500 g"],
                 "flavours": ["Premium", "Masala", "Instant Tea"],
                 "price_range": (35, 400)},
                {"brand": "Tetley",        "manufacturer": "Tata Consumer Products",
                 "sizes": ["100 g", "250 g", "500 g"],
                 "flavours": ["Green Tea", "Long Leaf", "Masala"],
                 "price_range": (70, 450)},
            ],
        },
        "Cooking Oil": {
            "department": "Grocery",
            "brands": [
                {"brand": "Fortune",      "manufacturer": "Adani Wilmar",
                 "sizes": ["500 ml", "1 L", "2 L", "5 L"],
                 "flavours": ["Sunflower", "Soyabean", "Mustard", "Rice Bran"],
                 "price_range": (70, 900)},
                {"brand": "Saffola",      "manufacturer": "Marico",
                 "sizes": ["500 ml", "1 L", "2 L", "5 L"],
                 "flavours": ["Gold", "Total", "Active", "Tasty"],
                 "price_range": (80, 1000)},
                {"brand": "Sundrop",      "manufacturer": "Agro Tech Foods",
                 "sizes": ["500 ml", "1 L", "2 L"],
                 "flavours": ["Heart", "Superlite", "Goldlite"],
                 "price_range": (65, 450)},
                {"brand": "Dhara",        "manufacturer": "Mother Dairy",
                 "sizes": ["500 ml", "1 L", "5 L"],
                 "flavours": ["Mustard", "Refined Groundnut", "Soyabean"],
                 "price_range": (60, 850)},
            ],
        },
        "Moisturiser": {
            "department": "Wellness Beauty",
            "brands": [
                {"brand": "NIVEA",        "manufacturer": "Beiersdorf",
                 "sizes": ["50 ml", "100 ml", "200 ml", "400 ml"],
                 "flavours": ["Original", "Aloe Vera", "SPF 15", "Cocoa Nourish"],
                 "price_range": (100, 550)},
                {"brand": "Vaseline",     "manufacturer": "HUL",
                 "sizes": ["100 ml", "200 ml", "400 ml"],
                 "flavours": ["Healthy White", "Cocoa Glow", "Deep Moisture"],
                 "price_range": (80, 400)},
                {"brand": "Pond's",       "manufacturer": "HUL",
                 "sizes": ["50 ml", "100 ml", "200 ml"],
                 "flavours": ["Light Moisturiser", "Super Light Gel", "Cold Cream"],
                 "price_range": (80, 350)},
                {"brand": "Biotique",     "manufacturer": "Bio Veda Action Research",
                 "sizes": ["50 ml", "120 ml", "190 ml"],
                 "flavours": ["Morning Nectar", "Aloe Vera", "Henna Leaf"],
                 "price_range": (100, 400)},
            ],
        },
    }

    product_catalogue = []
    # ── Restrict to a single focus category ────────────────────────────────
    FOCUS_CATEGORY = "Chips"
    for pid in product_ids:
        cat   = FOCUS_CATEGORY
        spec  = PRODUCT_CATALOGUE_SPEC[cat]
        dept  = spec["department"]
        brand_info = random.choice(spec["brands"])

        # price realistic to brand's range and proportional to size
        lo, hi = brand_info["price_range"]
        sizes  = brand_info["sizes"]
        chosen_size = random.choice(sizes)
        # larger size index → higher price within the range
        size_frac = (sizes.index(chosen_size) + 1) / len(sizes)
        base = lo + (hi - lo) * size_frac
        price = round(base * random.uniform(0.90, 1.10), 2)   # ±10 % jitter

        product_catalogue.append({
            "Product ID":    pid,
            "Category":      cat,
            "Department":    dept,
            "Manufacturer":  brand_info["manufacturer"],
            "Brand":         brand_info["brand"],
            "Size":          chosen_size,
            "Flavour":       random.choice(brand_info["flavours"]),
            "Price ($)":     price,
        })
    df_products = pd.DataFrame(product_catalogue)
    product_price = dict(zip(df_products["Product ID"], df_products["Price ($)"]))

    # ── Campaign / creative IDs ────────────────────────────────────────────────
    campaign_ids = [f"CMP-{i}" for i in random.sample(range(10, 200), 20)]
    creative_ids = seq_ids("CRV", 30)

    # ── Promotion IDs ─────────────────────────────────────────────────────────
    promo_ids = ["PROMO-BOGO", "PROMO-10PCT", "PROMO-BUNDLE", "PROMO-CB5", "PROMO-FLAT20"]

    # ── Geography ─────────────────────────────────────────────────────────────
    states = ["IL","CA","GA","NY","TX","FL","WA","OH","PA","NC",
              "AZ","CO","MA","MI","NV","OR","VA","NJ","MN","WI"]
    state_zips = {s: [str(random.randint(10000, 99999)) for _ in range(15)] for s in states}

    return dict(
        lcy_ids        = lcy_ids,
        cust_ids       = cust_ids,
        cust_to_lcy    = cust_to_lcy,
        cookie_ids     = cookie_ids,
        cookie_to_cust = cookie_to_cust,
        store_ids      = store_ids,
        product_ids    = product_ids,
        df_products    = df_products,
        product_price  = product_price,
        campaign_ids   = campaign_ids,
        creative_ids   = creative_ids,
        promo_ids      = promo_ids,
        states         = states,
        state_zips     = state_zips,
    )


# ══════════════════════════════════════════════════════════════════════════════
# TABLE GENERATORS
# ══════════════════════════════════════════════════════════════════════════════

def gen_crosswalk_lcy(pools: dict) -> pd.DataFrame:
    """
    Crosswalk 1 — LoyaltyCardID ↔ CustomerID
    ------------------------------------------
    Bridge table resolving anonymous loyalty card to known customer.
    One customer can hold multiple loyalty cards; one card can be shared by
    multiple customers (captured here as separate rows).
    """
    rows = [
        {"Loyalty Card ID": lcy, "Customer ID": cust}
        for cust, lcy in pools["cust_to_lcy"].items()
    ]
    return pd.DataFrame(rows)


def gen_crosswalk_cookie(pools: dict) -> pd.DataFrame:
    """
    Crosswalk 2 — CookieID ↔ CustomerID
    ---------------------------------------
    Maps anonymous web cookies to known customers (Many cookies → one customer).
    Enables joining Exposure data back to demographics via CustomerID.
    """
    rows = [
        {"Cookie ID": ck, "Customer ID": cust}
        for ck, cust in pools["cookie_to_cust"].items()
    ]
    return pd.DataFrame(rows)


def gen_loyalty_card_data(pools: dict) -> pd.DataFrame:
    """
    Table 1 — Loyalty Card Data  (10 000 rows)
    -------------------------------------------
    Core transaction table keyed on LoyaltyCardID.
    No CustomerID here — resolved via Crosswalk 1.

    Columns : LoyaltyCardID, TransactionID, TransactionDate, StoreID,
              ProductID, Quantity, UnitPrice, PromoPerUnit, TotalAmountPaid

    Total Amount Paid = (UnitPrice − PromoPerUnit) × Quantity
    """
    txn_ids = seq_ids("TXN", N_TRANSACTIONS)
    rows = []

    for tid in txn_ids:
        lcy  = random.choice(pools["lcy_ids"])
        pid  = random.choice(pools["product_ids"])
        qty  = random.randint(1, 10)
        unit = pools["product_price"][pid]

        # Promo: ~45 % of lines get a discount (0 – 30 % of unit price)
        if random.random() < 0.45:
            promo_pct   = random.choice([0.05, 0.10, 0.15, 0.20, 0.25, 0.30])
            promo_unit  = round(unit * promo_pct, 2)
        else:
            promo_unit  = 0.0

        total_paid = round((unit - promo_unit) * qty, 2)

        rows.append({
            "Loyalty Card ID":     lcy,
            "Transaction ID":      tid,
            "Transaction Date":    rand_dt(),
            "Store ID":            random.choice(pools["store_ids"]),
            "Product ID":          pid,
            "Quantity":            qty,
            "Unit Price ($)":      unit,
            "Promo Per Unit ($)":  promo_unit,
            "Total Amount Paid ($)": total_paid,
        })

    df = pd.DataFrame(rows).sort_values("Transaction Date").reset_index(drop=True)
    return df


def gen_demographics(pools: dict) -> pd.DataFrame:
    """
    Table 2 — Demographic & Location Attributes  (2 500 rows)
    -----------------------------------------------------------
    One row per customer. No LoyaltyCardID — resolved via Crosswalk 1.
    Join key : CustomerID.
    Relationship : Many-to-One ← Loyalty Card Data (via Crosswalk).
    """
    age_groups   = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
    income_bkts  = ["<$30k", "$30k-$50k", "$50k-$75k", "$75k-$100k", "$100k+"]
    edu_levels   = ["High School", "Some College", "Bachelor's", "Master's", "Doctorate"]
    data_sources = ["Loyalty Card", "Third-Party", "Survey"]

    rows = []
    for cid in pools["cust_ids"]:
        state = random.choice(pools["states"])
        rows.append({
            "Customer ID":        cid,
            "Zip Code":           random.choice(pools["state_zips"][state]),
            "State":              state,
            "Age Group":          random.choice(age_groups),
            "Income Bracket":     random.choice(income_bkts),
            "Household Size":     random.randint(1, 6),
            "Number of Children": random.randint(0, 4),
            "Education Level":    random.choice(edu_levels),
            "Data Source":        random.choice(data_sources),
        })

    return pd.DataFrame(rows)


def gen_store_pos(df_loyalty: pd.DataFrame, pools: dict) -> pd.DataFrame:
    """
    Table 3 — Store POS Data with Promotions  (10 000 rows)
    ---------------------------------------------------------
    One POS record per transaction (mirrors Loyalty Card Data).
    Join key  : TransactionID AND StoreID.
    Relationship : One-to-Many ← Loyalty Card Data (header → line items).

    Adds store-level promotion metadata not present in the loyalty table.
    """
    promo_types = ["BOGO", "Discount", "Bundle", "Cashback", "Flat-Off"]
    rows = []

    for _, txn in df_loyalty.iterrows():
        has_promo = txn["Promo Per Unit ($)"] > 0

        if has_promo:
            promo_id    = random.choice(pools["promo_ids"])
            promo_type  = random.choice(promo_types)
            promo_val   = txn["Promo Per Unit ($)"]
            p_start     = rand_dt("2025-01-01", "2026-02-28")
            p_end       = p_start + timedelta(days=random.randint(7, 60))
        else:
            promo_id, promo_type, promo_val, p_start, p_end = "NONE", None, 0.0, None, None

        rows.append({
            "Transaction ID":          txn["Transaction ID"],
            "Store ID":                txn["Store ID"],
            "Transaction Date":        txn["Transaction Date"],
            "Product ID":              txn["Product ID"],
            "Quantity":                txn["Quantity"],
            "Unit Price ($)":          txn["Unit Price ($)"],
            "Promotion ID":            promo_id,
            "Store Promotion Type":    promo_type,
            "Store Promotion Value ($)": promo_val,
            "Promotion Start Date":    p_start,
            "Promotion End Date":      p_end,
        })

    return pd.DataFrame(rows)


def gen_exposure(pools: dict) -> pd.DataFrame:
    """
    Table 4 — Exposure to Campaign Data  (10 000 rows)
    ----------------------------------------------------
    Keyed on CookieID (anonymous). No CustomerID directly —
    resolved via Crosswalk 2 (Cookie ↔ Customer).
    Relationship : Many-to-One ← Demographics (via Crosswalk).
    """
    channels     = ["Email", "Web Display", "Mobile App", "Social Media", "SMS", "Direct Mail"]
    interactions = ["Click", "Impression", "View", "Engagement", "Ignored", "Purchase"]

    rows = []
    for _ in range(N_EXPOSURES):
        rows.append({
            "Campaign ID":      random.choice(pools["campaign_ids"]),
            "Cookie ID":        random.choice(pools["cookie_ids"]),
            "Channel":          random.choice(channels),
            "Exposure Date":    rand_dt("2025-01-01", "2026-03-28"),
            "Interaction Type": random.choice(interactions),
            "Creative ID":      random.choice(pools["creative_ids"]),
        })

    df = pd.DataFrame(rows).sort_values("Exposure Date").reset_index(drop=True)
    return df


# ══════════════════════════════════════════════════════════════════════════════
# EXCEL STYLING
# ══════════════════════════════════════════════════════════════════════════════

# Header colour palette per sheet (hex, no #)
SHEET_COLORS = {
    "README":              "1F4E79",
    "Loyalty_Card_Data":   "1F4E79",
    "Demographic_Attrs":   "375623",
    "Store_POS":           "7B3F00",
    "Exposure_Campaign":   "4A235A",
    "Product_Attributes":  "154360",
    "Crosswalk_LCY_Cust":  "616A6B",
    "Crosswalk_Cookie_Cust":"616A6B",
}


def _thin(color="B8CCE4"):
    return Side(style="thin", color=color)


def style_sheet(ws, df: pd.DataFrame, hdr_color: str = "1F4E79"):
    """Write DataFrame to worksheet with professional formatting."""
    hdr_fill  = PatternFill("solid", start_color=hdr_color)
    hdr_font  = Font(bold=True, color="FFFFFF", name="Arial", size=10)
    hdr_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell_font  = Font(name="Arial", size=9)
    cell_align = Alignment(horizontal="left", vertical="center")
    alt_fill   = PatternFill("solid", start_color="EAF2FB")
    border     = Border(left=_thin(), right=_thin(), top=_thin(), bottom=_thin())

    # Header
    ws.row_dimensions[1].height = 32
    for c_idx, col in enumerate(df.columns, 1):
        cell = ws.cell(row=1, column=c_idx, value=col)
        cell.font = hdr_font; cell.fill = hdr_fill
        cell.alignment = hdr_align; cell.border = border

    # Data
    for r_idx, row in enumerate(df.itertuples(index=False), 2):
        for c_idx, val in enumerate(row, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = cell_font; cell.alignment = cell_align; cell.border = border
            if r_idx % 2 == 0:
                cell.fill = alt_fill

    # Column widths
    for c_idx, col in enumerate(df.columns, 1):
        max_len = max(len(str(col)), df[col].astype(str).str.len().max())
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max_len + 3, 32)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def write_readme(ws, sheets_meta: list):
    """Write the README summary sheet."""
    hdr_color = "1F4E79"
    hdr_fill  = PatternFill("solid", start_color=hdr_color)
    hdr_font  = Font(bold=True, color="FFFFFF", name="Arial", size=10)
    border    = Border(left=_thin(), right=_thin(), top=_thin(), bottom=_thin())
    col_widths = [28, 42, 10, 38, 38]
    headers    = ["Sheet", "Description", "Rows", "Join Key(s)", "Relationship"]

    for c_idx, (h, w) in enumerate(zip(headers, col_widths), 1):
        ws.column_dimensions[get_column_letter(c_idx)].width = w
        cell = ws.cell(row=1, column=c_idx, value=h)
        cell.font = hdr_font; cell.fill = hdr_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[1].height = 28

    for r_idx, meta in enumerate(sheets_meta, 2):
        for c_idx, val in enumerate(meta, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = Font(name="Arial", size=10)
            cell.alignment = Alignment(horizontal="left", vertical="center")
            cell.border = border
        ws.row_dimensions[r_idx].height = 22


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("▶ Building reference pools …")
    pools = build_pools()

    print("▶ Generating Crosswalk tables …")
    df_xwalk_lcy    = gen_crosswalk_lcy(pools)
    df_xwalk_cookie = gen_crosswalk_cookie(pools)

    print("▶ Generating Loyalty Card Data (100 000 rows) …")
    df_loyalty = gen_loyalty_card_data(pools)

    print("▶ Generating Demographic Attributes (25 000 rows) …")
    df_demo = gen_demographics(pools)

    print("▶ Generating Store POS + Promotions (100 000 rows) …")
    df_pos = gen_store_pos(df_loyalty, pools)

    print("▶ Generating Exposure to Campaign Data (100 000 rows) …")
    df_exp = gen_exposure(pools)

    df_products = pools["df_products"]

    # README metadata
    readme_meta = [
        ("Loyalty_Card_Data",    "Core transaction table keyed on LoyaltyCardID",
         len(df_loyalty),  "LoyaltyCardID",                  "Source / Hub"),
        ("Demographic_Attrs",    "Customer demographics (no LoyaltyCardID — use Crosswalk 1)",
         len(df_demo),     "CustomerID",                     "Many-to-One ← Loyalty Card (via Crosswalk)"),
        ("Store_POS",            "Store POS records with store-level promotion metadata",
         len(df_pos),      "TransactionID AND StoreID",       "One-to-Many ← Loyalty Card (header→items)"),
        ("Exposure_Campaign",    "Campaign exposure events keyed on anonymous CookieID",
         len(df_exp),      "CookieID",                        "Many-to-One ← Demographics (via Crosswalk 2)"),
        ("Product_Attributes",   "Product master: category, brand, size, flavour, price",
         len(df_products), "ProductID",                       "Lookup / Dimension"),
        ("Crosswalk_LCY_Cust",   "Bridge: LoyaltyCardID ↔ CustomerID",
         len(df_xwalk_lcy),"LoyaltyCardID / CustomerID",      "Many-to-One (many customers → one card)"),
        ("Crosswalk_Cookie_Cust","Bridge: CookieID ↔ CustomerID",
         len(df_xwalk_cookie),"CookieID / CustomerID",        "Many-to-One (many cookies → one customer)"),
    ]

    data_sheets = [
        ("Loyalty_Card_Data",    df_loyalty),
        ("Demographic_Attrs",    df_demo),
        ("Store_POS",            df_pos),
        ("Exposure_Campaign",    df_exp),
        ("Product_Attributes",   df_products),
        ("Crosswalk_LCY_Cust",   df_xwalk_lcy),
        ("Crosswalk_Cookie_Cust",df_xwalk_cookie),
    ]

    print(f"▶ Writing {OUTPUT_FILE} …")
    wb = Workbook()
    ws_readme = wb.active
    ws_readme.title = "README"
    write_readme(ws_readme, readme_meta)

    for sheet_name, df in data_sheets:
        ws = wb.create_sheet(title=sheet_name)
        style_sheet(ws, df, hdr_color=SHEET_COLORS.get(sheet_name, "1F4E79"))

    wb.save(OUTPUT_FILE)

    print("\n✅  Done!\n")
    print(f"   {'Sheet':<28} {'Rows':>8}   Key columns")
    print(f"   {'─'*70}")
    for name, df in data_sheets:
        key_cols = ", ".join(df.columns[:3].tolist())
        print(f"   {name:<28} {len(df):>8,}   {key_cols} …")
    print(f"\n   📄  Output → {OUTPUT_FILE}")


if __name__ == "__main__":
    main()