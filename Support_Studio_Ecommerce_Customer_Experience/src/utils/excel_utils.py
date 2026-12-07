
from pathlib import Path
from openpyxl import load_workbook


# Project data folder
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"

PRODUCT_FILE = DATA_DIR / "Product_Details.xlsx"
ORDER_FILE = DATA_DIR / "Order_Queries.xlsx"
CART_FILE = DATA_DIR / "Cart_Queries.xlsx"


def read_products():
    """Return all products as a list of dictionaries."""
    wb = load_workbook(PRODUCT_FILE, read_only=True, data_only=True)
    ws = wb["Products"]

    headers = [cell.value for cell in ws[1]]
    products = []

    for row in ws.iter_rows(min_row=2, values_only=True):
        if not any(value is not None for value in row):
            continue

        products.append(dict(zip(headers, row)))

    wb.close()
    return products


def find_product(search_text):
    """Find products by product ID or product name."""
    search_text = search_text.strip().lower()

    if not search_text:
        return []

    products = read_products()

    return [
        product
        for product in products
        if search_text in str(product["product_id"]).lower()
        or search_text in str(product["product_name"]).lower()
    ]


def find_order(order_id, customer_id):
    """Find an order using both order ID and customer ID."""
    wb = load_workbook(ORDER_FILE, read_only=True, data_only=True)
    ws = wb["Orders"]

    headers = [cell.value for cell in ws[1]]
    result = None

    for row in ws.iter_rows(min_row=2, values_only=True):
        order = dict(zip(headers, row))

        if (
            str(order.get("order_id", "")).strip().lower()
            == order_id.strip().lower()
            and str(order.get("customer_id", "")).strip().lower()
            == customer_id.strip().lower()
        ):
            result = order
            break

    wb.close()
    return result


def append_log(file_path, sheet_name, record):
    """Append one record to an existing workbook sheet."""
    wb = load_workbook(file_path)
    ws = wb[sheet_name]

    headers = [cell.value for cell in ws[1]]
    row = [record.get(header) for header in headers]

    ws.append(row)
    wb.save(file_path)
    wb.close()


def append_order_query(record):
    """Append a customer order query to Order_Query_Log."""
    append_log(
        ORDER_FILE,
        "Order_Query_Log",
        record,
    )


def append_cart_query(record):
    """Append a customer cart query to Cart_Query_Log."""
    append_log(
        CART_FILE,
        "Cart_Query_Log",
        record,
    )
