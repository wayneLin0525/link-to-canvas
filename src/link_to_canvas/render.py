import json
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote, urlparse

from .common import digest, ffmpeg, load, safe_title, save, timestamp
from .editor import validate


def mindmap(path, tree):
    def topic(n):
        item = dict(id=uuid.uuid4().hex, title=n["title"])
        if n["children"]:
            item["children"] = {"attached": [topic(c) for c in n["children"]]}
        return item

    root = topic(tree)
    root["structureClass"] = "org.xmind.ui.logic.right"
    sheet_id = uuid.uuid4().hex
    content = [
        {"id": sheet_id, "class": "sheet", "title": tree["title"], "rootTopic": root}
    ]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, value in [
            ("content.json", content),
            (
                "metadata.json",
                {
                    "creator": {"name": "link-to-canvas", "version": "0.1.0"},
                    "activeSheetId": sheet_id,
                },
            ),
            (
                "manifest.json",
                {"file-entries": {"content.json": {}, "metadata.json": {}}},
            ),
        ]:
            z.writestr(name, json.dumps(value, ensure_ascii=False))


def canvas_name(source):
    return "阅读画布.html" if source["kind"] == "article" else "节目阅读画布.html"


def deliver(job, output, source, raw, edit):
    article = source["kind"] == "article"
    starts, anchors = validate(edit, raw, article)

    def mapped(n):
        return dict(
            title=n["title"],
            anchor=anchors[n["ref"]],
            children=[mapped(c) for c in n.get("children", [])],
        )

    tree = dict(title=edit["title"], children=[mapped(n) for n in edit["outline"]])

    def xnode(n):
        label = (n["anchor"] + " ") if "anchor" in n else ""
        return dict(
            title=label + n["title"], children=[xnode(c) for c in n["children"]]
        )

    mode = "原文" if article else "逐字稿"
    chapters = []
    origin = source["source"]
    if urlparse(origin).scheme not in ("http", "https"):
        origin = Path(origin).name
    doc = ["# " + edit["title"], "", "来源　" + origin, ""]
    if not article:
        doc += [
            "时长　" + timestamp(source["duration"]),
            "",
            "校对说明　" + edit.get("review_notes", ""),
            "",
        ]
        if not edit.get("review_notes", "").strip():
            raise ValueError("请填写实际校对范围 review_notes")
    for i, c in enumerate(edit["sections"]):
        key = anchors[c["first"]]
        doc += ["## " + key + " " + c["title"], ""]
        lines = []
        for u in edit["units"][
            starts[i] : starts[i + 1] if i + 1 < len(starts) else None
        ]:
            speaker = u.get("speaker", "").strip()
            label = " · ".join(
                filter(None, [speaker, "EN" if u.get("lang") == "en" else ""])
            )
            lines.append((f"**{label}**　" if label else "") + u["text"].strip())
            if u.get("zh", "").strip():
                lines.append("**中**　" + u["zh"].strip())
        doc += ["\n\n".join(lines), ""]
        chapters.append(dict(time=key, title=c["title"], text="\n\n".join(lines)))
    project = output / (safe_title(source["title"]) + "-" + job.name[:8])
    signature = digest(json.dumps(edit, sort_keys=True, ensure_ascii=False))
    if project.exists():
        receipt = project / ".generation.json"
        state = load(receipt) if receipt.is_file() else {}
        if state.get("review") == signature:
            expected = [
                project / (mode + ".md"),
                project / "内容脑图.xmind",
                project / canvas_name(source),
            ]
            if not article:
                expected.extend(
                    [project / source["media"], project / state["playback"]]
                )
            if all(p.is_file() and p.stat().st_size > 0 for p in expected):
                return project
        raise ValueError(f"已存在不同版本或不完整成品；请先移走目录再生成：{project}")
    stage = Path(tempfile.mkdtemp(prefix=".render-", dir=job))
    try:
        asset = ""
        if not article:
            media = job / source["media"]
            copy = stage / media.name
            shutil.copyfile(media, copy)
            asset = media.name
            if media.suffix.lower() not in {
                ".mp4",
                ".webm",
                ".mp3",
                ".wav",
                ".m4a",
                ".ogg",
            } or source.get("needs_preview"):
                asset = "playback.mp4" if source["kind"] == "video" else "playback.m4a"
                flags = (
                    [
                        "-map",
                        f"0:{source['video_index']}",
                        "-c:v",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                    ]
                    if source["kind"] == "video"
                    else ["-vn"]
                )
                subprocess.run(
                    [
                        ffmpeg(),
                        "-nostdin",
                        "-loglevel",
                        "error",
                        "-i",
                        str(media),
                        *flags,
                        "-map",
                        f"0:{source['audio_index']}",
                        "-c:a",
                        "aac",
                        str(stage / asset),
                    ],
                    check=True,
                )
        (stage / (mode + ".md")).write_text("\n".join(doc), encoding="utf-8")
        mindmap(stage / "内容脑图.xmind", xnode(tree))
        data = dict(
            title=edit["title"],
            summary=edit["overview"],
            points=edit["points"],
            show=source.get("publisher") or edit["title"],
            article=article,
            video=source["kind"] == "video",
            media=quote(asset),
            duration=timestamp(source.get("duration", 0)),
            chapters=chapters,
            tree=tree,
        )
        template = (
            files("link_to_canvas").joinpath("canvas.html").read_text(encoding="utf-8")
        )
        if article:
            template = (
                template.replace("节目画布", "文章画布")
                .replace("节目简介", "文章简介")
                .replace("搜索整期逐字稿", "搜索全文")
                .replace("逐字稿", "原文")
            )
        (stage / canvas_name(source)).write_text(
            template.replace(
                "@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
            ),
            encoding="utf-8",
        )
        save(stage / ".generation.json", {"review": signature, "playback": asset})
        stage.rename(project)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return project
