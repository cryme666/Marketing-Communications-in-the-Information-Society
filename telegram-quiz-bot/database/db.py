from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
import pytz
from datetime import datetime, timedelta
from pathlib import Path


def _utc_now() -> datetime:
    return datetime.now(pytz.UTC)


def _utc_now_iso() -> str:
    return _utc_now().replace(microsecond=0).isoformat()


def _parse_stored_datetime(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = pytz.timezone(config.TIMEZONE).localize(dt)
    return dt.astimezone(pytz.UTC)

import aiosqlite
import yaml

import config
from models.item_collection import ItemCollection


@dataclass
class ResultRow:
    test_name: str
    score_percent: float
    completed_at: str


@dataclass
class AdminRow:
    user_id: int
    chat_id: str
    username: str | None
    role: str


@dataclass
class ClassRow:
    id: int
    name: str
    created_by: int
    member_count: int


@dataclass
class ScheduledTestRow:
    id: int
    class_id: int
    class_name: str
    test_id: int
    test_name: str
    scheduled_at: str
    status: str
    time_limit: int
    started_at: str | None


@dataclass
class ClassMemberRow:
    user_id: int
    chat_id: str
    username: str | None


@dataclass
class ScheduledMemberResultRow:
    chat_id: str
    username: str | None
    score_percent: float | None


class Database:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or config.DB_PATH

    async def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        schema = config.SCHEMA_PATH.read_text(encoding="utf-8")
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(schema)
            await db.commit()
        from database.migrate import run_migrations

        await run_migrations(self.db_path)

    async def upsert_user(self, chat_id: str, username: str | None) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO users (chat_id, username)
                VALUES (?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET username = excluded.username
                """,
                (chat_id, username),
            )
            await db.commit()
            cursor = await db.execute("SELECT id FROM users WHERE chat_id = ?", (chat_id,))
            row = await cursor.fetchone()
            return int(row[0])

    async def get_user_by_chat_id(self, chat_id: str) -> tuple[int, str | None] | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, username FROM users WHERE chat_id = ?",
                (chat_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            return int(row[0]), row[1]

    async def get_user_by_username(self, username: str) -> tuple[int, str] | None:
        normalized = username.lstrip("@").lower()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, chat_id FROM users WHERE LOWER(username) = ?",
                (normalized,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            return int(row[0]), str(row[1])

    async def sync_superadmins(self, chat_ids: list[str]) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            for chat_id in chat_ids:
                chat_id = chat_id.strip()
                if not chat_id:
                    continue
                await db.execute(
                    """
                    INSERT INTO users (chat_id, username)
                    VALUES (?, NULL)
                    ON CONFLICT(chat_id) DO NOTHING
                    """,
                    (chat_id,),
                )
                cursor = await db.execute(
                    "SELECT id FROM users WHERE chat_id = ?",
                    (chat_id,),
                )
                row = await cursor.fetchone()
                if row:
                    await db.execute(
                        """
                        INSERT INTO admins (user_id, role, granted_by)
                        VALUES (?, 'superadmin', NULL)
                        ON CONFLICT(user_id) DO UPDATE SET role = 'superadmin'
                        """,
                        (int(row[0]),),
                    )
            await db.commit()

    async def get_user_role(self, chat_id: str, env_superadmin_ids: list[str]) -> str:
        if chat_id in env_superadmin_ids:
            return "superadmin"
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT a.role FROM admins a
                JOIN users u ON u.id = a.user_id
                WHERE u.chat_id = ?
                """,
                (chat_id,),
            )
            row = await cursor.fetchone()
            return str(row[0]) if row else "student"

    async def is_admin(self, chat_id: str, env_superadmin_ids: list[str]) -> bool:
        return await self.get_user_role(chat_id, env_superadmin_ids) in ("admin", "superadmin")

    async def is_superadmin(self, chat_id: str, env_superadmin_ids: list[str]) -> bool:
        return await self.get_user_role(chat_id, env_superadmin_ids) == "superadmin"

    async def grant_admin(self, username: str, granted_by_user_id: int) -> str | None:
        user = await self.get_user_by_username(username)
        if not user:
            return None
        user_id, _ = user
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO admins (user_id, role, granted_by)
                VALUES (?, 'admin', ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    role = CASE
                        WHEN admins.role = 'superadmin' THEN 'superadmin'
                        ELSE 'admin'
                    END,
                    granted_by = excluded.granted_by
                """,
                (user_id, granted_by_user_id),
            )
            await db.commit()
        return username.lstrip("@")

    async def revoke_admin(self, username: str, env_superadmin_ids: list[str]) -> str | None:
        user = await self.get_user_by_username(username)
        if not user:
            return None
        user_id, chat_id = user
        if chat_id in env_superadmin_ids:
            return "protected"
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT role FROM admins WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            if not row or row[0] == "superadmin":
                return "protected"
            await db.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
            await db.commit()
        return username.lstrip("@")

    async def list_admins(self) -> list[AdminRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT a.user_id, u.chat_id, u.username, a.role
                FROM admins a
                JOIN users u ON u.id = a.user_id
                ORDER BY a.role DESC, u.username
                """
            )
            rows = await cursor.fetchall()
            return [
                AdminRow(
                    user_id=int(r[0]),
                    chat_id=str(r[1]),
                    username=r[2],
                    role=str(r[3]),
                )
                for r in rows
            ]

    async def sync_tests_from_yaml(self, tests_dir: Path | None = None) -> None:
        directory = tests_dir or config.TESTS_DIR
        async with aiosqlite.connect(self.db_path) as db:
            for yaml_path in sorted(directory.glob("*.yaml")):
                collection = ItemCollection.load_yaml(yaml_path)
                await db.execute(
                    """
                    INSERT INTO tests (test_name, time_limit)
                    VALUES (?, ?)
                    ON CONFLICT(test_name) DO UPDATE SET time_limit = excluded.time_limit
                    """,
                    (collection.test_name, collection.time_limit),
                )
            await db.commit()

    async def upsert_test(self, test_name: str, time_limit: int) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO tests (test_name, time_limit)
                VALUES (?, ?)
                ON CONFLICT(test_name) DO UPDATE SET time_limit = excluded.time_limit
                """,
                (test_name, time_limit),
            )
            await db.commit()
            cursor = await db.execute(
                "SELECT id FROM tests WHERE test_name = ?",
                (test_name,),
            )
            row = await cursor.fetchone()
            return int(row[0])

    async def test_name_exists(self, test_name: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT 1 FROM tests WHERE test_name = ?",
                (test_name,),
            )
            return await cursor.fetchone() is not None

    async def get_all_tests(self) -> list[tuple[int, str, int]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, test_name, time_limit FROM tests ORDER BY test_name"
            )
            rows = await cursor.fetchall()
            return [(int(row[0]), str(row[1]), int(row[2])) for row in rows]

    async def get_test_by_id(self, test_id: int) -> tuple[str, int] | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT test_name, time_limit FROM tests WHERE id = ?",
                (test_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            return str(row[0]), int(row[1])

    async def get_test_id_by_name(self, test_name: str) -> int | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id FROM tests WHERE test_name = ?",
                (test_name,),
            )
            row = await cursor.fetchone()
            return int(row[0]) if row else None

    async def insert_result(
        self,
        user_id: int,
        test_id: int,
        score_percent: float,
        scheduled_test_id: int | None = None,
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO results (user_id, test_id, score_percent, scheduled_test_id)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, test_id, score_percent, scheduled_test_id),
            )
            await db.commit()

    async def fetch_user_results(self, chat_id: str) -> list[ResultRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT t.test_name, r.score_percent, r.completed_at
                FROM results r
                JOIN users u ON u.id = r.user_id
                JOIN tests t ON t.id = r.test_id
                WHERE u.chat_id = ?
                ORDER BY r.completed_at DESC
                """,
                (chat_id,),
            )
            rows = await cursor.fetchall()
            return [
                ResultRow(
                    test_name=str(row[0]),
                    score_percent=float(row[1]),
                    completed_at=str(row[2]),
                )
                for row in rows
            ]

    async def create_class(self, name: str, created_by: int) -> int | None:
        async with aiosqlite.connect(self.db_path) as db:
            try:
                cursor = await db.execute(
                    "INSERT INTO classes (name, created_by) VALUES (?, ?)",
                    (name, created_by),
                )
                await db.commit()
                return int(cursor.lastrowid)
            except aiosqlite.IntegrityError:
                return None

    async def get_classes_for_admin(
        self, user_id: int, is_superadmin: bool
    ) -> list[ClassRow]:
        async with aiosqlite.connect(self.db_path) as db:
            if is_superadmin:
                cursor = await db.execute(
                    """
                    SELECT c.id, c.name, c.created_by,
                           COUNT(cm.user_id) AS member_count
                    FROM classes c
                    LEFT JOIN class_members cm ON cm.class_id = c.id
                    GROUP BY c.id
                    ORDER BY c.name
                    """
                )
            else:
                cursor = await db.execute(
                    """
                    SELECT c.id, c.name, c.created_by,
                           COUNT(cm.user_id) AS member_count
                    FROM classes c
                    LEFT JOIN class_members cm ON cm.class_id = c.id
                    WHERE c.created_by = ?
                    GROUP BY c.id
                    ORDER BY c.name
                    """,
                    (user_id,),
                )
            rows = await cursor.fetchall()
            return [
                ClassRow(
                    id=int(r[0]),
                    name=str(r[1]),
                    created_by=int(r[2]),
                    member_count=int(r[3]),
                )
                for r in rows
            ]

    async def get_class_by_id(self, class_id: int) -> ClassRow | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT c.id, c.name, c.created_by, COUNT(cm.user_id)
                FROM classes c
                LEFT JOIN class_members cm ON cm.class_id = c.id
                WHERE c.id = ?
                GROUP BY c.id
                """,
                (class_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            return ClassRow(
                id=int(row[0]),
                name=str(row[1]),
                created_by=int(row[2]),
                member_count=int(row[3]),
            )

    async def add_class_member(
        self, class_id: int, user_id: int, added_by: int
    ) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    """
                    INSERT INTO class_members (class_id, user_id, added_by)
                    VALUES (?, ?, ?)
                    """,
                    (class_id, user_id, added_by),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def remove_class_member(self, class_id: int, user_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM class_members WHERE class_id = ? AND user_id = ?",
                (class_id, user_id),
            )
            await db.commit()

    async def get_class_members(self, class_id: int) -> list[ClassMemberRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT u.id, u.chat_id, u.username
                FROM class_members cm
                JOIN users u ON u.id = cm.user_id
                WHERE cm.class_id = ?
                ORDER BY u.username
                """,
                (class_id,),
            )
            rows = await cursor.fetchall()
            return [
                ClassMemberRow(
                    user_id=int(r[0]),
                    chat_id=str(r[1]),
                    username=r[2],
                )
                for r in rows
            ]

    async def create_scheduled_test(
        self,
        class_id: int,
        test_id: int,
        scheduled_at: datetime,
        created_by: int,
    ) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO scheduled_tests (class_id, test_id, scheduled_at, created_by)
                VALUES (?, ?, ?, ?)
                """,
                (class_id, test_id, scheduled_at.isoformat(), created_by),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def fetch_due_scheduled_tests(self) -> list[ScheduledTestRow]:
        now = _utc_now()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT st.id, st.class_id, c.name, st.test_id, t.test_name,
                       st.scheduled_at, st.status, t.time_limit, st.started_at
                FROM scheduled_tests st
                JOIN classes c ON c.id = st.class_id
                JOIN tests t ON t.id = st.test_id
                WHERE st.status = 'pending'
                ORDER BY st.scheduled_at
                """
            )
            rows = await cursor.fetchall()

        due: list[ScheduledTestRow] = []
        for row in rows:
            scheduled = self._row_to_scheduled(row)
            if _parse_stored_datetime(scheduled.scheduled_at) <= now:
                due.append(scheduled)
        return due

    async def fetch_active_scheduled_for_user(self, user_id: int) -> list[ScheduledTestRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT st.id, st.class_id, c.name, st.test_id, t.test_name,
                       st.scheduled_at, st.status, t.time_limit, st.started_at
                FROM scheduled_tests st
                JOIN classes c ON c.id = st.class_id
                JOIN tests t ON t.id = st.test_id
                JOIN class_members cm ON cm.class_id = st.class_id
                WHERE cm.user_id = ? AND st.status = 'active'
                ORDER BY st.started_at DESC
                """,
                (user_id,),
            )
            rows = await cursor.fetchall()
            return [self._row_to_scheduled(r) for r in rows]

    async def get_scheduled_test(self, scheduled_id: int) -> ScheduledTestRow | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT st.id, st.class_id, c.name, st.test_id, t.test_name,
                       st.scheduled_at, st.status, t.time_limit, st.started_at
                FROM scheduled_tests st
                JOIN classes c ON c.id = st.class_id
                JOIN tests t ON t.id = st.test_id
                WHERE st.id = ?
                """,
                (scheduled_id,),
            )
            row = await cursor.fetchone()
            return self._row_to_scheduled(row) if row else None

    async def activate_scheduled_test(self, scheduled_id: int) -> None:
        now = _utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE scheduled_tests
                SET status = 'active', started_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (now, scheduled_id),
            )
            await db.commit()

    async def complete_scheduled_test(self, scheduled_id: int) -> bool:
        now = _utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                UPDATE scheduled_tests
                SET status = 'completed', completed_at = ?
                WHERE id = ? AND status = 'active'
                """,
                (now, scheduled_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def fetch_active_scheduled_tests(self) -> list[ScheduledTestRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT st.id, st.class_id, c.name, st.test_id, t.test_name,
                       st.scheduled_at, st.status, t.time_limit, st.started_at
                FROM scheduled_tests st
                JOIN classes c ON c.id = st.class_id
                JOIN tests t ON t.id = st.test_id
                WHERE st.status = 'active'
                ORDER BY st.started_at DESC
                """
            )
            rows = await cursor.fetchall()
            return [self._row_to_scheduled(r) for r in rows]

    async def get_scheduled_test_creator_chat_id(self, scheduled_id: int) -> str | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT u.chat_id
                FROM scheduled_tests st
                JOIN users u ON u.id = st.created_by
                WHERE st.id = ?
                """,
                (scheduled_id,),
            )
            row = await cursor.fetchone()
            return str(row[0]) if row else None

    async def get_scheduled_test_member_results(
        self, scheduled_id: int
    ) -> list[ScheduledMemberResultRow]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT u.chat_id, u.username, r.score_percent
                FROM scheduled_tests st
                JOIN class_members cm ON cm.class_id = st.class_id
                JOIN users u ON u.id = cm.user_id
                LEFT JOIN results r
                    ON r.scheduled_test_id = st.id AND r.user_id = cm.user_id
                WHERE st.id = ?
                ORDER BY r.score_percent IS NULL, r.score_percent DESC, u.username
                """,
                (scheduled_id,),
            )
            rows = await cursor.fetchall()
            return [
                ScheduledMemberResultRow(
                    chat_id=str(r[0]),
                    username=str(r[1]) if r[1] else None,
                    score_percent=float(r[2]) if r[2] is not None else None,
                )
                for r in rows
            ]

    async def fetch_expired_active_scheduled(self) -> list[ScheduledTestRow]:
        now = _utc_now()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT st.id, st.class_id, c.name, st.test_id, t.test_name,
                       st.scheduled_at, st.status, t.time_limit, st.started_at
                FROM scheduled_tests st
                JOIN classes c ON c.id = st.class_id
                JOIN tests t ON t.id = st.test_id
                WHERE st.status = 'active' AND st.started_at IS NOT NULL
                """
            )
            rows = await cursor.fetchall()

        expired: list[ScheduledTestRow] = []
        for row in rows:
            scheduled = self._row_to_scheduled(row)
            if scheduled.started_at is None:
                continue
            started = _parse_stored_datetime(scheduled.started_at)
            if started + timedelta(seconds=scheduled.time_limit) <= now:
                expired.append(scheduled)
        return expired

    async def count_scheduled_participants(self, scheduled_id: int) -> tuple[int, int]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT COUNT(DISTINCT cm.user_id),
                       COUNT(DISTINCT r.user_id)
                FROM scheduled_tests st
                JOIN class_members cm ON cm.class_id = st.class_id
                LEFT JOIN results r ON r.scheduled_test_id = st.id AND r.user_id = cm.user_id
                WHERE st.id = ?
                """,
                (scheduled_id,),
            )
            row = await cursor.fetchone()
            return int(row[0]), int(row[1])

    async def get_total_users(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM users")
            row = await cursor.fetchone()
            return int(row[0])

    async def get_active_users(self, days: int) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT COUNT(DISTINCT user_id) FROM results
                WHERE completed_at >= datetime('now', ?)
                """,
                (f"-{days} days",),
            )
            row = await cursor.fetchone()
            return int(row[0])

    async def get_average_scores_by_test(self) -> list[tuple[str, float, int]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT t.test_name, AVG(r.score_percent), COUNT(r.id)
                FROM results r
                JOIN tests t ON t.id = r.test_id
                GROUP BY t.id
                ORDER BY t.test_name
                """
            )
            rows = await cursor.fetchall()
            return [(str(r[0]), round(float(r[1]), 2), int(r[2])) for r in rows]

    async def get_top_results(self, limit: int = 5) -> list[tuple[str, str, float, str]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                SELECT COALESCE(u.username, u.chat_id), t.test_name,
                       r.score_percent, r.completed_at
                FROM results r
                JOIN users u ON u.id = r.user_id
                JOIN tests t ON t.id = r.test_id
                ORDER BY r.score_percent DESC, r.completed_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
            return [(str(r[0]), str(r[1]), float(r[2]), str(r[3])) for r in rows]

    async def get_class_analytics(
        self, class_id: int
    ) -> tuple[int, list[tuple[str, float, int, int]]]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM class_members WHERE class_id = ?",
                (class_id,),
            )
            member_count = int((await cursor.fetchone())[0])

            cursor = await db.execute(
                """
                SELECT t.test_name, AVG(r.score_percent),
                       COUNT(r.id),
                       (SELECT COUNT(*) FROM class_members WHERE class_id = st.class_id)
                FROM scheduled_tests st
                JOIN tests t ON t.id = st.test_id
                LEFT JOIN results r ON r.scheduled_test_id = st.id
                WHERE st.class_id = ? AND st.status IN ('active', 'completed')
                GROUP BY st.id
                ORDER BY st.scheduled_at DESC
                LIMIT 10
                """,
                (class_id,),
            )
            rows = await cursor.fetchall()
            sessions = [
                (str(r[0]), round(float(r[1] or 0), 2), int(r[2]), int(r[3]))
                for r in rows
            ]
            return member_count, sessions

    def find_yaml_by_test_name(self, test_name: str) -> Path | None:
        for yaml_path in sorted(config.TESTS_DIR.glob("*.yaml")):
            with yaml_path.open(encoding="utf-8") as file:
                data = yaml.safe_load(file)
            if data.get("test_name") == test_name:
                return yaml_path
        return None

    @staticmethod
    def slugify_test_name(test_name: str) -> str:
        normalized = unicodedata.normalize("NFKD", test_name)
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        slug = re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")
        return slug or "test"

    def save_test_yaml(self, test_data: dict) -> Path:
        slug = self.slugify_test_name(test_data["test_name"])
        path = config.TESTS_DIR / f"{slug}.yaml"
        counter = 1
        while path.exists():
            existing = yaml.safe_load(path.read_text(encoding="utf-8"))
            if existing.get("test_name") == test_data["test_name"]:
                break
            path = config.TESTS_DIR / f"{slug}_{counter}.yaml"
            counter += 1
        with path.open("w", encoding="utf-8") as file:
            yaml.dump(test_data, file, allow_unicode=True, sort_keys=False)
        return path

    @staticmethod
    def _row_to_scheduled(row: tuple) -> ScheduledTestRow:
        return ScheduledTestRow(
            id=int(row[0]),
            class_id=int(row[1]),
            class_name=str(row[2]),
            test_id=int(row[3]),
            test_name=str(row[4]),
            scheduled_at=str(row[5]),
            status=str(row[6]),
            time_limit=int(row[7]),
            started_at=str(row[8]) if row[8] else None,
        )
