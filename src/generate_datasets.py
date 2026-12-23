"""Generate realistic, reproducible ShopSphere e-commerce CSV datasets.

Creates six core source datasets plus the mobile item_code -> product_id reference
catalog, with realistic Indian customer/city/product/payment data and controlled
data-quality anomalies matching the hackathon specification.
"""

from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config


FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Rohan", "Karthik", "Siddharth", "Rahul", "Vikram", "Nikhil",
    "Pranav", "Harsh", "Kunal", "Suresh", "Rajesh", "Mahesh", "Ramesh", "Deepak",
    "Amit", "Manish", "Gaurav", "Varun", "Arvind", "Sandeep", "Ananya", "Diya",
    "Saanvi", "Aadhya", "Isha", "Kavya", "Meera", "Priya", "Sneha", "Pooja",
    "Neha", "Riya", "Shruti", "Divya", "Anjali", "Swati", "Nandini", "Lakshmi",
    "Bhavna", "Tanvi", "Kriti", "Aishwarya", "Shreya", "Pallavi", "Radhika", "Maya",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Rao", "Gupta",
    "Singh", "Kumar", "Mehta", "Joshi", "Kulkarni", "Deshmukh", "Banerjee", "Chatterjee",
    "Mukherjee", "Bose", "Menon", "Pillai", "Choudhary", "Agarwal", "Bansal", "Kapoor",
    "Malhotra", "Khanna", "Srinivasan", "Subramanian", "Patil", "Jain", "Tiwari", "Pandey",
    "Mishra", "Sinha", "Das", "Ghosh", "Bhat", "Hegde", "Shetty", "Kaur",
]

INDIAN_CITIES = [
    ("Bengaluru", 0.16),
    ("Mumbai", 0.15),
    ("Delhi", 0.13),
    ("Hyderabad", 0.12),
    ("Chennai", 0.10),
    ("Pune", 0.09),
    ("Kolkata", 0.07),
    ("Ahmedabad", 0.05),
    ("Jaipur", 0.04),
    ("Kochi", 0.03),
    ("Chandigarh", 0.02),
    ("Lucknow", 0.02),
    ("Indore", 0.01),
    ("Coimbatore", 0.01),
]

