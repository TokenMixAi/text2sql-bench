import sqlite3, random, json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

DDL = """CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL, price REAL NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id), status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE order_items (order_id INTEGER NOT NULL REFERENCES orders(id), product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL, unit_price REAL NOT NULL);"""

def build(seed):
    rng = random.Random(seed)
    if os.path.exists('shop.db'): os.remove('shop.db')
    con = sqlite3.connect('shop.db'); cur = con.cursor()
    cur.executescript(DDL)
    countries = ['US','DE','JP','BR','FR','IN','GB','CN']
    first = ['Alex','Sam','Jordan','Taylor','Casey','Morgan','Riley','Quinn','Avery','Dana','Kai','Lee','Noor','Omar','Yuki','Wei','Ana','Luis','Emma','Ravi']
    last = ['Smith','Kim','Tanaka','Silva','Muller','Patel','Brown','Chen','Garcia','Dubois','Ito','Khan','Novak','Costa','Wang','Berg','Rossi','Sato','Lopez','Das']
    names = set()
    for i in range(1,61):
        while True:
            n = f"{rng.choice(first)} {rng.choice(last)}"
            if n not in names: names.add(n); break
        cur.execute("INSERT INTO customers VALUES (?,?,?,?)", (i,n,rng.choice(countries),f"2024-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}"))
    cats = ['Electronics','Books','Home','Sports','Toys']
    prods = []
    for i in range(1,21):
        c = cats[(i-1)%5]
        p = round(rng.uniform(5,500),2)
        prods.append((i,f"{c} Item {i}",c,p))
        cur.execute("INSERT INTO products VALUES (?,?,?,?)", prods[-1])
    oid=0
    for _ in range(350):
        oid+=1
        cust = rng.randint(1,52)  # customers 53-60 never order
        status = rng.choices(['completed','cancelled','refunded'],[0.75,0.15,0.10])[0]
        dt = f"2025-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}"
        cur.execute("INSERT INTO orders VALUES (?,?,?,?)",(oid,cust,status,dt))
        for _ in range(rng.randint(1,4)):
            pid = rng.randint(1,20)
            cur.execute("INSERT INTO order_items VALUES (?,?,?,?)",(oid,pid,rng.randint(1,5),prods[pid-1][3]))
    con.commit()
    return con

QUESTIONS = [
 ("q01","How many orders are there in total? Return a single number.",
  "SELECT COUNT(*) FROM orders"),
 ("q02","Which 3 countries have the most customers? Return only the country codes, ordered by customer count descending, ties broken alphabetically by country code.",
  "SELECT country FROM customers GROUP BY country ORDER BY COUNT(*) DESC, country ASC LIMIT 3"),
 ("q03","What is the total revenue from completed orders? Revenue is quantity * unit_price summed over order items. Return a single number rounded to 2 decimals.",
  "SELECT ROUND(SUM(oi.quantity*oi.unit_price),2) FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE o.status='completed'"),
 ("q04","Which product category generated the highest revenue across completed orders? Return only the category name.",
  "SELECT p.category FROM order_items oi JOIN orders o ON o.id=oi.order_id JOIN products p ON p.id=oi.product_id WHERE o.status='completed' GROUP BY p.category ORDER BY SUM(oi.quantity*oi.unit_price) DESC LIMIT 1"),
 ("q05","Which customer has the highest total spend on completed orders? Return only the customer's name.",
  "SELECT c.name FROM customers c JOIN orders o ON o.customer_id=c.id JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY c.id ORDER BY SUM(oi.quantity*oi.unit_price) DESC LIMIT 1"),
 ("q06","Which calendar month of 2025 had the most orders (any status)? Return the month in YYYY-MM format. If tied, return the earliest such month.",
  "SELECT strftime('%Y-%m',created_at) m FROM orders GROUP BY m ORDER BY COUNT(*) DESC, m ASC LIMIT 1"),
 ("q07","What is the average order value of completed orders? Order value is the sum of quantity * unit_price of the order's items. Return a single number rounded to 2 decimals.",
  "SELECT ROUND(AVG(v),2) FROM (SELECT SUM(oi.quantity*oi.unit_price) v FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY o.id)"),
 ("q08","How many customers have never placed any order? Return a single number.",
  "SELECT COUNT(*) FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id=c.id)"),
 ("q09","For each product category, find the best-selling product by total quantity sold across all orders. Return rows of (category, product name), ties broken alphabetically by product name.",
  """SELECT category, name FROM (SELECT p.category category, p.name name, ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(oi.quantity) DESC, p.name ASC) rn FROM products p JOIN order_items oi ON oi.product_id=p.id GROUP BY p.id) WHERE rn=1"""),
 ("q10","Among customers who placed at least one completed order, what share placed two or more completed orders? Return a single number between 0 and 1 rounded to 2 decimals.",
  "SELECT ROUND(AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END),2) FROM (SELECT customer_id, COUNT(*) n FROM orders WHERE status='completed' GROUP BY customer_id)"),
]

def norm_rows(rows):
    out=[]
    for r in rows:
        t=[]
        for v in r:
            if isinstance(v,float): t.append(round(v,2))
            elif isinstance(v,int): t.append(round(float(v),2))
            else: t.append(str(v).strip())
        out.append(tuple(t))
    return sorted(out, key=lambda x: [str(i) for i in x])

seed=42
while True:
    con = build(seed); cur = con.cursor()
    expected = {}
    ok=True
    for qid,q,ref in QUESTIONS:
        rows = cur.execute(ref).fetchall()
        if not rows or rows[0][0] is None: ok=False; break
        expected[qid]=norm_rows(rows)
    # tie checks for uniqueness-sensitive questions
    if ok:
        t4 = cur.execute("SELECT SUM(oi.quantity*oi.unit_price) v FROM order_items oi JOIN orders o ON o.id=oi.order_id JOIN products p ON p.id=oi.product_id WHERE o.status='completed' GROUP BY p.category ORDER BY v DESC LIMIT 2").fetchall()
        t5 = cur.execute("SELECT SUM(oi.quantity*oi.unit_price) v FROM customers c JOIN orders o ON o.customer_id=c.id JOIN order_items oi ON oi.order_id=o.id WHERE o.status='completed' GROUP BY c.id ORDER BY v DESC LIMIT 2").fetchall()
        if abs(t4[0][0]-t4[1][0])<1 or abs(t5[0][0]-t5[1][0])<1: ok=False
    if ok: break
    seed+=1
print("seed:",seed)
json.dump({"ddl":DDL,"seed":seed,"questions":[{"id":a,"q":b,"ref":c,"expected":expected[a]} for a,b,c in QUESTIONS]}, open('questions.json','w'), indent=1)
for qid,q,ref in QUESTIONS:
    print(qid, expected[qid][:3], '...' if len(expected[qid])>3 else '')
