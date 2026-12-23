import os
import re
import time
from dataclasses import dataclass

from pymongo import MongoClient
from pymongo.errors import ConfigurationError, ConnectionFailure, OperationFailure, PyMongoError

MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class MongoConfig:
    uri: str
    database: str
    collection: str
    options: dict


def load_config():
    required = ("MONGO_URI", "MONGO_DATABASE", "MONGO_COLLECTION")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise ValueError("Missing configuration: " + ", ".join(missing))
    uri, database, collection = (os.environ[key] for key in required)
    if not uri.startswith(("mongodb://", "mongodb+srv://")):
        raise ValueError("Invalid MongoDB URI format")
    for name in (database, collection):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError("Invalid database or collection name")
    username, password = os.getenv("MONGO_USERNAME"), os.getenv("MONGO_PASSWORD")
    if bool(username) != bool(password):
        raise ValueError("Username and password must be provided together")
    options = dict(timeoutMS=5000, serverSelectionTimeoutMS=3000,
                   connectTimeoutMS=3000, retryReads=False, retryWrites=False)
    if username and password:
        options.update(username=username, password=password,
                       authSource=os.getenv("MONGO_AUTH_SOURCE", database))
    elif os.getenv("MONGO_AUTH_SOURCE"):
        options["authSource"] = os.environ["MONGO_AUTH_SOURCE"]
    return MongoConfig(uri, database, collection, options)


class DataError(Exception):
    """An integrity mismatch, not a transient connection failure."""


def run_operation(operation):
    try:
        config = load_config()
    except ValueError as error:
        print(f"ERROR: {error}")
        return 1
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with MongoClient(config.uri, **config.options) as client:
                client.admin.command("ping")
                db = client[config.database]
                if config.collection not in db.list_collection_names():
                    raise DataError(f"Collection not found: {config.collection}")
                operation(db[config.collection], config)
                return 0
        except DataError as error:
            print(f"ERROR: {error}")
            return 1
        except (ConfigurationError, ValueError):
            print("ERROR: Invalid MongoDB configuration.")
            return 1
        except OperationFailure as error:
            print(f"ERROR: Database operation failed ({type(error).__name__}, code: {error.code}).")
            print("Check credentials, permissions, schema validation and write results.")
            return 1
        except ConnectionFailure:
            print(f"Connection failed. Attempt {attempt}/{MAX_ATTEMPTS}")
            if attempt < MAX_ATTEMPTS:
                time.sleep(attempt)
        except PyMongoError as error:
            print(f"ERROR: MongoDB error: {type(error).__name__}")
            return 1
    print(f"ERROR: MongoDB unavailable after {MAX_ATTEMPTS} attempts.")
    print("Check SSH tunnel, EC2 instance and MongoDB service.")
    return 1
