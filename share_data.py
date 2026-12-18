"""Append-only product IDs keep shared comparisons stable across weekly refreshes."""
import json
import re
from pathlib import Path

def build():
    page = Path("37a9b1cfd1.html")
    source = page.read_text()
    data = json.loads(source.split("const sets=", 1)[1].split(";\n", 1)[0])
    date = re.search(r"采集日期 (\d{4}-\d\d-\d\d)", source)[1]
    file = Path("s/data.json")
    records = json.loads(file.read_text()) if file.exists() else []
    registry = {(board, row[-1]): pos for pos, (board, _, row) in enumerate(records)}
    if len(registry) != len(records):
        raise ValueError("Duplicate permanent ID")
    ids = []
    for board, rows in enumerate(data):
        current = []
        for row in rows:
            key = (board, row[-1])
            if key not in registry:
                registry[key] = len(records)
                records.append(None)
            pos = registry[key]
            records[pos] = [board, date, row]
            current.append(pos)
        ids.append(current)
    if len(records) > 36**3:
        raise ValueError("Share ID capacity exceeded")
    encoded = json.dumps(ids, separators=(",", ":"))
    source, count = re.subn(r"^const shareIds=.*$", "const shareIds=" + encoded, source, flags=re.M)
    if count != 1:
        raise ValueError("Missing share IDs")
    page.write_text(source)
    file.write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    build()
