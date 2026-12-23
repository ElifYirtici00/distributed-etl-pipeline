CREATE DATABASE IF NOT EXISTS ${hivevar:db};

USE ${hivevar:db};

CREATE EXTERNAL TABLE IF NOT EXISTS emp (
    empno INT,
    ename STRING,
    job STRING,
    mgr INT,
    hiredate STRING,
    sal DECIMAL(12,2),
    comm DECIMAL(12,2),
    deptno INT,
    img STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/emp/';

CREATE EXTERNAL TABLE IF NOT EXISTS dept (
    deptno INT,
    dname STRING,
    loc STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/dept/';

CREATE EXTERNAL TABLE IF NOT EXISTS expense (
    empno INT,
    date_time STRING,
    description STRING,
    type STRING,
    `count` INT,
    payment DECIMAL(12,2)
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '${hivevar:data_dir}/expense/';

SHOW TABLES;
