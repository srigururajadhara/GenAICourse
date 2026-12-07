from datetime import date
from pathlib import Path
from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"

PRODUCT_FILE = DATA_DIR / "Product_Details.xlsx"
ORDER_FILE = DATA_DIR / "Order_Queries.xlsx"
CART_FILE = DATA_DIR / "Cart_Queries.xlsx"

DEMO_CUSTOMER_DIRECTORY = {
    "CUST1001": ("Aarav Sharma", "aarav.sharma@example.com"),
    "CUST1002": ("Ananya Iyer", "ananya.iyer@example.com"),
    "CUST1003": ("Rohan Verma", "rohan.verma@example.com"),
    "CUST1004": ("Meera Nair", "meera.nair@example.com"),
    "CUST1005": ("Karthik Reddy", "karthik.reddy@example.com"),
    "CUST1006": ("Priya Menon", "priya.menon@example.com"),
    "CUST1007": ("Vikram Joshi", "vikram.joshi@example.com"),
    "CUST1008": ("Sneha Kulkarni", "sneha.kulkarni@example.com"),
    "CUST1009": ("Arjun Mehta", "arjun.mehta@example.com"),
    "CUST1010": ("Divya Kapoor", "divya.kapoor@example.com"),
    "CUST1011": ("Siddharth Rao", "siddharth.rao@example.com"),
    "CUST1012": ("Neha Deshmukh", "neha.deshmukh@example.com"),
    "CUST1013": ("Rahul Bhatia", "rahul.bhatia@example.com"),
    "CUST1014": ("Kavya Pillai", "kavya.pillai@example.com"),
    "CUST1015": ("Aditya Malhotra", "aditya.malhotra@example.com"),
    "CUST1016": ("Pooja Choudhary", "pooja.choudhary@example.com"),
    "CUST1017": ("Nikhil Agarwal", "nikhil.agarwal@example.com"),
    "CUST1018": ("Ishita Banerjee", "ishita.banerjee@example.com"),
    "CUST1019": ("Varun Krishnan", "varun.krishnan@example.com"),
    "CUST1020": ("Riya Sengupta", "riya.sengupta@example.com"),
}


def _read_sheet_dicts(file_path: Path, sheet_name: str) -> list:
    if not file_path.exists():
        return []
    wb = load_workbook(file_path, read_only=True, data_only=True)
    try:
        if sheet_name not in wb.sheetnames:
            return []
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        records = []
        for row in rows[1:]:
            if not any(v is not None and str(v).strip() != "" for v in row):
                continue
            records.append(dict(zip(headers, row)))
        return records
    finally:
        wb.close()


def read_products() -> list:
    return _read_sheet_dicts(PRODUCT_FILE, "Products")


def get_product_by_id(product_id: str):
    needle = str(product_id or "").strip().lower()
    if not needle:
        return None
    for product in read_products():
        if str(product.get("product_id", "")).strip().lower() == needle:
            return product
    return None


def find_product(search_text: str) -> list:
    needle = str(search_text or "").strip().lower()
    if not needle:
        return []
    products = read_products()
    exact_or_sub = [
        p for p in products
        if needle in str(p.get("product_id", "")).lower()
        or needle in str(p.get("product_name", "")).lower()
        or needle in str(p.get("brand", "")).lower()
        or needle in str(p.get("category", "")).lower()
    ]
    if exact_or_sub:
        return exact_or_sub
    tokens = [t for t in needle.split() if len(t) > 2]
    if not tokens:
        return []
    return [
        p for p in products
        if any(
            t in f"{p.get('product_name', '')} {p.get('brand', '')} {p.get('category', '')} {p.get('specifications', '')}".lower()
            for t in tokens
        )
    ]


def read_orders() -> list:
    return _read_sheet_dicts(ORDER_FILE, "Orders")


def get_orders_for_customer(customer_id: str) -> list:
    cid = str(customer_id or "").strip().lower()
    if not cid:
        return []
    return [o for o in read_orders() if str(o.get("customer_id", "")).strip().lower() == cid]


