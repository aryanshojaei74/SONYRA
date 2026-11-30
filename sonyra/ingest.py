"""SONYRA music ingestion — imports legal, streamable catalogs (Jamendo API)."""
import aiohttp

JAMENDO_API = "https://api.jamendo.com/v3.0/tracks/"

GENRE_TAGS = {
    "all": None,
    "electronic": "electronic",
    "hiphop": "hiphop",
    "pop": "pop",
    "rock": "rock",
    "rnb": "rnb",
    "lounge": "lounge",
    "soundtrack": "soundtrack",
}


def genre_names() -> dict:
    return GENRE_TAGS


async def fetch_jamendo(client_id: str, limit: int = 30,
                        order: str = "popularity_week", tag: str | None = None) -> list:
    """Fetch streamable tracks from Jamendo.

    order: popularity_week (new/hot), popularity_total, releasedate (newest)
    Returns list of dicts: title / artist / url (direct mp3 stream).
    """
    params = {
        "client_id": client_id,
        "format": "json",
        "limit": min(max(limit, 1), 200),
        "order": order,
        "audioformat": "mp31",
    }
    if tag:
        params["tags"] = tag
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as s:
        async with s.get(JAMENDO_API, params=params) as r:
            data = await r.json()
    if data.get("headers", {}).get("status") != "success":
        raise RuntimeError(f"Jamendo error: {data.get('headers', {})}")
    out = []
    for t in data.get("results", []):
        url = t.get("audio") or t.get("audiodownload")
        if not url:
            continue
        out.append({
            "title": (t.get("name") or "Unknown")[:120],
            "artist": (t.get("artist_name") or "SONYRA")[:100],
            "url": url,
        })
    return out
