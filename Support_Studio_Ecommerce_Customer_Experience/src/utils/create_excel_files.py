
from pathlib import Path
from datetime import date, timedelta
import random

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


# Project data directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

random.seed(42)


def format_worksheet(ws):
    """Apply basic formatting to an Excel worksheet."""
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(
            start_color="1F4E78",
            end_color="1F4E78",
            fill_type="solid",
        )
        cell.alignment = Alignment(horizontal="center")

    for column_cells in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column_cells[0].column)

        for cell in column_cells:
            if cell.value is not None:
                max_length = max(max_length, len(str(cell.value)))

        ws.column_dimensions[column_letter].width = min(max_length + 3, 35)


def save_workbook(filename, sheets):
    """Create and save a workbook containing the given sheets."""
    wb = Workbook()
    default_sheet = wb.active
    wb.remove(default_sheet)

    for sheet_name, headers, rows in sheets:
        ws = wb.create_sheet(sheet_name)
        ws.append(headers)

        for row in rows:
            ws.append(row)

        format_worksheet(ws)

    file_path = DATA_DIR / filename
    wb.save(file_path)
    print(f"Created: {file_path}")


# --------------------------------------------------
# 1. Product_Details.xlsx
# --------------------------------------------------

product_headers = [
    "product_id",
    "product_name",
    "category",
    "brand",
    "price",
    "currency",
    "description",
    "specifications",
    "compatibility",
    "stock_quantity",
    "stock_status",
    "warranty_months",
]

product_catalog = [
    ("Wireless Mouse", "Accessories", "TechNova", 799, "2.4GHz wireless, 1600 DPI", "Windows, macOS"),
    ("Mechanical Keyboard", "Accessories", "KeyPro", 2499, "Blue switches, USB-C", "Windows, macOS, Linux"),
    ("USB-C Hub", "Accessories", "ConnectPlus", 1899, "6-in-1 hub, HDMI, USB 3.0", "USB-C laptops"),
    ("Laptop Stand", "Accessories", "DeskMate", 1299, "Aluminium, adjustable", "Most laptops"),
    ("Webcam HD", "Accessories", "ViewTech", 2199, "1080p, built-in microphone", "Windows, macOS"),
    ("Bluetooth Speaker", "Audio", "SoundWave", 1599, "20W, Bluetooth 5.3", "Bluetooth devices"),
    ("Headphones", "Audio", "AudioMax", 2999, "Over-ear, noise isolation", "3.5mm audio devices"),
    ("USB Microphone", "Audio", "VoicePro", 3499, "Condenser, USB connection", "Windows, macOS"),
    ("Power Bank", "Mobile", "ChargeUp", 1499, "10000mAh, 20W output", "USB charging devices"),
    ("Wireless Charger", "Mobile", "ChargeUp", 999, "15W wireless charging", "Qi-enabled phones"),
    ("Phone Holder", "Mobile", "GripGo", 499, "Adjustable desk holder", "Most smartphones"),
    ("Fast Charging Cable", "Mobile", "ConnectPlus", 399, "USB-C, 1.5m, 60W", "USB-C devices"),
    ("Portable SSD", "Storage", "DataVault", 5999, "1TB, USB 3.2", "Windows, macOS"),
    ("USB Flash Drive", "Storage", "DataVault", 699, "128GB, USB 3.0", "USB-A devices"),
    ("External Hard Drive", "Storage", "DataVault", 4299, "2TB, USB 3.0", "Windows, macOS"),
    ("Wi-Fi Router", "Networking", "NetConnect", 2799, "Dual-band, AC1200", "Broadband connections"),
    ("Ethernet Adapter", "Networking", "NetConnect", 899, "USB-C to Gigabit Ethernet", "USB-C laptops"),
    ("Smart LED Bulb", "Smart Home", "HomeBright", 599, "RGB, Wi-Fi enabled", "2.4GHz Wi-Fi"),
    ("Smart Plug", "Smart Home", "HomeBright", 799, "Wi-Fi, energy monitoring", "2.4GHz Wi-Fi"),
    ("Security Camera", "Smart Home", "SecureView", 3499, "1080p, night vision", "2.4GHz Wi-Fi"),
    ("Monitor 24 inch", "Displays", "ViewTech", 8999, "24-inch, Full HD, 75Hz", "HDMI, VGA"),
    ("Monitor 27 inch", "Displays", "ViewTech", 13999, "27-inch, QHD, 100Hz", "HDMI, DisplayPort"),
    ("Laptop Cooling Pad", "Accessories", "CoolDesk", 1199, "Dual fan, USB powered", "Most laptops"),
    ("Gaming Mouse Pad", "Accessories", "GameZone", 599, "Large surface, non-slip", "Desktop setups"),
    ("Laptop Backpack", "Bags", "CarryPro", 1799, "15.6-inch laptop compartment", "Laptops up to 15.6 inches"),
]

