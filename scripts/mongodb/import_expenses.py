import argparse
import csv
import sys

from pymongo import ReplaceOne

from mongo_config import DataError, run_operation
from prepare_expenses import prepare_expenses
from reconcile import reconcile_collection


def import_expenses(source, destination):
    # Never import an existing JSONL file. Validate the CSV for every run.
    try:
        documents = prepare_expenses(source, destination)
    except (OSError, ValueError, csv.Error) as error:
        print(f"ERROR: {error}")
        return 1

    def operation(collection, config):
        if not collection.write_concern.acknowledged:
            raise DataError("Import requires acknowledged write concern")
        result = collection.bulk_write(
            [ReplaceOne({"_id": doc["_id"]}, doc, upsert=True)
             for doc in documents],
            ordered=True,
        )
        if not result.acknowledged:
            raise DataError("Import was not acknowledged")
        count = reconcile_collection(collection, documents)
        print(f"Import successful: {count} records reconciled")
        print(f"Target: {config.database}.{config.collection}")

    return run_operation(operation)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    sys.exit(import_expenses(args.source, args.destination))
