"""Refresh all four ranking tables as a single validated snapshot."""
from changelog import write_summary
import datetime
import html
import json
from pathlib import Path
import re
import time
from urllib import request, robotparser

BASE = "https://nanoreview.net"
BOT = "HardwareBenchmarksWeekly"
UA = BOT + "/1.0 (+https://github.com/810443353/hardware-benchmarks)"
HEADERS = {
    "desktop-chips": "# CPU Rating Cinebench 2026 Single-Core Cinebench 2026 Multi-Core Cores * TDP Cache L3",
    "desktop-graphics": "# GPU Rating Gaming Render TFLOPS (FP32) Geekbench OpenCL 3DMark Time Spy",
    "laptop-chips": "# CPU Rating Perf. iGPU Energy Cinebench 2024 Single-Core Cinebench 2024 Multi-Core Cores * TDP Cache L3",
    "laptop-graphics": "# GPU Rating Gaming Render Energy TFLOPS (FP32) * Geekbench OpenCL 3DMark Time Spy",
}
BRANDS = dict(intel="Intel", amd="AMD", nvidia="NVIDIA", geforce="NVIDIA",
              radeon="AMD", qualcomm="Qualcomm", adreno="Qualcomm", arc="Intel")
EXCLUDE = re.compile(r"\b(Pro|Ada|Blackwell|Xeon|EPYC|Threadripper|Quadro|Tesla|Instinct|Apple)\b|^RTX A\d|^T\d|^M\d|^[ABHL]\d{2,3}\b", re.I)


def download(path):
    url = BASE + path
    for attempt in range(3):
        try:
            req = request.Request(url, headers={"User-Agent": UA})
            with request.urlopen(req, timeout=30) as res:
                if res.status != 200 or res.url != url:
                    raise ValueError(f"Unexpected response for {path}")
                return res.read(3000000).decode("utf-8")
        except OSError as exc:
            if attempt == 2 or getattr(exc, "code", 500) < 500:
                raise
            time.sleep(10 * (attempt + 1))


def clean(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s)).split())


def parse(kind, source, old):
    parts = re.findall(r"<tr\b[^>]*>(.*?)</tr>", source, re.S)
    if not parts or clean(parts[0]) != HEADERS[kind]:
        raise ValueError(f"{kind}: missing table or changed test version/columns")
    rows, seen = [], set()
    cpu = kind.endswith("chips")
    for tr in parts[1:]:
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S)
        if len(cells) != {"desktop-chips":8, "laptop-chips":11, "desktop-graphics":8, "laptop-graphics":9}[kind]:
            raise ValueError(f"{kind}: wrong column count")
        match = re.search(r'href="(/en/(cpu|gpu)/([a-z0-9-]+))"[^>]*>(.*?)</a>', cells[1], re.S)
        if not match or match[2] != ("cpu" if cpu else "gpu"):
            raise ValueError(f"{kind}: invalid product link")
        href, _, slug, title = match.groups()
        name = clean(title)
        if slug.startswith("apple-") or EXCLUDE.search(name):
            continue
        brand = BRANDS[slug.split("-")[0]]
        if not name or href in seen:
            raise ValueError(f"{kind}: empty model or duplicate {href}")
        seen.add(href)
        score, *values = map(clean, cells[2:])
        if kind == "laptop-chips":
            values = values[3:5] + values[:3] + values[5:]
        if not cpu:
            values = [values[0], values[-1], values[1], values[-2], values[-3]] + values[2:-3]
        row = [name, brand, int(score.split()[0]), *[int(v) if v.isdigit() else v for v in values], href]
        if not 0 <= row[2] <= 100:
            raise ValueError(f"{kind}: invalid rating")
        for idx, value in enumerate(row[:-1]):
            if isinstance(value, str) and not re.fullmatch(r"[a-zA-Z0-9 .()+:/%-]+", value):
                raise ValueError(f"{kind}: unsafe or unexpected text at {href}")
            if idx >= 3 and idx not in ([len(row)-4,len(row)-3,len(row)-2] if cpu else [7]):
                if value != "-" and not isinstance(value, int):
                    raise ValueError(f"{kind}: unexpected score at {href}")
        rows.append(row)
    if len(seen.intersection(r[-1] for r in old)) < .85 * len(old) or len(rows) < 50:
        raise ValueError(f"{kind}: too many missing models")
    for idx in range(3, len(old[0])-1):
        if sum(r[idx] != "-" for r in rows) < .85 * sum(r[idx] != "-" for r in old):
            raise ValueError(f"{kind}: too many missing values in column {idx}")
    print(kind, len(rows), "models", "changed" if old != rows else "unchanged", flush=True)
    return rows


def refresh(fetch=download):
    page = Path("37a9b1cfd1.html")
    before, data = page.read_text().split("const sets=", 1)
    raw, after = data.split(";\n", 1)
    old = json.loads(raw)
    rules = robotparser.RobotFileParser()
    robots = fetch("/robots.txt")
    if "user-agent:" not in robots.lower():
        raise ValueError("Could not read robots.txt")
    rules.parse(robots.splitlines())
    result = []
    for i, kind in enumerate(HEADERS):
        path = "/en/" + ("gpu" if i % 2 else "cpu") + "-list/" + kind + "-rating"
        if not rules.can_fetch(BOT, BASE + path):
            raise ValueError(f"Disallowed by robots.txt: {path}")
        if fetch is download:
            time.sleep(max(2, rules.crawl_delay(BOT) or 0))
        result.append(parse(kind, fetch(path), old[i]))
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    write_summary(old, result, now.strftime("%Y-%m-%d %H:%M"))
    if old == result:
        return
    date = now.date()
    after, n = re.subn(r"采集日期 \d{4}-\d\d-\d\d", f"采集日期 {date}", after)
    if n != 1:
        raise ValueError("Expected one snapshot date")
    encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    updated = before + "const sets=" + encoded + ";\n" + after
    page.write_text(updated)


if __name__ == "__main__":
    refresh()
