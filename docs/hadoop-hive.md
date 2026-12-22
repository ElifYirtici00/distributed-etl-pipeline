# Hadoop HDFS and Hive Integration

## Overview

This component provides distributed file storage and SQL
access for the ETL pipeline.

Apache NiFi transfers data from MySQL and MongoDB into
HDFS as JSON Lines. Apache Hive exposes the stored data
through external tables without duplicating the files.

## Tested Environment

- Ubuntu 26.04.1 LTS (WSL2)
- OpenJDK 8
- Apache Hadoop 3.3.6
- Apache Hive 4.0.1
- Python 3.14
- Embedded Derby Metastore
- HiveServer2 and Beeline
- Single-node pseudo-distributed Hadoop

These versions are used for an isolated educational
environment, not a public production deployment.

## Data Layout

Default Hive database: `swe307_26`

Default HDFS base directory:

```text
/user/hive/warehouse/big25/
    emp/
    dept/
    expense/
    errors/
```

Each data directory contains JSON Lines files with one
JSON object per line. Numeric values must be JSON numbers,
and missing nullable values must be represented as null.

No partitioning is used because the project dataset is small.

The Hive tables are EXTERNAL so their metadata can be managed
independently of the underlying HDFS files.

The expense JSON field is named `count`. The analytics
component may expose it as `item_count` through a view.

Monetary fields use DECIMAL(12,2).

## Installation

Install OpenJDK 8 and download the designated Hadoop and
Hive binary releases from the official Apache archive.

Extract both distributions and configure JAVA_HOME,
HADOOP_HOME, HIVE_HOME, HADOOP_CONF_DIR and PATH.

Configuration examples are available under:

`scripts/hadoop-hive/config/`

From the repository root, after configuring these variables:

```bash
mkdir -p ~/hadoop-data/{namenode,datanode}
mkdir -p ~/hive-data

cp scripts/hadoop-hive/config/core-site.xml.example \
    "$HADOOP_CONF_DIR/core-site.xml"

sed "s|@HOME@|$HOME|g" \
    scripts/hadoop-hive/config/hdfs-site.xml.template \
    > "$HADOOP_CONF_DIR/hdfs-site.xml"

sed "s|@HOME@|$HOME|g" \
    scripts/hadoop-hive/config/hive-site.xml.template \
    > "$HIVE_HOME/conf/hive-site.xml"

cp scripts/hadoop-hive/config/hive-env.sh.example \
    "$HIVE_HOME/conf/hive-env.sh"
```

Initialize the NameNode only on a new installation:

```bash
hdfs namenode -format -nonInteractive
```

Never reformat an existing NameNode containing data.

Start HDFS:

```bash
hdfs --daemon start namenode
hdfs --daemon start datanode
hdfs dfsadmin -report
```

Prepare the Hive directories:

```bash
hdfs dfs -mkdir -p /tmp /user/$USER
hdfs dfs -chmod 1777 /tmp
```

Initialize the Derby schema once:

```bash
schematool -dbType derby -initSchema
```

Start HiveServer2:

```bash
nohup hiveserver2 > ~/hive-data/hiveserver2.log 2>&1 &
```

Wait until port 10000 is listening, then run:

```bash
./scripts/hadoop-hive/setup_hdfs.sh
```

The setup script creates the HDFS directories and Hive
external tables. Existing tables and files are preserved.

## Configuration

The setup supports the following environment variables:

- HDFS_BASE_DIR: HDFS data directory
- HIVE_DB: target Hive database
- HIVE_JDBC_URL: HiveServer2 JDBC endpoint
- HIVE_USER: Hive connection username

Private endpoints, SSH keys, credentials and invitation
links must not be committed to source control.

## NiFi Integration

NiFi runs on a separate WSL2 machine.

The connection uses a private Tailscale network
and a restricted SSH tunnel. HDFS services remain bound
to the local interface.

An example client tunnel is:

```bash
ssh -NT -p 2222 \
  -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:9000:127.0.0.1:9000 \
  -L 127.0.0.1:9866:127.0.0.1:9866 \
  nifi_tunnel@TAILSCALE_HOST
```

