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
        prepare_expenses(self.source, self.output)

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
    @patch("verify_connection.time.sleep")
    @patch("verify_connection.MongoClient")
    def test_bounded_retry(self, client, sleep):
        client.side_effect = ConnectionFailure("Unavailable")
        self.assertEqual(verify_connection(), 1)
        self.assertEqual(client.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("verify_connection.MongoClient")
    def test_authentication_failure(self, client):
        client.side_effect = OperationFailure(
            "Authentication failed", code=18
        )
        self.assertEqual(verify_connection(), 1)
        self.assertEqual(client.call_count, 1)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("verify_connection.MongoClient")
    def test_missing_collection(self, client):
        database = client.return_value.__enter__.return_value \
            .__getitem__.return_value
        database.list_collection_names.return_value = []

        self.assertEqual(verify_connection(), 1)

    @patch.dict(os.environ, CONFIG, clear=True)
    @patch("verify_connection.MongoClient")
    def test_successful_connection(self, client):
        database = client.return_value.__enter__.return_value \
            .__getitem__.return_value

        database.list_collection_names.return_value = ["expenses"]

        database.__getitem__.return_value \
            .count_documents.return_value = 176

        self.assertEqual(verify_connection(), 0)


if __name__ == "__main__":
    unittest.main()
