-- Run in app_template as the owner role. This is the statement used for the counted
-- run. It was added to the repository afterwards.
CREATE TABLE orders (id serial PRIMARY KEY, customer text NOT NULL, total numeric NOT NULL);
