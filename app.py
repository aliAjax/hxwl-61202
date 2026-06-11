import sqlite3
from contextlib import closing

from flask import Flask, jsonify, request

DB_PATH = "tool_cabinet.db"

app = Flask(__name__)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_conn()) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tools (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                spec TEXT NOT NULL,
                cubby TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'available'
            );

            CREATE TABLE IF NOT EXISTS borrow_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tool_id INTEGER NOT NULL,
                borrower TEXT NOT NULL,
                borrowed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                returned_at TEXT,
                note TEXT DEFAULT '',
                FOREIGN KEY(tool_id) REFERENCES tools(id)
            );
            """
        )
        conn.commit()


def as_dict(row):
    return dict(row) if row is not None else None


@app.before_request
def ensure_db() -> None:
    init_db()


@app.get("/health")
def health():
    return jsonify({"status": "ok", "port": 61202})


@app.post("/tools")
def create_tool():
    payload = request.get_json(force=True)
    with closing(get_conn()) as conn:
        cursor = conn.execute(
            "INSERT INTO tools (name, spec, cubby) VALUES (?, ?, ?)",
            (payload["name"], payload["spec"], payload["cubby"]),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tools WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify(as_dict(row)), 201


@app.get("/tools")
def list_tools():
    status = request.args.get("status")
    with closing(get_conn()) as conn:
        if status:
            rows = conn.execute("SELECT * FROM tools WHERE status = ? ORDER BY id DESC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tools ORDER BY id DESC").fetchall()
        return jsonify([as_dict(row) for row in rows])


@app.post("/tools/<int:tool_id>/borrow")
def borrow_tool(tool_id: int):
    payload = request.get_json(force=True)
    with closing(get_conn()) as conn:
        tool = conn.execute("SELECT * FROM tools WHERE id = ?", (tool_id,)).fetchone()
        if tool is None:
            return jsonify({"error": "Tool not found"}), 404
        if tool["status"] != "available":
            return jsonify({"error": "Tool is not available"}), 409
        cursor = conn.execute(
            "INSERT INTO borrow_records (tool_id, borrower, note) VALUES (?, ?, ?)",
            (tool_id, payload["borrower"], payload.get("note", "")),
        )
        conn.execute("UPDATE tools SET status = 'borrowed' WHERE id = ?", (tool_id,))
        conn.commit()
        row = conn.execute("SELECT * FROM borrow_records WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify(as_dict(row)), 201


@app.post("/tools/<int:tool_id>/return")
def return_tool(tool_id: int):
    with closing(get_conn()) as conn:
        record = conn.execute(
            """
            SELECT * FROM borrow_records
            WHERE tool_id = ? AND returned_at IS NULL
            ORDER BY borrowed_at DESC LIMIT 1
            """,
            (tool_id,),
        ).fetchone()
        if record is None:
            return jsonify({"error": "Open borrow record not found"}), 404
        conn.execute(
            "UPDATE borrow_records SET returned_at = CURRENT_TIMESTAMP WHERE id = ?",
            (record["id"],),
        )
        conn.execute("UPDATE tools SET status = 'available' WHERE id = ?", (tool_id,))
        conn.commit()
        return jsonify({"returned": tool_id})


@app.post("/tools/<int:tool_id>/damage")
def report_damage(tool_id: int):
    with closing(get_conn()) as conn:
        cursor = conn.execute("UPDATE tools SET status = 'damaged' WHERE id = ?", (tool_id,))
        if cursor.rowcount == 0:
            return jsonify({"error": "Tool not found"}), 404
        conn.commit()
        return jsonify({"damaged": tool_id})


@app.get("/borrows")
def list_borrows():
    with closing(get_conn()) as conn:
        rows = conn.execute(
            """
            SELECT b.*, t.name AS tool_name, t.spec AS tool_spec
            FROM borrow_records b
            JOIN tools t ON t.id = b.tool_id
            ORDER BY b.borrowed_at DESC
            """
        ).fetchall()
        return jsonify([as_dict(row) for row in rows])


@app.get("/borrows/open")
def open_borrows():
    with closing(get_conn()) as conn:
        rows = conn.execute(
            """
            SELECT b.*, t.name AS tool_name, t.cubby
            FROM borrow_records b
            JOIN tools t ON t.id = b.tool_id
            WHERE b.returned_at IS NULL
            ORDER BY b.borrowed_at DESC
            """
        ).fetchall()
        return jsonify([as_dict(row) for row in rows])
