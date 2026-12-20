#!/bin/bash
# =====================================================
# run_tests.sh
# Hive analiz sorgularini test verisi uzerinde calistirir ve
# sonuclari beklenen sonuclarla (tests/expected/) karsilastirir.
#
# Kullanim (repo klasorunden):
#   bash analytics/tests/run_tests.sh
#
# On kosul: HDFS ve YARN acik (start-dfs.sh, start-yarn.sh)
# =====================================================

# Script nereden calistirilirsa calistirilsin repo klasorune gec
cd "$(dirname "$0")/../.."

RESULTS=analytics/tests/results
mkdir -p "$RESULTS"
PASS=0
FAIL=0

# Test verisini HDFS'e yukler
# $1 = yerel klasor, $2 = HDFS klasoru
load_data() {
  for table in dept emp expense; do
    hdfs dfs -mkdir -p "$2/$table"
    hdfs dfs -put -f "$1/$table.csv" "$2/$table/"
  done
}

# Bir HiveQL dosyasini calistirir, sadece sonuc satirlarini
# virgulle ayrilmis olarak kaydeder
# $1 = ayar dosyasi, $2 = sorgu dosyasi, $3 = cikti dosyasi
# Beeline'in hata/uyari ciktisi "$3.log" dosyasina yazilir.
run_hql() {
  beeline -u jdbc:hive2:// -n "$USER" \
    --silent=true --showHeader=false --outputformat=tsv2 \
    -i "$1" -f "$2" 2>"$3.log" \
    | grep $'\t' | tr '\t' ',' > "$3"
}

# Bir sorgunun sonucunu beklenen sonucla karsilastirir
# $1 = test adi, $2 = ayar dosyasi, $3 = sorgu dosyasi, $4 = beklenen sonuc
check() {
  actual="$RESULTS/$1.csv"
  run_hql "$2" "$3" "$actual"
  if diff -q "$4" "$actual" > /dev/null; then
    echo "PASS  $1"
    PASS=$((PASS + 1))
  else
    echo "FAIL  $1"
    echo "      Hata kaydi: $actual.log"
    diff "$4" "$actual"
    FAIL=$((FAIL + 1))
  fi
}

Q=analytics/queries
E=analytics/tests/expected
CLEAN=analytics/config/test.hql
BAD=analytics/config/test_bad.hql

echo "== 1) Test verisi HDFS'e yukleniyor"
load_data analytics/test-data     /analytics-test
load_data analytics/test-data-bad /analytics-test-bad

echo "== 2) Test veritabanlari kuruluyor"
run_hql "$CLEAN" "$Q/01_create_test_tables.hql" "$RESULTS/setup_clean.txt"
run_hql "$BAD"   "$Q/01_create_test_tables.hql" "$RESULTS/setup_bad.txt"

echo "== 3) Testler calisiyor (her biri yaklasik 30 saniye)"
check 02_dept_salary_summary "$CLEAN" "$Q/02_dept_salary_summary.hql" "$E/02_dept_salary_summary.csv"
check 03_expense_by_type     "$CLEAN" "$Q/03_expense_by_type.hql"     "$E/03_expense_by_type.csv"
check 04_expense_by_dept     "$CLEAN" "$Q/04_expense_by_dept.hql"     "$E/04_expense_by_dept.csv"
check 05_top_spenders        "$CLEAN" "$Q/05_top_spenders.hql"        "$E/05_top_spenders.csv"
check 06_quality_clean       "$CLEAN" "$Q/06_data_quality_checks.hql" "$E/06_quality_clean.csv"
check 06_quality_bad         "$BAD"   "$Q/06_data_quality_checks.hql" "$E/06_quality_bad.csv"

echo ""
echo "Sonuc: $PASS PASS, $FAIL FAIL"

# Bir test bile basarisizsa script hata koduyla bitsin
[ "$FAIL" -eq 0 ]