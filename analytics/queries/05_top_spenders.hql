-- =====================================================
-- 05_top_spenders.hql
-- Soru : En cok harcama yapan 5 calisan kim?
-- Girdi: expense, emp, dept
-- Cikti: empno | ename | job | dname | salary | txn_count | total_payment
-- =====================================================
USE analytics_test;
-- Map join'i kapat: tek makinede ayri surec acmaya calisip hata veriyor (hocanin W12 Joins slaydi)
SET hive.auto.convert.join=false;

SELECT
  e.empno,
  e.ename,
  e.job,
  d.dname,
  e.sal           AS salary,
  COUNT(*)        AS txn_count,
  SUM(x.payment)  AS total_payment
FROM expense x
JOIN emp  e ON e.empno  = x.empno
JOIN dept d ON d.deptno = e.deptno
GROUP BY e.empno, e.ename, e.job, d.dname, e.sal
ORDER BY total_payment DESC
LIMIT 5;