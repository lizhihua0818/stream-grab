import os
import re
import uuid
import base64
import tempfile
from pathlib import Path

# Ensure ffmpeg and deno are in PATH
_EXTRA_PATHS = [
    "/opt/anaconda3/bin",
    "/usr/local/bin",
    "/opt/homebrew/bin",
    os.path.expanduser("~/.deno/bin"),
]
for _d in _EXTRA_PATHS:
    if os.path.isdir(_d) and _d not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{_d}:{os.environ['PATH']}"

from flask import Flask, request, jsonify, send_file, render_template
import yt_dlp
from yt_dlp.networking.impersonate import ImpersonateTarget

app = Flask(__name__)

DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "ytbdlp_downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)


def _save_cookies(cookies_b64):
    """Save base64-encoded cookies.txt content to a temp file."""
    if not cookies_b64:
        return None
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", prefix="ytbdlp_cookies_", delete=False
    )
    tmp.write(base64.b64decode(cookies_b64).decode("utf-8", errors="replace"))
    tmp.close()
    return tmp.name


def _try_extract(url, download=False, extra_opts=None, cookiefile=None):
    """Try to extract info. If Cloudflare 403, retry with impersonation."""
    base_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }
    if extra_opts:
        base_opts.update(extra_opts)
    if cookiefile:
        base_opts["cookiefile"] = cookiefile

    # First try: without impersonation
    try:
        with yt_dlp.YoutubeDL(base_opts) as ydl:
            return ydl.extract_info(url, download=download)
    except Exception as e:
        error_msg = str(e)
        # Check if it's a Cloudflare 403 or bot detection
        if "403" not in error_msg and "Cloudflare" not in error_msg and "bot" not in error_msg.lower():
            raise

    # Retry with impersonation
    base_opts["impersonate"] = ImpersonateTarget()
    with yt_dlp.YoutubeDL(base_opts) as ydl:
        return ydl.extract_info(url, download=download)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/info", methods=["POST"])
def video_info():
    data = request.get_json()
    url = data.get("url", "").strip()
    cookies_b64 = data.get("cookies", "")
    if not url:
        return jsonify({"error": "请输入视频URL"}), 400

    cookiefile = _save_cookies(cookies_b64)
    try:
        info = _try_extract(url, cookiefile=cookiefile)

        formats = []
        for fmt in info.get("formats", []):
            if fmt.get("video_ext") == "none" and fmt.get("audio_ext") == "none":
                continue

            note = fmt.get("format_note", "")
            ext = fmt.get("ext", "")
            filesize = fmt.get("filesize") or fmt.get("filesize_approx")
            resolution = fmt.get("resolution", "")
            has_audio = fmt.get("audio_ext") != "none"
            has_video = fmt.get("video_ext") != "none"

            if not resolution:
                url_res = re.search(
                    r"/(\d{3,4}P)[./]",
                    fmt.get("url", "") or fmt.get("manifest_url", "") or "",
                )
                if url_res:
                    resolution = url_res.group(1)

            label_parts = []
            if resolution and resolution != "audio only":
                label_parts.append(resolution)
            if ext:
                label_parts.append(ext)
            if note:
                label_parts.append(note)
            if has_audio and not has_video:
                label_parts.append("纯音频")
            if filesize:
                label_parts.append(f"{filesize / 1024 / 1024:.1f}MB")

            formats.append(
                {
                    "format_id": fmt.get("format_id", ""),
                    "label": (
                        " / ".join(label_parts)
                        if label_parts
                        else fmt.get("format_id", "unknown")
                    ),
                    "resolution": resolution,
                    "ext": ext,
                    "filesize": filesize,
                    "note": note,
                    "has_audio": has_audio,
                    "has_video": has_video,
                }
            )

        return jsonify(
            {
                "title": info.get("title", "未知标题"),
                "thumbnail": info.get("thumbnail", ""),
                "duration": info.get("duration", 0),
                "webpage_url": info.get("webpage_url", url),
                "uploader": info.get("uploader", ""),
                "formats": formats,
            }
        )

    except Exception as e:
        return jsonify({"error": f"获取视频信息失败: {str(e)}"}), 500
    finally:
        if cookiefile:
            os.unlink(cookiefile)


@app.route("/api/download", methods=["POST"])
def download():
    data = request.get_json()
    url = data.get("url", "").strip()
    format_id = data.get("format_id", "").strip()
    cookies_b64 = data.get("cookies", "")

    if not url:
        return jsonify({"error": "请输入视频URL"}), 400

    task_id = uuid.uuid4().hex
    output_dir = DOWNLOAD_DIR / task_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(output_dir / "%(title)s.%(ext)s")

    dl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": output_template,
        "merge_output_format": "mp4",
    }

    if format_id:
        dl_opts["format"] = f"{format_id}+bestaudio/best"
    else:
        dl_opts["format"] = "bestvideo+bestaudio/best"

    cookiefile = _save_cookies(cookies_b64)
    try:
        info = _try_extract(url, download=True, extra_opts=dl_opts, cookiefile=cookiefile)

        actual_file = None
        for f in output_dir.iterdir():
            if f.suffix in (".mp4", ".mkv", ".webm", ".flv", ".avi"):
                actual_file = str(f)
                break

        if not actual_file:
            return jsonify({"error": "下载完成但未找到输出文件"}), 500

        return send_file(
            actual_file,
            as_attachment=True,
            download_name=os.path.basename(actual_file),
        )

    except Exception as e:
        import shutil
        shutil.rmtree(output_dir, ignore_errors=True)
        return jsonify({"error": f"下载失败: {str(e)}"}), 500
    finally:
        if cookiefile:
            os.unlink(cookiefile)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
