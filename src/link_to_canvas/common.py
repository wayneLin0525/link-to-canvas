import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe


def ffmpeg():
    return shutil.which("ffmpeg") or get_ffmpeg_exe()


def safe_title(title):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title).strip(" .")
    return " ".join(clean.split())[:60].rstrip(" .") or "Untitled"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    os.replace(f.name, path)


def timestamp(seconds):
    h, r = divmod(int(seconds), 3600)
    m, s = divmod(r, 60)
    return f"{h:02}:{m:02}:{s:02}"
