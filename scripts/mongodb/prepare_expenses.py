import argparse
import csv
import os
import re
import tempfile

from datetime import datetime
from decimal import Decimal, DecimalException
from pathlib import Path

from bson import json_util
from bson.decimal128 import Decimal128

EXPECTED_COUNT = 176
INT32_MAX = 2**31 - 1
FIELDS = ["empno", "date_time", "description", "type", "count", "payment"]


def positive_int32(value):
    number = int(value)
    if not 1 <= number <= INT32_MAX:
        raise ValueError("Integer must be within positive BSON Int32 range")
    return number


def read_expenses(source, expected_count=EXPECTED_COUNT):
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

                empno = positive_int32(values[0])
                date_time = values[1]
                count = positive_int32(values[4])
                payment = Decimal(values[5])
                if not payment.is_finite() or payment < 0:
                    raise ValueError("Invalid payment")
                # Constructing Decimal128 rejects out-of-range or inexact values.
                bson_payment = Decimal128(payment)

                if not re.fullmatch(
                    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{9}",
                    date_time,
                ):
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
                    "description": values[2],
                    "type": values[3],
                    "count": count,
                    "payment": bson_payment,
                })
            except (ValueError, DecimalException) as error:
                raise ValueError(f"CSV line {line_number}: {error}") from error

    if len(documents) != expected_count:
        raise ValueError(
            f"Dataset completeness error: expected {expected_count} "
            f"records, found {len(documents)}"
        )
    return documents


def prepare_expenses(source, destination, expected_count=EXPECTED_COUNT):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("CSV and JSONL paths must be different")

    # Invalidate any previous output before validation; no stale file survives
    # a failed preparation. Only publish a fully written same-directory file.
    destination.unlink(missing_ok=True)
    documents = read_expenses(source, expected_count)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=destination.parent, prefix=".expense-", suffix=".tmp",
            delete=False,
        ) as file:
            temporary = Path(file.name)
            for document in documents:
                file.write(json_util.dumps(document, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    print(f"Validated records: {len(documents)}")
    print(f"Unique identifiers: {len(documents)}")
    print(f"Output file: {destination}")
    return documents


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        prepare_expenses(args.source, args.destination)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"ERROR: {error}\n")
