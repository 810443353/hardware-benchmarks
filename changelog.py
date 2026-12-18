"""Summarize validated snapshots using the source product URL as identity."""
import html
import os
from pathlib import Path

NAMES = ["台式机 CPU", "台式机 GPU", "笔记本 CPU", "笔记本 GPU"]
CPU = ["单核", "多核"]
SPECS = ["核心数", "TDP", "三级缓存"]
GPU = ["游戏评分", "Time Spy", "渲染评分", "OpenCL", "TFLOPS"]
FIELDS = [CPU + SPECS, GPU, CPU + ["CPU 性能", "核显", "能效"] + SPECS, GPU + ["能效"]]
START, END = "<!-- updates -->", "<!-- /updates -->"
SEP = "<!-- check -->"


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


def record(page, old, new, stamp):
    parts = [compare(i, old[i], new[i]) for i in (2, 3, 0, 1)]
    counts = [sum(col) for col in zip(*(p[0] for p in parts))]
    status = caption(counts, old != new)
    if old == new:
        status = "四榜均无变化"
    title = f"{stamp}　{status}"
    summary = ["## " + title + "（北京时间）"]
    body = ""
    for i, (nums, lines) in zip((2, 3, 0, 1), parts):
        label = f"{NAMES[i]}（{len(new[i])} 款） · {caption(nums, lines)}"
        summary.append("### " + label)
        summary.extend("- " + line for line in lines)
        if lines:
            items = "".join("<li>" + html.escape(line) + "</li>" for line in lines)
            body += f"<details><summary>{label}</summary><ul>{items}</ul></details>"
        else:
            body += f"<p>{label}</p>"
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as out:
            out.write("\n\n".join(summary) + "\n")
    left, tail = page.split(START)
    history, right = tail.split(END)
    entries = history.split(SEP)[1:]
    # Merge repeated same-day checks only when both found no change.
    if entries and old == new and entries[0].startswith(f"<details><summary>{stamp[:10]}") and "四榜均无变化" in entries[0]:
        return page
    entry = f"<details><summary>{title}</summary>{body}</details>"
    intro = (f'<summary>更新记录　<small>最近检查 {stamp} · {status}</small></summary>'
             '<p>北京时间 · 保留最近 52 条检查记录。同日连续无变化合并显示。移出表示当前榜单不再收录。</p>')
    return left + START + intro + SEP + SEP.join([entry] + entries[:51]) + END + right
