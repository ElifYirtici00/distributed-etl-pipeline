-- =====================================================
-- 01_create_test_tables.hql
-- Test verisi icin Hive tablolarini olusturur.
-- Veri: HDFS'te /analytics-test/{dept,emp,expense}
-- =====================================================

-- Test icin ayri bir veritabani (gercek pipeline veritabanina dokunmaz)
CREATE DATABASE IF NOT EXISTS analytics_test;
USE analytics_test;

-- ---------- dept: departmanlar (MySQL'den gelecek) ----------
CREATE EXTERNAL TABLE IF NOT EXISTS dept (
  deptno INT,
  dname  STRING,
  loc    STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION '/analytics-test/dept'
TBLPROPERTIES ('skip.header.line.count'='1');

-- ---------- emp: calisanlar (MySQL'den gelecek) ----------
CREATE EXTERNAL TABLE IF NOT EXISTS emp (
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

-- ---------- expense_raw: harcamalarin ham hali (MongoDB'den gelecek) ----------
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

-- ---------- expense: temizlenmis gorunum (analizlerde bunu kullanacagiz) ----------
CREATE VIEW IF NOT EXISTS expense AS
SELECT
  CAST(TRIM(empno) AS INT)              AS empno,
  TRIM(date_time)                       AS date_time,
  TRIM(description)                     AS description,
  TRIM(type)                            AS type,
  CAST(TRIM(item_count) AS INT)         AS item_count,
  CAST(TRIM(payment) AS DECIMAL(10,2))  AS payment
FROM expense_raw;