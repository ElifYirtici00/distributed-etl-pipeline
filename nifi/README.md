# Apache NiFi ETL Pipeline

## Requirements

- Apache NiFi 2.13.0
- MySQL Connector/J 9.5.0
- Accessible MySQL, MongoDB and Hadoop HDFS services
- SSH tunnels for remote database and HDFS access

## Setup

1. Import distributed-etl-flow.json into Apache NiFi.
2. Configure the SWE307 ETL Parameters context.
3. Set the local JDBC driver and Hadoop configuration paths.
4. Configure MySQL and MongoDB connection parameters.
5. Enter database passwords directly in Controller Services.
6. Enable Controller Services and verify connectivity.
7. Run the source, conversion and HDFS processors.

Never commit database passwords or SSH private keys.

## Pipeline Architecture

- MySQL Employees -> ConvertRecord -> HDFS
- MySQL Departments -> ConvertRecord -> HDFS
- MongoDB Expenses -> ConvertRecord -> HDFS

All three pipelines produce JSON Lines output.

MongoDB Standard JSON mode ensures numeric payment values
are compatible with Hive DECIMAL(12,2).

## Error Handling

Failed FlowFiles are routed to LogAttribute and PutFile.
Failed records are stored in the configured local directory.
Connections use backpressure thresholds of 10000 objects
and 1 GB.

## Integration Results

The original running pipeline was successfully tested
with real project data:

- Employees: 14 records
- Departments: 4 records
- Expenses: 176 records
- Total: 194 records
- Hive JOIN: 176 records
- Total payment: 154976.50
- Analytics integration checks: 6 PASS, 0 FAIL

The exported parameterized JSON passes JSON syntax
validation. The exported flow was successfully imported into NiFi 2.13.0.
All 11 processors and pipeline connections were restored.
The imported flow was not executed and requires environment
configuration before use.


## Execution and Delivery Semantics

The pipeline is designed for controlled batch execution.

Source processors should be triggered once per intended
dataset transfer. Repeated extraction may create duplicate
HDFS records and affect Hive analytical results.

Before repeating a full load, inspect existing HDFS output
and coordinate dataset replacement with the HDFS operator.

Exactly-once delivery and automatic deduplication are not
guaranteed.

Monitor processor status, queues, bulletins and failure logs.
Inspect failed records before correcting and retrying them.

## Error Handling Validation

Error handling components passed configuration validation.
Malformed-record failure routing was not tested at runtime.
