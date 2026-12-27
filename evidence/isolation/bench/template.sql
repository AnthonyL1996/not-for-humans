-- Run in app_template as the owner role. Reconstructed from worker.py after the
-- counted run: the original statement was not recorded.
CREATE TABLE orders (id serial PRIMARY KEY, customer text NOT NULL, total int NOT NULL);