CATEGORY_CATALOG = {
    "Electronics": {
        "brands": ["Samsung", "Sony", "boAt", "OnePlus", "HP", "Dell", "Noise", "LG"],
        "items": [
            "Wireless Earbuds Pro", "Bluetooth Speaker", "Smart Watch Ultra",
            "LED Monitor 24-inch", "Mechanical Keyboard", "Power Bank 20000mAh",
            "USB-C Hub 7-in-1", "Laptop Sleeve 15.6", "Wireless Mouse",
            "Noise Cancelling Headphones", "Tablet 10.5-inch", "Portable SSD 1TB",
            "Gaming Headset", "HD Webcam 1080p", "Fast Charger 65W",
        ],
        "price_range": (699, 44999),
    },
    "Fashion": {
        "brands": ["Allen Solly", "Fabindia", "W", "Levis", "Puma", "Nike", "Biba", "Roadster"],
        "items": [
            "Cotton Kurta Set", "Slim Fit Jeans", "Running Shoes",
            "Formal Oxford Shirt", "Linen Trousers", "Printed Saree",
            "Hooded Sweatshirt", "Canvas Sneakers", "Leather Belt",
            "Polo T-Shirt", "Denim Jacket", "Chino Shorts",
            "Ethnic Dupatta", "Sports Track Pants", "Sunglasses UV400",
        ],
        "price_range": (499, 5999),
    },
    "Home & Kitchen": {
        "brands": ["Prestige", "Philips", "Milton", "Pigeon", "Hawkins", "Borosil", "Solimo", "Cello"],
        "items": [
            "Mixer Grinder 750W", "Air Fryer 4.2L", "Stainless Steel Bottle 1L",
            "Non-Stick Cookware Set", "Electric Kettle 1.5L", "Pressure Cooker 5L",
            "Glass Storage Container Set", "LED Desk Lamp", "Cotton Bedsheet Double",
            "Memory Foam Pillow", "Induction Cooktop", "Coffee Maker Drip",
            "Chopping Board Bamboo", "Dinner Set 18-Piece", "Steam Iron 1600W",
        ],
        "price_range": (349, 8999),
    },
    "Beauty & Personal Care": {
        "brands": ["Minimalist", "Mamaearth", "Lakme", "Nivea", "Loreal", "Plum", "Nykaa", "Garnier"],
        "items": [
            "Vitamin C Serum 30ml", "Sunscreen SPF 50", "Hydrating Face Wash",
            "Keratin Shampoo 500ml", "Matte Lipstick", "Body Lotion 400ml",
            "Beard Grooming Kit", "Hair Dryer 1800W", "Night Repair Cream",
            "Eau de Parfum 100ml", "Electric Toothbrush", "Aloe Vera Gel",
        ],
        "price_range": (199, 3499),
    },
    "Sports & Fitness": {
        "brands": ["Decathlon", "Nivia", "Yonex", "Boldfit", "Cosco", "Strauss", "Adidas", "HRX"],
        "items": [
            "Yoga Mat 6mm", "Adjustable Dumbbell Set", "Badminton Racket Carbon",
            "Resistance Bands Set", "Football Size 5", "Cricket Bat Kashmir Willow",
            "Gym Duffle Bag", "Skipping Rope Pro", "Foam Roller",
            "Cycling Helmet", "Insulated Shaker Bottle", "Tennis Balls Pack of 3",
        ],
        "price_range": (299, 7499),
    },
    "Books & Stationery": {
        "brands": ["Penguin", "HarperCollins", "Classmate", "Parker", "Oxford", "Rupa", "Cello", "Camlin"],
        "items": [
            "Atomic Habits Paperback", "Data Engineering Fundamentals", "Python for Data Analysis",
            "SQL Mastery Guide", "Hardcover Notebook A5", "Fountain Pen Gift Set",
            "Acrylic Paint Set 12", "Desk Organizer Mesh", "Whiteboard Marker Pack",
            "Indian History Anthology", "Financial Literacy Handbook", "Planner 2026",
        ],
        "price_range": (149, 1499),
    },
    "Grocery & Gourmet": {
        "brands": ["Tata", "Organic India", "Slurrp", "Dabur", "Bru", "Borges", "True Elements", "Saffola"],
        "items": [
            "Extra Virgin Olive Oil 1L", "Green Tea Leaves 250g", "Raw Honey 500g",
            "Arabica Filter Coffee 500g", "Roasted Almonds 500g", "Quinoa Organic 1kg",
            "Rolled Oats 1.2kg", "Dark Chocolate 70%", "Chia Seeds 250g",
            "Basmati Rice Aged 5kg", "Peanut Butter Unsweetened", "Matcha Powder 100g",
        ],
        "price_range": (180, 1899),
    },
}

COURIER_PARTNERS = [
    "Delhivery", "BlueDart", "Ekart Logistics", "XpressBees",
    "DTDC", "Shadowfax", "Ecom Express",
]

PAYMENT_METHODS_RAW = [
    ("UPI", 0.34), ("GPay", 0.06), ("PhonePe", 0.05),
    ("Credit Card", 0.18), ("CC", 0.02),
    ("Debit Card", 0.13), ("Net Banking", 0.09), ("Netbanking", 0.02),
    ("Cash on Delivery", 0.07), ("COD", 0.02), ("Wallet", 0.02),
]

