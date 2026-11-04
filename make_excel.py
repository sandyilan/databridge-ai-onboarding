import csv
from openpyxl import Workbook

with open("shipments.csv", "r", encoding="utf-8-sig", newline="") as file:
    rows = list(csv.reader(file))

workbook = Workbook()
sheet = workbook.active
sheet.title = "Shipments"

for row in rows:
    sheet.append(row)

workbook.save("shipments.xlsx")
print("Created shipments.xlsx")