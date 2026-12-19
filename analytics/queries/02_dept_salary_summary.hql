-- =====================================================
-- 02_dept_salary_summary.hql
-- Soru : Her departmanda kac kisi calisiyor, maas toplami ve ortalamasi ne?
-- Girdi: dept, emp
-- Cikti: deptno | dname | emp_count | total_salary | avg_salary
-- =====================================================
USE analytics_test;
-- Map join'i kapat: tek makinede ayri surec acmaya calisip hata veriyor (hocanin W12 Joins slaydi)
SET hive.auto.convert.join=false;

SELECT
  d.deptno,
  d.dname,
  COUNT(e.empno)                    AS emp_count,
  COALESCE(SUM(e.sal), 0)           AS total_salary,
  ROUND(COALESCE(AVG(e.sal), 0), 2) AS avg_salary
FROM dept d
LEFT JOIN emp e ON e.deptno = d.deptno
GROUP BY d.deptno, d.dname
ORDER BY d.deptno;