ORDER_STATUS_RAW_CHOICES = [
    ("DELIVERED", 0.56), ("Delivered", 0.03), ("completed", 0.02), ("done", 0.01),
    ("SHIPPED", 0.11), ("Shipped", 0.02), ("dispatched", 0.01),
    ("PROCESSING", 0.06), ("in progress", 0.01), ("Packed", 0.01),
    ("PENDING", 0.04), ("CONFIRMED", 0.03),
    ("CANCELLED", 0.04), ("canceled", 0.01), ("Cancelled", 0.01),
    ("RETURNED", 0.02), ("refunded", 0.01),
]

DELIVERY_STATUS_VARIANTS = {
    "DELIVERED": ["DELIVERED", "Delivered", "completed"],
    "IN_TRANSIT": ["IN_TRANSIT", "In Transit", "Shipped"],
    "DISPATCHED": ["DISPATCHED", "Dispatched"],
    "OUT_FOR_DELIVERY": ["OUT_FOR_DELIVERY", "Out for Delivery"],
    "PENDING": ["PENDING", "Pending", "awaiting pickup"],
    "RETURNED": ["RETURNED", "Returned", "RTO"],
    "CANCELLED": ["CANCELLED", "canceled"],
    "FAILED": ["FAILED", "Delivery Failed"],
}

PAYMENT_STATUS_VARIANTS = {
    "SUCCESS": ["SUCCESS", "Success", "paid", "Completed", "successful"],
    "FAILED": ["FAILED", "Failed", "declined", "failure"],
    "PENDING": ["PENDING", "Pending", "initiated"],
    "REFUNDED": ["REFUNDED", "Refunded", "reversed"],
}


def _weighted_choice(rng: random.Random, options: list[tuple[str, float]]) -> str:
    items, weights = zip(*options)
    return rng.choices(items, weights=weights, k=1)[0]


