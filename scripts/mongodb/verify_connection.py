import os
import sys
import time

from pymongo import MongoClient
from pymongo.errors import (
    ConfigurationError,
    ConnectionFailure,
    OperationFailure,
    PyMongoError,
)

MAX_ATTEMPTS = 3


def verify_connection():
    required = ("MONGO_URI", "MONGO_DATABASE", "MONGO_COLLECTION")
    missing = [key for key in required if not os.getenv(key)]

    if missing:
        print("ERROR: Missing configuration: " + ", ".join(missing))
        return 1

    uri = os.environ["MONGO_URI"]
    database = os.environ["MONGO_DATABASE"]
    collection = os.environ["MONGO_COLLECTION"]

    if not uri.startswith(("mongodb://", "mongodb+srv://")):
        print("ERROR: Invalid MongoDB URI format.")
        return 1

    username = os.getenv("MONGO_USERNAME")
    password = os.getenv("MONGO_PASSWORD")

    if bool(username) != bool(password):
        print("ERROR: Username and password must be provided together.")
        return 1

    options = {
        "timeoutMS": 4000,
        "serverSelectionTimeoutMS": 3000,
        "connectTimeoutMS": 3000,
        "retryReads": False,
        "retryWrites": False,
    }

    if username and password:
        options.update(
            username=username,
            password=password,
            authSource=os.getenv("MONGO_AUTH_SOURCE", database),
        )

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with MongoClient(uri, **options) as client:
                client.admin.command("ping")

                db = client[database]

                if collection not in db.list_collection_names():
                    print(f"ERROR: Collection not found: {collection}")
                    return 1

                count = db[collection].count_documents({})

                print("MongoDB connection: SUCCESS")
                print(f"Database: {database}")
                print(f"Collection: {collection}")
                print(f"Record count: {count}")
                return 0

        except (ConfigurationError, ValueError):
            print("ERROR: Invalid MongoDB configuration.")
            return 1

        except OperationFailure as error:
            print(f"ERROR: Database operation failed (code: {error.code}).")
            print("Check credentials and database permissions.")
            return 1

        except ConnectionFailure:
            print(f"Connection failed. Attempt {attempt}/{MAX_ATTEMPTS}")

            if attempt < MAX_ATTEMPTS:
                time.sleep(attempt)

        except PyMongoError as error:
            print(f"ERROR: MongoDB error: {type(error).__name__}")
            return 1

    print("ERROR: MongoDB unavailable after 3 attempts.")
    print("Check SSH tunnel, EC2 instance and MongoDB service.")
    return 1


if __name__ == "__main__":
    sys.exit(verify_connection())
