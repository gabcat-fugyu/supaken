"""【一時的な診断】天界到達の確認。"""
import json, urllib.request
def note(title, lines):
    msg = "%0A".join(str(s).replace("%", "%25").replace("\r", "").replace("\n", " ") for s in lines)
    print(f"::notice title={title}::{msg}")
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 supaken-probe"})))
d = get("https://supaken.com/api/public/challenge")
p = d.get("player") or {}
note("state", [json.dumps({k: v for k, v in p.items() if k not in ("deck",)}, ensure_ascii=False),
               json.dumps({k: d.get(k) for k in ("maxWin", "maxLose", "lastStreak", "counted", "leagues", "arenas", "days", "updatedAt", "startedAt", "rankedOpen")}, ensure_ascii=False)[:2500]])
b = get("https://supaken.com/api/public/challenge/day?d=2026-12-27")
rk = [x for x in b if x.get("ty") == "pathOfLegend"]
note("ranked", [f"ランクマ {len(rk)}戦 / 今日 {len(b)}戦",
   " ".join(f"{x['t'][9:13]}L{x.get('lg')}{x['r']}{x.get('st')}{'+' if (x.get('ch') or 0)>=0 else ''}{x.get('ch')}" for x in rk[-70:])])
