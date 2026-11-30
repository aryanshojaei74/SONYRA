"""Async SQLite layer for SONYRA."""
from pathlib import Path
import time

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id     INTEGER PRIMARY KEY,
    username  TEXT,
    full_name TEXT,
    joined_at INTEGER,
    is_banned INTEGER DEFAULT 0,
    is_premium INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS artists (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS tracks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    artist_id INTEGER REFERENCES artists(id),
    url       TEXT NOT NULL,
    duration  INTEGER DEFAULT 0,
    plays     INTEGER DEFAULT 0,
    added_at  INTEGER
);
CREATE TABLE IF NOT EXISTS favorites (
    tg_id    INTEGER NOT NULL,
    track_id INTEGER NOT NULL,
    PRIMARY KEY (tg_id, track_id)
);
CREATE TABLE IF NOT EXISTS follows (
    tg_id     INTEGER NOT NULL,
    artist_id INTEGER NOT NULL,
    PRIMARY KEY (tg_id, artist_id)
);
"""


class Database:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as c:
            await c.executescript(SCHEMA)
            await c.commit()

    async def _exec(self, sql: str, params=()) -> None:
        async with aiosqlite.connect(self.path) as c:
            await c.execute(sql, params)
            await c.commit()

    async def _all(self, sql: str, params=()) -> list:
        async with aiosqlite.connect(self.path) as c:
            c.row_factory = aiosqlite.Row
            cur = await c.execute(sql, params)
            return [dict(r) for r in await cur.fetchall()]

    async def _one(self, sql: str, params=()):
        rows = await self._all(sql, params)
        return rows[0] if rows else None

    # ---------- users ----------
    async def upsert_user(self, u) -> None:
        await self._exec(
            "INSERT INTO users (tg_id, username, full_name, joined_at) "
            "VALUES (?,?,?,?) ON CONFLICT(tg_id) DO UPDATE SET username=?, full_name=?",
            (u.id, u.username or "", u.full_name or "", int(time.time()),
             u.username or "", u.full_name or ""),
        )

    async def is_banned(self, tg_id: int) -> bool:
        row = await self._one("SELECT is_banned FROM users WHERE tg_id=?", (tg_id,))
        return bool(row and row["is_banned"])

    async def set_ban(self, tg_id: int, banned: bool) -> None:
        await self._exec("UPDATE users SET is_banned=? WHERE tg_id=?",
                         (1 if banned else 0, tg_id))

    async def all_user_ids(self) -> list:
        rows = await self._all("SELECT tg_id FROM users WHERE is_banned=0")
        return [r["tg_id"] for r in rows]

    async def count_users(self) -> int:
        row = await self._one("SELECT COUNT(*) AS n FROM users")
        return row["n"] if row else 0

    async def recent_users(self, limit=10) -> list:
        return await self._all(
            "SELECT tg_id, username, full_name, joined_at FROM users "
            "ORDER BY joined_at DESC LIMIT ?", (limit,))

    # ---------- artists & tracks ----------
    async def add_artist(self, name: str) -> int:
        row = await self._one("SELECT id FROM artists WHERE name=?", (name,))
        if row:
            return row["id"]
        await self._exec("INSERT INTO artists (name) VALUES (?)", (name,))
        row = await self._one("SELECT id FROM artists WHERE name=?", (name,))
        return row["id"]

    async def add_track(self, title: str, artist: str, url: str) -> int:
        aid = await self.add_artist(artist)
        await self._exec(
            "INSERT INTO tracks (title, artist_id, url, added_at) VALUES (?,?,?,?)",
            (title, aid, url, int(time.time())))
        row = await self._one(
            "SELECT id FROM tracks ORDER BY id DESC LIMIT 1")
        return row["id"]

    async def list_tracks(self, limit=50) -> list:
        return await self._all(
            "SELECT t.id, t.title, t.url, t.plays, a.name AS artist "
            "FROM tracks t LEFT JOIN artists a ON a.id=t.artist_id "
            "ORDER BY t.added_at DESC LIMIT ?", (limit,))

    async def get_track(self, tid: int):
        return await self._one(
            "SELECT t.id, t.title, t.url, t.plays, a.name AS artist "
            "FROM tracks t LEFT JOIN artists a ON a.id=t.artist_id WHERE t.id=?", (tid,))

    async def list_artist_tracks(self, aid: int) -> list:
        return await self._all(
            "SELECT t.id, t.title, t.url, t.plays, a.name AS artist "
            "FROM tracks t LEFT JOIN artists a ON a.id=t.artist_id "
            "WHERE t.artist_id=? ORDER BY t.plays DESC", (aid,))

    async def list_artists(self) -> list:
        return await self._all(
            "SELECT a.id, a.name, COUNT(t.id) AS tracks "
            "FROM artists a LEFT JOIN tracks t ON t.artist_id=a.id "
            "GROUP BY a.id ORDER BY tracks DESC")

    async def increment_plays(self, tid: int) -> None:
        await self._exec("UPDATE tracks SET plays=plays+1 WHERE id=?", (tid,))

    # ---------- favorites & follows ----------
    async def toggle_favorite(self, tg_id: int, tid: int) -> bool:
        row = await self._one(
            "SELECT 1 FROM favorites WHERE tg_id=? AND track_id=?", (tg_id, tid))
        if row:
            await self._exec(
                "DELETE FROM favorites WHERE tg_id=? AND track_id=?", (tg_id, tid))
            return False
        await self._exec(
            "INSERT INTO favorites (tg_id, track_id) VALUES (?,?)", (tg_id, tid))
        return True

    async def list_favorites(self, tg_id: int) -> list:
        return await self._all(
            "SELECT t.id, t.title, t.url, t.plays, a.name AS artist "
            "FROM favorites f JOIN tracks t ON t.id=f.track_id "
            "LEFT JOIN artists a ON a.id=t.artist_id WHERE f.tg_id=?", (tg_id,))

    async def toggle_follow(self, tg_id: int, aid: int) -> bool:
        row = await self._one(
            "SELECT 1 FROM follows WHERE tg_id=? AND artist_id=?", (tg_id, aid))
        if row:
            await self._exec(
                "DELETE FROM follows WHERE tg_id=? AND artist_id=?", (tg_id, aid))
            return False
        await self._exec(
            "INSERT INTO follows (tg_id, artist_id) VALUES (?,?)", (tg_id, aid))
        return True

    async def list_followed_artists(self, tg_id: int) -> list:
        return await self._all(
            "SELECT a.id, a.name, COUNT(t.id) AS tracks "
            "FROM follows fo JOIN artists a ON a.id=fo.artist_id "
            "LEFT JOIN tracks t ON t.artist_id=a.id WHERE fo.tg_id=? "
            "GROUP BY a.id", (tg_id,))
