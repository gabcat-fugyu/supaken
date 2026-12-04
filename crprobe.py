"""【一時的な診断】全員のバッジから新しい名前を探す。"""
import json, os, collections
from pathlib import Path
from collect import api_get, load_json
token = os.environ["CR_API_TOKEN"]
def note(title, lines):
    msg = "%0A".join(str(s).replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")
def j(v, n=300): return json.dumps(v, ensure_ascii=False)[:n]
tags = [p.name for p in Path("data").iterdir() if (p / "recent.json").exists()]
cnt, ex = collections.Counter(), {}
for t in tags:
    p = api_get(f"/players/%23{t}", token) or {}
    for b in p.get("badges") or []:
        n = str(b.get("name"))
        if n.startswith("Mastery"): continue
        cnt[n] += 1
        ex.setdefault(n, {k: v for k, v in b.items() if k != "iconUrls"})
odd = [n for n in cnt if any(s in n.lower() for s in ("crown", "duel", "compet", "series", "king", "rank", "league", "2026", "202611", "202612"))]
note("badge names", [f"{len(tags)}人 / 種類{len(cnt)}"] + [", ".join(sorted(cnt))[i:i+900] for i in range(0, len(", ".join(sorted(cnt))), 900)][:4])
note("badge samples", [f"{n} ({cnt[n]}人): {j(ex[n])}" for n in sorted(odd)])
