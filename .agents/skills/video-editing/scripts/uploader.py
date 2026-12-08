#!/usr/bin/env python3
"""Lightweight chunked video uploader & studio preview server (binds 0.0.0.0:3000)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from urllib.parse import parse_qs, quote, unquote, urlparse
import uuid

PORT = int(os.environ.get("PORT", "3000"))
STUDIO_DIR = Path(os.environ.get("VIDEO_STUDIO_DIR", "/tmp/video-studio"))
UPLOADS_DIR = STUDIO_DIR / "uploads"
OUTPUTS_DIR = STUDIO_DIR / "outputs"
THUMBS_DIR = STUDIO_DIR / "thumbs"
CHUNKS_DIR = STUDIO_DIR / "chunks"

for d in (UPLOADS_DIR, OUTPUTS_DIR, THUMBS_DIR, CHUNKS_DIR):
    d.mkdir(parents=True, exist_ok=True)

SESSIONS = {}


def safe_filename(name: str) -> str:
    base = Path(name or "clip.mp4").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or f"clip_{int(time.time())}.mp4"


def unique_path(directory: Path, filename: str) -> Path:
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    idx = 2
    while True:
        alt = directory / f"{stem}_{idx}{suffix}"
        if not alt.exists():
            return alt
        idx += 1


def probe_media(path: Path) -> dict:
    info = {"duration": None, "width": None, "height": None, "codec": None, "fps": None, "has_audio": False}
    if not shutil.which("ffprobe"):
        return info
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        data = json.loads(res.stdout or "{}")
        fmt = data.get("format") or {}
        if fmt.get("duration"):
            info["duration"] = round(float(fmt["duration"]), 2)
        for stream in data.get("streams") or []:
            ctype = stream.get("codec_type")
            if ctype == "video" and info["codec"] is None:
                info["codec"] = stream.get("codec_name")
                info["width"] = stream.get("width")
                info["height"] = stream.get("height")
                rate = stream.get("r_frame_rate", "")
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    if float(den) > 0:
                        info["fps"] = round(float(num) / float(den), 2)
            elif ctype == "audio":
                info["has_audio"] = True
    except Exception:
        pass
    return info


def ensure_thumb(bucket: str, path: Path) -> str | None:
    if not shutil.which("ffmpeg"):
        return None
    thumb_name = f"{bucket}__{path.name}.jpg"
    thumb_path = THUMBS_DIR / thumb_name
    if thumb_path.exists() and thumb_path.stat().st_mtime >= path.stat().st_mtime:
        return f"media/thumbs/{quote(thumb_name)}"
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                "0.5",
                "-i",
                str(path),
                "-frames:v",
                "1",
                "-vf",
                "scale=480:-2",
                "-q:v",
                "4",
                str(thumb_path),
            ],
            capture_output=True,
            timeout=12,
        )
        if not thumb_path.exists():
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(path),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=480:-2",
                    "-q:v",
                    "4",
                    str(thumb_path),
                ],
                capture_output=True,
                timeout=12,
            )
        if thumb_path.exists():
            return f"media/thumbs/{quote(thumb_name)}"
    except Exception:
        pass
    return None


def list_bucket(bucket: str, directory: Path) -> list[dict]:
    items = []
    for p in sorted(directory.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not p.is_file() or p.name.startswith("."):
            continue
        meta_file = THUMBS_DIR / f".meta_{bucket}__{p.name}.json"
        meta = None
        if meta_file.exists() and meta_file.stat().st_mtime >= p.stat().st_mtime:
            try:
                meta = json.loads(meta_file.read_text())
            except Exception:
                meta = None
        if meta is None:
            meta = probe_media(p)
            try:
                meta_file.write_text(json.dumps(meta))
            except Exception:
                pass
        thumb = ensure_thumb(bucket, p)
        items.append(
            {
                "name": p.name,
                "bucket": bucket,
                "size": p.stat().st_size,
                "mtime": int(p.stat().st_mtime),
                "url": f"media/{bucket}/{quote(p.name)}",
                "thumb": thumb,
                **meta,
            }
        )
    return items


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Video Studio Dropzone</title>
  <style>
    :root {
      --bg: #171915;
      --panel: #20231e;
      --panel-hover: #272b24;
      --ink: #f5f3ee;
      --muted: #a6a59e;
      --line: rgba(245, 243, 238, 0.14);
      --accent: #5c7cfa;
      --accent-strong: #2949ed;
      --ok: #51cf66;
      --danger: #ff6b6b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.45;
      padding: 24px 18px 56px;
    }
    .shell { max-width: 980px; margin: 0 auto; }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--line);
      margin-bottom: 22px;
    }
    .eyebrow {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent);
    }
    h1 {
      margin: 4px 0 0;
      font-size: clamp(24px, 4vw, 34px);
      letter-spacing: -0.02em;
    }
    .path-pill {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      color: var(--muted);
      background: var(--panel);
      border: 1px solid var(--line);
      padding: 6px 10px;
      border-radius: 999px;
    }
    .dropzone {
      border: 2px dashed rgba(92, 124, 250, 0.55);
      background: var(--panel);
      border-radius: 16px;
      padding: 34px 20px;
      text-align: center;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
    }
    .dropzone:hover, .dropzone.dragover {
      background: var(--panel-hover);
      border-color: var(--accent);
    }
    .dropzone h2 { margin: 8px 0 6px; font-size: 20px; }
    .dropzone p { margin: 0; color: var(--muted); font-size: 14px; }
    .btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin-top: 14px;
      padding: 10px 18px;
      border-radius: 999px;
      border: 1px solid transparent;
      background: var(--accent-strong);
      color: #fff;
      font-weight: 600;
      font-size: 14px;
      cursor: pointer;
      text-decoration: none;
    }
    .btn--ghost {
      margin-top: 0;
      padding: 6px 12px;
      font-size: 12px;
      background: transparent;
      border-color: var(--line);
      color: var(--ink);
    }
    .btn--ghost:hover { border-color: var(--ink); }
    .btn--danger { color: var(--danger); }
    .queue { margin-top: 16px; display: grid; gap: 10px; }
    .queue-item {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 10px 14px;
      font-size: 13px;
    }
    .queue-row { display: flex; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
    .bar { height: 6px; background: rgba(255,255,255,0.08); border-radius: 999px; overflow: hidden; }
    .bar > span { display: block; height: 100%; width: 0%; background: var(--accent); transition: width 0.12s linear; }
    section { margin-top: 30px; }
    .section-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
    }
    .section-head h2 { margin: 0; font-size: 18px; }
    .count {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      color: var(--muted);
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
      gap: 14px;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 12px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .card video, .card img, .card .placeholder {
      width: 100%;
      aspect-ratio: 16 / 9;
      background: #0d0e0c;
      object-fit: cover;
      display: block;
    }
    .card .placeholder {
      display: grid;
      place-items: center;
      color: var(--muted);
      font-size: 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .card-body { padding: 12px 14px; display: grid; gap: 8px; flex: 1; }
    .card-title {
      font-weight: 600;
      font-size: 14px;
      word-break: break-all;
    }
    .meta {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      gap: 6px 10px;
    }
    .card-actions { display: flex; gap: 8px; margin-top: auto; padding-top: 4px; }
    .empty {
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 20px;
      color: var(--muted);
      font-size: 14px;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <div>
        <div class="eyebrow">● Live Workspace Studio</div>
        <h1>Drop Clips &amp; Preview Edits</h1>
      </div>
      <div class="path-pill">/tmp/video-studio/uploads</div>
    </header>

    <div class="dropzone" id="dropzone" role="button" tabindex="0" aria-label="Upload video, audio, or image files">
      <div class="eyebrow">Chunked Upload · Large Files Supported</div>
      <h2>Drag &amp; drop your video clips here</h2>
      <p>Supports MP4, MOV, WebM, MKV, MP3, WAV, PNG, JPG — uploads directly into the sandbox</p>
      <span class="btn">Choose files</span>
      <input id="fileInput" type="file" multiple accept="video/*,audio/*,image/*" hidden />
    </div>

    <div class="queue" id="queue"></div>

    <section>
      <div class="section-head">
        <h2>Finished Edits <span class="count" id="outputsCount">(0)</span></h2>
        <button class="btn btn--ghost" id="refreshBtn" type="button">Refresh ↻</button>
      </div>
      <div id="outputsGrid"></div>
    </section>

    <section>
      <div class="section-head">
        <h2>Uploaded Source Clips <span class="count" id="uploadsCount">(0)</span></h2>
      </div>
      <div id="uploadsGrid"></div>
    </section>
  </div>

  <script>
    const CHUNK_SIZE = 4 * 1024 * 1024; // 4 MB per request so proxies never reject large clips
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("fileInput");
    const queueEl = document.getElementById("queue");

    function fmtBytes(bytes) {
      if (bytes < 1024) return bytes + " B";
      if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
      return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    }

    function fmtDuration(sec) {
      if (sec == null) return "";
      const m = Math.floor(sec / 60);
      const s = (sec % 60).toFixed(1).padStart(4, "0");
      return m + ":" + s;
    }

    function esc(s) {
      return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }

    function renderList(containerId, countId, items, emptyText) {
      document.getElementById(countId).textContent = "(" + items.length + ")";
      const el = document.getElementById(containerId);
      if (!items.length) {
        el.innerHTML = '<div class="empty">' + esc(emptyText) + "</div>";
        return;
      }
      el.innerHTML = '<div class="grid">' + items.map(item => {
        const specs = [
          fmtBytes(item.size),
          item.width && item.height ? item.width + "×" + item.height : "",
          item.fps ? item.fps + " fps" : "",
          fmtDuration(item.duration),
          item.codec ? item.codec.toUpperCase() : ""
        ].filter(Boolean).join(" · ");

        const posterAttr = item.thumb ? ' poster="' + esc(item.thumb) + '"' : "";
        return `
          <article class="card">
            <video controls preload="metadata" playsinline src="${esc(item.url)}"${posterAttr}></video>
            <div class="card-body">
              <div class="card-title">${esc(item.name)}</div>
              <div class="meta">${esc(specs)}</div>
              <div class="card-actions">
                <a class="btn btn--ghost" href="${esc(item.url)}?download=1" download="${esc(item.name)}">Download ↓</a>
                <button class="btn btn--ghost btn--danger" type="button" data-del-bucket="${esc(item.bucket)}" data-del-name="${esc(item.name)}">Remove</button>
              </div>
            </div>
          </article>
        `;
      }).join("") + "</div>";
    }

    async function loadFiles() {
      const res = await fetch("api/files");
      const data = await res.json();
      renderList("outputsGrid", "outputsCount", data.outputs || [], "Edited videos will appear here ready to play and download.");
      renderList("uploadsGrid", "uploadsCount", data.uploads || [], "No clips uploaded yet — drop files above to begin.");
    }

    async function uploadOne(file) {
      const row = document.createElement("div");
      row.className = "queue-item";
      row.innerHTML = `
        <div class="queue-row"><span>${esc(file.name)}</span><span class="status">Starting…</span></div>
        <div class="bar"><span></span></div>
      `;
      queueEl.prepend(row);
      const statusEl = row.querySelector(".status");
      const barEl = row.querySelector(".bar > span");

      try {
        const initRes = await fetch("api/upload/init", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: file.name, size: file.size })
        });
        if (!initRes.ok) throw new Error("Init failed (" + initRes.status + ")");
        const { upload_id } = await initRes.json();

        let offset = 0;
        while (offset < file.size || file.size === 0) {
          const slice = file.slice(offset, offset + CHUNK_SIZE);
          const buf = await slice.arrayBuffer();
          let ok = false;
          for (let attempt = 0; attempt < 3 && !ok; attempt++) {
            const putRes = await fetch(`api/upload/chunk?id=${encodeURIComponent(upload_id)}&offset=${offset}`, {
              method: "PUT",
              headers: { "Content-Type": "application/octet-stream" },
              body: buf
            });
            if (putRes.ok) ok = true;
            else if (attempt === 2) throw new Error("Chunk failed (" + putRes.status + ")");
          }
          offset += slice.size;
          const pct = file.size ? Math.min(100, Math.round((offset / file.size) * 100)) : 100;
          barEl.style.width = pct + "%";
          statusEl.textContent = pct + "% (" + fmtBytes(offset) + " / " + fmtBytes(file.size) + ")";
          if (file.size === 0) break;
        }

        statusEl.textContent = "Inspecting stream…";
        const doneRes = await fetch("api/upload/complete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ upload_id })
        });
        if (!doneRes.ok) throw new Error("Complete failed (" + doneRes.status + ")");
        const saved = await doneRes.json();
        barEl.style.background = "var(--ok)";
        statusEl.textContent = "Uploaded ✓ → " + saved.name;
        await loadFiles();
      } catch (err) {
        barEl.style.background = "var(--danger)";
        statusEl.textContent = "Error: " + err.message;
      }
    }

    async function handleFiles(fileList) {
      for (const file of Array.from(fileList || [])) {
        await uploadOne(file);
      }
    }

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
    });
    fileInput.addEventListener("change", () => {
      handleFiles(fileInput.files);
      fileInput.value = "";
    });
    ["dragenter", "dragover"].forEach(ev => dropzone.addEventListener(ev, e => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    }));
    ["dragleave", "drop"].forEach(ev => dropzone.addEventListener(ev, e => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    }));
    dropzone.addEventListener("drop", e => handleFiles(e.dataTransfer.files));

    document.addEventListener("click", async e => {
      const btn = e.target.closest("[data-del-bucket]");
      if (!btn) return;
      const bucket = btn.getAttribute("data-del-bucket");
      const name = btn.getAttribute("data-del-name");
      await fetch(`api/files?bucket=${encodeURIComponent(bucket)}&name=${encodeURIComponent(name)}`, { method: "DELETE" });
      await loadFiles();
    });

    document.getElementById("refreshBtn").addEventListener("click", loadFiles);
    loadFiles();
  </script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print(f"[studio] {self.address_string()} - {fmt % args}", flush=True)

    def _send_json(self, status: int, payload: dict):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length > 0 else b""

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path.lstrip("/")

        if route in ("", "index.html"):
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
            return

        if route == "api/files":
            self._send_json(
                200,
                {
                    "uploads": list_bucket("uploads", UPLOADS_DIR),
                    "outputs": list_bucket("outputs", OUTPUTS_DIR),
                },
            )
            return

        if route.startswith("media/"):
            parts = route.split("/", 2)
            if len(parts) == 3:
                _, bucket, raw_name = parts
                bucket_map = {"uploads": UPLOADS_DIR, "outputs": OUTPUTS_DIR, "thumbs": THUMBS_DIR}
                base_dir = bucket_map.get(bucket)
                if base_dir:
                    target = (base_dir / Path(unquote(raw_name)).name).resolve()
                    if target.parent == base_dir.resolve() and target.is_file():
                        self._serve_file(target, download="download=1" in parsed.query)
                        return

        self._send_json(404, {"error": "Not found"})

    def _serve_file(self, path: Path, download: bool = False):
        size = path.stat().st_size
        ctype, _ = mimetypes.guess_type(path.name)
        ctype = ctype or "application/octet-stream"
        range_header = self.headers.get("Range")

        start, end = 0, size - 1
        status = 200
        if range_header and range_header.startswith("bytes=") and size > 0:
            m = re.match(r"bytes=(\d*)-(\d*)", range_header)
            if m:
                s_str, e_str = m.groups()
                if s_str:
                    start = int(s_str)
                    end = int(e_str) if e_str else size - 1
                elif e_str:
                    start = max(0, size - int(e_str))
                end = min(end, size - 1)
                if start <= end < size:
                    status = 206

        length = (end - start + 1) if size > 0 else 0
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(length))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()

        if length > 0:
            with path.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        break
                    remaining -= len(chunk)

    def do_POST(self):
        parsed = urlparse(self.path)
        route = parsed.path.lstrip("/")
        body = self._read_body()

        if route == "api/upload/init":
            payload = json.loads(body.decode("utf-8") or "{}")
            uid = uuid.uuid4().hex
            fname = safe_filename(payload.get("filename", "clip.mp4"))
            part_path = CHUNKS_DIR / f"{uid}.part"
            part_path.write_bytes(b"")
            SESSIONS[uid] = {"filename": fname, "part": part_path}
            self._send_json(200, {"upload_id": uid, "filename": fname})
            return

        if route == "api/upload/complete":
            payload = json.loads(body.decode("utf-8") or "{}")
            uid = payload.get("upload_id", "")
            sess = SESSIONS.pop(uid, None)
            if not sess or not sess["part"].exists():
                self._send_json(400, {"error": "Unknown upload session"})
                return
            dest = unique_path(UPLOADS_DIR, sess["filename"])
            shutil.move(str(sess["part"]), str(dest))
            meta = probe_media(dest)
            ensure_thumb("uploads", dest)
            self._send_json(200, {"name": dest.name, "path": str(dest), **meta})
            return

        self._send_json(404, {"error": "Not found"})

    def do_PUT(self):
        parsed = urlparse(self.path)
        route = parsed.path.lstrip("/")
        if route == "api/upload/chunk":
            qs = parse_qs(parsed.query)
            uid = (qs.get("id") or [""])[0]
            offset = int((qs.get("offset") or ["0"])[0])
            sess = SESSIONS.get(uid)
            if not sess:
                self._send_json(400, {"error": "Unknown upload session"})
                return
            data = self._read_body()
            with sess["part"].open("r+b") as f:
                f.seek(offset)
                f.write(data)
            self._send_json(200, {"written": len(data), "offset": offset})
            return

        self._send_json(404, {"error": "Not found"})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        route = parsed.path.lstrip("/")
        if route == "api/files":
            qs = parse_qs(parsed.query)
            bucket = (qs.get("bucket") or [""])[0]
            name = Path((qs.get("name") or [""])[0]).name
            base_dir = {"uploads": UPLOADS_DIR, "outputs": OUTPUTS_DIR}.get(bucket)
            if base_dir and name:
                target = (base_dir / name).resolve()
                if target.parent == base_dir.resolve() and target.is_file():
                    target.unlink()
                    self._send_json(200, {"deleted": name})
                    return
            self._send_json(404, {"error": "File not found"})
            return

        self._send_json(404, {"error": "Not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), StudioHandler)
    print(f"[studio] Video Studio Dropzone listening on http://0.0.0.0:{PORT}", flush=True)
    server.serve_forever()
