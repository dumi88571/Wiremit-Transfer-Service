USE wiremit_transfers;

-- (a) PENDING transfers older than 1 hour, with customer and recipient names
SELECT
    t.id AS transfer_id,
    c.full_name AS customer_name,
    r.full_name AS recipient_name,
    t.amount,
    t.fee,
    t.total,
    t.status,
    t.created_at
FROM transfers t
JOIN customers c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < NOW() - INTERVAL 1 HOUR
ORDER BY t.created_at ASC;

-- (b) Total amount and total fees per customer for the current month, highest first
-- Excludes CANCELLED and FAILED transfers so only active/completed volume is counted
SELECT
    c.id AS customer_id,
    c.full_name AS customer_name,
    COUNT(t.id) AS transfer_count,
    COALESCE(SUM(t.amount), 0.00) AS total_amount,
    COALESCE(SUM(t.fee), 0.00) AS total_fees
FROM customers c
JOIN transfers t ON t.customer_id = c.id
WHERE YEAR(t.created_at) = YEAR(CURDATE())
  AND MONTH(t.created_at) = MONTH(CURDATE())
  AND t.status IN ('PENDING', 'PAID')
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC;

-- (c) Customers who have never sent a transfer
SELECT
    c.id AS customer_id,
    c.full_name,
    c.email,
    c.phone,
    c.created_at
FROM customers c
LEFT JOIN transfers t ON t.customer_id = c.id
WHERE t.id IS NULL
ORDER BY c.id ASC;
