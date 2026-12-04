"""【一時的な診断】クラウンシリーズの順位の在りか。"""
import json, os
from pathlib import Path
from collect import api_get, unpack_recent, load_json
token = os.environ["CR_API_TOKEN"]
def note(title, lines):
    msg = "%0A".join(str(s).replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")
def j(v, n=400): return json.dumps(v, ensure_ascii=False)[:n]

events, players = {}, []
for f in sorted(Path("data").glob("*/recent.json")):
    for b in unpack_recent(load_json(f, [])):
        if b.get("type") == "competitiveDuel":
            events[b.get("eventTag")] = events.get(b.get("eventTag"), 0) + 1
            if f.parent.name not in players: players.append(f.parent.name)

# 1) eventTag をトーナメントとして引く
lines = []
for ev in events:
    t = str(ev).lstrip("#")
    for path in (f"/tournaments/%23{t}", f"/events/%23{t}", f"/leaderboards/%23{t}"):
        d = api_get(path, token)
        if d is None: lines.append(f"{path}: なし"); continue
        mem = d.get("membersList") or d.get("items") or []
        lines.append(f"{path}: keys={sorted(d.keys())} 人数={len(mem)} meta={j({k:v for k,v in d.items() if k not in ('membersList','items')},300)}")
        lines += ["  " + j(m, 200) for m in mem[:3]]
note("event lookups", lines)

# 2) 参加者のプレイヤー情報で、見慣れない項目を全部出す
lines = []
for tag in players[:2]:
    p = api_get(f"/players/%23{tag}", token) or {}
    lines.append(f"[{tag}] keys: " + ", ".join(sorted(p.keys())))
    for k in ("leagueStatistics", "progress"):
        if k in p: lines.append(f"{k} = {j(p[k], 600)}")
    bn = [b.get("name") for b in p.get("badges") or []]
    lines.append("badges: " + ", ".join(map(str, bn)))
    an = [a.get("name") for a in p.get("achievements") or []]
    lines.append("achievements: " + ", ".join(map(str, an)))
    for b in p.get("badges") or []:
        if any(s in str(b.get("name","")).lower() for s in ("crown", "duel", "compet", "series", "king")):
            lines.append("badge " + j(b, 300))
note("participants", lines)

# 3) 推測のエンドポイント
lines = []
for path in ("/locations/global/crownseries/players?limit=2", "/locations/global/competitive/players?limit=2",
             "/locations/57000122/crownseries/players?limit=2", "/crownseries", "/competitive/leaderboard",
             "/locations/global/duels/players?limit=2", "/globaltournaments", "/events"):
    d = api_get(path, token)
    lines.append(f"{path}: {'なし' if d is None else j(d, 300)}")
note("guess endpoints", lines)