Replace TAILSCALE_HOST with the privately shared endpoint.

After establishing the tunnel, configure the NiFi Hadoop
client to use `hdfs://localhost:9000`.

The NiFi operating identity must have write permissions
on the relevant HDFS directories.

Invalid records must be routed to the errors directory
rather than being mixed with valid table data.

Hadoop uses simple authentication in this educational
environment. It is not equivalent to Kerberos-based
production authentication.

## Independent HDFS I/O Utility

The Python utility supports JSONL validation, HDFS uploads
and validated reads.

```bash
python3 scripts/hadoop-hive/hdfs_io.py --help
```

Uploads are validated before transfer and initially written
to a hidden staging file. The final filename becomes visible
after a successful rename.

Duplicate files are rejected. Failed operations return a
non-zero exit status.

The utility is an independent verification tool and does
not replace NiFi's ETL processors.

## Verification

Run the isolated automated test suite:

```bash
./tests/hadoop-hive/integration_test.sh
```

Verified result: ALL 12 TESTS PASSED.

1. HDFS and Hive setup
2. Employee HDFS round-trip
3. Department HDFS round-trip
4. Expense HDFS round-trip
5. Hive JOIN
6. Malformed JSON rejection
7. Invalid schema rejection
8. Missing HDFS file
9. Duplicate file rejection
10. HDFS permission denial
11. Simulated incomplete upload ignored by Hive
12. Simulated HDFS connectivity failure

Tests use a separate database and HDFS directory with
synthetic records. Production table data is not modified.

## Troubleshooting and Recovery

- Connection refused: verify NameNode, DataNode, HiveServer2
  and SSH tunnel status.
- Permission denied: verify the client's HDFS identity and
  directory permissions.
- Missing path: run the setup script and check configuration.
- Malformed records: validate the JSONL schema and route
  rejected records separately.
- Interrupted upload: inspect hidden staging files and
  remove abandoned files before retrying.
- Duplicate output: do not blindly overwrite existing files.
- Java heap errors: configure a 3 GB heap in hive-env.sh.
- MapredLocalTask errors: disable hive.auto.convert.join.
- For the current small dataset, mapreduce.task.io.sort.mb
  is configured to 32.
- SLF4J multiple binding warnings were observed but did not
  prevent successful execution.

## Integration Status

Status: COMPLETED AND VERIFIED (2026-12-22).

Local HDFS/Hive setup, JSONL read/write, joins and all
12 automated tests are verified.

Live cross-machine NiFi data transfer from MySQL and
MongoDB to HDFS and Hive has been successfully verified.

### Record Reconciliation

| Dataset | Expected | HDFS | Hive | Status |
|---|---:|---:|---:|---|
| Employees | 14 | 14 | 14 | PASS |
| Departments | 4 | 4 | 4 | PASS |
| Expenses | 176 | 176 | 176 | PASS |
| Total | 194 | 194 | 194 | PASS |

- All 194 records contain valid JSON.
- The HDFS errors directory contains no rejected records.
- All 176 expense payment values are numeric and readable
  as DECIMAL(12,2) in the swe307_26 database.
- The MongoDB Extended JSON decimal format issue was
  resolved by transferring standard JSON numeric values.
- Hive SELECT, COUNT, SUM, MIN and MAX queries succeeded.
- The three-table JOIN returned 176 records.
- Total expense payment before and after JOIN: 154976.50.

### End-to-End Analytics Verification

The analytics pipeline check was executed against the
actual NiFi-transferred HDFS data using the separate
swe307_26_analytics database.

| Test | Result |
|---|---|
| Row count reconciliation | PASS |
| Data quality checks | PASS |
| Department salary summary | PASS |
| Expenses by type | PASS |
| Expenses by department | PASS |
| Top spenders | PASS |

Final result: 6 PASS, 0 FAIL.

The MySQL/MongoDB -> NiFi -> HDFS -> Hive -> Analytics
pipeline has been successfully verified with the current
project dataset.

No pending integration issues were identified during
the final verification.
