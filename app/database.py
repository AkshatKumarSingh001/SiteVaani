"""SQLite persistence, schema initialization, and pre-seeded demo data for SiteVaani."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator, Optional

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent / "sitevaani.db")


def get_db_path(db_path: Optional[str] = None) -> str:
    """Resolve the active SQLite database path."""
    if db_path:
        return db_path
    return os.environ.get("DATABASE_PATH", DEFAULT_DB_PATH)


@contextmanager
def get_connection(db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with row access and foreign keys enabled."""
    conn = sqlite3.connect(get_db_path(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    """Create database tables if missing and seed initial data on first startup."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                is_default INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS workers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id INTEGER NOT NULL REFERENCES sites(id),
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                daily_rate INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id INTEGER NOT NULL REFERENCES sites(id),
                worker_id INTEGER REFERENCES workers(id),
                worker_name TEXT NOT NULL,
                role TEXT NOT NULL,
                headcount INTEGER NOT NULL DEFAULT 1,
                days REAL NOT NULL,
                daily_rate INTEGER NOT NULL,
                entry_date TEXT NOT NULL,
                batch_id TEXT,
                is_undone INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS kharchi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id INTEGER NOT NULL REFERENCES sites(id),
                worker_id INTEGER NOT NULL REFERENCES workers(id),
                worker_name TEXT NOT NULL,
                amount INTEGER NOT NULL,
                entry_date TEXT NOT NULL,
                batch_id TEXT,
                is_undone INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id INTEGER NOT NULL REFERENCES sites(id),
                material_name TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT NOT NULL,
                entry_date TEXT NOT NULL,
                batch_id TEXT,
                is_undone INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS action_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                entry_id INTEGER NOT NULL,
                action_kind TEXT NOT NULL,
                previous_value TEXT,
                is_undone INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pending_sessions (
                session_id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        site_count = conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0]
        if site_count == 0:
            _seed_initial_data(conn)


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    """Populate initial sites, workers, and realistic earlier-week activity."""
    today = date.today()
    two_days_ago = (today - timedelta(days=2)).isoformat()
    one_day_ago = (today - timedelta(days=1)).isoformat()
    ts_two_days = f"{two_days_ago}T10:30:00"
    ts_one_day = f"{one_day_ago}T18:15:00"

    conn.execute("INSERT INTO sites (name, is_default) VALUES (?, ?)", ("Sharma Ji Site", 1))
    sharma_id = conn.execute("SELECT id FROM sites WHERE name = ?", ("Sharma Ji Site",)).fetchone()["id"]

    conn.execute("INSERT INTO sites (name, is_default) VALUES (?, ?)", ("Patel Villa", 0))
    patel_id = conn.execute("SELECT id FROM sites WHERE name = ?", ("Patel Villa",)).fetchone()["id"]

    sharma_workers = [
        ("Ramesh", "Mistri", 800),
        ("Sonu", "Beldar", 500),
        ("Raju", "Mistri", 800),
        ("Raju", "Beldar", 500),
        ("Manoj", "Mistri", 800),
        ("Vijay", "Beldar", 500),
    ]
    worker_ids: dict[tuple[int, str, str], int] = {}
    for name, role, rate in sharma_workers:
        cur = conn.execute(
            "INSERT INTO workers (site_id, name, role, daily_rate) VALUES (?, ?, ?, ?)",
            (sharma_id, name, role, rate),
        )
        worker_ids[(sharma_id, name, role)] = cur.lastrowid

    patel_workers = [
        ("Suresh", "Mistri", 850),
        ("Deepak", "Beldar", 500),
    ]
    for name, role, rate in patel_workers:
        cur = conn.execute(
            "INSERT INTO workers (site_id, name, role, daily_rate) VALUES (?, ?, ?, ?)",
            (patel_id, name, role, rate),
        )
        worker_ids[(patel_id, name, role)] = cur.lastrowid

    seed_attendance = [
        (sharma_id, worker_ids[(sharma_id, "Ramesh", "Mistri")], "Ramesh", "Mistri", 1, 1.0, 800, two_days_ago, ts_two_days),
        (sharma_id, worker_ids[(sharma_id, "Ramesh", "Mistri")], "Ramesh", "Mistri", 1, 1.0, 800, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Sonu", "Beldar")], "Sonu", "Beldar", 1, 1.0, 500, two_days_ago, ts_two_days),
        (sharma_id, worker_ids[(sharma_id, "Sonu", "Beldar")], "Sonu", "Beldar", 1, 1.0, 500, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Raju", "Mistri")], "Raju", "Mistri", 1, 1.0, 800, two_days_ago, ts_two_days),
        (sharma_id, worker_ids[(sharma_id, "Raju", "Mistri")], "Raju", "Mistri", 1, 1.0, 800, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Raju", "Beldar")], "Raju", "Beldar", 1, 1.0, 500, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Manoj", "Mistri")], "Manoj", "Mistri", 1, 1.0, 800, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Vijay", "Beldar")], "Vijay", "Beldar", 1, 1.0, 500, two_days_ago, ts_two_days),
        (patel_id, worker_ids[(patel_id, "Suresh", "Mistri")], "Suresh", "Mistri", 1, 1.0, 850, two_days_ago, ts_two_days),
        (patel_id, worker_ids[(patel_id, "Suresh", "Mistri")], "Suresh", "Mistri", 1, 1.0, 850, one_day_ago, ts_one_day),
        (patel_id, worker_ids[(patel_id, "Deepak", "Beldar")], "Deepak", "Beldar", 1, 1.0, 500, one_day_ago, ts_one_day),
    ]
    for row in seed_attendance:
        conn.execute(
            """
            INSERT INTO attendance
            (site_id, worker_id, worker_name, role, headcount, days, daily_rate, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'seed', ?)
            """,
            row,
        )

    seed_kharchi = [
        (sharma_id, worker_ids[(sharma_id, "Sonu", "Beldar")], "Sonu", 500, one_day_ago, ts_one_day),
        (sharma_id, worker_ids[(sharma_id, "Ramesh", "Mistri")], "Ramesh", 300, two_days_ago, ts_two_days),
        (patel_id, worker_ids[(patel_id, "Deepak", "Beldar")], "Deepak", 300, one_day_ago, ts_one_day),
    ]
    for row in seed_kharchi:
        conn.execute(
            """
            INSERT INTO kharchi
            (site_id, worker_id, worker_name, amount, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, 'seed', ?)
            """,
            row,
        )

    seed_materials = [
        (sharma_id, "UltraTech Cement", 50.0, "bori", two_days_ago, ts_two_days),
        (sharma_id, "Bricks (Eent)", 2000.0, "pieces", two_days_ago, ts_two_days),
        (patel_id, "ACC Cement", 30.0, "bori", one_day_ago, ts_one_day),
    ]
    for row in seed_materials:
        conn.execute(
            """
            INSERT INTO materials
            (site_id, material_name, quantity, unit, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, 'seed', ?)
            """,
            row,
        )


def new_batch_id() -> str:
    return uuid.uuid4().hex[:12]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_sites(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT id, name, is_default FROM sites ORDER BY is_default DESC, id ASC").fetchall()
        return [dict(r) for r in rows]


def get_site_by_id(site_id: Optional[int], db_path: Optional[str] = None) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        if site_id is not None:
            row = conn.execute("SELECT id, name, is_default FROM sites WHERE id = ?", (site_id,)).fetchone()
            if row:
                return dict(row)
        row = conn.execute("SELECT id, name, is_default FROM sites ORDER BY is_default DESC, id ASC LIMIT 1").fetchone()
        if not row:
            raise ValueError("No sites found in database")
        return dict(row)


def get_workers(site_id: Optional[int] = None, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        if site_id is not None:
            rows = conn.execute(
                "SELECT id, site_id, name, role, daily_rate FROM workers WHERE site_id = ? ORDER BY id ASC",
                (site_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, site_id, name, role, daily_rate FROM workers ORDER BY site_id ASC, id ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def create_attendance(
    site_id: int,
    worker_id: Optional[int],
    worker_name: str,
    role: str,
    headcount: int,
    days: float,
    daily_rate: int,
    batch_id: str,
    entry_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    d = entry_date or date.today().isoformat()
    ts = now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO attendance
            (site_id, worker_id, worker_name, role, headcount, days, daily_rate, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (site_id, worker_id, worker_name, role, headcount, days, daily_rate, d, batch_id, ts),
        )
        entry_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, 'attendance', ?, 'create', NULL, ?)
            """,
            (batch_id, entry_id, ts),
        )
        return {
            "id": entry_id,
            "site_id": site_id,
            "worker_id": worker_id,
            "worker_name": worker_name,
            "role": role,
            "headcount": headcount,
            "days": days,
            "daily_rate": daily_rate,
            "entry_date": d,
            "created_at": ts,
        }


def create_kharchi(
    site_id: int,
    worker_id: int,
    worker_name: str,
    amount: int,
    batch_id: str,
    entry_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    d = entry_date or date.today().isoformat()
    ts = now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO kharchi (site_id, worker_id, worker_name, amount, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (site_id, worker_id, worker_name, amount, d, batch_id, ts),
        )
        entry_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, 'kharchi', ?, 'create', NULL, ?)
            """,
            (batch_id, entry_id, ts),
        )
        return {
            "id": entry_id,
            "site_id": site_id,
            "worker_id": worker_id,
            "worker_name": worker_name,
            "amount": amount,
            "entry_date": d,
            "created_at": ts,
        }


def create_material(
    site_id: int,
    material_name: str,
    quantity: float,
    unit: str,
    batch_id: str,
    entry_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    d = entry_date or date.today().isoformat()
    ts = now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO materials (site_id, material_name, quantity, unit, entry_date, batch_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (site_id, material_name, quantity, unit, d, batch_id, ts),
        )
        entry_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, 'materials', ?, 'create', NULL, ?)
            """,
            (batch_id, entry_id, ts),
        )
        return {
            "id": entry_id,
            "site_id": site_id,
            "material_name": material_name,
            "quantity": quantity,
            "unit": unit,
            "entry_date": d,
            "created_at": ts,
        }


