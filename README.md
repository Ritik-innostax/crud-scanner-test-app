# CRUD scanner test app

A small in-memory CRUD app (Python standard library only) for testing the QA scanner's clean-up and Careful-mode behaviour locally.

## Run

    python3 server.py          # http://127.0.0.1:8090/
    python3 server.py 8091     # another port

Seeded records: customers 1-3, products 1-3. Restart the server to reset the data.

## API

- `GET/POST /api/customers`, `GET/PUT/PATCH/DELETE /api/customers/<id>`
- `GET/POST /api/products`, `GET/PUT/PATCH/DELETE /api/products/<id>`

A name is required and must not be blank or only spaces (400 otherwise). Text is stored as typed and escaped when shown on the page.
