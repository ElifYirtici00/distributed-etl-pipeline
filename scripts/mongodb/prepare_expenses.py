import csv
import json
import re
import sys

from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = [
    "empno", "date_time", "description",
    "type", "count", "payment"
]


def prepare_expenses(source, destination):
    documents = []
    seen_ids = set()

    with open(source, encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, skipinitialspace=True, strict=True)

        header = [field.strip() for field in next(reader, [])]

        if header != FIELDS:
            raise ValueError(f"Invalid CSV header: {header}")

        for line_number, row in enumerate(reader, start=2):
            try:
                values = [value.strip() for value in row]

                if len(values) != len(FIELDS):
                    raise ValueError("Incorrect number of fields")

                if not all(values):
                    raise ValueError("Missing required field")

                empno = int(values[0])
                date_time = values[1]
                description = values[2]
                expense_type = values[3]
                count = int(values[4])
                payment = Decimal(values[5])

                if empno <= 0 or count <= 0:
                    raise ValueError("Invalid employee number or count")

                if not payment.is_finite() or payment < 0:
                    raise ValueError("Invalid payment")

                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T"
                                    r"\d{2}:\d{2}:\d{2}\.\d{9}",
                                    date_time):
                    raise ValueError("Invalid timestamp format")

                datetime.fromisoformat(date_time[:26])

                record_id = f"{empno}:{date_time}"

                if record_id in seen_ids:
                    raise ValueError(f"Duplicate record: {record_id}")

                seen_ids.add(record_id)

                documents.append({
                    "_id": record_id,
                    "empno": empno,
                    "date_time": date_time,
                    "description": description,
                    "type": expense_type,
                    "count": count,
                    "payment": {
                        "$numberDecimal": str(payment)
                    }
                })

            except (ValueError, InvalidOperation) as error:
                raise ValueError(
                    f"CSV line {line_number}: {error}"
                ) from error

    if not documents:
        raise ValueError("No expense records found")

    with open(destination, "w", encoding="utf-8") as file:
        for document in documents:
            file.write(json.dumps(document, ensure_ascii=False) + "\n")

    print(f"Validated records: {len(documents)}")
    print(f"Unique identifiers: {len(seen_ids)}")
    print(f"Output file: {destination}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: prepare_expenses.py INPUT_CSV OUTPUT_JSONL")

    try:
        prepare_expenses(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"ERROR: {error}")
