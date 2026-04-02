"""CSV → SQLite 統合DB同期 + 変更履歴管理."""

import csv
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

JST = timezone(timedelta(hours=9))
DATA_DIR = Path(__file__).parent / "data"
DB_PATH = DATA_DIR / "tools.db"

# 同期対象のCSV（拡張子なし = category名）
CATEGORIES = [
    "todos", "invoice", "receipt", "nippo",
    "schedule_slots", "contacts", "meals", "meetings",
]


def init_db(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS changelog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            action TEXT NOT NULL,
            old_value TEXT,
            new_value TEXT,
            changed_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_records_category ON records(category);
        CREATE INDEX IF NOT EXISTS idx_changelog_category ON changelog(category);
        CREATE INDEX IF NOT EXISTS idx_changelog_changed_at ON changelog(changed_at);
    """)


def read_csv_rows(category: str) -> list[str]:
    """CSVを読んで各行をJSON文字列のリストで返す."""
    path = DATA_DIR / f"{category}.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in reader]


def sync():
    conn = sqlite3.connect(str(DB_PATH))
    init_db(conn)
    now = datetime.now(JST).isoformat()

    for cat in CATEGORIES:
        csv_rows = read_csv_rows(cat)

        # DB上の現在のレコード
        db_rows = conn.execute(
            "SELECT id, content FROM records WHERE category = ? ORDER BY id",
            (cat,),
        ).fetchall()
        db_contents = {row[1] for row in db_rows}
        csv_contents = set(csv_rows)

        # 新規 (CSVにあってDBにない)
        for content in csv_rows:
            if content not in db_contents:
                conn.execute(
                    "INSERT INTO records (category, content, created_at) VALUES (?, ?, ?)",
                    (cat, content, now),
                )
                conn.execute(
                    "INSERT INTO changelog (category, action, new_value, changed_at) VALUES (?, 'INSERT', ?, ?)",
                    (cat, content, now),
                )

        # 削除 (DBにあってCSVにない)
        for db_id, content in db_rows:
            if content not in csv_contents:
                conn.execute("DELETE FROM records WHERE id = ?", (db_id,))
                conn.execute(
                    "INSERT INTO changelog (category, action, old_value, changed_at) VALUES (?, 'DELETE', ?, ?)",
                    (cat, content, now),
                )

    conn.commit()

    # サマリー出力
    total = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    changes = conn.execute(
        "SELECT COUNT(*) FROM changelog WHERE changed_at = ?", (now,)
    ).fetchone()[0]
    conn.close()

    print(f"[sync_db] {now}: {total} records, {changes} changes")


if __name__ == "__main__":
    sync()
