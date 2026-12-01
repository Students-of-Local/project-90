import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta
from itertools import islice


def deterministic_choice(seed: str, n: int, choices: list):
    """Return a deterministic choice from choices based on seed and n."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    idx = int.from_bytes(h[:4], 'big') % len(choices)
    return choices[idx]

def deterministic_int(seed: str, n: int, lo: int, hi: int):
    """Return a deterministic integer in [lo, hi]."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    val = int.from_bytes(h[:4], 'big')
    return lo + (val % (hi - lo + 1))

def deterministic_bytes(seed: str, n: int, length: int) -> bytes:
    """Return deterministic bytes."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return h[:length]

def gen_order_id(seed: str, n: int) -> str:
    patterns = [
        lambda: f"ORD-{deterministic_int(seed, n*100, 10000, 99999)}",
        lambda: f"ORDER{deterministic_int(seed, n*100, 100000, 999999)}",
        lambda: f"#{deterministic_int(seed, n*100, 1000, 9999)}-{deterministic_int(seed, n*100+1, 100, 999)}",
        lambda: f"INV-{deterministic_int(seed, n*100, 20000, 89999)}",
        lambda: f"TXN{deterministic_int(seed, n*100, 1000000, 9999999)}",
    ]
    return deterministic_choice(seed, n, patterns)()

def gen_customer_name(seed: str, n: int) -> str:
    first_names = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth",
                   "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
                  "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]
    formats = [
        lambda: f"{deterministic_choice(seed, n*10, first_names)} {deterministic_choice(seed, n*10+1, last_names)}",
        lambda: f"{deterministic_choice(seed, n*10, first_names)} {deterministic_choice(seed, n*10+1, last_names)} Jr.",
        lambda: f"{deterministic_choice(seed, n*10, first_names)[0]}. {deterministic_choice(seed, n*10+1, last_names)}",
        lambda: f"{deterministic_choice(seed, n*10, first_names)} {deterministic_choice(seed, n*10+1, last_names)} III",
    ]
    return deterministic_choice(seed, n, formats)()

def gen_total(seed: str, n: int) -> float:
    # Generate totals from $10 to $5000 with two decimal places
    cents = deterministic_int(seed, n, 1000, 500000)
    return round(cents / 100.0, 2)

def gen_ship_date(seed: str, n: int) -> str:
    # Dates within last 60 days
    base = datetime(2024, 1, 15)
    days_offset = deterministic_int(seed, n, 0, 60)
    ship_date = base + timedelta(days=days_offset)
    return ship_date.strftime("%Y-%m-%d")

def gen_carrier(seed: str, n: int) -> str:
    carriers = ["FedEx", "UPS", "USPS", "DHL", "Amazon Logistics", "OnTrac", "LaserShip", "Pitney Bowes"]
    return deterministic_choice(seed, n, carriers)

def gen_tracking_number(seed: str, n: int, carrier: str) -> str:
    if carrier == "FedEx":
        # FedEx: 12 or 15 digits
        length = deterministic_choice(seed, n, [12, 15])
        return ''.join(str(deterministic_int(seed, n*10+i, 0, 9)) for i in range(length))
    elif carrier == "UPS":
        # UPS: 1Z + 16 chars
        return "1Z" + ''.join(deterministic_choice(seed, n*10+i, "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ") for i in range(16))
    elif carrier == "USPS":
        # USPS: 22 digits or 9400 + 18 digits
        fmt = deterministic_choice(seed, n, ["digits", "9400"])
        if fmt == "digits":
            return ''.join(str(deterministic_int(seed, n*10+i, 0, 9)) for i in range(22))
        else:
            return "9400" + ''.join(str(deterministic_int(seed, n*10+i, 0, 9)) for i in range(18))
    elif carrier == "DHL":
        # DHL: 10 digits
        return ''.join(str(deterministic_int(seed, n*10+i, 0, 9)) for i in range(10))
    else:
        # Generic alphanumeric
        length = deterministic_int(seed, n, 10, 20)
        chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        return ''.join(deterministic_choice(seed, n*10+i, chars) for i in range(length))

def gen_subject_text(seed: str, n: int, order_id: str) -> str:
    templates = [
        f"Order Confirmation - {order_id}",
        f"Your order {order_id} has shipped",
        f"Shipment notification for {order_id}",
        f"Order {order_id} - Shipping Confirmation",
        f"Tracking information for order {order_id}",
        f"Your purchase {order_id} is on the way",
        f"Shipment update: {order_id}",
        f"Confirmation: Order {order_id} shipped",
    ]
    return deterministic_choice(seed, n, templates)

def gen_input_text(seed: str, n: int, facts: dict) -> str:
    """Generate varied input text stating all facts."""
    order = facts["order"]
    shipment = facts["shipment"]
    subject = facts["subject_text"]
    
    # Different template styles
    style = deterministic_int(seed, n, 0, 9)
    
    order_id = order["id"]
    customer = order["customer_name"]
    total = order["total"]
    ship_date = shipment["ship_date"]
    carrier = shipment["carrier"]
    tracking = shipment["tracking_number"]
    
    # Format total as currency
    total_str = f"${total:,.2f}"
    
    if style == 0:
        # Formal email format
        return (f"Subject: {subject}\n\n"
                f"Dear {customer},\n\n"
                f"Thank you for your order {order_id}. Your order total is {total_str}.\n"
                f"Your package shipped on {ship_date} via {carrier}.\n"
                f"Tracking number: {tracking}\n\n"
                f"Regards,\nCustomer Service")
    
    elif style == 1:
        # Compact single paragraph
        return (f"{subject}. Order {order_id} for {customer} totaling {total_str} "
                f"shipped {ship_date} via {carrier} (tracking: {tracking}).")
    
    elif style == 2:
        # Structured with labels
        return (f"Subject: {subject}\n"
                f"Order ID: {order_id}\n"
                f"Customer: {customer}\n"
                f"Order Total: {total_str}\n"
                f"Ship Date: {ship_date}\n"
                f"Carrier: {carrier}\n"
                f"Tracking #: {tracking}")
    
    elif style == 3:
        # Casual confirmation
        return (f"Hi {customer},\n\n"
                f"Great news! Your order {order_id} (${total:,.2f}) has shipped.\n"
                f"Carrier: {carrier}\n"
                f"Ship date: {ship_date}\n"
                f"Track it: {tracking}\n\n"
                f"Thanks for shopping with us!")
    
    elif style == 4:
        # Minimal transaction record style
        return (f"TXN|{order_id}|{customer}|{total_str}|{ship_date}|{carrier}|{tracking}|{subject}")
    
    elif style == 5:
        # Reversed field order
        return (f"Tracking: {tracking} | Carrier: {carrier} | Shipped: {ship_date} | "
                f"Total: {total_str} | Customer: {customer} | Order: {order_id} | Subject: {subject}")
    
    elif style == 6:
        # Multi-line with colons
        return (f"Subject: {subject}\n"
                f"Order: {order_id}\n"
                f"Name: {customer}\n"
                f"Amount: {total_str}\n"
                f"Shipped: {ship_date}\n"
                f"Via: {carrier}\n"
                f"Track: {tracking}")
    
    elif style == 7:
        # Narrative with different phrasing
        return (f"Confirmation email sent to {customer} regarding order {order_id}. "
                f"The order amount was {total_str}. Shipment dispatched {ship_date} "
                f"through {carrier} with tracking number {tracking}. Reference: {subject}")
    
    elif style == 8:
        # JSON-like but not JSON
        return (f"{{ subject: {subject}, order_id: {order_id}, customer: {customer}, "
                f"total: {total_str}, ship_date: {ship_date}, carrier: {carrier}, "
                f"tracking: {tracking} }}")
    
    else:  # style == 9
        # Table-like format
        return (f"Subject: {subject}\n"
                f"+------------+----------------------+\n"
                f"| Field      | Value                |\n"
                f"+------------+----------------------+\n"
                f"| Order ID   | {order_id:<20} |\n"
                f"| Customer   | {customer:<20} |\n"
                f"| Total      | {total_str:<20} |\n"
                f"| Ship Date  | {ship_date:<20} |\n"
                f"| Carrier    | {carrier:<20} |\n"
                f"| Tracking   | {tracking:<20} |\n"
                f"+------------+----------------------+")

def generate_rows(seed: str, per_task: int):
    rows = []
    for i in range(per_task):
        row_num = i + 1
        
        # Generate all facts deterministically
        order_id = gen_order_id(seed, row_num)
        customer_name = gen_customer_name(seed, row_num)
        total = gen_total(seed, row_num)
        ship_date = gen_ship_date(seed, row_num)
        carrier = gen_carrier(seed, row_num)
        tracking_number = gen_tracking_number(seed, row_num, carrier)
        subject_text = gen_subject_text(seed, row_num, order_id)
        
        facts = {
            "order": {
                "id": order_id,
                "customer_name": customer_name,
                "total": total
            },
            "shipment": {
                "ship_date": ship_date,
                "carrier": carrier,
                "tracking_number": tracking_number
            },
            "subject_text": subject_text
        }
        
        input_text = gen_input_text(seed, row_num, facts)
        
        # Create unique ID
        row_id = f"v-s0144-{row_num:02d}"
        
        rows.append({
            "id": row_id,
            "sample_no": 144,
            "input": input_text,
            "facts": facts
        })
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Error: --per-task must be 10", file=sys.stderr)
        sys.exit(1)
    
    rows = generate_rows(args.seed, args.per_task)
    
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
