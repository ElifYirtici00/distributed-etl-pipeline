"""One atomic initial import of the SWE307 employee dataset."""
import argparse
import csv
import os
from pathlib import Path
import re
import sys
from datetime import datetime
from decimal import Decimal

import mysql.connector as mysql

DEPT = "deptno,dname,loc"
EMP = "empno,ename,job,mgr,hiredate,sal,comm,deptno,img"


def settings():
    cfg = {}
    for field in ("host", "database", "user", "password"):
        key = "MYSQL_" + field.upper()
        value = os.getenv(key)
        if not value or not value.strip():
            raise ValueError(f"Missing {key}")
        cfg[field] = value
    for key, field, default, limit in [
        ("MYSQL_PORT", "port", "3306", 65535),
        ("MYSQL_TIMEOUT", "connection_timeout", "5", 120),
    ]:
        value = os.getenv(key, default)
        if not re.fullmatch("[0-9]{1,5}", value) or not 1 <= int(value) <= limit:
            raise ValueError(f"Invalid {key}")
        cfg[field] = int(value)
    ca = os.getenv("MYSQL_SSL_CA")
    if ca:
        if not Path(ca).is_file():
            raise ValueError("Invalid MYSQL_SSL_CA")
        cfg.update(ssl_ca=ca, ssl_verify_cert=True, ssl_verify_identity=True)
    elif cfg["host"] not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Remote host requires MYSQL_SSL_CA")
    return dict(cfg, autocommit=False, sql_mode="STRICT_ALL_TABLES",
                charset="utf8mb4", raise_on_warnings=True)


def identifier(s):
    if not re.fullmatch("[0-9]{1,10}", s) or not 1 <= int(s) <= 2147483647:
        raise ValueError("invalid ID")
    return int(s)


def money(s):
    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?", s):
        raise ValueError("invalid amount")
    return Decimal(s)


def rows(path, header):
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != header.split(","):
            raise ValueError(f"{path}: incorrect header")
        for fields in reader:
            try:
                data = [s.strip() for s in fields]
                if header == DEPT:
                    key, name, loc = data
                    row = (identifier(key), name, loc)
                else:
                    key, name, job, mgr, hired, sal, comm, dept, img = data
                    row = (identifier(key), name, job, identifier(mgr) if mgr else None,
                           datetime.strptime(hired, "%d-%b-%Y").date(), money(sal),
                           money(comm) if comm else None, identifier(dept), img)
                if "" in row or row[0] in result:
                    raise ValueError("empty field or duplicate key")
                result[row[0]] = row
            except ValueError as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    if not result:
        raise ValueError(f"{path}: no data")
    return result


def batch(folder):
    departments = rows(folder / "dept.csv", DEPT)
    pending = rows(folder / "emp.csv", EMP)
    # Both load and --verify require the complete SWE307 snapshot.
    for filename, records, expected in (("dept.csv", departments, 4), ("emp.csv", pending, 14)):
        if len(records) != expected:
            raise ValueError(f"{filename}: expected {expected} rows, got {len(records)}")
    employees = {}
    while pending:
        ready = [r for r in pending.values() if r[3] is None or r[3] in employees]
        if not ready:
            raise ValueError(f"Missing manager or cycle at empno={min(pending)}")
        for row in ready:
            if row[7] not in departments:
                raise ValueError(f"Unknown department at empno={row[0]}")
            employees[row[0]] = pending.pop(row[0])
    return departments, employees


def run(config, tables, verify):
    stage = "connect"
    try:
        with mysql.connect(**config) as db:
            try:
                stage = "transaction"
                db.start_transaction()
                with db.cursor() as cur:
                    for table, columns, records in zip(("dept", "emp"), (DEPT, EMP), tables):
                        # Only internal constants supply identifiers. Bind all CSV values.
                        if not verify:
                            marks = ",".join(["%s"] * len(columns.split(",")))
                            sql = f"INSERT INTO {table} ({columns}) VALUES ({marks})"
                            for key, row in records.items():
                                stage = f"insert {table} ID={key}"
                                cur.execute(sql, row)
                        stage = f"read {table}"
                        cur.execute(f"SELECT {columns} FROM {table} ORDER BY 1")
                        if cur.fetchall() != sorted(records.values()):
                            raise ValueError(f"{table}: database and CSV differ")
                stage = "commit (outcome uncertain on disconnect, run --verify)"
                db.commit()
                stage = "close"
            except Exception:
                try:
                    db.rollback()
                except mysql.Error as error:
                    print(f"Rollback unconfirmed ({error.errno})", file=sys.stderr)
                raise
    except mysql.Error as exc:
        raise RuntimeError(f"{stage}: MySQL error {exc.errno} ({exc.sqlstate})") from exc


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, default=Path(__file__).parent)
    parser.add_argument("--verify", action="store_true", help="read only")
    args = parser.parse_args()
    try:
        config = settings()
        tables = batch(args.dir)
        run(config, tables, args.verify)
        print("Verified" if args.verify else "Committed", "dept=%d emp=%d" %
              (len(tables[0]), len(tables[1])))
    except (ValueError, OSError, csv.Error, RuntimeError) as error:
        sys.exit(f"ERROR: {error}")
