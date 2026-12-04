"""Acquire one source. Cache the acquisition only after decoding/probing succeeds."""

import mimetypes
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import av
import feedparser
import requests
import trafilatura
from bs4 import BeautifulSoup
from yt_dlp import YoutubeDL

from .common import ffmpeg, load, save

MEDIA = {
    ".mp3",
    ".m4a",
    ".aac",
    ".wav",
    ".flac",
    ".ogg",
    ".opus",
    ".mp4",
    ".m4v",
    ".webm",
    ".mov",
    ".mkv",
    ".aiff",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; link-to-canvas/0.1)"}


def http_url(value):
    return urlparse(value).scheme.lower() in ("http", "https") and bool(
        urlparse(value).hostname
    )


def platform(url):
    host = (urlparse(url).hostname or "").lower()
    return any(
        host == d or host.endswith("." + d)
        for d in (
            "youtube.com",
            "youtu.be",
            "bilibili.com",
            "b23.tv",
            "youtube-nocookie.com",
        )
    )


def probe(path):
    with av.open(str(path)) as f:
        tracks = list(f.streams.audio)
        if not tracks:
            raise ValueError("素材没有音轨")
        stream = next(
            (t for t in tracks if t.disposition.default & t.disposition), tracks[0]
        )
        pictures = [
            s for s in f.streams.video if not s.disposition.attached_pic & s.disposition
        ]
        duration = (f.duration or 0) / av.time_base
        if not duration and stream.duration is not None:
            duration = float(stream.duration * stream.time_base)
        if duration <= 0:
            raise ValueError("无法确定素材时长")
        video = pictures[0] if pictures else None
        browser_video = not video or video.codec_context.name in {
            "h264",
            "vp8",
            "vp9",
            "av1",
        }
        browser_audio = stream.codec_context.name in {
            "aac",
            "mp3",
            "opus",
            "vorbis",
            "pcm_s16le",
            "pcm_s24le",
            "pcm_f32le",
        }
        return dict(
            kind="video" if video else "audio",
            duration=duration,
            audio_index=stream.index,
            video_index=video.index if video else None,
            needs_preview=not (browser_video and browser_audio),
        )


def platform_download(url, job):
    # A single combined MP4 is preferred; separate audio and video are merged if needed.
    opts = dict(
        noplaylist=True,
        playlistend=1,
        format="b[ext=mp4]/bv*[ext=mp4]+ba[ext=m4a]/b/bv*+ba",
        outtmpl=str(job / "source.%(ext)s"),
        ffmpeg_location=ffmpeg(),
        merge_output_format="mp4",
        js_runtimes={"node": {}, "deno": {}},
        quiet=True,
        noprogress=True,
        logtostderr=True,
        socket_timeout=25,
        retries=2,
    )
    with YoutubeDL(opts) as ydl:
        raw = ydl.extract_info(url, download=True)
    if not raw or raw.get("_type") == "playlist":
        raise ValueError("请提供一个视频或指定的分 P 链接")
    media = next(
        (
            p
            for p in sorted(job.glob("source.*"))
            if p.stem == "source" and p.suffix.lower() in MEDIA
        ),
        None,
    )
    if not media:
        raise ValueError("未找到已下载的音视频")
    p = parse_qs(urlparse(url).query).get("p", ["1"])[-1]
    if (
        "bilibili.com" in (urlparse(url).hostname or "")
        and p != "1"
        and not raw["id"].endswith("_p" + p)
    ):
        raise ValueError(f"未能确认指定的分 P {p}")
    # Caption errors must not discard a successfully downloaded original.
    available = {}
    for key in ("subtitles", "automatic_captions"):
        langs = raw.get(key) or {}
        for lang in ("en-orig", "zh-Hans", "zh-CN", "zh", "en"):
            if lang in langs and (
                key == "subtitles"
                or lang.endswith("-orig")
                or not any("tlang=" in f.get("url", "") for f in langs[lang])
            ):
                available.setdefault(lang, key)
    for lang, key in available.items():
        try:
            with YoutubeDL(
                {
                    **opts,
                    "skip_download": True,
                    "writesubtitles": key == "subtitles",
                    "writeautomaticsub": key == "automatic_captions",
                    "subtitleslangs": [lang],
                    "subtitlesformat": "vtt/srt/json3/best",
                    "outtmpl": str(job / ("captions-" + key + ".%(ext)s")),
                }
            ) as ydl:
                ydl.process_ie_result(dict(raw), download=True)
        except Exception as exc:
            print(
                f"字幕 {lang} 获取失败，继续按原声处理：{type(exc).__name__}",
                file=sys.stderr,
            )
    return dict(
        title=raw.get("title") or raw["id"],
        media=media.name,
        **probe(media),
        source_id=raw["id"],
        publisher=raw.get("channel") or raw.get("uploader") or "",
        chapters=raw.get("chapters") or [],
    )


