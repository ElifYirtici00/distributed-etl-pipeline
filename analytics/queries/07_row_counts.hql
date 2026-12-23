-- =====================================================
-- 07_row_counts.hql
-- Kaynak sistemlerdeki kayit sayilarini Hive'daki sayilarla karsilastirir
-- (source-to-Hive record count reconciliation).
--
-- Kaynak sayilari (Hive EC2'deki veritabanlarina baglanamadigi icin sabit):
--   MySQL   swe307_26.dept          ->   4 kayit
--   MySQL   swe307_26.emp           ->  14 kayit
--   MongoDB distributed_etl.expenses -> 176 kayit
--
-- status: OK       -> Hive'daki sayi kaynakla ayni
--         MISMATCH -> kayit kaybi ya da fazladan kayit var
-- =====================================================
USE ${hivevar:db};

SELECT table_name,
       hive_rows,
       source_rows,
       CASE WHEN hive_rows = source_rows THEN 'OK' ELSE 'MISMATCH' END AS status
FROM (
    SELECT 'dept' AS table_name, COUNT(*) AS hive_rows, 4 AS source_rows FROM dept
    UNION ALL
    SELECT 'emp', COUNT(*), 14 FROM emp
    UNION ALL
    SELECT 'expense', COUNT(*), 176 FROM expense
) counts
ORDER BY table_name;