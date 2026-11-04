import csv
import re
from datetime import datetime


ALIASES = {
    "shipment_id": ["loadid", "shipmentid", "trackingnumber"],
    "origin": ["origin", "from", "source"],
    "destination": ["destination", "to"],
    "ship_date": ["shipdate", "shipmentdate", "pickupdate"],
    "delivered_at": ["deliveredat", "deliverydate", "delivereddate"],
    "status": ["status", "shipmentstatus", "deliverystatus"],
}

OUTPUT_COLUMNS = [
    "shipment_id",
    "origin",
    "destination",
    "ship_date",
    "delivered_at",
    "status",
]


def normalize_header(header):
    return re.sub(r"[^a-z0-9]", "", header.lower())


def suggest_mapping(columns):
    headers_by_normalized_name = {
        normalize_header(column): column
        for column in columns
    }

    mapping = {}

    for standard_name, aliases in ALIASES.items():
        source_column = None

        for alias in aliases:
            if alias in headers_by_normalized_name:
                source_column = headers_by_normalized_name[alias]
                break

        mapping[standard_name] = source_column

    return mapping


def normalize_date(value):
    value = value.strip()

    if not value:
        return ""

    for date_format in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            parsed_date = datetime.strptime(value, date_format)
            return parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            pass

    return None


clean_rows = []
seen_ids = set()
problem_rows = 0

with open("shipments.csv", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    reader.fieldnames = [name.strip() for name in reader.fieldnames]

    mapping = suggest_mapping(reader.fieldnames)

    print("Suggested column mapping:")
    for standard_name, source_column in mapping.items():
        print(f"  {standard_name} <- {source_column or 'not found'}")

    if mapping["shipment_id"] is None:
        raise SystemExit("Could not find a shipment ID column.")

    if mapping["ship_date"] is None:
        raise SystemExit("Could not find a ship date column.")

    for row_number, row in enumerate(reader, start=2):
        errors = []

        shipment_id = row[mapping["shipment_id"]].strip()

        if not shipment_id:
            errors.append("missing shipment ID")
        elif shipment_id in seen_ids:
            errors.append(f"duplicate shipment ID {shipment_id}")
        else:
            seen_ids.add(shipment_id)

        cleaned_row = {
            "shipment_id": shipment_id,
            "origin": row.get(mapping["origin"], "").strip()
            if mapping["origin"] else "",
            "destination": row.get(mapping["destination"], "").strip()
            if mapping["destination"] else "",
            "ship_date": "",
            "delivered_at": "",
            "status": row.get(mapping["status"], "").strip()
            if mapping["status"] else "",
        }

        for standard_name in ("ship_date", "delivered_at"):
            source_column = mapping[standard_name]

            if source_column is None:
                continue

            original_date = row.get(source_column, "").strip()
            normalized_date = normalize_date(original_date)

            if standard_name == "ship_date" and not original_date:
                errors.append("missing ship date")
            elif original_date and normalized_date is None:
                errors.append(f"invalid date in {source_column}")
            else:
                cleaned_row[standard_name] = normalized_date

        if errors:
            print(f"Row {row_number}: " + "; ".join(errors))
            problem_rows += 1
        else:
            clean_rows.append(cleaned_row)

with open("clean_shipments.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=OUTPUT_COLUMNS)
    writer.writeheader()
    writer.writerows(clean_rows)

print(f"Clean rows: {len(clean_rows)}")
print(f"Rows with problems: {problem_rows}")
print("Saved clean data to clean_shipments.csv")