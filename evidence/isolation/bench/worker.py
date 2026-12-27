"""One worker: apply this worktree's migration, then run ten tests. Exit 0 if all pass."""
import sys, time, psycopg
role, url = int(sys.argv[1]), sys.argv[2]
MIGRATION = {1: "ALTER TABLE orders ADD COLUMN status text NOT NULL DEFAULT 'new'",
             2: "ALTER TABLE orders RENAME COLUMN total TO amount",
             3: "CREATE TABLE invoices (id serial PRIMARY KEY, order_id int NOT NULL)",
             4: "ALTER TABLE orders ADD COLUMN currency text NOT NULL",
             5: None,
             6: "CREATE INDEX orders_customer ON orders (customer)"}
INSERT = {2: "INSERT INTO orders (customer, amount) VALUES (%s, 10)",
          4: "INSERT INTO orders (customer, total, currency) VALUES (%s, 10, 'EUR')"}
CHECK = {1: "SELECT count(*) FROM orders WHERE status = 'new'", 5: "SELECT count(*) FROM orders WHERE status = 'new'",
         2: "SELECT sum(amount) / 10 FROM orders", 4: "SELECT count(*) FROM orders WHERE currency = 'EUR'"}
try:
    with psycopg.connect(url, autocommit=True, options="-c lock_timeout=10000") as db:
        db.execute("TRUNCATE orders")
        if MIGRATION[role]:
            db.execute(MIGRATION[role])
        for test in range(10):
            db.execute("TRUNCATE orders")
            for n in range(5):
                db.execute(INSERT.get(role, "INSERT INTO orders (customer, total) VALUES (%s, 10)"), (f"c{n}",))
            time.sleep(0.05)
            got = db.execute(CHECK.get(role, "SELECT count(*) FROM orders")).fetchone()[0]
            assert got == 5, f"test {test}: expected 5, got {got}"
            if role == 3:
                db.execute("TRUNCATE invoices"); db.execute("INSERT INTO invoices (order_id) SELECT id FROM orders")
                assert db.execute("SELECT count(*) FROM invoices").fetchone()[0] == 5, "invoices"
except (psycopg.Error, AssertionError, TypeError) as e:
    print(f"{type(e).__name__}: {str(e).splitlines()[0]}"); sys.exit(1)
