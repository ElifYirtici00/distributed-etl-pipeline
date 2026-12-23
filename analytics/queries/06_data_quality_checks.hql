-- =====================================================
-- 06_data_quality_checks.hql
-- Soru : Veride kurallara uymayan (bozuk) satir var mi?
-- Girdi: dept, emp, expense (hangi veritabani oldugu ayar dosyasindan gelir)
-- Cikti: check_name | failed_rows
--        failed_rows = 0  -> kural saglaniyor
--        failed_rows > 0  -> o kadar bozuk satir var
--
-- Calistirma:
--   beeline -u jdbc:hive2:// -n $USER -i analytics/config/test.hql \
--     -f analytics/queries/06_data_quality_checks.hql
-- =====================================================
USE ${hivevar:db};
-- Map join'i kapat: tek makinede ayri surec acmaya calisip hata veriyor (hocanin W12 Joins slaydi)
SET hive.auto.convert.join=false;

SELECT check_name, failed_rows
FROM (
  -- ---------- emp (MySQL'den) ----------

  -- Ayni calisan numarasi birden fazla kez var mi?
  SELECT 'emp_duplicate_empno' AS check_name,
         COUNT(*) - COUNT(DISTINCT empno) AS failed_rows
  FROM emp

  UNION ALL
  -- Maas negatif mi?
  SELECT 'emp_negative_salary', COUNT(*)
  FROM emp WHERE sal < 0

  UNION ALL
  -- Maas bos ya da sayi degil mi? (sayiya cevrilemeyen deger NULL olur)
  SELECT 'emp_invalid_salary', COUNT(*)
  FROM emp WHERE sal IS NULL

  UNION ALL
  -- Departman bos mu?
  SELECT 'emp_missing_deptno', COUNT(*)
  FROM emp WHERE deptno IS NULL

  UNION ALL
  -- Departman dolu ama dept tablosunda boyle bir departman yok mu?
  SELECT 'emp_unknown_deptno', COUNT(*)
  FROM emp e
  LEFT JOIN dept d ON e.deptno = d.deptno
  WHERE e.deptno IS NOT NULL AND d.deptno IS NULL

  -- ---------- expense (MongoDB'den) ----------

  UNION ALL
  -- Harcama, emp tablosunda olmayan bir calisana mi ait?
  SELECT 'expense_unknown_empno', COUNT(*)
  FROM expense x
  LEFT JOIN emp e ON x.empno = e.empno
  WHERE e.empno IS NULL

  UNION ALL
  -- Tutar negatif mi?
  SELECT 'expense_negative_payment', COUNT(*)
  FROM expense WHERE payment < 0

  UNION ALL
  -- Adet bos, sayi degil ya da sifir/negatif mi?
  SELECT 'expense_invalid_count', COUNT(*)
  FROM expense WHERE item_count IS NULL OR item_count <= 0

  UNION ALL
  -- Tarih bos mu?
  SELECT 'expense_missing_date', COUNT(*)
  FROM expense WHERE date_time IS NULL OR date_time = ''
) checks
ORDER BY check_name;