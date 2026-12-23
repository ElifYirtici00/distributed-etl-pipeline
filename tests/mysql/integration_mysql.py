"""Explicit opt-in. Use a fresh, dedicated MySQL database with init_schema.sql."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "mysql"))
import load


def check_counts(cfg, expected):
    # A different connection sees only committed data.
    with load.mysql.connect(**cfg) as db, db.cursor() as cur:
        cur.execute("SELECT (SELECT COUNT(*) FROM dept), (SELECT COUNT(*) FROM emp)")
        actual = cur.fetchone()
        if actual != expected:
            raise AssertionError(f"expected {expected}, got {actual}")
        return actual


def rejected(cfg, tables, code, counts):
    try:
        load.run(cfg, tables, False)
    except RuntimeError as exc:
        if not isinstance(exc.__cause__, load.mysql.Error) or exc.__cause__.errno != code:
            raise
    else:
        raise AssertionError(f"expected MySQL error {code}")
    print(f"PASS errno={code} committed(dept,emp)={check_counts(cfg, counts)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, type=Path)
    args = parser.parse_args()
    cfg = load.settings()
    if cfg["database"] != "swe307_pr7_test" or cfg["host"] != "127.0.0.1":
        sys.exit("Use only the local swe307_pr7_test database")
    tables = load.batch(args.dir)
    check_counts(cfg, (0, 0))
    with load.mysql.connect(**cfg) as db, db.cursor() as cur:
        cur.execute("SELECT VERSION(), @@foreign_key_checks")
        version, checks = cur.fetchone()
        if checks != 1:
            raise AssertionError("Foreign key checks disabled")
        print(f"MySQL {version}, Connector/Python {load.mysql.__version__}")

    # Corrupt the final employee AFTER validation to exercise InnoDB itself.
    dept, emp = tables
    last = next(reversed(emp))
    for index, label, keys in [(7, "deptno", dept), (3, "mgr", emp)]:
        row = list(emp[last])
        row[index] = next(i for i in range(1, len(keys) + 2) if i not in keys)
        print(f"invalid {label} on employee 14", end=": ")
        rejected(cfg, (dept, {**emp, last: tuple(row)}), 1452, (0, 0))

    load.run(cfg, tables, False)
    print("PASS commit", check_counts(cfg, (4, 14)))
    print("duplicate", end=": ")
    rejected(cfg, tables, 1062, (4, 14))
    load.run(cfg, tables, True)
    print("PASS full verification after duplicate")


if __name__ == "__main__":
    main()
