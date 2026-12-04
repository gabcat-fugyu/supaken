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

# 1) /events の中身
evs = api_get("/events", token) or []
note("events", [j(e, 350) for e in (evs if isinstance(evs, list) else [evs])][:40])
cands = [e.get("eventTag") for e in evs if isinstance(e, dict)] + list(events)
lines = []
for ev in cands:
    t = str(ev).lstrip("#")
    for sub in ("", "/leaderboard", "/players", "/rankings", "/members"):
        d = api_get(f"/events/%23{t}{sub}?limit=2", token)
        if d is not None:
            lines.append(f"/events/#{t}{sub}: {j(d, 400)}")
note("event subpaths", lines or ["どれもなし"])
# 2) 参加者のプレイヤー情報で、見慣れない項目を全部出す
lines = []
for tag in players[:2]:
    p = api_get(f"/players/%23{tag}", token) or {}
    lines.append(f"[{tag}] keys: " + ", ".join(sorted(p.keys())))
    for k in ("leagueStatistics", "progress"):
        if k in p: lines.append(f"{k} = {j(p[k], 600)}")
    bn = [b.get("name") for b in p.get("badges") or []]
    lines.append("badges(後ろ30): " + ", ".join(map(str, bn[-30:])))
    an = [a.get("name") for a in p.get("achievements") or []]
    
    for b in p.get("badges") or []:
        if any(s in str(b.get("name","")).lower() for s in ("crown", "duel", "compet", "series", "king")):
            lines.append("badge " + j(b, 300))
note("participants", lines)