def article(html, url):
    # Prefer semantic article/main containers to navigation and preserve heading order.
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("nav, footer, script, style, aside, template, form"):
        tag.decompose()
    body = soup.find("article") or soup.find("main")
    title_tag = soup.find("h1") or soup.title
    title = title_tag.get_text(" ", strip=True) if title_tag else "文章"
    if body is None:
        extracted = trafilatura.extract(
            html,
            url=url,
            output_format="html",
            include_comments=False,
            include_tables=True,
        )
        body = BeautifulSoup(extracted or "", "html.parser")
    sections = []
    heading = title
    for tag in body.select("h1,h2,h3,h4,h5,h6,p,li,pre,blockquote,table"):
        if tag.find_parent("table"):
            continue
        if tag.name == "table":
            caption = tag.find("caption")
            rows = [caption.get_text(" ", strip=True)] if caption else []
            for row in tag.find_all("tr"):
                cells = row.find_all(["td", "th"], recursive=False)
                if cells:
                    rows.append(
                        " ｜ ".join(cell.get_text(" ", strip=True) for cell in cells)
                    )
            if rows:
                sections.append(dict(text="\n".join(rows), heading=heading))
            continue
        # Keep the parent item's own text even when it contains nested lists.
        pieces = [
            str(t).strip()
            for t in tag.find_all(string=True)
            if t.find_parent(
                ["p", "li", "pre", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"]
            )
            is tag
        ]
        text = " ".join(filter(None, pieces))
        if not text:
            continue
        if tag.name.startswith("h") and tag.name[1:].isdigit():
            heading = text
        else:
            sections.append(dict(text=text, heading=heading))
    if not sections:
        raise ValueError("页面没有可识别的文章正文，请提供原文或媒体链接")
    return dict(title=title, kind="article", paragraphs=sections)


def linked_feed(xml, base, episode):
    feed = feedparser.parse(xml)
    entries = [
        (e.get("title", ""), urljoin(base, enc.href))
        for e in feed.entries
        for enc in e.enclosures
        if enc.get("href")
        and (
            enc.get("type", "").startswith(("audio/", "video/"))
            or Path(urlparse(enc.href).path).suffix.lower() in MEDIA
        )
    ]
    if episode:
        entries = [item for item in entries if episode.casefold() in item[0].casefold()]
    if len(entries) != 1:
        raise ValueError(
            "请用 --episode 唯一指定单集。候选："
            + " / ".join(t for t, _ in entries[:12])
        )
    return entries[0]


def direct(stream, path):
    if path.suffix == ".part":
        raise ValueError("无效的媒体扩展名")
    partial = path.with_suffix(path.suffix + ".part")
    with partial.open("wb") as out:
        for block in stream.iter_content(1024 * 1024):
            out.write(block)
    info = probe(partial)
    os.replace(partial, path)
    return dict(media=path.name, **info)


def fetch(url, job, episode, depth=0):
    if depth > 3 or not http_url(url):
        raise ValueError("无法定位公开 HTTP(S) 单集媒体")
    if platform(url):
        return platform_download(url, job)
    with requests.get(url, headers=HEADERS, timeout=(15, 45), stream=True) as r:
        r.raise_for_status()
        base = r.url
        suffix = Path(urlparse(base).path).suffix.lower()
        mime = r.headers.get("Content-Type", "").split(";")[0].lower()
        if mime.startswith(("audio/", "video/")) or (
            suffix in MEDIA and "html" not in mime
        ):
            ext = (
                suffix
                if suffix in MEDIA
                else {
                    "audio/mpeg": ".mp3",
                    "audio/mp4": ".m4a",
                    "audio/x-wav": ".wav",
                }.get(mime)
                or mimetypes.guess_extension(mime)
                or ".media"
            )
            return dict(
                title=Path(urlparse(base).path).stem or "节目",
                **direct(r, job / ("source" + ext)),
            )
        payload = bytearray()
        for block in r.iter_content(65536):
            payload.extend(block)
            if len(payload) > 20_000_000:
                raise ValueError("网页或订阅源过大，请提供单集链接")
    raw = bytes(payload)
    if mime in {"application/rss+xml", "application/atom+xml"} or re.search(
        rb"<(?:rss|feed)\b", raw[:2000], re.I
    ):
        title, link = linked_feed(raw, base, episode)
        return {**fetch(link, job, episode, depth + 1), "title": title}
    soup = BeautifulSoup(raw, "html.parser")
    embed = soup.select_one(
        'audio[src],audio source[src],video[src],video source[src],meta[property="og:audio"],meta[property="og:audio:url"]'
    )
    if embed:
        link = embed.get("src") or embed.get("content")
        if link:
            title = soup.find("h1") or soup.title
            result = fetch(urljoin(base, link), job, episode, depth + 1)
            if title:
                result["title"] = title.get_text(" ", strip=True)
            return result
    alternate = soup.select_one(
        'link[type="application/rss+xml"][href],link[type="application/atom+xml"][href]'
    )
    if alternate and (episode or not soup.find(["article", "main"])):
        return fetch(urljoin(base, alternate["href"]), job, episode, depth + 1)
    return article(raw, base)


def acquire(source, job, episode):
    cache = job / "source.json"
    if cache.exists():
        info = load(cache)
        if info["kind"] == "article" or (job / info["media"]).is_file():
            return info
    if http_url(source):
        info = fetch(source, job, episode)
    else:
        path = Path(source).expanduser().resolve(strict=True)
        if path.suffix.lower() in (".html", ".htm"):
            info = article(path.read_bytes(), None)
        elif path.suffix.lower() in MEDIA:
            dest = job / ("source" + path.suffix.lower())
            shutil.copyfile(path, dest)
            info = dict(title=path.stem, media=dest.name, **probe(dest))
        else:
            raise ValueError("不支持的本地文件类型")
    info["source"] = source
    save(cache, info)
    return info
