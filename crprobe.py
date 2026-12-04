"""【一時的な診断】クラウンシリーズの順位がAPIで取れるか調べる。手動実行のみ。"""
import json, os, sys
from collect import api_get

token = os.environ["CR_API_TOKEN"]
tags = [t.strip().lstrip("#").upper() for t in sys.argv[1:] if t.strip()]
out = []
def note(title, lines):
    msg = "%0A".join(s.replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")

# 1) リーダーボード一覧
boards = (api_get("/leaderboards", token) or {}).get("items") or []
pass  # note("leaderboards", [f"{b.get('id')} | {b.get('name')}" for b in boards] or ["(なし)"])
hits = [b for b in boards if any(k in str(b.get("name", "")).lower() for k in ("crown", "duel", "king", "series", "grand"))]
unnamed = sorted([b for b in boards if not b.get("name")], key=lambda b: -int(b.get("id") or 0))
blines = []
for b in (hits + unnamed)[:12]:
    d = api_get(f"/leaderboards/{b.get('id')}?limit=2", token) or {}
    blines.append(f"{b.get('id')}: 件数{len(d.get('items') or [])} " + " / ".join(json.dumps(e, ensure_ascii=False)[:200] for e in (d.get("items") or [])[:2]))
note("boards", blines)

# 2) プレイヤー情報とバトルログ
jp = (api_get("/locations/57000122/pathoflegend/players?limit=1", token) or {}).get("items") or []
if jp:
    tags.append(str(jp[0].get("tag", "")).lstrip("#"))
for tag in tags[:3]:
    p = api_get(f"/players/%23{tag}", token) or {}
    lines = ["keys: " + ", ".join(sorted(p.keys()))]
    prog = p.get("progress") or {}
    lines += [f"progress {k} = {json.dumps(v, ensure_ascii=False)[:250]}" for k, v in prog.items()]
    for k, v in p.items():
        if any(s in k.lower() for s in ("crown", "duel", "compet", "series", "seasonresult")):
            lines.append(f"{k} = {json.dumps(v, ensure_ascii=False)[:250]}")
    bl = api_get(f"/players/%23{tag}/battlelog", token) or []
    types = {}
    for b in bl:
        types[b.get("type")] = types.get(b.get("type"), 0) + 1
    lines.append("battle types: " + json.dumps(types, ensure_ascii=False))
    duel = [b for b in bl if "duel" in str(b.get("type", "")).lower() or "compet" in str(b.get("type", "")).lower()]
    for b in duel[:2]:
        top = {k: v for k, v in b.items() if k not in ("team", "opponent")}
        me = {k: v for k, v in (b.get("team") or [{}])[0].items() if k not in ("cards", "rounds", "supportCards")}
        lines.append("duel top: " + json.dumps(top, ensure_ascii=False)[:400])
        lines.append("duel me: " + json.dumps(me, ensure_ascii=False)[:400])
    note(f"player {tag}", lines)

# 3) R2に保存済みの対戦から competitiveDuel の中身を見る
from pathlib import Path
from collect import unpack_recent, load_json
seen = []
for f in sorted(Path("data").glob("*/recent.json")):
    for b in unpack_recent(load_json(f, [])):
        if "duel" in str(b.get("type", "")).lower() and b.get("type") != "riverRaceDuel":
            seen.append(b)
if seen:
    import collections
    st = collections.Counter()
    gr = []
    for x in seen:
        m = (x.get("team") or [{}])[0]
        st[(x.get("leagueNumber"), x.get("eventTag"), x.get("gameMode", {}).get("name"))] += 1
        if m.get("globalRank") is not None:
            gr.append((m.get("name"), m.get("globalRank"), m.get("startingTrophies"), x.get("battleTime")))
    trend = {}
    for x in sorted(seen, key=lambda x: x.get("battleTime", "")):
        m = (x.get("team") or [{}])[0]
        trend.setdefault(m.get("name"), []).append(f"{x.get('battleTime','')[4:8]}:L{x.get('leagueNumber')}:{m.get('startingTrophies')}:{m.get('crowns')}-{(x.get('opponent') or [{}])[0].get('crowns')}")
    note("duel stats", [f"{k} = {v}" for k, v in st.most_common(12)] + [f"globalRankあり {len(gr)}件 " + json.dumps(gr[:5], ensure_ascii=False)])
    note("duel trend", [f"{n}: " + " ".join(v[-12:]) for n, v in list(trend.items())[:8]])
    b = seen[0]
    top = {k: v for k, v in b.items() if k not in ("team", "opponent")}
    me = {k: (v if k not in ("cards", "supportCards") else f"[{len(v)}]") for k, v in (b.get("team") or [{}])[0].items()}
    rounds = me.pop("rounds", None)
    note("saved duel", [f"件数 {len(seen)}", "top: " + json.dumps(top, ensure_ascii=False)[:500],
                        "me: " + json.dumps(me, ensure_ascii=False)[:500],
                        "rounds: " + json.dumps(rounds, ensure_ascii=False)[:300]])
else:
    note("saved duel", ["保存済みのデュエルなし"])
