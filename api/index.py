import base64
import json
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from urllib.parse import parse_qs, urlparse
import requests
from PIL import Image

HEADERS = {"User-Agent": "EPaperMusicDisplay/1.0"}

def fetch_cover_image(artist, title, album, release_mbid):
    # 1. Try MusicBrainz Cover Art Archive
    if release_mbid:
        try:
            r = requests.get(
                "https://" + "coverartarchive.org/release/" + release_mbid + "/front-250",
                headers=HEADERS,
                timeout=8,
            )
            if r.status_code == 200:
                return Image.open(BytesIO(r.content))
        except Exception:
            pass

    # 2. Fallback to iTunes Search API
    try:
        query = f"{artist} {album or title}".strip()
        r = requests.get(
            "https://" + "https://apple.com",
            params={"term": query, "entity": "song", "limit": 1},
            timeout=8,
        )
        results = r.json().get("results", [])
        if results and results[0].get("artworkUrl100"):
            art_url = results[0]["artworkUrl100"].replace("100x100bb", "250x250bb")
            img_r = requests.get(art_url, timeout=8)
            if img_r.status_code == 200:
                return Image.open(BytesIO(img_r.content))
    except Exception:
        pass

    return None

def image_to_1bit_base64(img):
    img = img.convert("L").resize((122, 122), Image.Resampling.LANCZOS)
    img = img.convert("1")

    raw = bytearray(16 * 122)
    pixels = img.load()
    for y in range(122):
        for x in range(122):
            if pixels[x, y] != 0:
                raw[y * 16 + (x // 8)] |= 1 << (7 - (x % 8))

    return base64.b64encode(bytes(raw)).decode("ascii")

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        user = query.get("user", [""])[0]

        payload = {"now_playing": False}

        if user:
            try:
                url = "https://" + "api.listenbrainz.org/1/user/" + user + "/playing-now"
                resp = requests.get(url, headers=HEADERS, timeout=10)
                if resp.status_code == 200:
                    listens = resp.json().get("payload", {}).get("listens", [])
                    if listens:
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

                        payload = {
                            "now_playing": True,
                            "song": song,
                            "artist": artist,
                            "bitmap": bitmap_b64,
                        }
            except Exception as e:
                payload = {"now_playing": False, "error": str(e)}

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))
