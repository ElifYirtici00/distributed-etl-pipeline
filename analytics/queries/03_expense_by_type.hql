-- =====================================================
-- 03_expense_by_type.hql
-- Soru : Hangi harcama turu en cok parayi tutuyor?
-- Girdi: expense (MongoDB'den gelen harcamalar)
-- Cikti: type | txn_count | total_items | total_payment | avg_payment
-- =====================================================
USE analytics_test;

SELECT
  type,
  COUNT(*)               AS txn_count,
  SUM(item_count)        AS total_items,
  SUM(payment)           AS total_payment,
  ROUND(AVG(payment), 2) AS avg_payment
FROM expense
GROUP BY type
ORDER BY total_payment DESC;