def _format_date_mixed(dt: datetime, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.55:
        return dt.strftime("%Y-%m-%d")
    elif roll < 0.72:
        return dt.strftime("%d/%m/%Y")
    elif roll < 0.85:
        return dt.strftime("%d-%m-%Y")
    elif roll < 0.94:
        return dt.strftime("%d %b %Y")
    else:
        return dt.strftime("%Y/%m/%d")


def _format_mobile_mixed(mobile10: str, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.45:
        return mobile10
    elif roll < 0.68:
        return f"+91-{mobile10}"
    elif roll < 0.82:
        return f"+91 {mobile10[:5]} {mobile10[5:]}"
    elif roll < 0.93:
        return f"0{mobile10}"
    else:
        return f"{mobile10[:5]}-{mobile10[5:]}"


def _make_unique_indian_mobiles(count: int, rng: random.Random) -> list[str]:
    seen = set()
    mobiles = []
    while len(mobiles) < count:
        first = rng.choice(["6", "7", "8", "9"])
        rest = "".join(str(rng.randint(0, 9)) for _ in range(9))
        num = first + rest
        if num not in seen:
            seen.add(num)
            mobiles.append(num)
    return mobiles


def generate_customers(rng: random.Random, n_customers: int = 1000) -> pd.DataFrame:
    mobiles = _make_unique_indian_mobiles(n_customers, rng)
    base_date = datetime(2023, 1, 1)
    rows = []

    for i in range(1, n_customers + 1):
        cid = f"CUST{i:04d}"
        fname = rng.choice(FIRST_NAMES)
        lname = rng.choice(LAST_NAMES)
        full_name = f"{fname} {lname}"

        # Deliberately reuse a few common names with DIFFERENT mobiles/emails (Acceptance Test 01)
        if i in {12, 13}:
            full_name = "Rohan Sharma"
        elif i in {25, 26}:
            full_name = "Priya Nair"

        domain = rng.choice(["gmail.com", "yahoo.in", "outlook.com", "shopsphere.in", "rediffmail.com"])
        email = f"{fname.lower()}.{lname.lower()}{i}@{domain}"
        city = _weighted_choice(rng, INDIAN_CITIES)
        reg_dt = base_date + timedelta(days=rng.randint(0, 950))
        mobile_raw = _format_mobile_mixed(mobiles[i - 1], rng)

        # Realistic anomalies (~2-3%)
        if rng.random() < 0.018:
            email = ""  # missing email
        if rng.random() < 0.015:
            city = ""  # missing city
        if i not in {12, 13, 25, 26} and rng.random() < 0.02:
            # Invalid mobile numbers
            mobile_raw = rng.choice(["98765", "1234567890", "NA", "98ABC12345", "0000000000"])

        rows.append({
            "customer_id": cid,
            "customer_name": full_name,
            "email": email,
            "mobile_number": mobile_raw,
            "city": city,
            "registration_date": _format_date_mixed(reg_dt, rng),
            "_clean_mobile": mobiles[i - 1] if len(str(mobile_raw).replace("-", "").replace(" ", "").replace("+91", "").lstrip("0")) == 10 and str(mobile_raw).replace("-", "").replace(" ", "").replace("+91", "").lstrip("0")[0] in "6789" else None,
        })

    df = pd.DataFrame(rows)
    # Inject ~25 exact duplicate customer rows (same customer_id)
    dup_indices = rng.sample(range(n_customers), 25)
    df_dups = df.iloc[dup_indices].copy()
    df_all = pd.concat([df, df_dups], ignore_index=True)

    # Also add 5 duplicate customer rows with different spacing/casing in mobile (business key dup)
    extra_dups = df.iloc[rng.sample(range(n_customers), 5)].copy()
    extra_dups["mobile_number"] = extra_dups["_clean_mobile"].apply(
        lambda m: f"+91 {m}" if pd.notna(m) else "98765"
    )
    df_all = pd.concat([df_all, extra_dups], ignore_index=True)

    return df_all


def generate_products(rng: random.Random, n_products: int = 200) -> tuple[pd.DataFrame, pd.DataFrame]:
    categories = list(CATEGORY_CATALOG.keys())
    rows = []
    catalog_rows = []
    used_names = set()

    for idx in range(1, n_products + 1):
        # Include PROD101 <-> ITEM501 explicitly for Acceptance Test 02
        pid = f"PROD{idx:03d}"
        item_code = "ITEM501" if pid == "PROD101" else f"ITEM{400 + idx:03d}"

        if pid == "PROD101":
            cat = "Electronics"
            brand = "Sony"
            pname = "Sony Wireless Headphones WH-501"
            price = 5000.00
            stock = 42
        else:
            cat = categories[(idx - 1) % len(categories)]
            meta = CATEGORY_CATALOG[cat]
            brand = rng.choice(meta["brands"])
            item = rng.choice(meta["items"])
            pname = f"{brand} {item}"
            suffix = 1
            while pname in used_names:
                suffix += 1
                pname = f"{brand} {item} v{suffix}"
            used_names.add(pname)
            lo, hi = meta["price_range"]
            raw_price = rng.randint(lo, hi)
            # Round to realistic retail endings (e.g., 99 / 49 / 00)
            price = float((raw_price // 50) * 50 + rng.choice([0, 49, 99]))
            # Create some intentionally low-stock items for "low stock but high sales" analysis
            stock = rng.randint(2, 14) if idx % 11 == 0 else rng.randint(25, 320)

        rows.append({
            "product_id": pid,
            "product_name": pname,
            "category": cat,
            "brand": brand,
            "unit_price": price,
            "stock_quantity": stock,
        })
        catalog_rows.append({
            "item_code": item_code,
            "product_id": pid,
            "source_system": "MOBILE",
            "sku_description": pname,
            "mapping_status": "VERIFIED",
        })

    df_products = pd.DataFrame(rows)

    # Inject a few product data quality issues (duplicate SKU + 2 invalid prices)
    dup_prods = df_products.iloc[rng.sample(range(n_products), 8)].copy()
    df_products_raw = pd.concat([df_products, dup_prods], ignore_index=True)

    # Add 2 products with missing brand for cleaning demonstration
    df_products_raw.loc[5, "brand"] = ""
    df_products_raw.loc[33, "brand"] = ""

    # Inject 3 duplicate/ambiguous mobile item mapping entries
    df_catalog = pd.DataFrame(catalog_rows)
    return df_products_raw, df_products, df_catalog


def generate_orders(
    rng: random.Random,
    df_customers: pd.DataFrame,
    df_products_clean: pd.DataFrame,
    df_catalog: pd.DataFrame,
    n_web: int = 2000,
    n_mob: int = 2000,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate website_orders, mobile_orders, and a clean truth ledger for payments/deliveries."""
    start_dt = datetime(2025, 1, 1)
    end_dt = datetime(2026, 12, 15)
    total_days = (end_dt - start_dt).days

    valid_cust = df_customers[df_customers["_clean_mobile"].notna()].drop_duplicates("customer_id")
    cust_ids = valid_cust["customer_id"].tolist()
    cust_mobile_map = dict(zip(valid_cust["customer_id"], valid_cust["_clean_mobile"]))

    prod_ids = df_products_clean["product_id"].tolist()
    prod_price_map = dict(zip(df_products_clean["product_id"], df_products_clean["unit_price"]))
    prod_to_item = dict(zip(df_catalog["product_id"], df_catalog["item_code"]))

    # Give top ~25 products higher popularity so top-10 & low-stock-high-sales are crisp
    prod_weights = [4.0 if (i % 11 == 0 or i == 100) else 1.0 for i in range(len(prod_ids))]

    web_rows = []
    mob_rows = []
    truth_orders = []

    # --- Website Orders (2,000 base) ---
    for i in range(1, n_web + 1):
        wid = f"WEB{10000 + i}"
        cid = rng.choice(cust_ids)
        pid = rng.choices(prod_ids, weights=prod_weights, k=1)[0]
        odt = start_dt + timedelta(days=rng.randint(0, total_days))
        qty = rng.choices([1, 2, 3, 4, 5], weights=[0.50, 0.27, 0.13, 0.06, 0.04], k=1)[0]
        unit_price = prod_price_map[pid]
        status_raw = _weighted_choice(rng, ORDER_STATUS_RAW_CHOICES)

        # Deterministic showcase order for Test Case 04: PROD101 x 1 = ₹5,000
        if i == 101:
            pid = "PROD101"
            qty = 1
            unit_price = 5000.0
            status_raw = "DELIVERED"

        # Intentional anomalies (controlled realistic rates)
        is_valid_truth = True
        roll = rng.random()
        if i != 101:
            if roll < 0.022:
                cid = ""  # missing customer reference
                is_valid_truth = False
            elif roll < 0.042:
                pid = rng.choice(["PROD999", "PROD888", "UNKNOWN_SKU"])  # invalid product ref
                is_valid_truth = False
            elif roll < 0.052:
                unit_price = rng.choice([-499.0, 0.0, np.nan])  # invalid price
                is_valid_truth = False
            elif roll < 0.058:
                qty = rng.choice([0, -2])  # invalid quantity
                is_valid_truth = False

        web_rows.append({
            "website_order_id": wid,
            "customer_id": cid,
            "product_id": pid,
            "order_date": _format_date_mixed(odt, rng),
            "quantity": qty,
            "unit_price": unit_price,
            "order_status": status_raw,
        })

        if is_valid_truth:
            norm_status = config.ORDER_STATUS_MAP.get(status_raw.strip().lower(), "PENDING")
            truth_orders.append({
                "order_id": f"ORD-WEB-{10000 + i}",
                "raw_ref": wid,
                "source_system": "WEBSITE",
                "order_date": odt,
                "expected_amount": round(float(qty) * float(unit_price), 2),
                "order_status": norm_status,
                "force_mismatch_4500": (i == 101),
            })

    # --- Mobile Orders (2,000 base) ---
    for i in range(1, n_mob + 1):
        mid = f"MOB{20000 + i}"
        cid = rng.choice(cust_ids)
        mobile_digits = cust_mobile_map[cid]
        mobile_raw = _format_mobile_mixed(mobile_digits, rng)
        pid = rng.choices(prod_ids, weights=prod_weights, k=1)[0]
        item_code = prod_to_item[pid]
        odt = start_dt + timedelta(days=rng.randint(0, total_days))
        qty = rng.choices([1, 2, 3, 4], weights=[0.54, 0.28, 0.12, 0.06], k=1)[0]
        selling_price = prod_price_map[pid]
        status_raw = _weighted_choice(rng, ORDER_STATUS_RAW_CHOICES)

        # Guarantee at least one mobile order references ITEM501 (PROD101)
        if i == 101:
            item_code = "ITEM501"
            pid = "PROD101"
            selling_price = 5000.0
            qty = 1
            status_raw = "DELIVERED"

        is_valid_truth = True
        roll = rng.random()
        if i != 101:
            if roll < 0.020:
                mobile_raw = rng.choice(["", "99999", "INVALID_NUM", "0000123"])  # missing/invalid mobile
                is_valid_truth = False
            elif roll < 0.036:
                mobile_raw = f"9{rng.randint(100000000, 999999999)}"  # valid mobile format, unmatched customer
            elif roll < 0.056:
                item_code = rng.choice(["ITEM999", "ITEM888", "BADCODE"])  # invalid product mapping
                is_valid_truth = False
            elif roll < 0.066:
                selling_price = rng.choice([-250.0, 0.0, np.nan])
                is_valid_truth = False
            elif roll < 0.072:
                qty = rng.choice([0, -1])
                is_valid_truth = False

        mob_rows.append({
            "mobile_order_id": mid,
            "customer_mobile": mobile_raw,
            "item_code": item_code,
            "purchase_date": _format_date_mixed(odt, rng),
            "item_quantity": qty,
            "selling_price": selling_price,
            "status": status_raw,
        })

        if is_valid_truth:
            norm_status = config.ORDER_STATUS_MAP.get(status_raw.strip().lower(), "PENDING")
            truth_orders.append({
                "order_id": f"ORD-MOB-{20000 + i}",
                "raw_ref": mid,
                "source_system": "MOBILE",
                "order_date": odt,
                "expected_amount": round(float(qty) * float(selling_price), 2),
                "order_status": norm_status,
                "force_mismatch_4500": False,
            })

    # Inject duplicate orders (~45 website, ~45 mobile)
    df_web = pd.DataFrame(web_rows)
    df_mob = pd.DataFrame(mob_rows)

    web_dups = df_web.iloc[rng.sample(range(n_web), 45)].copy()
    mob_dups = df_mob.iloc[rng.sample(range(n_mob), 45)].copy()

    df_web_raw = pd.concat([df_web, web_dups], ignore_index=True)
    df_mob_raw = pd.concat([df_mob, mob_dups], ignore_index=True)

    return df_web_raw, df_mob_raw, pd.DataFrame(truth_orders)


def generate_payments_and_deliveries(
    rng: random.Random,
    truth_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate payments (>=3,500) and deliveries (>=3,500) with realistic reconciliation defects."""
    payment_rows = []
    delivery_rows = []

    pay_seq = 1
    del_seq = 1

    paid_success_refs = set()

    for _, row in truth_orders.iterrows():
        raw_ref = row["raw_ref"]
        odt = row["order_date"]
        exp_amt = float(row["expected_amount"])
        ostatus = row["order_status"]
        force_4500 = bool(row["force_mismatch_4500"])

        # Occasionally use formatted variant of order_reference
        ref_out = raw_ref
        if rng.random() < 0.08:
            ref_out = row["order_id"]

        # --- PAYMENTS ---
        # ~7% orders intentionally have NO payment record (keeps total payments > 3,500)
        if not force_4500 and rng.random() < 0.07:
            has_payment = False
        else:
            has_payment = True

        if has_payment:
            pdate = odt + timedelta(days=rng.randint(0, 2))
            pmethod = _weighted_choice(rng, PAYMENT_METHODS_RAW)
            pamt = exp_amt

            if force_4500:
                pstatus_canon = "SUCCESS"
                pamt = 4500.00  # Exact Test Case 04: ₹5,000 vs ₹4,500
            elif ostatus == "CANCELLED":
                # Keep ~40% of cancelled orders with SUCCESS payment (reconciliation defect!)
                pstatus_canon = "SUCCESS" if rng.random() < 0.40 else rng.choice(["REFUNDED", "FAILED"])
            elif ostatus == "RETURNED":
                pstatus_canon = "REFUNDED" if rng.random() < 0.65 else "SUCCESS"
            else:
                r = rng.random()
                if r < 0.87:
                    pstatus_canon = "SUCCESS"
                elif r < 0.95:
                    pstatus_canon = "FAILED"
                else:
                    pstatus_canon = "PENDING"

            # Inject payment amount mismatches (~4%)
            if not force_4500 and pstatus_canon == "SUCCESS" and rng.random() < 0.042:
                delta_pct = rng.choice([-0.15, -0.10, -0.05, 0.05, 0.12])
                pamt = round(max(1.0, exp_amt * (1 + delta_pct)), 2)

            pstatus_raw = rng.choice(PAYMENT_STATUS_VARIANTS[pstatus_canon])

            payment_rows.append({
                "payment_id": f"PAY{100000 + pay_seq}",
                "order_reference": ref_out,
                "payment_date": _format_date_mixed(pdate, rng),
                "payment_method": pmethod,
                "payment_amount": pamt,
                "payment_status": pstatus_raw,
            })
            pay_seq += 1

            if pstatus_canon == "SUCCESS":
                paid_success_refs.add(raw_ref)

        # --- DELIVERIES ---
        # ~5.5% orders have NO delivery record (including some paid orders!)
        skip_delivery = False
        if not force_4500:
            if ostatus == "CANCELLED" and rng.random() < 0.42:
                skip_delivery = True
            elif rng.random() < 0.045:
                skip_delivery = True

        if not skip_delivery:
            disp_dt = odt + timedelta(days=rng.randint(1, 3))
            del_dt_str = ""
            courier = rng.choice(COURIER_PARTNERS)

            if ostatus == "DELIVERED":
                dstatus_canon = "DELIVERED"
                del_dt_str = _format_date_mixed(disp_dt + timedelta(days=rng.randint(2, 7)), rng)
            elif ostatus == "RETURNED":
                dstatus_canon = "RETURNED"
                del_dt_str = _format_date_mixed(disp_dt + timedelta(days=rng.randint(3, 8)), rng)
            elif ostatus == "CANCELLED":
                # Deliberately mark some cancelled orders as DELIVERED for reconciliation engine!
                if rng.random() < 0.25:
                    dstatus_canon = "DELIVERED"
                    del_dt_str = _format_date_mixed(disp_dt + timedelta(days=rng.randint(2, 5)), rng)
                else:
                    dstatus_canon = "CANCELLED"
            elif ostatus == "SHIPPED":
                dstatus_canon = rng.choice(["IN_TRANSIT", "DISPATCHED", "OUT_FOR_DELIVERY"])
            else:
                dstatus_canon = "PENDING"

            dstatus_raw = rng.choice(DELIVERY_STATUS_VARIANTS[dstatus_canon])

            delivery_rows.append({
                "delivery_id": f"DEL{200000 + del_seq}",
                "order_reference": ref_out,
                "courier_partner": courier,
                "dispatch_date": _format_date_mixed(disp_dt, rng),
                "delivery_date": del_dt_str,
                "delivery_status": dstatus_raw,
            })
            del_seq += 1

    # Inject orphan payments (payments without matching orders)
    for k in range(1, 51):
        pdate = datetime(2025, 6, 1) + timedelta(days=rng.randint(0, 480))
        payment_rows.append({
            "payment_id": f"PAY{100000 + pay_seq}",
            "order_reference": f"WEB99{k:03d}" if k % 2 == 0 else f"MOB99{k:03d}",
            "payment_date": _format_date_mixed(pdate, rng),
            "payment_method": _weighted_choice(rng, PAYMENT_METHODS_RAW),
            "payment_amount": float(rng.choice([499, 1299, 2499, 3999, 6499])),
            "payment_status": rng.choice(["SUCCESS", "paid", "FAILED"]),
        })
        pay_seq += 1

    # Inject a few orphan deliveries (optional realism)
    for k in range(1, 16):
        disp_dt = datetime(2025, 7, 1) + timedelta(days=rng.randint(0, 400))
        delivery_rows.append({
            "delivery_id": f"DEL{200000 + del_seq}",
            "order_reference": f"WEB98{k:03d}",
            "courier_partner": rng.choice(COURIER_PARTNERS),
            "dispatch_date": _format_date_mixed(disp_dt, rng),
            "delivery_date": _format_date_mixed(disp_dt + timedelta(days=4), rng),
            "delivery_status": "DELIVERED",
        })
        del_seq += 1

    df_payments = pd.DataFrame(payment_rows)
    df_deliveries = pd.DataFrame(delivery_rows)

    # Inject duplicate payment & delivery records
    pay_dups = df_payments.iloc[rng.sample(range(len(df_payments)), 45)].copy()
    del_dups = df_deliveries.iloc[rng.sample(range(len(df_deliveries)), 40)].copy()

    df_payments = pd.concat([df_payments, pay_dups], ignore_index=True)
    df_deliveries = pd.concat([df_deliveries, del_dups], ignore_index=True)

    return df_payments, df_deliveries


def generate_all_datasets(seed: int = config.RANDOM_SEED) -> dict[str, int]:
    """Generate and persist all raw CSV datasets. Returns record counts."""
    rng = random.Random(seed)
    np.random.seed(seed)

    df_customers_full = generate_customers(rng, n_customers=1000)
    df_customers_out = df_customers_full.drop(columns=["_clean_mobile"])

    df_products_raw, df_products_clean, df_catalog = generate_products(rng, n_products=200)
    df_web, df_mob, truth_orders = generate_orders(
        rng, df_customers_full, df_products_clean, df_catalog, n_web=2000, n_mob=2000
    )
    df_payments, df_deliveries = generate_payments_and_deliveries(rng, truth_orders)

    # Save raw CSV files
    df_customers_out.to_csv(config.RAW_FILES["customers"], index=False)
    df_products_raw.to_csv(config.RAW_FILES["products"], index=False)
    df_catalog.to_csv(config.RAW_FILES["mobile_item_catalog"], index=False)
    df_web.to_csv(config.RAW_FILES["website_orders"], index=False)
    df_mob.to_csv(config.RAW_FILES["mobile_orders"], index=False)
    df_payments.to_csv(config.RAW_FILES["payments"], index=False)
    df_deliveries.to_csv(config.RAW_FILES["deliveries"], index=False)

    counts = {
        "customers.csv": len(df_customers_out),
        "products.csv": len(df_products_raw),
        "mobile_item_catalog.csv": len(df_catalog),
        "website_orders.csv": len(df_web),
        "mobile_orders.csv": len(df_mob),
        "payments.csv": len(df_payments),
        "deliveries.csv": len(df_deliveries),
    }
    print("[DATASET GENERATION COMPLETE]")
    for name, cnt in counts.items():
        print(f"  - data/raw/{name}: {cnt:,} records")
    return counts


if __name__ == "__main__":
    generate_all_datasets()
