-- 01. Written for PostgreSQL.
-- Q1. Sales are up. Is profit?
-- Contribution = net sales - refunds - product cost - shipping.
-- All amounts are in ringgit (RM).
-- Refunds are counted in the year of the original order.
-- Returned goods are treated as written off (no cost recovered).

WITH clean_lines AS (      -- the raw export contains duplicated rows
    SELECT DISTINCT * FROM order_lines
),
line_totals AS (           -- aggregate to order level before joining shipping
    SELECT l.order_id,
           SUM(l.net_amount)                         AS net_sales,
           SUM(l.quantity * l.list_price)            AS gross_sales,
           SUM(l.quantity * l.unit_cost)             AS product_cost,
           SUM(COALESCE(r.refund_amount, 0))         AS refunds
    FROM clean_lines l
    LEFT JOIN returns r ON r.order_line_id = l.order_line_id
    GROUP BY l.order_id
)
SELECT EXTRACT(YEAR FROM o.order_date)               AS order_year,
       COUNT(*)                                      AS orders,
       ROUND(SUM(t.gross_sales))                     AS gross_sales,
       ROUND(SUM(t.gross_sales - t.net_sales))       AS discounts,
       ROUND(SUM(t.net_sales))                       AS net_sales,
       ROUND(SUM(t.refunds))                         AS refunds,
       ROUND(SUM(t.product_cost))                    AS product_cost,
       ROUND(SUM(o.shipping_cost))                   AS shipping,
       ROUND(SUM(t.net_sales - t.refunds
                 - t.product_cost - o.shipping_cost)) AS contribution
FROM orders o
JOIN line_totals t ON t.order_id = o.order_id
GROUP BY EXTRACT(YEAR FROM o.order_date)
ORDER BY order_year;
