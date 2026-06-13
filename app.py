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

            CREATE TABLE IF NOT EXISTS material_dictionary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL CHECK(type IN ('clay', 'glaze')),
                name TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(type, name)
            );

            CREATE TABLE IF NOT EXISTS kiln_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_no TEXT,
                clay TEXT,
                glaze TEXT,
                temperature REAL,
                firing_date TEXT,
                status TEXT NOT NULL DEFAULT 'firing',
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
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


@app.post("/materials")
def create_material():
    payload = request.get_json(force=True)
    material_type = payload.get("type")
    name = payload.get("name")
    if material_type not in ("clay", "glaze"):
        return jsonify({"error": "type must be 'clay' or 'glaze'"}), 400
    if not name or not name.strip():
        return jsonify({"error": "name is required"}), 400
    with closing(get_conn()) as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO material_dictionary (type, name) VALUES (?, ?)",
                (material_type, name.strip()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return jsonify({"error": "material with same type and name already exists"}), 409
        row = conn.execute(
            "SELECT * FROM material_dictionary WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return jsonify(as_dict(row)), 201


@app.get("/materials")
def list_materials():
    material_type = request.args.get("type")
    with closing(get_conn()) as conn:
        if material_type:
            if material_type not in ("clay", "glaze"):
                return jsonify({"error": "type must be 'clay' or 'glaze'"}), 400
            rows = conn.execute(
                "SELECT * FROM material_dictionary WHERE type = ? ORDER BY name ASC",
                (material_type,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM material_dictionary ORDER BY type ASC, name ASC"
            ).fetchall()
        return jsonify([as_dict(row) for row in rows])


@app.delete("/materials/<int:material_id>")
def delete_material(material_id: int):
    with closing(get_conn()) as conn:
        cursor = conn.execute(
            "DELETE FROM material_dictionary WHERE id = ?", (material_id,)
        )
        if cursor.rowcount == 0:
            return jsonify({"error": "material not found"}), 404
        conn.commit()
        return jsonify({"deleted": material_id})


@app.post("/kiln-batches")
def create_kiln_batch():
    payload = request.get_json(force=True)
    with closing(get_conn()) as conn:
        cursor = conn.execute(
            """
            INSERT INTO kiln_batches (batch_no, clay, glaze, temperature, firing_date, status, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("batch_no"),
                payload.get("clay"),
                payload.get("glaze"),
                payload.get("temperature"),
                payload.get("firing_date"),
                payload.get("status", "firing"),
                payload.get("note", ""),
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM kiln_batches WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return jsonify(as_dict(row)), 201


@app.get("/kiln-batches")
def list_kiln_batches():
    with closing(get_conn()) as conn:
        rows = conn.execute(
            "SELECT * FROM kiln_batches ORDER BY id DESC"
        ).fetchall()
        return jsonify([as_dict(row) for row in rows])


@app.get("/kiln-batches/<int:batch_id>")
def get_kiln_batch(batch_id: int):
    with closing(get_conn()) as conn:
        row = conn.execute(
            "SELECT * FROM kiln_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if row is None:
            return jsonify({"error": "batch not found"}), 404
        return jsonify(as_dict(row))
