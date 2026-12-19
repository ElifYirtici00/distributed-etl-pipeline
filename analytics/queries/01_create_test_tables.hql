-- =====================================================
-- 01_create_test_tables.hql
-- Test verisi icin Hive tablolarini olusturur.
-- Veri: HDFS'te /analytics-test/{dept,emp,expense}
--
-- Yapi: her kaynak icin
--   *_raw tablo -> HDFS dosyasini oldugu gibi okur
--   view        -> baslik satirini ve bozuk satirlari eler, temizler
-- Analiz sorgulari sadece view'lari (dept, emp, expense) kullanir.
-- =====================================================

-- Test icin ayri bir veritabani (gercek pipeline veritabanina dokunmaz)
CREATE DATABASE IF NOT EXISTS analytics_test;
USE analytics_test;

-- ========== HAM TABLOLAR ==========

-- dept_raw: departmanlar (MySQL'den gelecek)
CREATE EXTERNAL TABLE IF NOT EXISTS dept_raw (
  deptno INT,
  dname  STRING,
  loc    STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION '/analytics-test/dept'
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
LOCATION '/analytics-test/emp'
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
LOCATION '/analytics-test/expense'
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