-- 02. Clean the raw data
-- Raw tables are never changed. Cleaned versions are views named clean_*,
-- so every fix can be traced and the script can be run again safely.
-- Written for PostgreSQL.

-- ---------------------------------------------------------------
-- Fix 1. State names
-- Problem:  the same state is spelled several ways (KL, Penang, JOHOR).
-- Decision: map each variant to the official OpenDOSM name, so sales
--           can be joined to the real state-level statistics.
-- ---------------------------------------------------------------
DROP VIEW IF EXISTS order_report;   -- made by file 04; run 04 again after this file
DROP VIEW IF EXISTS clean_customers;
DROP TABLE IF EXISTS state_alias;

CREATE TABLE state_alias (
    alias TEXT PRIMARY KEY,      -- lower case, no outer spaces
    state TEXT NOT NULL          -- official name, as in the states table
);

INSERT INTO state_alias (alias, state) VALUES
    ('kl',           'W.P. Kuala Lumpur'),
    ('kuala lumpur', 'W.P. Kuala Lumpur'),
    ('penang',       'Pulau Pinang'),
    ('p. pinang',    'Pulau Pinang'),
    ('malacca',      'Melaka'),
    ('n. sembilan',  'Negeri Sembilan'),
    ('johore',       'Johor');

CREATE VIEW clean_customers AS
SELECT c.customer_id,
       COALESCE(s.state, a.state) AS state,    -- NULL = unknown spelling, caught below
       c.segment,
       c.signup_date
FROM customers c
LEFT JOIN states s      ON LOWER(s.state) = LOWER(TRIM(c.state))  -- fixes case and spaces
LEFT JOIN state_alias a ON a.alias = LOWER(TRIM(c.state));        -- fixes other names

-- ---------------------------------------------------------------
-- Fix 2. Duplicate order lines
-- Problem:  some rows were exported twice, which overstates sales.
-- Decision: keep one copy. DISTINCT is safe because the duplicates match
--           in every column; the check below fails if any ever differ.
-- ---------------------------------------------------------------
DROP VIEW IF EXISTS clean_order_lines;

CREATE VIEW clean_order_lines AS
SELECT DISTINCT
       order_line_id, order_id, product_id, quantity,
       list_price, discount_pct, net_amount, unit_cost
FROM order_lines;

-- ---------------------------------------------------------------
-- Fix 3. Missing delivery dates
-- Problem:  some orders have no delivered_date.
-- Decision: keep the orders, because their sales are real, but do not
--           guess a date. is_late stays NULL, so AVG(is_late) skips them.
-- ---------------------------------------------------------------
DROP VIEW IF EXISTS clean_orders;

CREATE VIEW clean_orders AS
SELECT order_id, customer_id, fulfilment_site, channel,
       order_date, promised_date, delivered_date,
       shipping_method, shipping_cost,
       CASE WHEN delivered_date IS NULL THEN NULL
            WHEN delivered_date > promised_date THEN 1
            ELSE 0 END AS is_late,
       CASE WHEN delivered_date > promised_date
            THEN delivered_date - promised_date
            WHEN delivered_date IS NOT NULL THEN 0 END AS days_late
FROM orders;

-- ---------------------------------------------------------------
-- What was fixed
-- ---------------------------------------------------------------
SELECT 'Customer states corrected' AS fix, COUNT(*) AS rows_affected
FROM customers r JOIN clean_customers c ON c.customer_id = r.customer_id
WHERE r.state <> c.state
UNION ALL
SELECT 'Duplicate order lines removed',
       (SELECT COUNT(*) FROM order_lines) - (SELECT COUNT(*) FROM clean_order_lines)
UNION ALL
SELECT 'Orders with unknown delivery date',
       (SELECT COUNT(*) FROM clean_orders WHERE is_late IS NULL);

-- ---------------------------------------------------------------
-- Checks: every row should say PASS
-- ---------------------------------------------------------------
WITH checks AS (
    SELECT 'Every customer has an official state' AS check_name,
           (SELECT COUNT(*) FROM clean_customers WHERE state IS NULL) AS problems
    UNION ALL
    SELECT 'No customers lost or repeated',
           ABS((SELECT COUNT(*) FROM customers) - (SELECT COUNT(*) FROM clean_customers))
    UNION ALL
    SELECT 'Order line IDs are unique',
           (SELECT COUNT(*) - COUNT(DISTINCT order_line_id) FROM clean_order_lines)
    UNION ALL
    SELECT 'No order lines lost',
           (SELECT COUNT(DISTINCT order_line_id) FROM order_lines)
           - (SELECT COUNT(DISTINCT order_line_id) FROM clean_order_lines)
    UNION ALL
    SELECT 'Every order line has an order',
           (SELECT COUNT(*) FROM clean_order_lines l
            LEFT JOIN clean_orders o ON o.order_id = l.order_id WHERE o.order_id IS NULL)
    UNION ALL
    SELECT 'Every order has a customer',
           (SELECT COUNT(*) FROM clean_orders o
            LEFT JOIN clean_customers c ON c.customer_id = o.customer_id
            WHERE c.customer_id IS NULL)
    UNION ALL
    SELECT 'Every return has an order line',
           (SELECT COUNT(*) FROM returns r
            LEFT JOIN clean_order_lines l ON l.order_line_id = r.order_line_id
            WHERE l.order_line_id IS NULL)
    UNION ALL
    SELECT 'No order line was refunded twice',
           (SELECT COUNT(*) - COUNT(DISTINCT order_line_id) FROM returns)
    UNION ALL
    SELECT 'No delivery before its order date',
           (SELECT COUNT(*) FROM clean_orders WHERE delivered_date < order_date)
)
SELECT check_name, problems,
       CASE WHEN problems = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM checks;
