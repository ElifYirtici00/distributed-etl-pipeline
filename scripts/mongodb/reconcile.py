from mongo_config import DataError
from prepare_expenses import EXPECTED_COUNT, FIELDS


def verify_count(collection):
    count = collection.count_documents({})
    if count != EXPECTED_COUNT:
        raise DataError(f"Record count mismatch: expected {EXPECTED_COUNT}, found {count}")
    return count


def reconcile_documents(expected, actual):
    expected_by_id = {doc["_id"]: doc for doc in expected}
    actual_by_id = {doc["_id"]: doc for doc in actual}
    missing = expected_by_id.keys() - actual_by_id.keys()
    unexpected = actual_by_id.keys() - expected_by_id.keys()
    changed = []
    for key in expected_by_id.keys() & actual_by_id.keys():
        before, after = expected_by_id[key], actual_by_id[key]
        if any(
            field not in after
            or type(before[field]) is not type(after[field])
            or before[field] != after[field]
            for field in FIELDS
        ):
            changed.append(key)
    print(f"Reconciliation: missing={len(missing)}, unexpected={len(unexpected)}, changed={len(changed)}")
    if missing or unexpected or changed:
        raise DataError("Document reconciliation failed; check source and persisted data")
    return len(actual_by_id)


def reconcile_collection(collection, expected):
    count = reconcile_documents(expected, list(collection.find({})))
    persisted = verify_count(collection)
    if count != persisted:
        raise DataError("Collection changed during reconciliation; retry without concurrent writers")
    return persisted
