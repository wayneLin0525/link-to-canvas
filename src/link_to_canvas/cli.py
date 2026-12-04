import argparse
import importlib.metadata
import json
import shutil
import subprocess
import sys
from importlib.resources import files
from pathlib import Path

from yt_dlp.utils import DownloadError
from filelock import FileLock, Timeout

from .acquire import acquire, http_url
from .common import digest, ffmpeg, load, save
from .editor import draft
from .render import canvas_name, deliver
from .transcribe import recognize


def fingerprint(source, episode):
    if http_url(source):
        return digest(source + "\0" + (episode or ""))
    path = Path(source).expanduser().resolve(strict=True)
    stat = path.stat()
    return digest(f"{path}\0{stat.st_size}\0{stat.st_mtime_ns}")


def finish(job):
    state = load(job / "source.json")
    edit = load(job / "edit.json")
    project = deliver(job, job.parent.parent, state, load(job / "units.json"), edit)
    return dict(
        status="complete",
        project=str(project),
        canvas=str(project / canvas_name(state)),
    )


def run(args):
    source = (
        args.source
        if http_url(args.source)
        else str(Path(args.source).expanduser().resolve(strict=True))
    )
    root = args.output.expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if (repo / "pyproject.toml").is_file() and (root == repo or repo in root.parents):
        raise ValueError("请选择工具源码目录以外的 --output")
    job = root / ".link-to-canvas" / fingerprint(source, args.episode)
    job.mkdir(exist_ok=True, parents=True)
    with FileLock(str(job / "job.lock"), timeout=0):
        info = acquire(source, job, args.episode)
        settings = dict(
            model=args.model,
            language=args.language,
            chunk=args.chunk_seconds,
            device=args.device,
        )
        if info["kind"] == "article":
            settings = {}
        if (job / "edit.json").exists():
            if load(job / "settings.json") != settings:
                raise ValueError(
                    "此底稿的转写设置不同。复用原参数，或指定新的 --output 重新处理。"
                )
        else:
            if info["kind"] == "article":
                units = info["paragraphs"]
            else:
                units = recognize(
                    job,
                    info,
                    args.model,
                    args.language,
                    args.chunk_seconds,
                    args.device,
                )
            save(job / "settings.json", settings)
            save(job / "units.json", units)
            save(job / "edit.json", draft(info, units))
        if load(job / "edit.json")["status"] == "reviewed":
            return finish(job)
        return dict(
            status="needs_review",
            job=str(job),
            editable=str(job / "edit.json"),
            evidence=str(job / "units.json"),
            next="Follow the installed SKILL.md, then run link-to-canvas finish JOB",
        )


def install_skills(base):
    dest = base.expanduser().resolve() / "link-to-canvas"
    source = files("link_to_canvas").joinpath("skilldata")
    if not source.is_dir():
        source = Path(__file__).resolve().parents[2] / "skills" / "link-to-canvas"
    names = ["SKILL.md", "references/editorial.md"]
    for name in names:
        target = dest / name
        if (
            target.exists()
            and target.read_bytes() != source.joinpath(name).read_bytes()
        ):
            raise ValueError(f"目标存在不同版本，请移走后重试：{dest}")
    for name in names:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.joinpath(name).read_bytes())
    return dict(skill=str(dest))


def doctor():
    binary = ffmpeg()
    subprocess.run([binary, "-version"], check=True, stdout=subprocess.DEVNULL)
    import ctranslate2

    return dict(
        python=sys.version.split()[0],
        ffmpeg=binary,
        node=shutil.which("node"),
        deno=shutil.which("deno"),
        yt_dlp=importlib.metadata.version("yt-dlp"),
        cpu_compute=sorted(ctranslate2.get_supported_compute_types("cpu")),
        models="首次转写下载；离线时可用 --model 指向本机 CTranslate2 模型目录。",
    )


def main():
    parser = argparse.ArgumentParser(description="Link to Canvas · 长内容处理")
    sub = parser.add_subparsers(dest="cmd", required=True)
    start = sub.add_parser(
        "run", help="下载、识别并准备 Agent 校订底稿；已校订时生成作品"
    )
    start.add_argument("source")
    start.add_argument("--output", type=Path, default=Path.home() / "LinkToCanvas")
    start.add_argument("--episode", help="多集 RSS 中唯一匹配的标题片段")
    start.add_argument("--language", help="原声语言，例如 en 或 zh，默认自动识别")
    start.add_argument(
        "--model", default="small", help="多语模型名或本地 CTranslate2 模型路径"
    )
    start.add_argument("--device", choices=["cpu", "cuda", "auto"], default="cpu")
    start.add_argument("--chunk-seconds", type=int, default=600)
    end = sub.add_parser(
        "finish", help="检查已校订数据，生成 Markdown、XMind 和离线画布"
    )
    end.add_argument("job", type=Path)
    sub.add_parser("doctor", help="检查安装与转写运行时")
    install = sub.add_parser("install-skill", help="安装此版本配套的 Agent Skills 说明")
    install.add_argument(
        "--dir", type=Path, required=True, help="Agent 的 skills 父目录"
    )
    args = parser.parse_args()
    try:
        if args.cmd == "run":
            if args.chunk_seconds < 10:
                parser.error("--chunk-seconds 至少为 10")
            result = run(args)
        elif args.cmd == "finish":
            job = args.job.expanduser().resolve(strict=True)
            if job.parent.name != ".link-to-canvas":
                raise ValueError("请使用 run 返回的 job 路径")
            with FileLock(str(job / "job.lock"), timeout=0):
                result = finish(job)
        elif args.cmd == "doctor":
            result = doctor()
        else:
            result = install_skills(args.dir)
    except Timeout:
        parser.exit(1, "此素材正在处理中，请稍后重试。\n")
    except (
        DownloadError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.exit(1, f"处理未完成：{exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
