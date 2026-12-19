# AWS EC2 and MongoDB Integration

## 1. Overview

MongoDB is deployed on an AWS EC2 instance as an expense
data source for the distributed ETL pipeline.

The integration includes CSV preprocessing, document mapping,
schema validation, idempotent imports, configurable connectivity,
and bounded connection retries.

## 2. Deployment Configuration

| Component | Configuration |
|---|---|
| Cloud platform | AWS EC2 |
| Region | eu-central-1 |
| Operating system | Ubuntu Server 24.04 LTS |
| Instance type | t3.small |
| Storage | 20 GiB encrypted gp3 |
| MongoDB | Community Edition 8.0.40 |
| MongoDB Shell | 2.14.4 |
| Database | distributed_etl |
| Collection | expenses |

The EC2 host address and credentials are deployment-specific
and must not be committed.

## 3. Architecture

expense.csv
    -> CSV validation and cleaning
    -> Extended JSON documents
    -> MongoDB on AWS EC2
    -> Apache NiFi
    -> downstream Hadoop/Hive processing

Local clients connect through an SSH tunnel. MongoDB
listens on 127.0.0.1:27017 and is not exposed publicly.

The MongoDB deployment and source data are available.
The complete NiFi/Hadoop/Hive flow is integrated separately
by the responsible team members.

## 4. AWS Setup

1. Launch an Ubuntu 24.04 LTS EC2 instance.
2. Select a suitable instance type based on available credits
   and expected workload.
3. Configure encrypted EBS storage.
4. Create an SSH key pair.
5. Permit SSH connections only from authorized source IPs.
6. Do not expose MongoDB port 27017 to the public internet.

Check AWS pricing, credit availability and service eligibility
before provisioning or changing resources.

## 5. MongoDB Installation

```bash
sudo apt-get update
sudo apt-get install -y gnupg curl

curl -fsSL https://pgp.mongodb.com/server-8.0.asc | \
sudo gpg -o /usr/share/keyrings/mongodb-server-8.0.gpg --dearmor

echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/8.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-8.0.list

sudo apt-get update
sudo apt-get install -y mongodb-org

sudo systemctl enable --now mongod
sudo systemctl status mongod --no-pager
```

## 6. Authentication and Permissions

Connect to a fresh local MongoDB installation with mongosh.

Create the administrator:

```javascript
use admin

db.createUser({
    user: "etl_admin",
    pwd: passwordPrompt(),
    roles: [
        { role: "userAdminAnyDatabase", db: "admin" },
        { role: "dbAdmin", db: "distributed_etl" }
    ]
})
```

Create the ETL user:

```javascript
use distributed_etl

db.createUser({
    user: "etl_user",
    pwd: passwordPrompt(),
    roles: [
        { role: "readWrite", db: "distributed_etl" }
    ]
})
```

Use a separate read-only user when a pipeline component
only needs to extract documents.

Enable authentication in /etc/mongod.conf:

```yaml
net:
  port: 27017
  bindIp: 127.0.0.1

security:
  authorization: enabled
```

Restart MongoDB:

```bash
sudo systemctl restart mongod
```

Never share the administrator password or private SSH keys.
Each authorized team member should receive separate,
appropriately restricted access.

## 7. Document Mapping

| Field | BSON type | Required |
|---|---|---|
| _id | String | Yes |
| empno | Int32 | Yes |
| date_time | String | Yes |
| description | String | Yes |
| type | String | Yes |
| count | Int32 | Yes |
| payment | Decimal128 | Yes |

The identifier is constructed as empno:date_time.

Employee numbers are not unique on their own.
The compound source identifier distinguishes expense events.

Timestamps retain their original nanosecond precision as strings.
Payments use Decimal128 to preserve decimal precision.

The preprocessing script strips leading and trailing whitespace
from headers and values while preserving internal spaces.

Invalid headers, missing fields, invalid data types, malformed
timestamps and duplicate identifiers are rejected before import.

## 8. Schema Initialization

Transfer scripts/mongodb/init_schema.js to the MongoDB host.

```bash
mongosh --host 127.0.0.1 \
-u etl_admin \
--authenticationDatabase admin \
distributed_etl -p \
--file ~/init_schema.js
```

Set MONGO_COLLECTION to override the default collection name.

The script creates a new collection or updates the schema
of an existing collection.

Strict validation rejects documents that fail schema rules.

## 9. Expense Data Preparation

```bash
python scripts/mongodb/prepare_expenses.py \
/path/to/expense.csv \
/tmp/expense.jsonl
```

The input dataset contains 176 expense records.

Observed preparation results:

- Validated records: 176
- Unique identifiers: 176

Transfer the generated JSONL file securely to the EC2 host.

```bash
scp -i /path/to/private-key.pem \
/tmp/expense.jsonl \
ubuntu@EC2_HOST:~/
```

Raw data and generated files should only be shared through
approved team channels.

## 10. Idempotent MongoDB Import

On the MongoDB server:

```bash
mongoimport \
  --host 127.0.0.1 \
  --port 27017 \
  --username etl_user \
  --authenticationDatabase distributed_etl \
  --db distributed_etl \
  --collection expenses \
  --type json \
  --file ~/expense.jsonl \
  --mode upsert \
  --upsertFields _id \
  --stopOnError
```

