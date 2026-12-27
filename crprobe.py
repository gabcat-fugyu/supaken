"""【一時的な診断】企画ページの連勝の確認。"""
import json, os, urllib.request
from collect import api_get
def note(title, lines):
    msg = "%0A".join(str(s).replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")
d = json.load(urllib.request.urlopen(urllib.request.Request("https://supaken.com/api/public/challenge", headers={"User-Agent": "Mozilla/5.0 supaken-probe"})))
p = d.get("player") or {}
note("state", [f"player.streak={p.get('streak')} wins={p.get('wins')} losses={p.get('losses')} trophies={p.get('trophies')} best={p.get('bestTrophies')} pol={p.get('pol')}",
               f"maxWin={d.get('maxWin')} maxLose={d.get('maxLose')} lastStreak={d.get('lastStreak')} counted={d.get('counted')} rankedOpen={d.get('rankedOpen')} updated={d.get('updatedAt')} days={d.get('days')}"])
r = d.get("recent") or []
note("recent", [" ".join(f"{b.get('t','')[9:13]}{'R' if b.get('ty')=='pathOfLegend' else 'T' if b.get('ty')=='PvP' else '?'+str(b.get('ty'))}{b.get('r')}{b.get('s')}" for b in r[-60:])])
token = os.environ["CR_API_TOKEN"]
pr = api_get("/players/%2320VY92CUU8", token) or {}
note("profile", [f"currentWinLoseStreak={pr.get('currentWinLoseStreak')} wins={pr.get('wins')} losses={pr.get('losses')} battleCount={pr.get('battleCount')} trophies={pr.get('trophies')} pol={pr.get('currentPathOfLegendSeasonResult')}"])
bl = api_get("/players/%2320VY92CUU8/battlelog", token) or []
note("log", [" ".join(f"{b.get('battleTime','')[9:13]}{b.get('type')[:4]}{(b['team'][0].get('crowns'),b['opponent'][0].get('crowns'))}" for b in bl[:30])])
