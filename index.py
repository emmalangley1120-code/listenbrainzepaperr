import network
import time
import requests

SSID = "vodafone23489E"
PASSWORD = "Unicorn2018"
USERNAME = "e_mr"
HEADERS = {"User-Agent": "PicoNowPlaying/1.0"}

def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(SSID, PASSWORD)
        while not wlan.isconnected():
            time.sleep(0.5)
    print("Connected, IP:", wlan.ifconfig()[0])

def get_now_playing(username):
    url = f"https://listenbrainz.org{username}/playing-now"
    resp = requests.get(url, headers=HEADERS)
    data = resp.json()
    resp.close()  # Always close responses in MicroPython to free RAM

    listens = data.get("payload", {}).get("listens", [])
    if not listens:
        return None

    track = listens[0]["track_metadata"]
    additional = track.get("additional_info", {})
    mbid_mapping = track.get("mbid_mapping", {})

    title = track.get("track_name")
    artist = track.get("artist_name")
    album = track.get("release_name")
    release_mbid = mbid_mapping.get("release_mbid") or additional.get("release_mbid")

    cover_url = None
    if release_mbid:
        cover_url = f"https://coverartarchive.org{release_mbid}/front-250"

    return {
        "title": title,
        "artist": artist,
        "album": album,
        "cover_url": cover_url,
    }

connect_wifi()
print(get_now_playing(USERNAME))