Enter the password interactively.

Upsert mode prevents repeated imports from creating duplicate
documents with the same identifier. Matching documents may be
replaced with their latest imported representation.

Import errors stop the operation. An import is not atomic:
some records may have been written before a failure.

Inspect the error, fix the underlying problem, then retry
the same idempotent import. Do not retry validation or
authentication failures without correcting them first.

## 11. Environment Configuration

| Variable | Description |
|---|---|
| MONGO_URI | MongoDB connection URI |
| MONGO_DATABASE | Target database |
| MONGO_COLLECTION | Target collection |
| MONGO_USERNAME | Optional separately supplied username |
| MONGO_PASSWORD | Optional separately supplied password |
| MONGO_AUTH_SOURCE | Authentication database |

See scripts/mongodb/.env.example for a configuration template.

Environment variables must be exported or supplied by the
deployment environment. The verification script does not
automatically load dotenv files.

Never commit actual passwords, private keys or secret-bearing URIs.

## 12. Local Verification through SSH

Create an SSH tunnel from an authorized client:

```bash
ssh -fN \
-o ExitOnForwardFailure=yes \
-o ServerAliveInterval=30 \
-o ServerAliveCountMax=3 \
-i /path/to/private-key.pem \
-L 127.0.0.1:37017:127.0.0.1:27017 \
ubuntu@EC2_HOST
```

Install the Python dependencies:

```bash
pip install -r scripts/mongodb/requirements.txt
```

Configure environment variables:

```bash
export MONGO_URI='mongodb://127.0.0.1:37017/?directConnection=true'
export MONGO_DATABASE='distributed_etl'
export MONGO_COLLECTION='expenses'
export MONGO_USERNAME='etl_user'
export MONGO_AUTH_SOURCE='distributed_etl'

read -rs -p "MongoDB Password: " MONGO_PASSWORD
echo
export MONGO_PASSWORD
```

Run:

```bash
python scripts/mongodb/verify_connection.py
```

Expected result:

```text
MongoDB connection: SUCCESS
Database: distributed_etl
Collection: expenses
Record count: 176
```

The connection verifier uses a maximum of three attempts,
connection and operation timeouts, and bounded retry delays.

Authentication errors and invalid configuration fail immediately.
Missing collections are reported rather than treated as empty data.

## 13. Apache NiFi Integration Contract

Use a MongoDBControllerService with a compatible MongoDB
read processor, such as GetMongoRecord or GetMongo.

- Mongo database: distributed_etl
- Mongo collection: expenses
- Query: {}
- Expected source record count: 176

Use deployment-specific connection settings.
Configure passwords with sensitive parameters.

The date_time field must preserve its original precision.
Map payment to a decimal-compatible downstream representation.

Depending on the NiFi processor and record writer, Decimal128
may require conversion from MongoDB Extended JSON before
loading data into Hive.

The SSH tunnel address applies to the client host where the
tunnel is running, not automatically to another machine or
a Docker container.

The NiFi flow and team access configuration still require
integration and end-to-end validation.

## 14. Automated Tests

```bash
python -m unittest discover \
-s tests/mongodb \
-p "test_*.py" \
-v
```

Observed results: 16 passing tests.

The unit tests cover input validation, whitespace cleaning,
data types, deterministic identifiers, duplicate detection,
configuration errors, authentication errors, missing collections
and bounded connection retries.

MongoDB client operations are mocked in these unit tests.

## 15. Deployment Verification Results

| Verification | Result |
|---|---|
| MongoDB service running | PASS |
| Unauthorized read rejected | PASS |
| Authenticated connection | PASS |
| Document insert and read | PASS |
| Duplicate identifier rejected | PASS |
| Test record deletion | PASS |
| Local-only MongoDB listener | PASS |
| CSV preparation | 176 valid records |
| Initial import | 176 documents, 0 failures |
| Repeated import | 176 total documents |
| Malformed document rejected | PASS |
| Remote connection through SSH | PASS |
| Connection failure with bounded retry | PASS |
| Record count after recovery | 176 |
| Automated unit tests | 16 passed |

## 16. Operations and Troubleshooting

Check MongoDB:

```bash
sudo systemctl status mongod --no-pager
sudo journalctl -u mongod -n 50 --no-pager
```

Check the local tunnel:

```bash
ss -lntp | grep 37017
```

If the tunnel disconnects, reconnect before retrying.
If authentication fails, verify credentials and authSource.
If validation fails, correct the input data.

Stop the EC2 instance when extended downtime is expected.
EBS storage can continue consuming credits while stopped.

The assigned public IP may change after stopping and
starting the instance. Update deployment configuration accordingly.

Back up required data before terminating the EC2 instance.

## References

- https://www.mongodb.com/docs/v8.0/tutorial/install-mongodb-on-ubuntu/
- https://www.mongodb.com/docs/database-tools/mongoimport/
- https://nifi.apache.org/components/org.apache.nifi.mongodb.MongoDBControllerService/
- https://nifi.apache.org/components/org.apache.nifi.processors.mongodb.GetMongoRecord/
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/EC2_GetStarted.html