product_rows = []

for index, product in enumerate(product_catalog, start=1):
    name, category, brand, price, specs, compatibility = product
    stock = random.randint(0, 50)

    product_rows.append([
        f"PROD{index:03d}",
        name,
        category,
        brand,
        price,
        "INR",
        f"Demo product: {name}",
        specs,
        compatibility,
        stock,
        "In Stock" if stock > 0 else "Out of Stock",
        random.choice([6, 12, 12, 24]),
    ])

save_workbook(
    "Product_Details.xlsx",
    [("Products", product_headers, product_rows)],
)


# --------------------------------------------------
# 2. Order_Queries.xlsx
# --------------------------------------------------

# Fictional customer profiles for the demo workbook (reserved example.com emails).
demo_customers = {
    f"CUST{customer_id}": (name, f"{name.split()[0].lower()}.{name.split()[-1].lower()}@example.com")
    for customer_id, name in zip(
        range(1001, 1021),
        [
            "Arun Kumar", "Priya Raman", "Karthik S", "Divya Narayanan", "Vijay Kumar",
            "Meena Lakshmi", "Sanjay Raj", "Ananya Krishnan", "Ravi Shankar", "Nithya R",
            "Prakash M", "Kavya Srinivasan", "Suresh Babu", "Aishwarya V", "Gokul Raj",
            "Deepa M", "Hari Prasad", "Swetha Anand", "Manoj K", "Keerthana S",
        ],
    )
}

order_headers = [
    "order_id",
    "customer_id",
    "customer_name",
    "customer_email",
    "order_date",
    "product_ids",
    "items_summary",
    "quantity_summary",
    "order_total",
    "payment_status",
    "order_status",
    "delivery_status",
    "tracking_ref",
    "refund_status",
]

order_rows = []

payment_statuses = ["Paid", "Paid", "Paid", "Pending"]
order_statuses = ["Confirmed", "Processing", "Shipped", "Delivered"]
delivery_statuses = ["Not Shipped", "In Transit", "Delivered"]
refund_statuses = ["Not Requested", "Not Requested", "Not Requested", "Under Review"]

for index in range(1, 31):
    selected_products = random.sample(product_rows, random.randint(1, 3))
    quantities = [random.randint(1, 2) for _ in selected_products]

    product_ids = ", ".join(p[0] for p in selected_products)
    items_summary = ", ".join(p[1] for p in selected_products)
    quantity_summary = ", ".join(
        f"{p[1]} x {q}" for p, q in zip(selected_products, quantities)
    )

    total = sum(p[4] * q for p, q in zip(selected_products, quantities))

    customer_id = f"CUST{random.randint(1001, 1020)}"
    customer_name, customer_email = demo_customers[customer_id]

    order_rows.append([
        f"ORD{index:04d}",
        customer_id,
        customer_name,
        customer_email,
        date.today() - timedelta(days=random.randint(1, 90)),
        product_ids,
        items_summary,
        quantity_summary,
        total,
        random.choice(payment_statuses),
        random.choice(order_statuses),
        random.choice(delivery_statuses),
        f"DEMO-TRK-{index:04d}",
        random.choice(refund_statuses),
    ])

order_query_headers = [
    "query_id",
    "timestamp",
    "customer_id",
    "order_id",
    "customer_name",
    "customer_email",
    "query_text",
    "query_type",
    "agent_route",
    "resolution_status",
]

order_query_rows = []

save_workbook(
    "Order_Queries.xlsx",
    [
        ("Orders", order_headers, order_rows),
        ("Order_Query_Log", order_query_headers, order_query_rows),
    ],
)


# --------------------------------------------------
# 3. Cart_Queries.xlsx
# --------------------------------------------------

cart_query_headers = [
    "query_id",
    "timestamp",
    "customer_id",
    "cart_id",
    "product_ids",
    "items_summary",
    "cart_total",
    "query_text",
    "query_type",
    "resolution_status",
    "escalation_id",
]

cart_query_rows = []

save_workbook(
    "Cart_Queries.xlsx",
    [("Cart_Query_Log", cart_query_headers, cart_query_rows)],
)


print("\nAll Excel workbooks created successfully.")
