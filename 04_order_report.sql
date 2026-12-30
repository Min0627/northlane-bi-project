-- 04. One simple table for the dashboard (PostgreSQL)
-- Run 02_clean_data.sql first.
-- Result: a view called order_report with ONE ROW PER ORDER.
-- Power BI and all simple queries can use this instead of the raw tables.

DROP VIEW IF EXISTS order_report;

CREATE VIEW order_report AS
WITH order_totals AS (          -- add up the products inside each order
    SELECT l.order_id,
           SUM(l.quantity * l.list_price - l.net_amount) AS discounts,
           SUM(l.net_amount)                             AS net_sales,
           SUM(COALESCE(r.refund_amount, 0))             AS refunds,
           SUM(l.quantity * l.unit_cost)                 AS product_cost
    FROM clean_order_lines l
    LEFT JOIN returns r ON r.order_line_id = l.order_line_id
    GROUP BY l.order_id
)
SELECT o.order_id,
       o.order_date,
       CAST(EXTRACT(YEAR FROM o.order_date) AS INTEGER) AS order_year,
       o.fulfilment_site AS site,
       c.state           AS customer_state,
       o.channel,
       t.net_sales,
       t.discounts,
       t.refunds,
       t.product_cost,
       o.shipping_cost   AS shipping,
       t.net_sales - t.refunds - t.product_cost - o.shipping_cost AS profit,
       o.is_late         -- 1 = late, 0 = on time, empty = unknown
FROM clean_orders o
JOIN order_totals t    ON t.order_id = o.order_id
JOIN clean_customers c ON c.customer_id = o.customer_id;

-- Quick look: should show 2 rows, 2024 and 2025
SELECT order_year,
       ROUND(SUM(net_sales)) AS sales,
       ROUND(SUM(profit))    AS profit
FROM order_report
GROUP BY order_year
ORDER BY order_year;
