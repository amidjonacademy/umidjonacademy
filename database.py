import logging
import os
from typing import Any

import asyncpg

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._pool: asyncpg.Pool | None = None

    @property
    def pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("Database not initialized. Call init() first.")
        return self._pool

    async def _execute(self, query: str, *args: Any) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(query, *args)

    async def _fetchone(self, query: str, *args: Any) -> dict[str, Any] | None:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None

    async def _fetchall(self, query: str, *args: Any) -> list[dict[str, Any]]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]

    @staticmethod
    def _ssl_mode() -> str:
        """
        Railway ichki PostgreSQL — SSL shart emas (disable).
        Supabase yoki tashqi DB — SSL kerak (require).
        DATABASE_URL da 'supabase' so'zi bo'lsa avtomatik 'require' ishlatadi.
        """
        url = os.getenv("DATABASE_URL", "")
        if "supabase" in url or "sslmode=require" in url:
            return "require"
        return "disable"

    async def init(self) -> None:
        ssl = self._ssl_mode()
        logger.info("Connecting to database (ssl=%s)...", ssl)
        try:
            self._pool = await asyncpg.create_pool(
                self.database_url,
                ssl=ssl,
                min_size=1,
                max_size=5,
            )
        except Exception:
            logger.warning("SSL=%s failed, retrying with ssl=disable...", ssl)
            self._pool = await asyncpg.create_pool(
                self.database_url,
                ssl="disable",
                min_size=1,
                max_size=5,
            )

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS subjects (
                        id SERIAL PRIMARY KEY,
                        name TEXT UNIQUE NOT NULL,
                        emoji TEXT DEFAULT '',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS channels (
                        id SERIAL PRIMARY KEY,
                        channel_id BIGINT UNIQUE NOT NULL,
                        channel_username TEXT,
                        subject TEXT,
                        level TEXT,
                        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        telegram_id BIGINT UNIQUE,
                        language TEXT DEFAULT 'uz',
                        level TEXT,
                        current_subject TEXT,
                        current_lesson INTEGER DEFAULT 1,
                        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS lessons (
                        id SERIAL PRIMARY KEY,
                        subject TEXT,
                        level TEXT,
                        lesson_number INTEGER,
                        video_file_id TEXT UNIQUE,
                        title TEXT,
                        added_by_admin BIGINT,
                        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS quiz (
                        id SERIAL PRIMARY KEY,
                        lesson_id INTEGER REFERENCES lessons(id) ON DELETE CASCADE,
                        question_text TEXT,
                        option_a TEXT,
                        option_b TEXT,
                        option_c TEXT,
                        option_d TEXT,
                        correct_option TEXT
                    )
                """)
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS quiz_results (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER,
                        lesson_id INTEGER,
                        score INTEGER,
                        passed BOOLEAN,
                        attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_users_tg ON users(telegram_id)"
                )
                await conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_lessons_main ON lessons(subject, level, lesson_number)"
                )

        logger.info("Database initialized ✅")

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()

    # ── SUBJECTS ──────────────────────────────────────────────────────────────

    async def get_all_subjects(self) -> list[dict[str, Any]]:
        return await self._fetchall("SELECT * FROM subjects ORDER BY id ASC")

    async def add_subject(self, name: str, emoji: str = "") -> None:
        await self._execute(
            "INSERT INTO subjects(name, emoji) VALUES($1, $2) ON CONFLICT(name) DO NOTHING",
            name, emoji,
        )

    async def delete_subject(self, name: str) -> None:
        await self._execute("DELETE FROM subjects WHERE name = $1", name)

    async def subject_exists(self, name: str) -> bool:
        row = await self._fetchone("SELECT id FROM subjects WHERE name = $1", name)
        return row is not None

    # ── CHANNELS ──────────────────────────────────────────────────────────────

    async def save_channel(self, channel_id: int, username: str, subject: str, level: str) -> None:
        await self._execute("""
            INSERT INTO channels(channel_id, channel_username, subject, level)
            VALUES($1, $2, $3, $4)
            ON CONFLICT(channel_id) DO UPDATE SET subject=$3, level=$4, channel_username=$2
        """, channel_id, username, subject, level)

    async def get_channel(self, channel_id: int) -> dict[str, Any] | None:
        return await self._fetchone("SELECT * FROM channels WHERE channel_id = $1", channel_id)

    async def get_all_channels(self) -> list[dict[str, Any]]:
        return await self._fetchall("SELECT * FROM channels ORDER BY id ASC")

    async def delete_channel(self, channel_id: int) -> None:
        await self._execute("DELETE FROM channels WHERE channel_id = $1", channel_id)

    # ── USERS ─────────────────────────────────────────────────────────────────

    async def get_user_by_telegram_id(self, telegram_id: int) -> dict[str, Any] | None:
        return await self._fetchone("SELECT * FROM users WHERE telegram_id = $1", telegram_id)

    async def create_user(self, telegram_id: int, language: str | None = None) -> None:
        await self._execute("""
            INSERT INTO users(telegram_id, language)
            VALUES($1, COALESCE($2, 'uz'))
            ON CONFLICT(telegram_id) DO NOTHING
        """, telegram_id, language)

    async def update_user_language(self, telegram_id: int, language: str) -> None:
        await self._execute(
            "UPDATE users SET language=$1 WHERE telegram_id=$2", language, telegram_id
        )

    async def update_user_level(self, telegram_id: int, level: str) -> None:
        await self._execute(
            "UPDATE users SET level=$1, current_lesson=1 WHERE telegram_id=$2", level, telegram_id
        )

    async def update_user_subject(self, telegram_id: int, subject: str) -> None:
        await self._execute(
            "UPDATE users SET current_subject=$1, current_lesson=1 WHERE telegram_id=$2",
            subject, telegram_id,
        )

    async def users_count(self) -> int:
        row = await self._fetchone("SELECT COUNT(*) as cnt FROM users")
        return int(row["cnt"]) if row else 0

    async def popular_subjects(self, limit: int = 5) -> list[tuple[str, int]]:
        rows = await self._fetchall("""
            SELECT current_subject as subject, COUNT(*) as cnt
            FROM users WHERE current_subject IS NOT NULL AND current_subject != ''
            GROUP BY current_subject ORDER BY cnt DESC LIMIT $1
        """, limit)
        return [(str(r["subject"]), int(r["cnt"])) for r in rows]

    async def all_user_telegram_ids(self) -> list[int]:
        rows = await self._fetchall("SELECT telegram_id FROM users")
        return [int(r["telegram_id"]) for r in rows]

    # ── LESSONS ───────────────────────────────────────────────────────────────

    async def add_lesson(self, subject: str, level: str, lesson_number: int,
                         video_file_id: str, title: str, added_by_admin: int) -> int:
        async with self.pool.acquire() as conn:
            lesson_id = await conn.fetchval("""
                INSERT INTO lessons(subject, level, lesson_number, video_file_id, title, added_by_admin)
                VALUES($1,$2,$3,$4,$5,$6) RETURNING id
            """, subject, level, lesson_number, video_file_id, title, added_by_admin)
            return int(lesson_id)

    async def get_current_lesson(self, subject: str, level: str, lesson_number: int) -> dict[str, Any] | None:
        return await self._fetchone("""
            SELECT * FROM lessons WHERE subject=$1 AND level=$2 AND lesson_number=$3
        """, subject, level, lesson_number)

    async def get_lesson_by_id(self, lesson_id: int) -> dict[str, Any] | None:
        return await self._fetchone("SELECT * FROM lessons WHERE id=$1", lesson_id)

    async def next_lesson_number(self, subject: str, level: str) -> int:
        row = await self._fetchone(
            "SELECT MAX(lesson_number) as mx FROM lessons WHERE subject=$1 AND level=$2",
            subject, level,
        )
        if row and row["mx"] is not None:
            return int(row["mx"]) + 1
        return 1

    async def lessons_count_for(self, subject: str, level: str) -> int:
        row = await self._fetchone(
            "SELECT COUNT(*) as cnt FROM lessons WHERE subject=$1 AND level=$2",
            subject, level,
        )
        return int(row["cnt"]) if row else 0

    # ── QUIZ ──────────────────────────────────────────────────────────────────

    async def save_quiz_questions(self, lesson_id: int, questions: list[dict[str, Any]]) -> int:
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("DELETE FROM quiz WHERE lesson_id=$1", lesson_id)
                for q in questions:
                    await conn.execute("""
                        INSERT INTO quiz(lesson_id, question_text, option_a, option_b,
                                        option_c, option_d, correct_option)
                        VALUES($1,$2,$3,$4,$5,$6,$7)
                    """, lesson_id,
                        q["question_text"], q["option_a"], q["option_b"],
                        q["option_c"], q["option_d"], q["correct_option"].lower())
        return len(questions)

    async def get_quiz_by_lesson(self, lesson_id: int) -> list[dict[str, Any]]:
        return await self._fetchall(
            "SELECT * FROM quiz WHERE lesson_id=$1 ORDER BY id ASC", lesson_id
        )

    async def record_quiz_result(self, user_id: int, lesson_id: int, score: int, passed: bool) -> None:
        await self._execute("""
            INSERT INTO quiz_results(user_id, lesson_id, score, passed)
            VALUES($1,$2,$3,$4)
        """, user_id, lesson_id, score, passed)

    async def increment_user_lesson(self, telegram_id: int) -> None:
        await self._execute(
            "UPDATE users SET current_lesson=current_lesson+1 WHERE telegram_id=$1",
            telegram_id,
        )
