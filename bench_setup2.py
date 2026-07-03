import sqlite3, json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
con = sqlite3.connect('shop.db')
cur = con.cursor()

HARD = [
 ("q11","What is the median order value of completed orders? Order value is the sum of quantity * unit_price of the order's items. Use the standard median (average of the two middle values if the count is even). Return a single number rounded to 2 decimals.",
  """WITH v AS (SELECT SUM(oi.quantity*oi.unit_price) val FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY o.id),
     r AS (SELECT val, ROW_NUMBER() OVER (ORDER BY val) rn, COUNT(*) OVER () n FROM v)
     SELECT ROUND(AVG(val),2) FROM r WHERE rn IN ((n+1)/2, (n+2)/2)"""),
 ("q12","For each country that has at least one completed order, find the customer with the highest total completed-order spend. Return rows of (country, customer name), ties broken alphabetically by customer name.",
  """SELECT country, name FROM (
      SELECT c.country country, c.name name, ROW_NUMBER() OVER (PARTITION BY c.country ORDER BY SUM(oi.quantity*oi.unit_price) DESC, c.name ASC) rn
      FROM customers c JOIN orders o ON o.customer_id=c.id JOIN order_items oi ON oi.order_id=o.id
      WHERE o.status='completed' GROUP BY c.id) WHERE rn=1"""),
 ("q13","Comparing consecutive calendar months of 2025, which month had the largest absolute increase in completed-order revenue versus the immediately preceding calendar month? Only consider February through December. Return the month in YYYY-MM format.",
  """WITH mrev AS (SELECT strftime('%Y-%m',o.created_at) m, SUM(oi.quantity*oi.unit_price) rev
      FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY m)
     SELECT m FROM (SELECT m, rev - LAG(rev) OVER (ORDER BY m) d FROM mrev) WHERE d IS NOT NULL ORDER BY d DESC, m ASC LIMIT 1"""),
 ("q14","How many customers have placed at least one order and have ALL of their orders in 'completed' status? Return a single number.",
  """SELECT COUNT(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id HAVING SUM(CASE WHEN status<>'completed' THEN 1 ELSE 0 END)=0)"""),
 ("q15","Which pair of distinct products appears together in the same order most frequently (counting each order at most once per pair, any order status)? Return one row with the two product names, the alphabetically smaller name first. Break ties by the alphabetically smallest pair.",
  """WITH pairs AS (
      SELECT DISTINCT a.order_id, MIN(pa.name,pb.name) n1, MAX(pa.name,pb.name) n2
      FROM order_items a JOIN order_items b ON a.order_id=b.order_id AND a.product_id<b.product_id
      JOIN products pa ON pa.id=a.product_id JOIN products pb ON pb.id=b.product_id)
     SELECT n1, n2 FROM pairs GROUP BY n1,n2 ORDER BY COUNT(*) DESC, n1 ASC, n2 ASC LIMIT 1"""),
 ("q16","How many days is the longest gap between two consecutive order dates, looking at all distinct order dates in the table (any status)? Return a single integer number of days.",
  """WITH d AS (SELECT DISTINCT created_at FROM orders)
     SELECT CAST(MAX(julianday(created_at)-julianday(prev)) AS INTEGER) FROM (SELECT created_at, LAG(created_at) OVER (ORDER BY created_at) prev FROM d) WHERE prev IS NOT NULL"""),
 ("q17","Consider each customer's earliest completed order (break date ties by the smaller order id). What fraction of total completed-order revenue comes from these first orders? Return a single number between 0 and 1 rounded to 2 decimals.",
  """WITH ov AS (SELECT o.id, o.customer_id, o.created_at, SUM(oi.quantity*oi.unit_price) val,
        ROW_NUMBER() OVER (PARTITION BY o.customer_id ORDER BY o.created_at ASC, o.id ASC) rn
      FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY o.id)
     SELECT ROUND(SUM(CASE WHEN rn=1 THEN val ELSE 0 END)*1.0/SUM(val),2) FROM ov"""),
 ("q18","How many products have been ordered at least once overall but never appear in any completed order? Return a single number.",
  """SELECT COUNT(*) FROM (
      SELECT DISTINCT product_id FROM order_items
      EXCEPT
      SELECT DISTINCT oi.product_id FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE o.status='completed')"""),
 ("q19","Walking through the calendar months of 2025 in order and accumulating completed-order revenue, what is the first month where the cumulative revenue strictly exceeds 200000? Return the month in YYYY-MM format.",
  """WITH mrev AS (SELECT strftime('%Y-%m',o.created_at) m, SUM(oi.quantity*oi.unit_price) rev
      FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY m)
     SELECT m FROM (SELECT m, SUM(rev) OVER (ORDER BY m) c FROM mrev) WHERE c > 200000 ORDER BY m ASC LIMIT 1"""),
 ("q20","On average, how many distinct product categories does a completed order contain? Return a single number rounded to 2 decimals.",
  """SELECT ROUND(AVG(k),2) FROM (SELECT COUNT(DISTINCT p.category) k FROM orders o JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id WHERE o.status='completed' GROUP BY o.id)"""),
]

def norm_rows(rows):
    out=[]
    for r in rows:
        t=[]
        for v in r:
            if isinstance(v,(int,float)): t.append(round(float(v),2))
            else: t.append(str(v).strip() if v is not None else '')
        out.append(tuple(t))
    return sorted(out, key=lambda x: [str(i) for i in x])

Q = json.load(open('questions.json'))
new=[]
for qid,q,ref in HARD:
    rows = cur.execute(ref).fetchall()
    assert rows and rows[0][0] is not None, qid
    exp = norm_rows(rows)
    new.append({"id":qid,"q":q,"ref":ref,"expected":exp})
    print(qid, exp[:3], '...' if len(exp)>3 else '')
# 平局检查:q13/q15/q16 的第1、2名差距
t13 = cur.execute("""WITH mrev AS (SELECT strftime('%Y-%m',o.created_at) m, SUM(oi.quantity*oi.unit_price) rev FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY m) SELECT d FROM (SELECT m, rev-LAG(rev) OVER (ORDER BY m) d FROM mrev) WHERE d IS NOT NULL ORDER BY d DESC LIMIT 2""").fetchall()
t15 = cur.execute("""WITH pairs AS (SELECT DISTINCT a.order_id, MIN(pa.name,pb.name) n1, MAX(pa.name,pb.name) n2 FROM order_items a JOIN order_items b ON a.order_id=b.order_id AND a.product_id<b.product_id JOIN products pa ON pa.id=a.product_id JOIN products pb ON pb.id=b.product_id) SELECT COUNT(*) c FROM pairs GROUP BY n1,n2 ORDER BY c DESC LIMIT 2""").fetchall()
print('q13 gap top2:', t13, ' q15 pair count top2:', t15)
Q['questions'].extend(new)
json.dump(Q, open('questions.json','w'), indent=1)
print('total questions:', len(Q['questions']))
