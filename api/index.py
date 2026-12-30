import base64
from io import BytesIO
import requests
from fastapi import FastAPI
from PIL import Image

app = FastAPI()
HEADERS = {"User-Agent": "EPaperMusicDisplay/1.0"}

def fetch_cover_image(artist: str, title: str, album: str, release_mbid: str | None) -> Image.Image | None:
    # 1. Try MusicBrainz Cover Art Archive
    if release_mbid:
        try:
            r = requests.get(f"https://coverartarchive.org{release_mbid}/front-250", headers=HEADERS, timeout=8)
            if r.status_code == 200:
                return Image.open(BytesIO(r.content))
        except Exception:
            pass

    # 2. Fallback to iTunes Search API if MusicBrainz has no cover
    try:
        query = f"{artist} {album or title}".strip()
        r = requests.get("https://apple.com", params={"term": query, "entity": "song", "limit": 1}, timeout=8)
        results = r.json().get("results", [])
        if results and results[0].get("artworkUrl100"):
            art_url = results[0]["artworkUrl100"].replace("100x100bb", "250x250bb")
            img_r = requests.get(art_url, timeout=8)
            if img_r.status_code == 200:
                return Image.open(BytesIO(img_r.content))
    except Exception:
        pass

    return None

def image_to_1bit_base64(img: Image.Image) -> str:
    img = img.convert("L").resize((122, 122), Image.Resampling.LANCZOS)
    img = img.convert("1")  # Floyd-Steinberg dithering

    # Pack into 16 bytes/row x 122 rows = 1952 bytes
    raw = bytearray(16 * 122)
    pixels = img.load()
    for y in range(122):
        for x in range(122):
            if pixels[x, y] != 0:  # White pixel = 1
                raw[y * 16 + (x // 8)] |= (1 << (7 - (x % 8)))

    return base64.b64encode(bytes(raw)).decode("ascii")

@app.get("/get_track")
def get_track(user: str):
    url = f"https://listenbrainz.org{user}/playing-now"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    if resp.status_code != 200:
        return {"now_playing": False}

    listens = resp.json().get("payload", {}).get("listens", [])
    if not listens:
        return {"now_playing": False}

    meta = listens[0].get("track_metadata", {})
    song = meta.get("track_name", "Unknown")
    artist = meta.get("artist_name", "Unknown")
    album = meta.get("release_name", "")

    mbid = (
        meta.get("mbid_mapping", {}).get("release_mbid")
        or meta.get("additional_info", {}).get("release_mbid")
    )

    bitmap_b64 = ""
    img = fetch_cover_image(artist, song, album, mbid)
    if img:
        bitmap_b64 = image_to_1bit_base64(img)

    return {
        "now_playing": True,
        "song": song,
        "artist": artist,
        "bitmap": bitmap_b64,
    }