def find_latest_kharchi_for_worker(
    site_id: int,
    worker_id: int,
    amount: Optional[int] = None,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    with get_connection(db_path) as conn:
        if amount is not None:
            row = conn.execute(
                """
                SELECT * FROM kharchi
                WHERE site_id = ? AND worker_id = ? AND amount = ? AND is_undone = 0
                ORDER BY id DESC LIMIT 1
                """,
                (site_id, worker_id, amount),
            ).fetchone()
            if row:
                return dict(row)
        row = conn.execute(
            """
            SELECT * FROM kharchi
            WHERE site_id = ? AND worker_id = ? AND is_undone = 0
            ORDER BY id DESC LIMIT 1
            """,
            (site_id, worker_id),
        ).fetchone()
        return dict(row) if row else None


def update_kharchi_amount(
    kharchi_id: int,
    new_amount: int,
    batch_id: str,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    ts = now_iso()
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT * FROM kharchi WHERE id = ? AND is_undone = 0", (kharchi_id,)).fetchone()
        if not existing:
            return None
        old_amount = existing["amount"]
        conn.execute("UPDATE kharchi SET amount = ?, batch_id = ? WHERE id = ?", (new_amount, batch_id, kharchi_id))
        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, 'kharchi', ?, 'update', ?, ?)
            """,
            (batch_id, kharchi_id, json.dumps({"amount": old_amount}), ts),
        )
        updated = conn.execute("SELECT * FROM kharchi WHERE id = ?", (kharchi_id,)).fetchone()
        return dict(updated)


def find_latest_attendance_for_worker(
    site_id: int,
    worker_id: int,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM attendance
            WHERE site_id = ? AND worker_id = ? AND is_undone = 0
            ORDER BY id DESC LIMIT 1
            """,
            (site_id, worker_id),
        ).fetchone()
        return dict(row) if row else None


