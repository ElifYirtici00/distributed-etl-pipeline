# =====================================================
# csv_to_jsonl.py
# Test CSV'lerini, NiFi'nin HDFS'e yazacagi formatta
# JSON Lines dosyalarina cevirir (her satirda bir JSON kaydi).
#
# Kullanim (repo klasorunden):
#   python3 analytics/tests/csv_to_jsonl.py analytics/test-data
#   -> analytics/test-data/{dept,emp,expense}.json olusur
# =====================================================
import csv
import json
import sys
from datetime import datetime


def convert_value(column, text):
    """Bir CSV hucresini JSON'daki karsiligina cevirir."""
    text = text.strip()                      # expense'teki bosluklari temizle

    if text == "" or text == "\\000":        # bos alan ve KING'in \000'i -> null
        return None

    if column == "hiredate":                 # 17-DEC-1980 -> 1980-12-17 (MySQL formati)
        return datetime.strptime(text, "%d-%b-%Y").strftime("%Y-%m-%d")

    try:
        return int(text)                     # tam sayi mi? (7369, 20, 2)
    except ValueError:
        pass
    try:
        return float(text)                   # ondalikli sayi mi? (800.00, 26.90)
    except ValueError:
        return text                          # sayi degilse metin olarak birak


def convert_file(folder, table):
    """folder/table.csv dosyasini folder/table.json dosyasina cevirir."""
    with open(f"{folder}/{table}.csv") as csv_file, \
         open(f"{folder}/{table}.json", "w") as json_file:
        reader = csv.reader(csv_file)
        header = [name.strip() for name in next(reader)]   # ilk satir: sutun adlari
        for row in reader:
            if not row:                                     # bos satirlari atla
                continue
            record = {column: convert_value(column, value)
                      for column, value in zip(header, row)}
            json_file.write(json.dumps(record) + "\n")      # her kayit tek satir


folder = sys.argv[1]
for table in ["dept", "emp", "expense"]:
    convert_file(folder, table)
    print(f"{folder}/{table}.json olusturuldu")