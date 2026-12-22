#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="${HDFS_BASE_DIR:-/user/hive/warehouse/big25}"
HIVE_DB="${HIVE_DB:-swe307_26}"
JDBC_URL="${HIVE_JDBC_URL:-jdbc:hive2://localhost:10000/default}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ ! "$HIVE_DB" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]]; then
    echo "ERROR: Invalid Hive database name." >&2
    exit 1
fi

if [[ ! "$BASE_DIR" =~ ^/[a-zA-Z0-9_/-]+$ ]]; then
    echo "ERROR: Invalid HDFS base directory." >&2
    exit 1
fi

echo "Checking HDFS connectivity..."
hdfs dfs -ls / > /dev/null

echo "Creating HDFS directories..."
for table in emp dept expense errors; do
    hdfs dfs -mkdir -p "$BASE_DIR/$table"
done

echo "Creating Hive external tables..."
beeline -u "$JDBC_URL" \
    -n "${HIVE_USER:-$USER}" \
    --hivevar "db=$HIVE_DB" \
    --hivevar "data_dir=$BASE_DIR" \
    -f "$SCRIPT_DIR/init_schema.hql"

echo "HDFS and Hive setup completed successfully."
