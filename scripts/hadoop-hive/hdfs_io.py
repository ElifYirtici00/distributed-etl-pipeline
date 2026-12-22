#!/usr/bin/env python3

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from decimal import Decimal

BASE_DIR = os.environ.get(
    "HDFS_BASE_DIR", "/user/hive/warehouse/big25"
)

SCHEMAS = {
    "emp": {
        "empno": "int",
        "ename": "str",
        "job": "str",
        "mgr": "int?",
        "hiredate": "str",
        "sal": "number",
        "comm": "number?",
        "deptno": "int",
        "img": "str?"
    },
    "dept": {
        "deptno": "int",
        "dname": "str",
        "loc": "str"
    },
    "expense": {
        "empno": "int",
        "date_time": "str",
        "description": "str",
        "type": "str",
        "count": "int",
        "payment": "number"
    }
}


def valid_type(value, kind):
    if kind.endswith("?"):
        if value is None:
            return True
        kind = kind[:-1]

    if kind == "int":
        return type(value) is int and -(2**31) <= value < 2**31

    if kind == "str":
        return isinstance(value, str)

    if kind == "number":
        if type(value) not in (int, Decimal):
            return False
        number = Decimal(value)
        return (
            number.is_finite()
            and abs(number) < Decimal("10000000000")
            and number == number.quantize(Decimal("0.01"))
        )

    return False


def validate(path, table):
    schema = SCHEMAS[table]
    count = 0

    with open(path, encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            try:
                record = json.loads(line, parse_float=Decimal)

                if not isinstance(record, dict):
                    raise ValueError("Expected a JSON object")

                if set(record) != set(schema):
                    raise ValueError("Unexpected or missing fields")

                for field, kind in schema.items():
                    if not valid_type(record[field], kind):
                        raise ValueError(f"Invalid field: {field}")

            except ValueError as error:
                raise ValueError(
                    f"Line {line_number}: {error}"
                ) from error

            count += 1

    if count == 0:
        raise ValueError("Empty JSONL file")

    return count


def hdfs(*args):
    subprocess.run(["hdfs", "dfs", *args], check=True)


def target_path(table, name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.jsonl", name):
        raise ValueError("Invalid JSONL filename")

    return f"{BASE_DIR.rstrip('/')}/{table}/{name}"


def write_file(table, source, name):
    count = validate(source, table)
    target = target_path(table, name)
    directory = target.rsplit("/", 1)[0]
    staging = f"{directory}/.pending-{uuid.uuid4().hex}"

    hdfs("-ls", directory)

    try:
        hdfs("-put", str(source), staging)
        hdfs("-mv", staging, target)
    finally:
        subprocess.run(
            ["hdfs", "dfs", "-rm", "-f", staging],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

    print(f"SUCCESS: {count} records written to {target}")


def read_file(table, name):
    target = target_path(table, name)

    with tempfile.TemporaryDirectory() as directory:
        local = Path(directory) / "data.jsonl"
        hdfs("-get", target, str(local))
        validate(local, table)
        sys.stdout.write(local.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["validate", "put", "read"])
    parser.add_argument("table", choices=SCHEMAS)
    parser.add_argument("value")
    parser.add_argument("--name")
    args = parser.parse_args()

    try:
        if args.action == "validate":
            count = validate(args.value, args.table)
            print(f"SUCCESS: {count} valid records")

        elif args.action == "put":
            name = args.name or Path(args.value).name
            write_file(args.table, args.value, name)

        else:
            read_file(args.table, args.value)

    except KeyboardInterrupt:
        print("ERROR: Operation interrupted", file=sys.stderr)
        return 130

    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
