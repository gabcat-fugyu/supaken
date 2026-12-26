"""【一時的な診断】企画アカウントの中身を見る。"""
import json, os, collections
from collect import api_get
token = os.environ["CR_API_TOKEN"]
def note(title, lines):
    msg = "%0A".join(str(s).replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")
def j(v, n=500): return json.dumps(v, ensure_ascii=False)[:n]
tag = "20VY92CUU8"
p = api_get(f"/players/%23{tag}", token) or {}
keep = {k: v for k, v in p.items() if k not in ("cards", "badges", "achievements", "currentDeck", "currentDeckSupportCards", "supportCards", "currentFavouriteCard")}
note("profile", [j(keep, 2500)])
note("badges", [", ".join(f"{b.get('name')}:{b.get('progress')}" for b in p.get("badges") or [])[:1500]])
bl = api_get(f"/players/%23{tag}/battlelog", token) or []
note("types", [j(collections.Counter(b.get("type") for b in bl)), f"件数 {len(bl)}"])
lines = []
for b in bl[:25]:
    t = (b.get("team") or [{}])[0]; o = (b.get("opponent") or [{}])[0]
    lines.append(f"{b.get('battleTime')} {b.get('type')} {(b.get('gameMode') or {}).get('name')} L{b.get('leagueNumber')} {t.get('crowns')}-{o.get('crowns')} st={t.get('startingTrophies')} ch={t.get('trophyChange')} ost={o.get('startingTrophies')} arena={(b.get('arena') or {}).get('name')}")
note("battles", lines)
if bl:
    b = bl[0]
    note("raw0", ["top " + j({k: v for k, v in b.items() if k not in ('team', 'opponent')}),
                  "me " + j({k: v for k, v in (b.get('team') or [{}])[0].items() if k not in ('cards', 'supportCards', 'rounds')})])
