import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

from link_to_canvas.acquire import article, linked_feed, platform_download
from link_to_canvas.cli import main
from link_to_canvas.common import load, save

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def command(*args):
    with (
        patch("sys.argv", ["link-to-canvas", *map(str, args)]),
        redirect_stdout(StringIO()) as out,
    ):
        main()
    return json.loads(out.getvalue())


class ReadingWorkflow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "output"

    def prepare_article(self):
        job = Path(command("run", EXAMPLES / "mint.html", "--output", self.out)["job"])
        edit = load(job / "edit.json")
        edit.update(load(EXAMPLES / "mint-review.json"))
        save(job / "edit.json", edit)
        return job, edit

    def test_article_source_to_reviewed_canvas(self):
        job, edit = self.prepare_article()
        result = command("finish", job)
        project = Path(result["project"])
        self.assertEqual(
            command("run", EXAMPLES / "mint.html", "--output", self.out), result
        )
        page = BeautifulSoup(
            Path(result["canvas"]).read_text(encoding="utf-8"), "html.parser"
        )
        data = json.loads(page.select_one("#content").string)
        self.assertTrue(data["article"])
        self.assertEqual(data["tree"]["children"][0]["children"][1]["anchor"], "P0002")
        self.assertEqual(len(data["points"]), 2)
        self.assertIn("文章简介", page.get_text())
        self.assertNotIn("节目简介", page.get_text())
        md = (project / "原文.md").read_text(encoding="utf-8")
        for unit in edit["units"]:
            self.assertEqual(md.count(unit["text"]), 1)
        with zipfile.ZipFile(project / "内容脑图.xmind") as z:
            self.assertIsNone(z.testzip())
            sheets = json.loads(z.read("content.json"))
            root = sheets[0]["rootTopic"]
            self.assertEqual(root["structureClass"], "org.xmind.ui.logic.right")
            self.assertTrue(
                root["children"]["attached"][0]["title"].startswith("P0001")
            )

    def test_article_structure_and_unicode(self):
        src = "<article><h1>实验</h1><ul><li>上午<ul><li>测量</li></ul></li></ul><table><caption>读数</caption><tr><th>点位</th><th>水位</th></tr><tr><td>石桥</td><td>23.7</td></tr></table></article>"
        doc = article(src, None)
        self.assertEqual(
            [p["text"] for p in doc["paragraphs"]],
            ["上午", "测量", "读数\n点位 ｜ 水位\n石桥 ｜ 23.7"],
        )

    def test_wrong_ref_is_actionable(self):
        job, edit = self.prepare_article()
        edit["points"][1]["ref"] = "missing"
        from link_to_canvas.editor import validate

        with self.assertRaisesRegex(ValueError, r"points\[1\]\.ref.*missing"):
            validate(edit, load(job / "units.json"), True)

    def test_rss_episode_selection(self):
        feed = (
            '<rss version="2.0"><channel><title>Feed</title>'
            + "".join(
                f'<item><title>{name}</title><enclosure url="{name}.wav" type="audio/wav" length="44"/></item>'
                for name in ["Mint", "Lemon"]
            )
            + "</channel></rss>"
        )
        with self.assertRaisesRegex(ValueError, "--episode"):
            linked_feed(feed, "https://example.org/feed.xml", None)
        self.assertEqual(
            linked_feed(feed, "https://example.org/feed.xml", "mint"),
            ("Mint", "https://example.org/Mint.wav"),
        )

    def test_platform_selects_requested_part_and_final_file(self):
        # Keep platform tests reproducible without copying a publisher's video.
        (self.root / "source.f123.mp4").touch()
        (self.root / "source.mp4").touch()
        with (
            patch("link_to_canvas.acquire.YoutubeDL") as factory,
            patch(
                "link_to_canvas.acquire.probe",
                return_value={"kind": "video", "duration": 12},
            ),
        ):
            extractor = factory.return_value.__enter__.return_value
            extractor.extract_info.return_value = {
                "id": "BVexample_p2",
                "title": "Second",
            }
            link = "https://www.bilibili.com/video/BVexample/?p=2"
            info = platform_download(link, self.root)
            self.assertEqual(info["media"], "source.mp4")
            extractor.extract_info.assert_called_once_with(link, download=True)
            extractor.extract_info.return_value["id"] = "BVexample"
            with self.assertRaisesRegex(ValueError, "分 P 2"):
                platform_download(link, self.root)

    def test_media_review_translation_preview_and_idempotence(self):
        # Generate a short original container; substitute only speech recognition.
        from link_to_canvas.common import ffmpeg
        from link_to_canvas.editor import validate
        import subprocess

        media = self.root / "example.mkv"
        subprocess.run(
            [
                ffmpeg(),
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=size=64x64:duration=2",
                "-f",
                "lavfi",
                "-i",
                "sine=duration=2",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(media),
            ],
            check=True,
        )
        raw = [
            dict(start=0.1, end=0.8, text="A seed.", lang="en"),
            dict(start=1.1, end=1.8, text="Water it.", lang="en"),
        ]
        with patch("link_to_canvas.cli.recognize", return_value=raw) as asr:
            job = Path(command("run", media, "--output", self.out)["job"])
            command("run", media, "--output", self.out)
            asr.assert_called_once()
        edit = load(job / "edit.json")
        edit.update(
            status="reviewed",
            overview="播种与浇水",
            review_notes="测试用自制样例。",
            points=[
                {"title": "播种", "text": "放入种子。", "ref": "u00001"},
                {"title": "浇水", "text": "给种子浇水。", "ref": "u00002"},
            ],
        )
        edit["sections"] = [
            dict(first="u00001", title="播种"),
            dict(first="u00002", title="浇水"),
        ]
        edit["outline"] = [
            dict(title=s["title"], ref=s["first"]) for s in edit["sections"]
        ]
        with self.assertRaisesRegex(ValueError, "缺少中译"):
            validate(edit, raw, False)
        for u, zh in zip(edit["units"], ["一粒种子。", "给它浇水。"]):
            u["zh"] = zh
        save(job / "edit.json", edit)
        result = command("finish", job)
        project = Path(result["project"])
        self.assertEqual((project / "source.mkv").read_bytes(), media.read_bytes())
        self.assertIn("给它浇水。", (project / "逐字稿.md").read_text(encoding="utf-8"))
        self.assertTrue((project / "playback.mp4").stat().st_size > 0)
        self.assertEqual(command("finish", job), result)
        (project / "playback.mp4").unlink()
        with self.assertRaises(SystemExit):
            command("finish", job)

    def test_skill_installs_with_editorial_reference(self):
        dest = Path(command("install-skill", "--dir", self.root / "skills")["skill"])
        self.assertTrue((dest / "references/editorial.md").is_file())
        self.assertIn(
            "name: link-to-canvas", (dest / "SKILL.md").read_text(encoding="utf-8")
        )