def update_attendance_days(
    attendance_id: int,
    new_days: float,
    batch_id: str,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    ts = now_iso()
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT * FROM attendance WHERE id = ? AND is_undone = 0", (attendance_id,)).fetchone()
        if not existing:
            return None
        old_days = existing["days"]
        conn.execute("UPDATE attendance SET days = ?, batch_id = ? WHERE id = ?", (new_days, batch_id, attendance_id))
        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, 'attendance', ?, 'update', ?, ?)
            """,
            (batch_id, attendance_id, json.dumps({"days": old_days}), ts),
        )
        updated = conn.execute("SELECT * FROM attendance WHERE id = ?", (attendance_id,)).fetchone()
        return dict(updated)


def update_worker_rate(
    worker_id: int,
    daily_rate: int,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Update a worker's daily wage rate."""
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
        if not existing:
            return None
        conn.execute("UPDATE workers SET daily_rate = ? WHERE id = ?", (daily_rate, worker_id))
        updated = conn.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
        return dict(updated)


def update_entry(
    entry_type: str,
    entry_id: int,
    *,
    days: Optional[float] = None,
    headcount: Optional[int] = None,
    daily_rate: Optional[int] = None,
    amount: Optional[int] = None,
    quantity: Optional[float] = None,
    unit: Optional[str] = None,
    material_name: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Edit an existing non-undone Today entry and record action_history for undo."""
    if entry_type not in {"attendance", "kharchi", "materials"}:
        return None
    ts = now_iso()
    batch_id = new_batch_id()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            f"SELECT * FROM {entry_type} WHERE id = ? AND is_undone = 0",
            (entry_id,),
        ).fetchone()
        if not existing:
            return None

        if entry_type == "attendance":
            new_days = float(days) if days is not None else float(existing["days"])
            new_headcount = int(headcount) if headcount is not None else int(existing["headcount"])
            new_rate = int(daily_rate) if daily_rate is not None else int(existing["daily_rate"])
            new_name = existing["worker_name"]
            if existing["worker_id"] is None and headcount is not None:
                new_name = f"{new_headcount} {existing['role']}"
            prev = {
                "days": existing["days"],
                "headcount": existing["headcount"],
                "daily_rate": existing["daily_rate"],
                "worker_name": existing["worker_name"],
            }
            conn.execute(
                "UPDATE attendance SET days = ?, headcount = ?, daily_rate = ?, worker_name = ?, batch_id = ? WHERE id = ?",
                (new_days, new_headcount, new_rate, new_name, batch_id, entry_id),
            )
        elif entry_type == "kharchi":
            new_amount = int(amount) if amount is not None else int(existing["amount"])
            prev = {"amount": existing["amount"]}
            conn.execute(
                "UPDATE kharchi SET amount = ?, batch_id = ? WHERE id = ?",
                (new_amount, batch_id, entry_id),
            )
        else:
            new_qty = float(quantity) if quantity is not None else float(existing["quantity"])
            new_unit = unit.strip() if unit else existing["unit"]
            new_mat = material_name.strip() if material_name else existing["material_name"]
            prev = {
                "quantity": existing["quantity"],
                "unit": existing["unit"],
                "material_name": existing["material_name"],
            }
            conn.execute(
                "UPDATE materials SET quantity = ?, unit = ?, material_name = ?, batch_id = ? WHERE id = ?",
                (new_qty, new_unit, new_mat, batch_id, entry_id),
            )

        conn.execute(
            """
            INSERT INTO action_history (batch_id, entry_type, entry_id, action_kind, previous_value, created_at)
            VALUES (?, ?, ?, 'update', ?, ?)
            """,
            (batch_id, entry_type, entry_id, json.dumps(prev), ts),
        )
        updated = conn.execute(f"SELECT * FROM {entry_type} WHERE id = ?", (entry_id,)).fetchone()
        return dict(updated)


def undo_entry(entry_type: str, entry_id: int, db_path: Optional[str] = None) -> bool:
    """Mark a single Today entry as undone."""
    if entry_type not in {"attendance", "kharchi", "materials"}:
        return False
    with get_connection(db_path) as conn:
        cur = conn.execute(
            f"UPDATE {entry_type} SET is_undone = 1 WHERE id = ? AND is_undone = 0",
            (entry_id,),
        )
        conn.execute(
            "UPDATE action_history SET is_undone = 1 WHERE entry_type = ? AND entry_id = ?",
            (entry_type, entry_id),
        )
        return cur.rowcount > 0


def undo_last_batch(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Revert all actions from the most recent non-undone voice batch."""
    with get_connection(db_path) as conn:
        last_row = conn.execute(
            "SELECT batch_id FROM action_history WHERE is_undone = 0 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not last_row:
            return []
        batch_id = last_row["batch_id"]
        rows = conn.execute(
            "SELECT * FROM action_history WHERE batch_id = ? AND is_undone = 0 ORDER BY id DESC",
            (batch_id,),
        ).fetchall()
        reverted: list[dict[str, Any]] = []
        for act in rows:
            etype = act["entry_type"]
            eid = act["entry_id"]
            if act["action_kind"] == "create":
                conn.execute(f"UPDATE {etype} SET is_undone = 1 WHERE id = ?", (eid,))
            elif act["action_kind"] == "update" and act["previous_value"]:
                prev = json.loads(act["previous_value"])
                if etype == "kharchi" and "amount" in prev:
                    conn.execute("UPDATE kharchi SET amount = ? WHERE id = ?", (prev["amount"], eid))
                elif etype == "attendance" and "days" in prev:
                    if "headcount" in prev and "worker_name" in prev:
                        conn.execute(
                            "UPDATE attendance SET days = ?, headcount = ?, daily_rate = ?, worker_name = ? WHERE id = ?",
                            (
                                prev["days"],
                                prev["headcount"],
                                prev.get("daily_rate", 500),
                                prev["worker_name"],
                                eid,
                            ),
                        )
                    else:
                        conn.execute("UPDATE attendance SET days = ? WHERE id = ?", (prev["days"], eid))
                elif etype == "materials" and "quantity" in prev:
                    conn.execute(
                        "UPDATE materials SET quantity = ?, unit = ?, material_name = ? WHERE id = ?",
                        (prev["quantity"], prev["unit"], prev["material_name"], eid),
                    )
            conn.execute("UPDATE action_history SET is_undone = 1 WHERE id = ?", (act["id"],))
            reverted.append({"entry_type": etype, "entry_id": eid, "action_kind": act["action_kind"]})
        return reverted


def get_today_entries(
    site_id: int,
    entry_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    target_date = entry_date or date.today().isoformat()
    items: list[dict[str, Any]] = []
    with get_connection(db_path) as conn:
        att_rows = conn.execute(
            """
            SELECT * FROM attendance
            WHERE site_id = ? AND entry_date = ? AND is_undone = 0
            ORDER BY id DESC
            """,
            (site_id, target_date),
        ).fetchall()
        for r in att_rows:
            days = r["days"]
            day_label = "Aadha Din (0.5)" if days == 0.5 else ("Dedh Din (1.5)" if days == 1.5 else ("Full Day (1.0)" if days == 1.0 else f"{days} Din"))
            est_wage = int(round(r["headcount"] * days * r["daily_rate"]))
            items.append(
                {
                    "id": r["id"],
                    "entry_type": "attendance",
                    "site_id": r["site_id"],
                    "title": r["worker_name"],
                    "subtitle": f"{r['role']} · {day_label}",
                    "amount_or_qty": f"₹{est_wage:,}",
                    "badge": "Haziri",
                    "entry_date": r["entry_date"],
                    "created_at": r["created_at"],
                    "raw": {
                        "days": r["days"],
                        "headcount": r["headcount"],
                        "daily_rate": r["daily_rate"],
                        "is_bulk": r["worker_id"] is None,
                        "role": r["role"],
                    },
                }
            )

        kh_rows = conn.execute(
            """
            SELECT * FROM kharchi
            WHERE site_id = ? AND entry_date = ? AND is_undone = 0
            ORDER BY id DESC
            """,
            (site_id, target_date),
        ).fetchall()
        for r in kh_rows:
            items.append(
                {
                    "id": r["id"],
                    "entry_type": "kharchi",
                    "site_id": r["site_id"],
                    "title": r["worker_name"],
                    "subtitle": "Cash Advance (Kharchi)",
                    "amount_or_qty": f"₹{r['amount']:,}",
                    "badge": "Kharchi",
                    "entry_date": r["entry_date"],
                    "created_at": r["created_at"],
                    "raw": {"amount": r["amount"]},
                }
            )

        mat_rows = conn.execute(
            """
            SELECT * FROM materials
            WHERE site_id = ? AND entry_date = ? AND is_undone = 0
            ORDER BY id DESC
            """,
            (site_id, target_date),
        ).fetchall()
        for r in mat_rows:
            qty_str = f"{int(r['quantity'])}" if float(r["quantity"]).is_integer() else f"{r['quantity']}"
            items.append(
                {
                    "id": r["id"],
                    "entry_type": "materials",
                    "site_id": r["site_id"],
                    "title": r["material_name"],
                    "subtitle": "Material Delivery",
                    "amount_or_qty": f"{qty_str} {r['unit']}",
                    "badge": "Stock",
                    "entry_date": r["entry_date"],
                    "created_at": r["created_at"],
                    "raw": {
                        "material_name": r["material_name"],
                        "quantity": r["quantity"],
                        "unit": r["unit"],
                    },
                }
            )

        items.sort(key=lambda x: (x["created_at"], x["id"]), reverse=True)

        total_present = sum(r["headcount"] for r in att_rows)
        total_kharchi = sum(r["amount"] for r in kh_rows)
        total_deliveries = len(mat_rows)

        return {
            "date": target_date,
            "entries": items,
            "summary": {
                "attendance_count": total_present,
                "kharchi_total": total_kharchi,
                "material_deliveries": total_deliveries,
            },
        }


def get_weekly_workers_summary(
    site_id: int,
    ref_date: Optional[date] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    end_d = ref_date or date.today()
    start_d = end_d - timedelta(days=6)
    start_str = start_d.isoformat()
    end_str = end_d.isoformat()

    site = get_site_by_id(site_id, db_path)
    with get_connection(db_path) as conn:
        workers = conn.execute(
            "SELECT id, site_id, name, role, daily_rate FROM workers WHERE site_id = ? ORDER BY id ASC",
            (site["id"],),
        ).fetchall()

        summaries: list[dict[str, Any]] = []
        total_gross = 0.0
        total_kharchi_all = 0.0
        total_net = 0.0
        total_days_all = 0.0

        for w in workers:
            att_row = conn.execute(
                """
                SELECT COALESCE(SUM(days), 0.0) AS total_days
                FROM attendance
                WHERE site_id = ? AND worker_id = ? AND is_undone = 0
                  AND entry_date BETWEEN ? AND ?
                """,
                (site["id"], w["id"], start_str, end_str),
            ).fetchone()
            kh_row = conn.execute(
                """
                SELECT COALESCE(SUM(amount), 0) AS total_kharchi
                FROM kharchi
                WHERE site_id = ? AND worker_id = ? AND is_undone = 0
                  AND entry_date BETWEEN ? AND ?
                """,
                (site["id"], w["id"], start_str, end_str),
            ).fetchone()

            days_worked = round(float(att_row["total_days"]), 2)
            gross = round(days_worked * w["daily_rate"], 2)
            kharchi = float(kh_row["total_kharchi"])
            net = round(gross - kharchi, 2)

            total_days_all += days_worked
            total_gross += gross
            total_kharchi_all += kharchi
            total_net += net

            summaries.append(
                {
                    "id": w["id"],
                    "site_id": w["site_id"],
                    "site_name": site["name"],
                    "name": w["name"],
                    "role": w["role"],
                    "daily_rate": w["daily_rate"],
                    "days_worked": days_worked,
                    "gross_earned": gross,
                    "total_kharchi": kharchi,
                    "net_payable": net,
                    "week_start": start_str,
                    "week_end": end_str,
                }
            )

        bulk_rows = conn.execute(
            """
            SELECT role, SUM(headcount * days) AS total_person_days,
                   SUM(headcount * days * daily_rate) AS est_gross
            FROM attendance
            WHERE site_id = ? AND worker_id IS NULL AND is_undone = 0
              AND entry_date BETWEEN ? AND ?
            GROUP BY role
            """,
            (site["id"], start_str, end_str),
        ).fetchall()
        bulk_summary = [dict(r) for r in bulk_rows]

        return {
            "site_id": site["id"],
            "site_name": site["name"],
            "week_start": start_str,
            "week_end": end_str,
            "workers": summaries,
            "bulk_attendance": bulk_summary,
            "totals": {
                "days_worked": round(total_days_all, 2),
                "gross_earned": round(total_gross, 2),
                "total_kharchi": round(total_kharchi_all, 2),
                "net_payable": round(total_net, 2),
            },
        }


def get_stock_summary(site_id: int, db_path: Optional[str] = None) -> dict[str, Any]:
    site = get_site_by_id(site_id, db_path)
    with get_connection(db_path) as conn:
        totals_rows = conn.execute(
            """
            SELECT material_name, unit, SUM(quantity) AS total_quantity
            FROM materials
            WHERE site_id = ? AND is_undone = 0
            GROUP BY LOWER(material_name), LOWER(unit)
            ORDER BY MAX(id) DESC
            """,
            (site["id"],),
        ).fetchall()
        deliveries_rows = conn.execute(
            """
            SELECT id, material_name, quantity, unit, entry_date, created_at
            FROM materials
            WHERE site_id = ? AND is_undone = 0
            ORDER BY id DESC LIMIT 20
            """,
            (site["id"],),
        ).fetchall()
        return {
            "site_id": site["id"],
            "site_name": site["name"],
            "totals": [dict(r) for r in totals_rows],
            "deliveries": [dict(r) for r in deliveries_rows],
        }


def get_pending_state(session_id: str, db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT state_json FROM pending_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return None
        return json.loads(row["state_json"])


def set_pending_state(session_id: str, state: dict[str, Any], db_path: Optional[str] = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO pending_sessions (session_id, state_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
              state_json = excluded.state_json,
              updated_at = excluded.updated_at
            """,
            (session_id, json.dumps(state), now_iso()),
        )


def clear_pending_state(session_id: str, db_path: Optional[str] = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM pending_sessions WHERE session_id = ?", (session_id,))
