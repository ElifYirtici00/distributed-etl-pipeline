-- =====================================================
-- config/pipeline.hql
-- GERCEK veri icin ayarlar: NiFi'nin HDFS'e yazdigi klasorler.
-- Bizim view'larimiz ayri bir veritabaninda (swe307_26_analytics)
-- kurulur; Ayberk'in swe307_26 tablolarina dokunulmaz.
-- =====================================================
SET hivevar:db=swe307_26_analytics;
SET hivevar:data_dir=/user/hive/warehouse/big25;