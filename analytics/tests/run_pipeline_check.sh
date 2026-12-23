#!/bin/bash
# =====================================================
# run_pipeline_check.sh
# Uctan uca dogrulama: NiFi'nin HDFS'e yazdigi GERCEK veriyi
# Hive'da okur, kayit sayilarini kaynakla karsilastirir ve
# analiz sonuclarini beklenen sonuclarla kiyaslar.
#
# HDFS + Hive'in kurulu oldugu makinede calisir.
# Kullanim (repo klasorunden):
#   bash analytics/tests/run_pipeline_check.sh
#
# HiveServer2'ye baglanmak gerekirse:
#   HIVE_URL=jdbc:hive2://localhost:10000 bash analytics/tests/run_pipeline_check.sh
#
# HDFS'teki veri dosyalarina ve swe307_26 tablolarina dokunmaz.
# Kendi view'larini swe307_26_analytics veritabaninda kurar.
# =====================================================

cd "$(dirname "$0")/../.."

HIVE_URL="${HIVE_URL:-jdbc:hive2://}"
BASE=/user/hive/warehouse/big25
CONFIG=analytics/config/pipeline.hql
Q=analytics/queries
E=analytics/tests/expected
RESULTS=analytics/tests/results/pipeline
mkdir -p "$RESULTS"
PASS=0
FAIL=0

# Bir HiveQL dosyasini pipeline ayarlariyla calistirir
# $1 = sorgu dosyasi, $2 = cikti dosyasi
run_hql() {
  beeline -u "$HIVE_URL" -n "$USER" \
    --silent=true --showHeader=false --outputformat=tsv2 \
    -i "$CONFIG" -f "$1" 2>"$2.log" \
    | grep $'\t' | tr '\t' ',' > "$2"
}

# $1 = test adi, $2 = sorgu dosyasi, $3 = beklenen sonuc
check() {
  actual="$RESULTS/$1.csv"
  run_hql "$2" "$actual"
  if diff -q "$3" "$actual" > /dev/null; then
    echo "PASS  $1"
    PASS=$((PASS + 1))
  else
    echo "FAIL  $1"
    echo "      Hata kaydi: $actual.log"
    diff "$3" "$actual"
    FAIL=$((FAIL + 1))
  fi
}

echo "== 1) NiFi'nin HDFS'e yazdigi dosyalar"
hdfs dfs -ls -R "$BASE"

echo ""
echo "== 2) Hata klasorundeki (errors) kayit sayisi"
hdfs dfs -cat "$BASE/errors/*" 2>/dev/null | wc -l

echo ""
echo "== 3) Analiz veritabani kuruluyor (swe307_26_analytics)"
run_hql "$Q/01_create_tables_json.hql" "$RESULTS/setup.txt"

echo ""
echo "== 4) Kontroller (her biri yaklasik 30 saniye)"
check 07_row_counts          "$Q/07_row_counts.hql"          "$E/07_row_counts.csv"
check 06_quality             "$Q/06_data_quality_checks.hql" "$E/06_quality_clean.csv"
check 02_dept_salary_summary "$Q/02_dept_salary_summary.hql" "$E/02_dept_salary_summary.csv"
check 03_expense_by_type     "$Q/03_expense_by_type.hql"     "$E/03_expense_by_type.csv"
check 04_expense_by_dept     "$Q/04_expense_by_dept.hql"     "$E/04_expense_by_dept.csv"
check 05_top_spenders        "$Q/05_top_spenders.hql"        "$E/05_top_spenders.csv"

echo ""
echo "Sonuc: $PASS PASS, $FAIL FAIL"
[ "$FAIL" -eq 0 ]