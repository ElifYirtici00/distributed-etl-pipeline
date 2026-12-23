-- =====================================================
-- 01_create_test_tables.hql
-- Hive tablolarini ve temiz view'lari olusturur.
--
-- Degiskenler (analytics/config/ altindaki ayar dosyasinda SET ile tanimlanir):
--   db       : Hive veritabani adi       (or. analytics_test)
--   data_dir : HDFS'teki veri klasoru    (or. /analytics-test)
--              Icinde dept/, emp/, expense/ alt klasorleri olmali.
--
-- Calistirma ornegi:
--   beeline -u jdbc:hive2:// -n $USER \
--     -i analytics/config/test.hql \
--     -f analytics/queries/01_create_test_tables.hql
--
-- Not: Gomulu modda (jdbc:hive2://) beeline --hivevar degerlerini
-- Hive'a iletmiyor; bu yuzden degiskenleri -i ile ayar dosyasindan veriyoruz.
--
-- Yapi: her kaynak icin
--   *_raw tablo -> HDFS dosyasini oldugu gibi okur
--   view        -> baslik satirini ve bozuk satirlari eler, temizler
-- Analiz sorgulari sadece view'lari (dept, emp, expense) kullanir.
-- =====================================================

CREATE DATABASE IF NOT EXISTS ${hivevar:db};
USE ${hivevar:db};

-- ========== HAM TABLOLAR ==========

-- dept_raw: departmanlar (MySQL'den gelecek)
CREATE EXTERNAL TABLE IF NOT EXISTS dept_raw (
  deptno INT,
  dname  STRING,
  loc    STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION '${hivevar:data_dir}/dept'
TBLPROPERTIES ('skip.header.line.count'='1');

-- emp_raw: calisanlar (MySQL'den gelecek)
CREATE EXTERNAL TABLE IF NOT EXISTS emp_raw (
  empno    INT,
  ename    STRING,
  job      STRING,
  mgr      INT,
  hiredate STRING,
  sal      DECIMAL(10,2),
  comm     DECIMAL(10,2),
  deptno   INT,
  img      STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION '${hivevar:data_dir}/emp'
TBLPROPERTIES ('skip.header.line.count'='1');

-- expense_raw: harcamalar (MongoDB'den gelecek)
-- Dosyada virgullerden sonra bosluk var, bu yuzden once her sutunu STRING okuyoruz.
CREATE EXTERNAL TABLE IF NOT EXISTS expense_raw (
  empno       STRING,
  date_time   STRING,
  description STRING,
  type        STRING,
  item_count  STRING,
  payment     STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION '${hivevar:data_dir}/expense'
TBLPROPERTIES ('skip.header.line.count'='1');

-- ========== TEMIZ VIEW'LAR (analizlerde bunlari kullaniyoruz) ==========
-- Not: skip.header.line.count, MapReduce ile calisan sorgularda her zaman
-- uygulanmiyor. Baslik satirinda anahtar sutun NULL oldugu icin
-- "IS NOT NULL" filtresiyle basligi kendimiz eliyoruz.

DROP VIEW IF EXISTS dept;
CREATE VIEW dept AS
SELECT deptno, dname, loc
FROM dept_raw
WHERE deptno IS NOT NULL;

DROP VIEW IF EXISTS emp;
CREATE VIEW emp AS
SELECT empno, ename, job, mgr, hiredate, sal, comm, deptno, img
FROM emp_raw
WHERE empno IS NOT NULL;

DROP VIEW IF EXISTS expense;
CREATE VIEW expense AS
SELECT
  CAST(TRIM(empno) AS INT)              AS empno,
  TRIM(date_time)                       AS date_time,
  TRIM(description)                     AS description,
  TRIM(type)                            AS type,
  CAST(TRIM(item_count) AS INT)         AS item_count,
  CAST(TRIM(payment) AS DECIMAL(10,2))  AS payment
FROM expense_raw
WHERE CAST(TRIM(empno) AS INT) IS NOT NULL;