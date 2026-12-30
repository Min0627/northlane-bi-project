-- 03. Where did the profit go? (PostgreSQL)
-- Run 02_clean_data.sql first.
--
-- Idea: if every cost had stayed at its 2024 share of sales, extra sales
-- would have added profit. This measures that gain, then what each cost
-- took away by growing faster than sales. The steps add up exactly.

-- Step 1: total sales and costs for each order
WITH order_totals AS (
    SELECT l.order_id,
           SUM(l.quantity * l.list_price)                AS full_price_sales,
           SUM(l.quantity * l.list_price - l.net_amount) AS discounts,
           SUM(COALESCE(r.refund_amount, 0))             AS refunds,
           SUM(l.quantity * l.unit_cost)                 AS product_cost
    FROM clean_order_lines l
    LEFT JOIN returns r ON r.order_line_id = l.order_line_id
    GROUP BY l.order_id
),
-- Step 2: add everything up for each year
yearly AS (
    SELECT EXTRACT(YEAR FROM o.order_date) AS yr,
           SUM(t.full_price_sales)         AS sales,
           SUM(t.discounts)                AS discounts,
           SUM(t.refunds)                  AS refunds,
           SUM(t.product_cost)             AS product_cost,
           SUM(o.shipping_cost)            AS shipping
    FROM clean_orders o
    JOIN order_totals t ON t.order_id = o.order_id
    GROUP BY EXTRACT(YEAR FROM o.order_date)
),
-- Step 3: put 2024 (a) and 2025 (b) side by side
-- growth = how many times bigger 2025 sales were than 2024 sales
compared AS (
    SELECT a.sales - a.discounts - a.refunds - a.product_cost - a.shipping AS profit_2024,
           b.sales - b.discounts - b.refunds - b.product_cost - b.shipping AS profit_2025,
           b.sales / a.sales AS growth,
           a.discounts    AS disc_a, b.discounts    AS disc_b,
           a.refunds      AS ref_a,  b.refunds      AS ref_b,
           a.shipping     AS ship_a, b.shipping     AS ship_b,
           a.product_cost AS cost_a, b.product_cost AS cost_b
    FROM yearly a
    JOIN yearly b ON a.yr = 2024 AND b.yr = 2025
)
-- Step 4: one row for each step from 2024 profit to 2025 profit
SELECT 1 AS step, '2024 profit' AS item, ROUND(profit_2024) AS amount_rm FROM compared
UNION ALL
SELECT 2, 'Gain from selling more',     ROUND(profit_2024 * (growth - 1)) FROM compared
UNION ALL
SELECT 3, 'Lost to deeper discounts',   ROUND(disc_a * growth - disc_b)   FROM compared
UNION ALL
SELECT 4, 'Lost to more refunds',       ROUND(ref_a  * growth - ref_b)    FROM compared
UNION ALL
SELECT 5, 'Change in shipping cost',    ROUND(ship_a * growth - ship_b)   FROM compared
UNION ALL
SELECT 6, 'Change in product cost',     ROUND(cost_a * growth - cost_b)   FROM compared
UNION ALL
SELECT 7, '2025 profit',                ROUND(profit_2025)                FROM compared
ORDER BY step;
