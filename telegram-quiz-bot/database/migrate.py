from __future__ import annotations

from pathlib import Path

import aiosqlite

import config


async def _table_exists(db: aiosqlite.Connection, table: str) -> bool:
    cursor = await db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    )
    return await cursor.fetchone() is not None


async def _column_exists(db: aiosqlite.Connection, table: str, column: str) -> bool:
    cursor = await db.execute(f"PRAGMA table_info({table})")
    rows = await cursor.fetchall()
    return any(row[1] == column for row in rows)


async def run_migrations(db_path: Path | None = None) -> None:
    path = db_path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(path) as db:
        if not await _table_exists(db, "admins"):
            await db.execute(
                """
                CREATE TABLE admins (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id),
                    role TEXT NOT NULL CHECK(role IN ('admin', 'superadmin')),
                    granted_by INTEGER REFERENCES users(id),
                    granted_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

        if not await _table_exists(db, "classes"):
            await db.execute(
                """
                CREATE TABLE classes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    created_by INTEGER NOT NULL REFERENCES users(id),
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

        if not await _table_exists(db, "class_members"):
            await db.execute(
                """
                CREATE TABLE class_members (
                    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id),
                    added_by INTEGER REFERENCES users(id),
                    joined_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (class_id, user_id)
                )
                """
            )

        if not await _table_exists(db, "scheduled_tests"):
            await db.execute(
                """
                CREATE TABLE scheduled_tests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    class_id INTEGER NOT NULL REFERENCES classes(id),
                    test_id INTEGER NOT NULL REFERENCES tests(id),
                    scheduled_at DATETIME NOT NULL,
                    created_by INTEGER NOT NULL REFERENCES users(id),
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending', 'active', 'completed', 'cancelled')),
                    started_at DATETIME,
                    completed_at DATETIME
                )
                """
            )

        if await _table_exists(db, "results") and not await _column_exists(
            db, "results", "scheduled_test_id"
        ):
            await db.execute(
                "ALTER TABLE results ADD COLUMN scheduled_test_id INTEGER "
                "REFERENCES scheduled_tests(id)"
            )

        await db.commit()
