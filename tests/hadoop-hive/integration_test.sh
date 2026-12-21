#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPTS="$ROOT/scripts/hadoop-hive"
RUN_ID="$(date +%s)_$$"

export HIVE_DB="hdfs_test_$RUN_ID"
export HDFS_BASE_DIR="/user/$USER/hdfs-test-$RUN_ID"

JDBC="${HIVE_JDBC_URL:-jdbc:hive2://localhost:10000/default}"
TMP_DIR="$(mktemp -d)"

query() {
    beeline -u "$JDBC" \
        -n "${HIVE_USER:-$USER}" \
        --silent=true \
        --showHeader=false \
        --outputformat=tsv2 \
        -e "$1"
}

cleanup() {
    query "DROP DATABASE IF EXISTS $HIVE_DB CASCADE;" \
        >/dev/null 2>&1 || true

    hdfs dfs -rm -r -f "$HDFS_BASE_DIR" \
        >/dev/null 2>&1 || true

    rm -rf "$TMP_DIR"
}

trap cleanup EXIT

io() {
    python3 "$SCRIPTS/hdfs_io.py" "$@"
}

expect_fail() {
    local label="$1"
    shift

    if "$@"; then
        echo "FAIL: $label"
        exit 1
    fi

    echo "PASS: $label"
}

"$SCRIPTS/setup_hdfs.sh"
echo "PASS: HDFS and Hive setup"

cat > "$TMP_DIR/emp.jsonl" <<'DATA'
{"empno":990001,"ename":"TEST_USER","job":"ENGINEER","mgr":null,"hiredate":"2026-01-01","sal":3000.00,"comm":null,"deptno":990,"img":"test.png"}
DATA

cat > "$TMP_DIR/dept.jsonl" <<'DATA'
{"deptno":990,"dname":"IT_TEST","loc":"SAKARYA"}
DATA

cat > "$TMP_DIR/expense.jsonl" <<'DATA'
{"empno":990001,"date_time":"2026-12-21","description":"Transport test","type":"TRAVEL","count":2,"payment":150.50}
DATA

for table in emp dept expense; do
    io put "$table" "$TMP_DIR/$table.jsonl"
    io read "$table" "$table.jsonl" > "$TMP_DIR/read-$table.jsonl"

    cmp "$TMP_DIR/$table.jsonl" "$TMP_DIR/read-$table.jsonl"
    echo "PASS: $table HDFS round-trip"
done

RESULT="$(query "
USE $HIVE_DB;
SET hive.auto.convert.join=false;
SET mapreduce.task.io.sort.mb=32;
SELECT e.ename, d.dname, x.payment
FROM emp e
JOIN dept d ON e.deptno=d.deptno
JOIN expense x ON e.empno=x.empno;
")"

if [[ "$RESULT" != $'TEST_USER\tIT_TEST\t150.50' ]]; then
    echo "FAIL: Unexpected JOIN result: $RESULT"
    exit 1
fi

echo "PASS: Hive JOIN"

printf '{"broken":\n' > "$TMP_DIR/bad.jsonl"
expect_fail "Malformed JSON rejected" \
    io put emp "$TMP_DIR/bad.jsonl"

printf '{"empno":"invalid"}\n' > "$TMP_DIR/bad-schema.jsonl"
expect_fail "Invalid schema rejected" \
    io put emp "$TMP_DIR/bad-schema.jsonl"

expect_fail "Missing HDFS file" \
    io read emp missing.jsonl

expect_fail "Duplicate file rejected" \
    io put emp "$TMP_DIR/emp.jsonl"

hdfs dfs -chmod 700 "$HDFS_BASE_DIR/emp"

expect_fail "HDFS permission denied" \
    env HADOOP_USER_NAME=restricted_test_user \
    python3 "$SCRIPTS/hdfs_io.py" read emp emp.jsonl


# Simulate an abandoned upload.
hdfs dfs -put "$TMP_DIR/emp.jsonl" \
    "$HDFS_BASE_DIR/emp/.pending-interrupted-test"

ROWS="$(query "USE $HIVE_DB; SELECT COUNT(*) FROM emp;")"

[[ "$ROWS" == "1" ]] || {
    echo "FAIL: Incomplete upload became visible"
    exit 1
}

echo "PASS: Incomplete upload ignored by Hive"

# Simulate an unreachable NameNode without stopping the real cluster.
mkdir -p "$TMP_DIR/offline-conf"

cat > "$TMP_DIR/offline-conf/core-site.xml" <<'XML'
<configuration>
    <property>
        <name>fs.defaultFS</name>
        <value>hdfs://127.0.0.1:1</value>
    </property>
    <property>
        <name>ipc.client.connect.max.retries</name>
        <value>0</value>
    </property>
    <property>
        <name>ipc.client.connect.max.retries.on.timeouts</name>
        <value>0</value>
    </property>
</configuration>
XML

expect_fail "HDFS connectivity failure" \
    env HADOOP_CONF_DIR="$TMP_DIR/offline-conf" \
    python3 "$SCRIPTS/hdfs_io.py" read emp emp.jsonl

echo "ALL 12 TESTS PASSED"
