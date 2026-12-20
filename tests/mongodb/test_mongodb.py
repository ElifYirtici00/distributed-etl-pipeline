from decimal import Decimal
import json
import os
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from pymongo.errors import ConnectionFailure, OperationFailure

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "scripts/mongodb")
)

from prepare_expenses import prepare_expenses
from verify_connection import verify_connection
from import_expenses import import_expenses
from mongo_config import DataError
from reconcile import reconcile_documents


HEADER = "empno, date_time, description, type, count, payment\n"
ROW = "7521, 2025-12-10T11:20:34.735836515, Cinema, Entertainment, 2, 80.00\n"


class TestExpensePreparation(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.source = Path(self.directory.name) / "expense.csv"
        self.output = Path(self.directory.name) / "expense.jsonl"

    def tearDown(self):
        self.directory.cleanup()

    def prepare(self, content):
        self.source.write_text(content, encoding="utf-8")
        prepare_expenses(self.source, self.output, 1)

    def test_whitespace_cleaning(self):
        self.prepare(HEADER + ROW)
        document = json.loads(self.output.read_text())
        self.assertEqual(document["description"], "Cinema")
        self.assertEqual(document["type"], "Entertainment")

    def test_data_types(self):
        self.prepare(HEADER + ROW)
        document = json.loads(self.output.read_text())
        self.assertIsInstance(document["empno"], int)
        self.assertIsInstance(document["count"], int)
        self.assertEqual(document["payment"], {"$numberDecimal": "80.00"})

    def test_deterministic_id(self):
        self.prepare(HEADER + ROW)
        first = self.output.read_text()

        self.prepare(HEADER + ROW)
        self.assertEqual(first, self.output.read_text())

    def test_duplicate_record(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER + ROW + ROW)

    def test_invalid_header(self):
        with self.assertRaises(ValueError):
            self.prepare("wrong,header\n" + ROW)

    def test_missing_field(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER + ROW.replace("Cinema", ""))

    def test_invalid_count(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER + ROW.replace(", 2,", ", -2,"))

    def test_invalid_payment(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER + ROW.replace("80.00", "invalid"))

    def test_invalid_timestamp(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER + ROW.replace(
                "2025-12-10T11:20:34.735836515", "invalid-date"
            ))

    def test_empty_dataset(self):
        with self.assertRaises(ValueError):
            self.prepare(HEADER)


class TestMongoConnection(unittest.TestCase):

    CONFIG = {
        "MONGO_URI": "mongodb://localhost:27017",
        "MONGO_DATABASE": "distributed_etl",
        "MONGO_COLLECTION": "expenses",
    }

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_configuration(self):
        self.assertEqual(verify_connection(), 1)

    @patch.dict(os.environ, {
        **CONFIG, "MONGO_URI": "invalid-uri"
    }, clear=True)
    def test_invalid_uri(self):
        self.assertEqual(verify_connection(), 1)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("mongo_config.time.sleep")
    @patch("mongo_config.MongoClient")
    def test_bounded_retry(self, client, sleep):
        client.side_effect = ConnectionFailure("Unavailable")
        self.assertEqual(verify_connection(), 1)
        self.assertEqual(client.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("mongo_config.MongoClient")
    def test_authentication_failure(self, client):
        client.side_effect = OperationFailure(
            "Authentication failed", code=18
        )
        self.assertEqual(verify_connection(), 1)
        self.assertEqual(client.call_count, 1)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("mongo_config.MongoClient")
    def test_missing_collection(self, client):
        database = client.return_value.__enter__.return_value \
            .__getitem__.return_value
        database.list_collection_names.return_value = []

        self.assertEqual(verify_connection(), 1)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("mongo_config.MongoClient")
    def test_successful_connection(self, client):
        database = client.return_value.__enter__.return_value \
            .__getitem__.return_value

        database.list_collection_names.return_value = ["expenses"]

        database.__getitem__.return_value \
            .count_documents.return_value = 176

        self.assertEqual(verify_connection(), 0)



class TestReviewRegressions(unittest.TestCase):
    @staticmethod
    def dataset(count):
        return HEADER + "".join(
            ROW.replace("735836515", f"{i:09d}") for i in range(count)
        )

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.source = Path(self.directory.name) / "source.csv"
        self.output = Path(self.directory.name) / "output.jsonl"

    def tearDown(self):
        self.directory.cleanup()

    def test_exact_dataset_size(self):
        self.source.write_text(self.dataset(176), encoding="utf-8")
        self.assertEqual(len(prepare_expenses(self.source, self.output)), 176)

    def test_incomplete_and_oversized_dataset(self):
        for count in (175, 177):
            with self.subTest(count=count):
                self.source.write_text(self.dataset(count), encoding="utf-8")
                self.output.write_text("stale")
                with self.assertRaisesRegex(ValueError, "completeness"):
                    prepare_expenses(self.source, self.output)
                self.assertFalse(self.output.exists())

    def test_int32_limits(self):
        self.source.write_text(HEADER + ROW.replace("7521", "2147483647").replace(", 2,", ", 2147483647,"))
        self.assertEqual(prepare_expenses(self.source, self.output, 1)[0]["count"], 2147483647)
        for row in (ROW.replace("7521", "2147483648"),
                    ROW.replace(", 2,", ", 2147483648,")):
            self.source.write_text(HEADER + row)
            with self.assertRaisesRegex(ValueError, "Int32"):
                prepare_expenses(self.source, self.output, 1)

    def test_decimal128_constraints(self):
        for value in ("1E+6145", "1E-6177", "1.1234567890123456789012345678901234", "NaN", "Infinity"):
            with self.subTest(value=value):
                self.source.write_text(HEADER + ROW.replace("80.00", value))
                with self.assertRaises(ValueError):
                    prepare_expenses(self.source, self.output, 1)
        self.source.write_text(HEADER + ROW.replace("80.00", "1E+6144"))
        self.assertEqual(prepare_expenses(self.source, self.output, 1)[0]["payment"].to_decimal(), Decimal("1E+6144"))

    def test_failed_publish_leaves_no_artifact(self):
        self.source.write_text(self.dataset(176))
        self.output.write_text("stale")
        with patch("prepare_expenses.os.replace", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                prepare_expenses(self.source, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.glob(".expense-*.tmp")), [])

    @patch("import_expenses.run_operation")
    def test_import_never_uses_stale_output(self, run):
        self.source.write_text(self.dataset(175))
        self.output.write_text("stale")
        self.assertEqual(import_expenses(self.source, self.output), 1)
        run.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_reconciliation_missing_unexpected_changed(self):
        self.source.write_text(self.dataset(176))
        expected = prepare_expenses(self.source, self.output)
        self.assertEqual(reconcile_documents(expected, expected), 176)
        extra = dict(expected[0], _id="unexpected")
        changed = dict(expected[0], count=9)
        wrong_type = dict(expected[0], count=2.0)
        for actual in (expected[1:], [extra] + expected[1:],
                       [changed] + expected[1:], [wrong_type] + expected[1:],
                       [dict(expected[0], payment="80.00")] + expected[1:]):
            with self.assertRaises(DataError):
                reconcile_documents(expected, actual)

    @patch.dict(os.environ, TestMongoConnection.CONFIG, clear=True)
    @patch("mongo_config.MongoClient")
    def test_wrong_persisted_count(self, client):
        db = client.return_value.__enter__.return_value.__getitem__.return_value
        db.list_collection_names.return_value = ["expenses"]
        for count in (0, 175, 177):
            db.__getitem__.return_value.count_documents.return_value = count
            self.assertEqual(verify_connection(), 1)

    @patch.dict(os.environ, {**TestMongoConnection.CONFIG, "MONGO_DATABASE": "another_db", "MONGO_COLLECTION": "another_collection"}, clear=True)
    @patch("mongo_config.MongoClient")
    def test_import_and_verify_configurable_target(self, client):
        self.source.write_text(self.dataset(176))
        expected = prepare_expenses(self.source, self.output)
        connection = client.return_value.__enter__.return_value
        db = connection.__getitem__.return_value
        db.list_collection_names.return_value = ["another_collection"]
        collection = db.__getitem__.return_value
        collection.find.return_value = expected
        collection.count_documents.return_value = 176
        collection.bulk_write.return_value.acknowledged = True
        self.assertEqual(import_expenses(self.source, self.output), 0)
        connection.__getitem__.assert_called_with("another_db")
        db.__getitem__.assert_called_with("another_collection")
        self.assertEqual(len(collection.bulk_write.call_args.args[0]), 176)
        self.assertEqual(verify_connection(self.source), 0)
        collection.find.return_value = [dict(expected[0], description="corrupted")] + expected[1:]
        self.assertEqual(import_expenses(self.source, self.output), 1)
        self.assertEqual(verify_connection(self.source), 1)

    @patch.dict(os.environ, TestMongoConnection.CONFIG, clear=True)
    @patch("mongo_config.MongoClient")
    def test_write_failure_fails_immediately(self, client):
        self.source.write_text(self.dataset(176))
        db = client.return_value.__enter__.return_value.__getitem__.return_value
        db.list_collection_names.return_value = ["expenses"]
        db.__getitem__.return_value.bulk_write.side_effect = OperationFailure("validation", code=121)
        self.assertEqual(import_expenses(self.source, self.output), 1)
        self.assertEqual(client.call_count, 1)


if __name__ == "__main__":
    unittest.main()
