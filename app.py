import ipaddress, os, re, shutil, socket, tempfile
from urllib.parse import urlparse
from flask import Flask, jsonify, request, send_file, send_from_directory, after_this_request
import yt_dlp

app = Flask(__name__, static_folder="static")

FORMATS = {
    "best":  "best[ext=mp4]/best",
    "720":   "best[height<=720][ext=mp4]/best[height<=720]/best",
    "480":   "best[height<=480][ext=mp4]/best[height<=480]/best",
    "audio": "bestaudio[ext=m4a]/bestaudio",
}

def safe_url(url):
    """Only public http(s) links - blocks localhost / private network."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        for info in socket.getaddrinfo(p.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
    except socket.gaierror:
        return False
    return True

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

@app.post("/api/info")
def info():
    url = (request.json or {}).get("url", "").strip()
    if not safe_url(url):
        return jsonify(error="Yeh link sahi nahi hai. Poora link paste karein (https://...)."), 400
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
            d = ydl.extract_info(url, download=False)
    except Exception:
        return jsonify(error="Is link se video nahi mili. Link check karein ya private video na ho."), 422
    return jsonify(title=d.get("title"), thumbnail=d.get("thumbnail"),
                   duration=d.get("duration"), site=d.get("extractor_key"))

@app.get("/api/download")
def download():
    url = request.args.get("url", "").strip()
    quality = request.args.get("quality", "best")
    if not safe_url(url) or quality not in FORMATS:
        return "Bad request", 400
    tmp = tempfile.mkdtemp()
    opts = {"quiet": True, "noplaylist": True, "format": FORMATS[quality],
            "outtmpl": os.path.join(tmp, "%(title).80s.%(ext)s"), "restrictfilenames": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        path = os.path.join(tmp, os.listdir(tmp)[0])
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        return "Download fail hua. Dobara try karein.", 422

    @after_this_request
    def cleanup(resp):
        shutil.rmtree(tmp, ignore_errors=True)
        return resp
    return send_file(path, as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
