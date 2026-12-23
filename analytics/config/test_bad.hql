-- =====================================================
-- config/test_bad.hql
-- Bilerek bozulmus test verisi icin ayarlar (kalite kontrollerini denemek icin).
-- Kullanim: beeline ... -i analytics/config/test_bad.hql -f <sorgu dosyasi>
-- =====================================================
SET hivevar:db=analytics_test_bad;
SET hivevar:data_dir=/analytics-test-bad;