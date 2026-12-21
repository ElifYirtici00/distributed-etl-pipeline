#!/bin/bash
# =====================================================
# run_tests.sh
# Hive analiz sorgularini test verisi uzerinde calistirir ve
# sonuclari beklenen sonuclarla (tests/expected/) karsilastirir.
# Ayni testler hem CSV hem JSON formatindaki test verisiyle calisir.
#
# Kullanim (repo klasorunden):
#   bash analytics/tests/run_tests.sh
#
# On kosullar:
#   - HDFS ve YARN acik (start-dfs.sh, start-yarn.sh)
#   - ~/hive/conf/hive-env.sh icinde: export HADOOP_HEAPSIZE=2048
# =====================================================

# Script nereden calistirilirsa calistirilsin repo klasorune gec
cd "$(dirname "$0")/../.."

RESULTS=analytics/tests/results
mkdir -p "$RESULTS"
PASS=0
FAIL=0

# Test verisini HDFS'e yukler
# $1 = yerel klasor, $2 = HDFS klasoru, $3 = dosya uzantisi (csv / json)
load_data() {
  for table in dept emp expense; do
    hdfs dfs -mkdir -p "$2/$table"
    hdfs dfs -put -f "$1/$table.$3" "$2/$table/"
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

# Ayni 6 testi verilen veri setlerinde calistirir
# $1 = format adi (csv / json), $2 = temiz veri ayari, $3 = bozuk veri ayari
run_checks() {
  check "$1_02_dept_salary_summary" "$2" "$Q/02_dept_salary_summary.hql" "$E/02_dept_salary_summary.csv"
  check "$1_03_expense_by_type"     "$2" "$Q/03_expense_by_type.hql"     "$E/03_expense_by_type.csv"
  check "$1_04_expense_by_dept"     "$2" "$Q/04_expense_by_dept.hql"     "$E/04_expense_by_dept.csv"
  check "$1_05_top_spenders"        "$2" "$Q/05_top_spenders.hql"        "$E/05_top_spenders.csv"
  check "$1_06_quality_clean"       "$2" "$Q/06_data_quality_checks.hql" "$E/06_quality_clean.csv"
  check "$1_07_row_counts"          "$2" "$Q/07_row_counts.hql"          "$E/07_row_counts.csv"
  check "$1_06_quality_bad"         "$3" "$Q/06_data_quality_checks.hql" "$E/06_quality_bad.csv"
}

C=analytics/config

echo "== 1) Test verisi HDFS'e yukleniyor (CSV + JSON)"
load_data analytics/test-data     /analytics-test          csv
load_data analytics/test-data-bad /analytics-test-bad      csv
load_data analytics/test-data     /analytics-test-json     json
load_data analytics/test-data-bad /analytics-test-json-bad json

echo "== 2) Test veritabanlari kuruluyor"
run_hql "$C/test.hql"          "$Q/01_create_test_tables.hql"  "$RESULTS/setup_csv_clean.txt"
run_hql "$C/test_bad.hql"      "$Q/01_create_test_tables.hql"  "$RESULTS/setup_csv_bad.txt"
run_hql "$C/test_json.hql"     "$Q/01_create_tables_json.hql"  "$RESULTS/setup_json_clean.txt"
run_hql "$C/test_json_bad.hql" "$Q/01_create_tables_json.hql"  "$RESULTS/setup_json_bad.txt"

echo "== 3) CSV testleri (her biri yaklasik 30 saniye)"
run_checks csv  "$C/test.hql"      "$C/test_bad.hql"

echo "== 4) JSON testleri (her biri yaklasik 30 saniye)"
run_checks json "$C/test_json.hql" "$C/test_json_bad.hql"

echo ""
echo "Sonuc: $PASS PASS, $FAIL FAIL"

# Bir test bile basarisizsa script hata koduyla bitsin
[ "$FAIL" -eq 0 ]