import argparse
import csv
import sys

from mongo_config import run_operation
from prepare_expenses import read_expenses
from reconcile import reconcile_collection, verify_count


def verify_connection(source=None):
    try:
        expected = read_expenses(source) if source is not None else None
    except (OSError, ValueError, csv.Error) as error:
        print(f"ERROR: {error}")
        return 1

    def operation(collection, config):
        count = (reconcile_collection(collection, expected)
                 if expected is not None else verify_count(collection))
        print("MongoDB connection: SUCCESS")
        print(f"Database: {config.database}")
        print(f"Collection: {config.collection}")
        print(f"Record count: {count}")

    return run_operation(operation)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="Reconcile persisted documents against original CSV")
    args = parser.parse_args()
    sys.exit(verify_connection(args.source))
