"""Generate synthetic shipment files in four depot-specific layouts."""

import csv
import random
from pathlib import Path


OUTPUT_DIRECTORY = Path(__file__).resolve().parents[1] / "sample_data" / "generated"
ROW_COUNT = 1_000

DEPOT_FORMATS = [
    ("chennai_legacy.csv", ["Load ID", "Origin", "Destination", "Ship Date", "Delivered At", "Status"]),
    ("hyderabad_partner.csv", ["Tracking Number", "From", "To", "Shipment Date", "Delivery Date", "Delivery Status"]),
    ("kochi_modern.csv", ["Shipment ID", "Source", "Destination", "Pickup Date", "Delivered Date", "Shipment Status"]),
    ("mumbai_minimal.csv", ["loadid", "origin", "destination", "shipdate", "deliveredat", "shipmentstatus"]),
]

CITIES = ["Chennai", "Hyderabad", "Kochi", "Mumbai", "Pune", "Bengaluru", "Goa"]


def format_date(day, format_index):
    if format_index == 0:
        return f"2026-10-{day:02d}"
    if format_index == 1:
        return f"{day:02d}/10/2026"
    return f"{day:02d}-10-2026"


def build_row(index, format_index):
    shipment_id = f"SHP-{index:05d}"
    if index % 137 == 0:
        shipment_id = ""
    elif index % 101 == 0:
        shipment_id = f"SHP-{index - 1:05d}"

    day = (index % 28) + 1
    delivered_day = min(day + 1, 28)
    status = random.choice(["delivered", "in transit", "exception"])

    return [
        shipment_id,
        random.choice(CITIES),
        random.choice(CITIES),
        format_date(day, format_index),
        format_date(delivered_day, format_index) if status == "delivered" else "",
        status,
    ]


def main():
    random.seed(42)
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    for format_index, (filename, headers) in enumerate(DEPOT_FORMATS):
        output_path = OUTPUT_DIRECTORY / filename
        with output_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            for index in range(1, ROW_COUNT + 1):
                writer.writerow(build_row(index, format_index))

        print(f"Wrote {ROW_COUNT} rows to {output_path.name}")


if __name__ == "__main__":
    main()
