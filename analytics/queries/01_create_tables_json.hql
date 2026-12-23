-- =====================================================
-- 01_create_tables_json.hql
-- NiFi'nin HDFS'e yazdigi JSON Lines dosyalari icin Hive tablolari
-- ve temiz view'lar. (CSV versiyonu: 01_create_test_tables.hql)
--
-- Degiskenler (analytics/config/ altindaki ayar dosyasinda SET ile tanimlanir):
--   db       : Hive veritabani adi       (or. analytics_test_json)
--   data_dir : HDFS'teki veri klasoru    (or. /analytics-test-json)
--              Icinde dept/, emp/, expense/ alt klasorleri olmali.
--
-- Calistirma ornegi:
--   beeline -u jdbc:hive2:// -n $USER \
--     -i analytics/config/test_json.hql \
--     -f analytics/queries/01_create_tables_json.hql
--
-- Yapi:
--   *_raw tablo -> JSON dosyasini okur, her sutun STRING
--                  (bozuk bir deger, or. "sal": "abc", sorguyu durdurmasin)
--   view        -> sutunlari dogru tiplere cevirir (CAST)
-- View adlari ve sutunlari CSV versiyonuyla ayni; 02-06 sorgulari degismez.
-- =====================================================

CREATE DATABASE IF NOT EXISTS ${hivevar:db};
USE ${hivevar:db};

-- ========== HAM TABLOLAR (JSON) ==========
-- JsonSerDe: her satiri JSON olarak okur, JSON anahtarini ayni adli sutuna yazar.

-- dept_raw: departmanlar (MySQL'den, NiFi ile)
CREATE EXTERNAL TABLE IF NOT EXISTS dept_raw (
  deptno STRING,
  dname  STRING,
  loc    STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/dept';

-- emp_raw: calisanlar (MySQL'den, NiFi ile)
CREATE EXTERNAL TABLE IF NOT EXISTS emp_raw (
  empno    STRING,
  ename    STRING,
  job      STRING,
  mgr      STRING,
  hiredate STRING,
  sal      STRING,
  comm     STRING,
  deptno   STRING,
  img      STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/emp';

-- expense_raw: harcamalar (MongoDB'den, NiFi ile)
-- JSON'daki anahtar "count". COUNT Hive'da fonksiyon adi oldugu icin
-- sutun adini ters tirnak (`) icinde yaziyoruz.
CREATE EXTERNAL TABLE IF NOT EXISTS expense_raw (
  empno       STRING,
  date_time   STRING,
  description STRING,
  type        STRING,
  `count`     STRING,
  payment     STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/expense';

-- ========== TEMIZ VIEW'LAR (analizlerde bunlari kullaniyoruz) ==========

DROP VIEW IF EXISTS dept;
CREATE VIEW dept AS
SELECT
  CAST(deptno AS INT) AS deptno,
  TRIM(dname)         AS dname,
  TRIM(loc)           AS loc
FROM dept_raw
WHERE CAST(deptno AS INT) IS NOT NULL;

DROP VIEW IF EXISTS emp;
CREATE VIEW emp AS
SELECT
  CAST(empno AS INT)            AS empno,
  TRIM(ename)                   AS ename,
  TRIM(job)                     AS job,
  CAST(mgr AS INT)              AS mgr,
  TRIM(hiredate)                AS hiredate,
  CAST(sal AS DECIMAL(10,2))    AS sal,
  CAST(comm AS DECIMAL(10,2))   AS comm,
  CAST(deptno AS INT)           AS deptno,
  TRIM(img)                     AS img
FROM emp_raw
WHERE CAST(empno AS INT) IS NOT NULL;

DROP VIEW IF EXISTS expense;
CREATE VIEW expense AS
SELECT
  CAST(empno AS INT)              AS empno,
  TRIM(date_time)                 AS date_time,
  TRIM(description)               AS description,
  TRIM(type)                      AS type,
  CAST(`count` AS INT)            AS item_count,
  CAST(payment AS DECIMAL(10,2))  AS payment
FROM expense_raw
WHERE CAST(empno AS INT) IS NOT NULL;