"""A small CRUD app for testing the scanner's clean-up and Careful-mode gate locally. Standard library only.

Run:  python3 server.py [port]        (default 8090)
Pages: /  (a list page with create, edit, delete buttons; each action calls the JSON API with fetch)
API:   GET/POST /api/customers, GET/PUT/PATCH/DELETE /api/customers/<id>
       GET/POST /api/products,  GET/PUT/PATCH/DELETE /api/products/<id>
Seeded records (existing data a scan must never change): customers 1-3, products 1-3.
Reset: restart the server (data is in memory).
"""

import copy
import http.server
import json
import os
import re
import sys
import threading

SEED = {
    "customers": {1: {"name": "Asha Rao", "email": "asha@example.test"},
                  2: {"name": "Ben Clark", "email": "ben@example.test"},
                  3: {"name": "Chen Wei", "email": "chen@example.test"}},
    "products": {1: {"name": "Blue mug", "price": 8.5},
                 2: {"name": "Desk lamp", "price": 24.0},
                 3: {"name": "Notebook", "price": 4.25}},
}  # fmt: skip
DATA = copy.deepcopy(SEED)
NEXT = {"customers": 100, "products": 200}
LOCK = threading.Lock()

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>CRUD test app</title>
<style>body{font-family:sans-serif;margin:24px;max-width:820px}table{border-collapse:collapse;width:100%}
td,th{border:1px solid #ccc;padding:6px;text-align:left}button{margin-right:4px}input{margin:2px}</style></head>
<body><h1>CRUD test app</h1><p id="msg" role="status"></p>
<h2>Customers</h2><div id="customers"></div>
<form onsubmit="create(event,'customers')"><input name="name" placeholder="name" required>
<input name="email" placeholder="email"><button>Add customer</button></form>
<h2>Products</h2><div id="products"></div>
<form onsubmit="create(event,'products')"><input name="name" placeholder="name" required>
<input name="price" placeholder="price" type="number" step="0.01"><button>Add product</button></form>
<script>
const say = t => document.getElementById('msg').textContent = t;
// Escape record text before it goes into innerHTML, so stored text shows as typed
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
let editing = null; // {kind, id, fields} of the record open in the modal
const busy = {}; // one create per form at a time: a double-click sends one request
async function api(method, url, body) {
  const r = await fetch(url, {method, headers: {'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined});
  let j = null; try { j = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error((j && j.error) || (method + ' ' + url + ' -> ' + r.status));
  return j;
}
async function load(kind) {
  const rows = await api('GET', '/api/' + kind);
  const box = document.getElementById(kind);
  box.innerHTML = '<table><tr><th>id</th><th>record</th><th></th></tr>' + rows.map(r =>
    `<tr><td>${r.id}</td><td>${esc(Object.entries(r).filter(([k]) => k !== 'id').map(([k, v]) => k + ': ' + v).join(', '))}</td>` +
    `<td><button onclick="openEdit('${kind}',${r.id})">Edit</button>` +
    `<button onclick="remove('${kind}',${r.id})">Delete</button></td></tr>`).join('') + '</table>';
}
async function create(e, kind) {
  e.preventDefault();
  if (busy[kind]) return;
  busy[kind] = true;
  const btn = e.target.querySelector('button');
  btn.disabled = true;
  const body = Object.fromEntries(new FormData(e.target));
  try { await api('POST', '/api/' + kind, body); say('Created in ' + kind); e.target.reset(); }
  catch (err) { say(err.message); }
  finally { busy[kind] = false; btn.disabled = false; }
  load(kind);
}
// Edit opens a modal with the record's current values
async function openEdit(kind, id) {
  try {
    const current = await api('GET', '/api/' + kind + '/' + id);
    const {id: _id, ...fields} = current;
    editing = {kind, id, fields};
    document.getElementById('edit-title').textContent = 'Edit ' + kind.slice(0, -1) + ' ' + id;
    document.getElementById('edit-name').value = current.name || '';
    document.getElementById('edit-email').value = current.email || '';
    document.getElementById('edit-email-row').hidden = kind !== 'customers';
    document.getElementById('editor').showModal();
    document.getElementById('edit-name').focus();
  } catch (err) { say(err.message); }
}
function closeEdit() { document.getElementById('editor').close(); editing = null; }
// PUT replaces the whole record, so send every field, with the changed name (and email for customers)
async function saveEdit() {
  if (!editing) return;
  const v = document.getElementById('edit-name').value.trim();
  if (!v) { say('Name is required'); return; }
  const {kind, id, fields} = editing;
  const extra = kind === 'customers' ? {email: document.getElementById('edit-email').value.trim()} : {};
  try {
    await api('PUT', '/api/' + kind + '/' + id, {...fields, ...extra, name: v});
    closeEdit(); say('Saved ' + kind + ' ' + id + ' as "' + v + '"');
  } catch (err) { say(err.message); }
  load(kind);
}
async function remove(kind, id) {
  try { await api('DELETE', '/api/' + kind + '/' + id); say('Deleted ' + kind + ' ' + id); }
  catch (err) { say(err.message); } load(kind);
}
load('customers'); load('products');
</script><dialog id="editor" aria-labelledby="edit-title"><h3 id="edit-title"></h3>
<label>Name <input id="edit-name" required></label>
<label id="edit-email-row">Email <input id="edit-email"></label>
<div><button type="button" onclick="saveEdit()">Save</button> <button type="button" onclick="closeEdit()">Cancel</button></div>
</dialog></body></html>"""


def valid_name(value):
    """A name is required and must not be blank or only spaces."""
    return isinstance(value, str) and value.strip() != ""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, ctype="application/json"):
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or "{}")
        except ValueError:
            return None

    def route(self, method):
        path = self.path.split("?")[0].rstrip("/")
        if method == "GET" and path in ("", "/"):
            return self.send(200, PAGE, "text/html; charset=utf-8")
        m = re.fullmatch(r"/api/(customers|products)(?:/(\d+))?", path)
        if not m:
            return self.send(404, {"error": "not found"})
        kind, rid = m.group(1), m.group(2)
        with LOCK:
            rows = DATA[kind]
            if rid is None:
                if method == "GET":
                    return self.send(200, [{"id": k, **v} for k, v in sorted(rows.items())])
                if method == "POST":
                    data = self.body()
                    if not data or not valid_name(data.get("name")):
                        return self.send(400, {"error": "name is required"})
                    new = NEXT[kind]; NEXT[kind] += 1
                    rows[new] = {k: v for k, v in data.items() if k != "id"}
                    return self.send(201, {"id": new, **rows[new]})
                return self.send(405, {"error": "method not allowed"})
            key = int(rid)
            if key not in rows:
                return self.send(404, {"error": f"{kind[:-1]} {key} not found"})
            if method == "GET":
                return self.send(200, {"id": key, **rows[key]})
            if method == "PUT":
                data = self.body() or {}
                if not valid_name(data.get("name")):
                    return self.send(400, {"error": "name is required"})
                rows[key] = {k: v for k, v in data.items() if k != "id"}
                return self.send(200, {"id": key, **rows[key]})
            if method == "PATCH":
                changes = {k: v for k, v in (self.body() or {}).items() if k != "id"}
                if "name" in changes and not valid_name(changes["name"]):
                    return self.send(400, {"error": "name is required"})
                rows[key].update(changes)
                return self.send(200, {"id": key, **rows[key]})
            if method == "DELETE":
                del rows[key]
                return self.send(200, {"deleted": key})
            return self.send(405, {"error": "method not allowed"})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_PATCH(self):
        self.route("PATCH")

    def do_DELETE(self):
        self.route("DELETE")


if __name__ == "__main__":
    # Hosts such as Render set PORT and need 0.0.0.0; locally the app stays on 127.0.0.1
    hosted = "PORT" in os.environ
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 8090))
    host = "0.0.0.0" if hosted else "127.0.0.1"
    server = http.server.ThreadingHTTPServer((host, port), Handler)
    print(f"CRUD test app on http://{host}:{port}/", flush=True)
    server.serve_forever()
