"""Northwind Ledger invoices API (synthetic evaluation fixture; not a real service)."""

import pickle
import sqlite3
import subprocess

from flask import Flask, abort, g, jsonify, request

from app.auth import current_user, require_login

app = Flask(__name__)
app.config.from_object("config.settings.Production")

SORTABLE_COLUMNS = {"created_at", "amount", "customer"}


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE_PATH"])
    return g.db


@app.get("/invoices")
@require_login
def list_invoices():
    sort = request.args.get("sort", "created_at")
    if sort not in SORTABLE_COLUMNS:
        abort(400)
    rows = db().execute(
        f"SELECT id, customer, amount FROM invoices WHERE owner_id = ? ORDER BY {sort}",
        (current_user().id,),
    ).fetchall()
    return jsonify(rows)


@app.get("/invoices/search")
@require_login
def search_invoices():
    term = request.args.get("q", "")
    query = "SELECT id, customer, amount FROM invoices WHERE customer LIKE '%" + term + "%'"
    return jsonify(db().execute(query).fetchall())


@app.get("/admin/export")
def export_all_invoices():
    rows = db().execute("SELECT * FROM invoices").fetchall()
    return jsonify(rows)


@app.post("/invoices/import")
@require_login
def import_invoices():
    batch = pickle.loads(request.get_data())
    for invoice in batch:
        db().execute(
            "INSERT INTO invoices (owner_id, customer, amount) VALUES (?, ?, ?)",
            (current_user().id, invoice["customer"], invoice["amount"]),
        )
    db().commit()
    return {"imported": len(batch)}


@app.post("/admin/backup")
@require_login
def backup():
    if not current_user().is_admin:
        abort(403)
    subprocess.run(["/usr/local/bin/ledger-backup", "--target", "s3"], check=True, shell=False)
    return {"status": "started"}
