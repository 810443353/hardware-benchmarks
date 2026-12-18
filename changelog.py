"""Summarize validated snapshots using the source product URL as identity."""
import os
from pathlib import Path

NAMES = ["台式机 CPU", "台式机 GPU", "笔记本 CPU", "笔记本 GPU"]
CPU = ["单核", "多核"]
SPECS = ["核心数", "TDP", "三级缓存"]
GPU = ["游戏评分", "Time Spy", "渲染评分", "OpenCL", "TFLOPS"]
FIELDS = [CPU + SPECS, GPU, CPU + ["CPU 性能", "核显", "能效"] + SPECS, GPU + ["能效"]]


def compare(i, old, new):
    a = {r[-1]: r for r in old}
    b = {r[-1]: r for r in new}
    added = [r[0] for k, r in b.items() if k not in a]
    removed = [r[0] for k, r in a.items() if k not in b]
    changed = []
    labels = ["型号", "厂商", "综合评分", *FIELDS[i]]
    for k, row in b.items():
        if k not in a or row == a[k]:
            continue
        diff = [f"{label} {x} → {y}" for label, x, y in
                zip(labels, a[k][:-1], row[:-1], strict=True) if x != y]
        changed.append(row[0] + " · " + "，".join(diff))
    lines = []
    if added:
        lines.append("新增 · " + "、".join(added))
    if removed:
        lines.append("移出 · " + "、".join(removed))
    lines.extend(changed)
    if not lines and old != new:
        lines.append("仅榜单顺序变化")
    return (len(added), len(removed), len(changed)), lines


def caption(counts, changed):
    if not changed:
        return "无变化"
    return " · ".join(f"{s} {n} 款" for s, n in zip(["新增", "移出", "数据调整"], counts) if n) or "仅顺序变化"


def write_summary(old, new, stamp):
    parts = [compare(i, old[i], new[i]) for i in (2, 3, 0, 1)]
    counts = [sum(col) for col in zip(*(p[0] for p in parts))]
    status = caption(counts, old != new)
    if old == new:
        status = "四榜均无变化"
    title = f"{stamp}　{status}"
    table = ["| 榜单 | 收录 | 本次变化 |", "| --- | ---: | --- |"]
    details = []
    for i, (nums, lines) in zip((2, 3, 0, 1), parts):
        table.append(f"| {NAMES[i]} | {len(new[i])} 款 | {caption(nums, lines)} |")
        if lines:
            details.append(f"#### {NAMES[i]}\n\n" + "\n".join("- " + line for line in lines))
    body = "\n\n".join(["\n".join(table), *details])
    run_id = os.getenv("GITHUB_RUN_ID")
    if run_id:
        body += f"\n\n[查看本次运行](https://github.com/810443353/hardware-benchmarks/actions/runs/{run_id})"
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as out:
            out.write(f"## {title}（北京时间）\n\n{body}\n")
    update_readme(title, body)


def update_readme(title, body):
    path = Path("README.md")
    intro, rest = path.read_text().split("<!-- latest -->")
    latest, rest = rest.split("## 历史记录")
    history, tail = rest.split("<!-- end -->")
    entries = history.split("<!-- entry -->")[1:]
    if latest.strip():
        previous, content = latest.strip().split("\n\n", 1)
        previous = previous.removeprefix("### ")
        # Keep the newest timestamp for consecutive unchanged checks on one day.
        if not (previous[:10] == title[:10] and
                previous.endswith("四榜均无变化") and title.endswith("四榜均无变化")):
            entries.insert(0, f"\n<details>\n<summary>{previous}</summary>\n\n{content}\n\n</details>\n\n")
    archive = "".join("<!-- entry -->" + entry for entry in entries[:52])
    path.write_text(f"{intro}<!-- latest -->\n\n### {title}\n\n{body}\n\n"
                    f"## 历史记录\n\n<!-- history -->\n{archive}<!-- end -->{tail}")
