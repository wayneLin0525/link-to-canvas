"""Create and validate the hosting agent's editorial handoff."""

import math
from .common import timestamp


def draft(source, units):
    article = source["kind"] == "article"
    sections, previous = [], None
    for index, unit in enumerate(units):
        ref = f"u{index+1:05}"
        if article:
            group = unit["heading"]
        else:
            chapters = [
                c
                for c in source.get("chapters", [])
                if c["start_time"] <= unit["start"]
            ]
            group = (
                chapters[-1]["title"]
                if chapters
                else f"片段 {int(unit['start']//300)+1}"
            )
        if group != previous:
            sections.append(dict(title=group, first=ref))
        previous = group
    return dict(
        status="needs_review",
        title=source["title"],
        overview="",
        points=[],
        outline=[],
        sections=sections,
        units=[
            dict(
                id=f"u{i+1:05}",
                text=u["text"],
                speaker="",
                lang=u.get("lang", ""),
                zh="",
            )
            for i, u in enumerate(units)
        ],
    )


def chapter_key(article, index, start):
    return f"P{index+1:04}" if article else timestamp(math.floor(start))


def validate(edit, units, article):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(
        edit["status"] == "reviewed",
        "尚未校对：请按 SKILL.md 完成 edit.json，再设 status=reviewed",
    )
    require(edit["title"].strip() and edit["overview"].strip(), "请填写标题和导语")
    require(len(units) == len(edit["units"]) > 0, "底稿单元覆盖不完整")
    ids = {}
    for i, (raw, item) in enumerate(zip(units, edit["units"])):
        ref = f"u{i+1:05}"
        require(
            item["id"] == ref and item["text"].strip(), f"单元缺失或顺序有误：{ref}"
        )
        if article:
            require(item["text"] == raw["text"], f"请保留文章原文：{ref}")
        if not article:
            require(
                item["lang"] in ("en", "zh", "mixed", "other"), f"确认单元语言：{ref}"
            )
            if item["lang"] in ("en", "mixed"):
                require(item["zh"].strip(), f"缺少中译：{ref}")
        ids[ref] = i
    starts = [ids.get(c["first"], -1) for c in edit["sections"]]
    require(
        starts and starts[0] == 0 and sorted(set(starts)) == starts,
        "章节起点须从首个单元开始，依原序且互异",
    )
    require(all(c["title"].strip() for c in edit["sections"]), "章节标题为空")
    keys = [chapter_key(article, i, units[i].get("start", 0)) for i in starts]
    require(len(set(keys)) == len(keys), "同一秒有多个章节，请合并")
    anchors = {edit["sections"][i]["first"]: k for i, k in enumerate(keys)}

    def node(n):
        require(
            n["title"].strip() and n["ref"] in anchors, "脑图主题需引用有效章节的 first"
        )
        found = {n["ref"]}
        for child in n.get("children", []):
            found.update(node(child))
        return found

    covered = set()
    for n in edit["outline"]:
        covered.update(node(n))
    require(covered == set(anchors), "脑图需覆盖全部章节")
    require(edit["points"], "请提供有来源的简介要点")
    for i, p in enumerate(edit["points"]):
        require(
            p.get("ref") in anchors,
            f"points[{i}].ref 需引用章首单元，实际为 {p.get('ref')!r}",
        )
        require(
            p["title"].strip() and p["text"].strip(),
            f"points[{i}] 缺少简介小标题或说明",
        )
    return starts, anchors
