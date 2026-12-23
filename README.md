# Distributed ETL Pipeline

**SWE 307 – Big Data | Project 5**

Extract, Transform and Load (ETL) with Apache NiFi

## 1. Project Overview

This project implements a distributed ETL pipeline that extracts
data from two independent AWS-hosted database servers, transforms
the extracted records into JSON Lines format, and loads them into
Hadoop HDFS for analytical processing using Apache Hive.

The pipeline integrates relational and document-based data sources
within a unified data processing architecture.

## 2. System Architecture

```mermaid
flowchart TD
    A["AWS EC2 - MySQL<br/>Employees and Departments"]
    B["AWS EC2 - MongoDB<br/>Expenses"]

    A -->|SSH Tunnel| C["Apache NiFi"]
    B -->|SSH Tunnel| C

    C --> D["Record Transformation<br/>JSON Lines"]
    D --> E["Hadoop HDFS"]
    E --> F["Apache Hive"]
    F --> G["HiveQL Analytics"]

    C -. Failure .-> H["Error Logging and Local Storage"]
    D -. Failure .-> H
    E -. Write Failure .-> H
```

### ETL Stages

| Stage | Implementation |
|---|---|
| Extract | Retrieve employee and department records from MySQL and expense documents from MongoDB. |
| Transform | Convert extracted records into JSON Lines and ensure compatible data representations. |
| Load | Store transformed records in the corresponding HDFS directories. |
| Analyze | Query external Hive tables and perform analytical operations using HiveQL. |

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| AWS EC2 | Remote database hosting |
| MySQL | Relational employee and department data |
| MongoDB | Document-based expense data |
| Apache NiFi 2.13.0 | ETL orchestration |
| Hadoop HDFS | Distributed file storage |
| Apache Hive 4.0.1 | SQL-based data processing |
| HiveQL | Analytical queries |
| Python | Data preparation, validation and testing |
| SSH and Tailscale | Remote service connectivity |
| Git and GitHub | Version control and team collaboration |

## 4. Repository Structure

```text
distributed-etl-pipeline/
├── README.md
├── nifi/
│   ├── distributed-etl-flow.json
│   └── README.md
├── scripts/
│   ├── mysql/
│   ├── mongodb/
│   └── hadoop-hive/
├── analytics/
│   ├── queries/
│   ├── config/
│   ├── test-data/
│   ├── test-data-bad/
│   └── tests/
├── docs/
└── tests/
```

## 5. Setup and Execution

### 5.1 Clone the Repository

```bash
git clone https://github.com/ElifYirtici00/distributed-etl-pipeline.git
cd distributed-etl-pipeline
```

### 5.2 Prepare the Data Sources

Deploy MySQL and MongoDB on separate AWS EC2 instances.

- MySQL: import employee and department CSV datasets.
- MongoDB: validate and import the expense CSV dataset.
- Configure authenticated, read-only access for Apache NiFi.

Detailed instructions:

- [AWS MySQL Setup](docs/aws-mysql.md)
- [AWS MongoDB Setup](docs/aws-mongodb.md)

### 5.3 Prepare Hadoop and Hive

Configure Hadoop HDFS and Apache Hive, start the required
services, and initialize the external tables.

The default HDFS data layout is:

```text
/user/hive/warehouse/big25/
├── emp/
├── dept/
├── expense/
└── errors/
```

See the [Hadoop and Hive Setup Guide](docs/hadoop-hive.md).

### 5.4 Establish Remote Connections

Configure authorized SSH tunnels before starting the ETL flow.

| Service | Local Port | Remote Port |
|---|---:|---:|
| MySQL | 13306 | 3306 |
| MongoDB | 37017 | 27017 |
| HDFS NameNode | 9000 | 9000 |
| HDFS DataNode | 9866 | 9866 |

Remote hosts, credentials and SSH keys must be configured
according to the deployment environment.

### 5.5 Configure and Execute Apache NiFi

1. Start Apache NiFi.
2. Import `nifi/distributed-etl-flow.json`.
3. Configure the `SWE307 ETL Parameters` context.
4. Set the JDBC driver and Hadoop configuration paths.
5. Configure database connections and credentials.
6. Enable the required Controller Services.
7. Execute the ETL processors for the intended batch.
8. Verify HDFS output and inspect processor queues and errors.

See the [Apache NiFi Setup Guide](nifi/README.md).

**Important:** The pipeline uses controlled batch execution.
Repeated extraction may create duplicate HDFS records.
Inspect existing output before repeating a complete load.

### 5.6 Run HiveQL Analytics

On the Hadoop/Hive machine, execute:

```bash
HIVE_URL=jdbc:hive2://localhost:10000 bash analytics/tests/run_pipeline_check.sh
```

The analytics component provides:

- Department salary summaries
- Expenses grouped by type
- Expenses grouped by department
- Top five employees by total spending
- Data quality checks
- Source-to-Hive record reconciliation

See the [HiveQL Analytics Guide](analytics/README.md).

## 6. Integration and Validation Results

End-to-end integration was verified on 22–23 December 2026
using the actual project dataset.

### Record Reconciliation

| Dataset | Source | HDFS | Hive | Status |
|---|---:|---:|---:|---|
| Employees | 14 | 14 | 14 | PASS |
| Departments | 4 | 4 | 4 | PASS |
| Expenses | 176 | 176 | 176 | PASS |
| **Total** | **194** | **194** | **194** | **PASS** |

### Validation Summary

| Verification | Result |
|---|---|
| End-to-end data transfer | PASS |
| Valid JSON records | 194 |
| HDFS rejected records | 0 |
| Three-table Hive JOIN | 176 records |
| Total expense payment | 154976.50 |
| Data quality violations | 0 |
| End-to-end analytics checks | 6 PASS, 0 FAIL |
| MongoDB regression tests | 26 PASS |
| Hadoop/Hive integration tests | 12 PASS |
| NiFi exported flow import | 11 processors restored |

The verified integration successfully transferred all 194
source records to HDFS and Hive without record loss.

### Validation Scope and Limitations

- The original NiFi flow was executed successfully with real data.
- The exported NiFi flow was successfully re-imported but was
  not executed after re-import.
- NiFi error-handling components passed configuration validation.
  Malformed-record failure routing was not tested at runtime.
- Exactly-once delivery and automatic deduplication are not
  guaranteed.
- Remote service availability and deployment-specific
  configuration are required for execution.

## 7. Team Contributions

| Team Member | Responsibility |
|---|---|
| Serra | AWS EC2 and MongoDB integration |
| Elif | Apache NiFi ETL pipeline and project coordination |
| Ezgi | AWS EC2 and MySQL integration |
| Alican | HiveQL analytics and integration testing |
| Ayberk | Hadoop HDFS and Hive integration |

## 8. Documentation

| Component | Documentation |
|---|---|
| MySQL | [Setup and verification](docs/aws-mysql.md) |
| MongoDB | [Setup and verification](docs/aws-mongodb.md) |
| Hadoop and Hive | [Installation and integration](docs/hadoop-hive.md) |
| Apache NiFi | [Flow configuration and execution](nifi/README.md) |
| HiveQL Analytics | [Queries and testing](analytics/README.md) |

## 9. Security and Operational Notes

- Database credentials and private SSH keys must not be committed.
- Database access is restricted to authorized connections.
- NiFi uses read-only database accounts for extraction.
- Existing HDFS data must not be deleted or overwritten without
  coordination with the responsible team member.
- Cloud resources should be stopped when no longer required.

---

**SWE 307 – Big Data | Project 5 | December 2026**
