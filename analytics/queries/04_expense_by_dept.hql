-- =====================================================
-- 04_expense_by_dept.hql
-- Soru : Hangi departman ne kadar harcamis?
--        (MongoDB'deki harcamalar + MySQL'deki calisan/departman bilgisi)
-- Girdi: dept, emp, expense
-- Cikti: deptno | dname | spenders | txn_count | total_payment | avg_per_employee
-- =====================================================
USE analytics_test;
-- Map join'i kapat: tek makinede ayri surec acmaya calisip hata veriyor (hocanin W12 Joins slaydi)
SET hive.auto.convert.join=false;

SELECT
  d.deptno,
  d.dname,
  COUNT(DISTINCT x.empno)            AS spenders,
  COUNT(x.empno)                     AS txn_count,
  COALESCE(SUM(x.payment), 0)        AS total_payment,
  COALESCE(ROUND(SUM(x.payment) / COUNT(DISTINCT x.empno), 2), 0) AS avg_per_employee
FROM dept d
LEFT JOIN emp e     ON e.deptno = d.deptno
LEFT JOIN expense x ON x.empno  = e.empno
GROUP BY d.deptno, d.dname
ORDER BY total_payment DESC;