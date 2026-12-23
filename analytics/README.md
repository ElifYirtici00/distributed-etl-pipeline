# HiveQL Analytics and Integration Tests (Issue #4)

Analytical HiveQL queries on the emp, dept and expense data that NiFi writes
to HDFS, plus a repeatable test suite that checks them.

```
MongoDB (expenses) / MySQL (emp, dept) -> NiFi -> HDFS /user/hive/warehouse/big25/ -> Hive -> analytics (this folder)
```

## Folder layout

```
analytics/
├── queries/        HiveQL files 01-07
├── config/         Hive variables: database name + HDFS folder
├── test-data/      clean fixtures (CSV and JSON Lines)
├── test-data-bad/  fixtures with one error of each kind
└── tests/          test scripts, expected results, csv_to_jsonl.py
```

## Queries

| File | What it answers |
|---|---|
| `01_create_test_tables.hql` | CSV raw tables + typed views (tests only) |
| `01_create_tables_json.hql` | JSON Lines raw tables + typed views (tests and real data) |
| `02_dept_salary_summary.hql` | Employee count, total and average salary per department |
| `03_expense_by_type.hql` | Transactions, items and spending per expense type |
| `04_expense_by_dept.hql` | Spending per department and per spending employee |
| `05_top_spenders.hql` | Top 5 employees by total spending |
| `06_data_quality_checks.hql` | 9 data quality checks |
| `07_row_counts.hql` | Source vs Hive record counts |

Every query uses `${hivevar:db}`. The config file passed with `-i` decides
which database and HDFS folder are used:

| Config | Database | HDFS folder |
|---|---|---|
| `pipeline.hql` | `swe307_26_analytics` | `/user/hive/warehouse/big25` (real data) |
| `test.hql` / `test_bad.hql` | `analytics_test` / `analytics_test_bad` | `/analytics-test` / `/analytics-test-bad` |
| `test_json.hql` / `test_json_bad.hql` | `analytics_test_json` / `analytics_test_json_bad` | `/analytics-test-json` / `/analytics-test-json-bad` |

## Design decisions

- **Raw table + view layer.** Raw tables keep every column as `STRING`. Views
  cast to `INT` / `DECIMAL(10,2)` and rename `count` to `item_count`. An
  invalid value becomes `NULL` instead of failing the query, so the quality
  checks can count it.
- **Separate database.** `swe307_26_analytics` has its own EXTERNAL tables on
  the same HDFS files as the `swe307_26` tables from #5. Nothing is copied and
  the #5 tables are not changed.
- **Isolated tests.** Test data lives only in `/analytics-test*` folders and
  `analytics_test*` databases, never in the production folders.
- **No credentials** are stored in this folder.

## Prerequisites

- Hadoop 3.3.4 with HDFS running, Hive 4.0.1, Hive's `beeline` on `PATH`
- `export HADOOP_HEAPSIZE=2048` (or more) in `$HIVE_HOME/conf/hive-env.sh`
- JOIN queries set `hive.auto.convert.join=false` themselves

## Running

Test suite on fixtures (about 11 minutes):

```bash
bash analytics/tests/run_tests.sh
```

Uploads the fixtures, builds four test databases and runs 7 checks on CSV
data and 7 on JSON data. Expected last line: `Sonuc: 14 PASS, 0 FAIL`.

End-to-end check on real data, on the HDFS/Hive machine (about 4 minutes):

```bash
bash analytics/tests/run_pipeline_check.sh
# if Hive is used through HiveServer2:
HIVE_URL=jdbc:hive2://localhost:10000 bash analytics/tests/run_pipeline_check.sh
```

Single query:

```bash
beeline -u jdbc:hive2:// -n $USER -i analytics/config/pipeline.hql -f analytics/queries/05_top_spenders.hql
```

## Results

**End-to-end run on real NiFi data (23 Dec 2026): 6 PASS, 0 FAIL.**
dept 4, emp 14, expense 176 records (all match the sources), 0 records in
`errors`, all 9 quality checks 0, total payment 154976.50.

Department salaries (02):

| deptno | dname | employees | total salary | avg salary |
|---|---|---|---|---|
| 10 | ACCOUNTING | 3 | 8750.00 | 2916.67 |
| 20 | RESEARCH | 5 | 10875.00 | 2175.00 |
| 30 | SALES | 6 | 9400.00 | 1566.67 |
| 40 | OPERATIONS | 0 | 0.00 | 0.00 |

Spending by type (03):

| type | transactions | items | total payment | avg payment |
|---|---|---|---|---|
| Appliances | 41 | 66 | 132487.20 | 3231.40 |
| Food | 93 | 186 | 12754.30 | 137.14 |
| Hardware | 17 | 51 | 5865.00 | 345.00 |
| Entertainment | 25 | 39 | 3870.00 | 154.80 |

Spending by department (04):

| deptno | dname | spenders | transactions | total payment | per spender |
|---|---|---|---|---|---|
| 30 | SALES | 6 | 72 | 59629.35 | 9938.23 |
| 10 | ACCOUNTING | 3 | 45 | 49665.85 | 16555.28 |
| 20 | RESEARCH | 5 | 59 | 45681.30 | 9136.26 |
| 40 | OPERATIONS | 0 | 0 | 0.00 | 0.00 |

Top spenders (05):

| empno | ename | job | dname | sal | transactions | total payment |
|---|---|---|---|---|---|---|
| 7839 | KING | PRESIDENT | ACCOUNTING | 5000.00 | 18 | 31942.40 |
| 7844 | TURNER | SALESMAN | SALES | 1500.00 | 17 | 20648.40 |
| 7369 | SMITH | CLERK | RESEARCH | 800.00 | 11 | 14557.35 |
| 7521 | WARD | SALESMAN | SALES | 1250.00 | 15 | 12520.90 |
| 7788 | SCOTT | ANALYST | RESEARCH | 3000.00 | 9 | 12311.35 |

### Failure cases

`test-data-bad/` contains one error for each quality check: duplicate empno,
negative salary, non-numeric salary, missing and unknown deptno, expense for
an unknown employee, negative payment, invalid count and missing date. On this
data all 9 checks return 1, on clean data all return 0.

## Problems we hit

| Problem | Cause | Fix |
|---|---|---|
| `return code 1 from MapredLocalTask` on JOINs | Map-join in local mode | `SET hive.auto.convert.join=false;` |
| `OutOfMemoryError: Java heap space` | Default Hive heap too small | `HADOOP_HEAPSIZE=2048` |
| CSV header read as a data row | MapReduce local mode ignores `skip.header.line.count` | Views filter `WHERE key IS NOT NULL` |
| `--hivevar` not substituted (ParseException) | Embedded beeline | `SET hivevar:...` in config files passed with `-i` |
| `count` column | Reserved word in HiveQL | Backticks in the raw table, renamed to `item_count` |