def get_customer_profiles() -> list:
    orders = read_orders()
    counts = {}
    for o in orders:
        cid = str(o.get("customer_id", "")).strip().upper()
        if cid:
            counts[cid] = counts.get(cid, 0) + 1
    profiles = []
    for cid in sorted(counts.keys()):
        name, email = DEMO_CUSTOMER_DIRECTORY.get(cid, (f"Customer {cid}", f"{cid.lower()}@example.com"))
        profiles.append({
            "customer_id": cid,
            "customer_name": name,
            "customer_email": email,
            "order_count": counts[cid],
        })
    return profiles


def find_order(order_id: str, customer_id: str):
    oid = str(order_id or "").strip().lower()
    cid = str(customer_id or "").strip().lower()
    if not oid or not cid:
        return None
    for order in read_orders():
        if (
            str(order.get("order_id", "")).strip().lower() == oid
            and str(order.get("customer_id", "")).strip().lower() == cid
        ):
            return order
    return None


def append_log(file_path: Path, sheet_name: str, record: dict):
    wb = load_workbook(file_path)
    try:
        ws = wb[sheet_name]
        headers = [cell.value for cell in ws[1]]
        row = [record.get(header) for header in headers]
        ws.append(row)
        wb.save(file_path)
    finally:
        wb.close()


def append_order_query(record: dict):
    append_log(ORDER_FILE, "Order_Query_Log", record)


def append_cart_query(record: dict):
    append_log(CART_FILE, "Cart_Query_Log", record)


def read_order_query_log() -> list:
    return _read_sheet_dicts(ORDER_FILE, "Order_Query_Log")


def read_cart_query_log() -> list:
    return _read_sheet_dicts(CART_FILE, "Cart_Query_Log")


def create_order_from_cart(customer_id: str, cart: dict, total_amount: float) -> dict:
    if not cart:
        raise ValueError("Cannot place an order with an empty cart.")
    cid = str(customer_id or "CUST1002").strip().upper()
    existing_orders = read_orders()
    next_num = len(existing_orders) + 1
    existing_ids = {str(o.get("order_id", "")).strip().upper() for o in existing_orders}
    while f"ORD{next_num:04d}" in existing_ids:
        next_num += 1
    order_id = f"ORD{next_num:04d}"
    tracking_ref = f"STUDIO-TRK-{next_num:04d}"

    items = list(cart.values())
    new_order = {
        "order_id": order_id,
        "customer_id": cid,
        "order_date": date.today().isoformat(),
        "product_ids": ", ".join(str(i["product_id"]) for i in items),
        "items_summary": ", ".join(str(i["product_name"]) for i in items),
        "quantity_summary": ", ".join(f"{i['product_name']} x {i['quantity']}" for i in items),
        "order_total": round(float(total_amount), 2),
        "payment_status": "Paid",
        "order_status": "Confirmed",
        "delivery_status": "Not Shipped",
        "tracking_ref": tracking_ref,
        "refund_status": "Not Requested",
    }
    append_log(ORDER_FILE, "Orders", new_order)

    wb = load_workbook(PRODUCT_FILE)
    try:
        ws = wb["Products"]
        headers = [cell.value for cell in ws[1]]
        pid_col = headers.index("product_id") + 1
        qty_col = headers.index("stock_quantity") + 1
        status_col = headers.index("stock_status") + 1
        for r in range(2, ws.max_row + 1):
            pid = str(ws.cell(r, pid_col).value or "").strip()
            if pid in cart:
                cur_stock = int(ws.cell(r, qty_col).value or 0)
                new_stock = max(0, cur_stock - int(cart[pid]["quantity"]))
                ws.cell(r, qty_col, new_stock)
                ws.cell(r, status_col, "In Stock" if new_stock > 0 else "Out of Stock")
        wb.save(PRODUCT_FILE)
    finally:
        wb.close()
    return new_order
