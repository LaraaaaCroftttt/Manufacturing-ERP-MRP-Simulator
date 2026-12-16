-- Run after python database.py using a SQLite client.
-- 1. Direct bill of materials and component quantities
SELECT p.id AS parent,p.description AS assembly,
       c.id AS component,c.description,b.qty_per
FROM bom b JOIN items p ON p.id=b.parent_id
JOIN items c ON c.id=b.child_id ORDER BY p.id,c.id;
-- 2. Weekly independent finished-goods demand
SELECT d.week,i.id,i.description,d.qty
FROM demand d JOIN items i ON i.id=d.item_id
ORDER BY d.week,i.id;
-- 3. Supplier exposure across saved scenarios (purchase orders only)
SELECT o.run_id,s.name AS supplier,COUNT(*) AS order_lines,
       SUM(o.cost_cents)/100.0 AS purchase_value_eur,
       SUM(o.expedite) AS expedite_exceptions
FROM plan_orders o JOIN items i ON i.id=o.item_id
JOIN suppliers s ON s.id=i.supplier_id
GROUP BY o.run_id,s.id ORDER BY o.run_id,purchase_value_eur DESC;
-- 4. Most recent saved scenario's pre-horizon releases
SELECT i.id,i.description,o.due_week,o.release_week,o.qty
FROM plan_orders o JOIN items i ON i.id=o.item_id
WHERE o.run_id=(SELECT MAX(id) FROM plan_runs) AND o.expedite=1
ORDER BY o.release_week,i.id;
