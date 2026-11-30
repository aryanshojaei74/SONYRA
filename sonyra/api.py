"""REST API for the SONYRA Mini App with Telegram initData validation."""
import hashlib
import hmac
import json
from pathlib import Path

from aiohttp import web

WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"


def validate_init_data(init_data: str, bot_token: str):
    """Validate Telegram WebApp initData (HMAC-SHA256) and return the user dict."""
    try:
        pairs = dict(p.split("=", 1) for p in init_data.split("&"))
    except Exception:
        return None
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        return None
    try:
        return json.loads(pairs.get("user", "{}"))
    except Exception:
        return None


def build_app(db, bot) -> web.Application:
    async def auth(request):
        auth = request.headers.get("Authorization", "")
        init = auth[4:] if auth.startswith("tma ") else request.query.get("init_data", "")
        user = validate_init_data(init, bot.token or "")
        return user

    async def index(request):
        return web.FileResponse(WEBAPP_DIR / "index.html")

    async def health(request):
        return web.json_response({"ok": True, "app": "SONYRA"})

    async def tracks(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        rows = await db.list_tracks()
        favs = {t["id"] for t in await db.list_favorites(user["id"])}
        for t in rows:
            t["favorite"] = t["id"] in favs
        return web.json_response(rows)

    async def artists(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        rows = await db.list_artists()
        follows = {a["id"] for a in await db.list_followed_artists(user["id"])}
        for a in rows:
            a["following"] = a["id"] in follows
        return web.json_response(rows)

    async def play(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        tid = int(request.match_info["tid"])
        await db.increment_plays(tid)
        return web.json_response({"ok": True})

    async def favorite(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        tid = int(request.match_info["tid"])
        added = await db.toggle_favorite(user["id"], tid)
        return web.json_response({"favorite": added})

    async def follow(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        aid = int(request.match_info["aid"])
        added = await db.toggle_follow(user["id"], aid)
        return web.json_response({"following": added})

    async def me(request):
        user = await auth(request)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        favs = await db.list_favorites(user["id"])
        follows = await db.list_followed_artists(user["id"])
        return web.json_response({
            "name": user.get("first_name", ""),
            "favorites": len(favs),
            "following": len(follows),
        })

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/api/health", health)
    app.router.add_get("/api/tracks", tracks)
    app.router.add_get("/api/artists", artists)
    app.router.add_get("/api/me", me)
    app.router.add_post("/api/tracks/{tid}/play", play)
    app.router.add_post("/api/tracks/{tid}/favorite", favorite)
    app.router.add_post("/api/artists/{aid}/follow", follow)
    app.router.add_static("/static/", WEBAPP_DIR)
    return app
