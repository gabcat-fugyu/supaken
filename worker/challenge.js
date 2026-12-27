// 企画用の「0から天界チャレンジ」ページのデータ。
//
// 決めたアカウント(wrangler.toml の CHALLENGE_TAGS)だけ、1分ごと(cron)にクラロワAPIから
// プロフィールと対戦ログを取ってきて R2 に貯める。対戦ログは直近30試合しか返らないので、
// 1〜2分に1試合のペースでも取りこぼさないように短い間隔で取る。
//
// R2 の置き場(members/challenge/<タグ>/)
//   state.json        … 画面に出すもの全部(今の戦績・連勝・推移・直近の試合・カードの辞書)
//   b-YYYY-MM-DD.json … その日(日本時間)の全試合。古い順
//
// 画面からは /api/public/challenge?tag=... (state.json) と
// /api/public/challenge/day?tag=...&d=YYYY-MM-DD (その日の全試合) を読む。誰でも見られる。

const CR_API = "https://proxy.royaleapi.dev/v1";
const UA = "supaken-challenge/1.0 (+https://supaken.com)";
const TAG_CHARS = /^[0289PYLQGRJCUV]{3,12}$/;
// 連勝・勝率に数える試合(トロフィー戦とランクマ)。イベントやフレンド戦は数えない
const COUNTED = new Set(["PvP", "pathOfLegend"]);
const RECENT_MAX = 60;      // state.json に入れる直近の試合
const SNAP_MAX = 3000;      // 推移グラフの点の上限(超えたら古い方を間引く)
// ランクマが解放されるトロフィー(シーズン90から)。これより前はプロフィールのリーグが「1」でも、まだ解放されていない
const RANKED_UNLOCK = 13500;

const prefix = (tag) => `members/challenge/${tag}/`;
const cleanTag = (t) => String(t || "").toUpperCase().replace(/[^0-9A-Z]/g, "").replace(/O/g, "0");
export const challengeTags = (env) =>
  String(env.CHALLENGE_TAGS || "").split(",").map(cleanTag).filter((t) => TAG_CHARS.test(t));

async function crGet(env, path) {
  const res = await fetch(`${CR_API}${path}`, {
    headers: { Authorization: `Bearer ${env.CR_API_TOKEN}`, Accept: "application/json", "User-Agent": UA },
  });
  if (!res.ok) throw new Error(`API ${res.status} ${path}`);
  return res.json();
}
async function readJson(env, key, fallback) {
  const obj = await env.DATA.get(key);
  if (!obj) return fallback;
  try { return await obj.json(); } catch { return fallback; }
}
const putJson = (env, key, value) => env.DATA.put(key, JSON.stringify(value), {
  httpMetadata: { contentType: "application/json; charset=utf-8" },
});

// "20261226T042006.271Z" → Date
function parseTime(raw) {
  const m = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})/.exec(raw || "");
  return m ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6])) : null;
}
// 日本時間の日付 "YYYY-MM-DD"
const jstDay = (d) => new Date(d.getTime() + 9 * 3600e3).toISOString().slice(0, 10);

// カードは id だけ持ち、名前と画像は辞書(state.cards)にまとめる
function remember(cards, c) {
  if (!c || typeof c.id !== "number" || cards[c.id]) return;
  const u = c.iconUrls || {};
  cards[c.id] = [c.name || "", u.medium || "", u.evolutionMedium || "", u.heroMedium || "", c.elixirCost ?? null];
}
const deckIds = (list, cards) => (list || []).map((c, i) => {
  remember(cards, c);
  return i < 3 && c.evolutionLevel ? `${c.id}:${c.evolutionLevel}` : `${c.id}`;
});

function slimBattle(b, tag, cards) {
  const me = (b.team || []).find((p) => cleanTag(p.tag) === tag) || (b.team || [])[0] || {};
  const op = (b.opponent || [])[0] || {};
  const mc = me.crowns ?? 0, oc = op.crowns ?? 0;
  const tower = (me.supportCards || [])[0], otower = (op.supportCards || [])[0];
  remember(cards, tower); remember(cards, otower);
  return {
    t: b.battleTime, ty: b.type, md: b.gameMode ? b.gameMode.name : null, lg: b.leagueNumber ?? null,
    ar: b.arena ? b.arena.name : null,
    r: mc > oc ? "w" : mc < oc ? "l" : "d", mc, oc,
    st: me.startingTrophies ?? null, ch: me.trophyChange ?? null,
    on: op.name || "", ocl: op.clan ? op.clan.name : null, ost: op.startingTrophies ?? null,
    d: deckIds(me.cards, cards), od: deckIds(op.cards, cards),
    tw: tower ? tower.id : null, otw: otower ? otower.id : null,
  };
}

// 連勝・連敗の数え方。勝ち → 連勝+1、負け → 連敗+1、引き分け → 途切れる(0)
const nextStreak = (s, r) => r === "w" ? (s > 0 ? s + 1 : 1) : r === "l" ? (s < 0 ? s - 1 : -1) : 0;

function snapOf(now, p) {
  const pol = p.currentPathOfLegendSeasonResult || {};
  return [now, p.trophies ?? null, p.wins ?? null, p.losses ?? null, p.currentWinLoseStreak ?? null,
    pol.leagueNumber ?? null, pol.trophies ?? null];
}

async function collectOne(env, tag) {
  const [p, log] = await Promise.all([crGet(env, `/players/%23${tag}`), crGet(env, `/players/%23${tag}/battlelog`)]);
  const now = new Date().toISOString();
  const state = await readJson(env, prefix(tag) + "state.json", null) || {
    tag, startedAt: null, maxWin: 0, maxLose: 0, counted: { w: 0, l: 0, d: 0, three: 0 },
    lastKey: null, lastStreak: null, days: [], arenas: [], leagues: [], snaps: [], recent: [], cards: {},
  };
  const cards = state.cards;
  const profileStreak = typeof p.currentWinLoseStreak === "number" ? p.currentWinLoseStreak : null;

  // 新しく増えた試合だけ(古い順に)
  const fresh = (Array.isArray(log) ? log : [])
    .filter((b) => b.battleTime && (!state.lastKey || b.battleTime > state.lastKey))
    .sort((a, b) => (a.battleTime < b.battleTime ? -1 : 1))
    .map((b) => slimBattle(b, tag, cards));

  // 最初の1回だけ: プロフィールの「今の連勝」から、ログの一番古い試合より前の連勝数を逆算する
  let s = state.lastStreak;
  if (s == null) {
    s = 0;
    const counted = fresh.filter((b) => COUNTED.has(b.ty)).reverse();   // 新しい順
    if (profileStreak && counted.length) {
      const want = profileStreak > 0 ? "w" : "l";
      let run = 0;
      while (run < counted.length && counted[run].r === want) run++;
      if (run === counted.length) s = profileStreak > 0 ? profileStreak - run : profileStreak + run;
    }
  }

  const byDay = new Map();
  for (const b of fresh) {
    if (COUNTED.has(b.ty)) {
      s = nextStreak(s, b.r);
      b.s = s;
      state.counted[b.r] = (state.counted[b.r] || 0) + 1;
      if (b.r === "w" && b.mc === 3) state.counted.three = (state.counted.three || 0) + 1;
      state.maxWin = Math.max(state.maxWin, s);
      state.maxLose = Math.max(state.maxLose, -s);
    }
    const when = parseTime(b.t);
    if (!state.startedAt && when) state.startedAt = when.toISOString();
    // アリーナ・リーグに初めて着いた時
    if (b.ty === "PvP" && b.ar && !state.arenas.some((a) => a.name === b.ar)) {
      state.arenas.push({ name: b.ar, at: when ? when.toISOString() : now, trophies: b.st });
    }
    if (b.ty === "pathOfLegend" && b.lg && !state.leagues.some((l) => l.n === b.lg)) {
      state.leagues.push({ n: b.lg, at: when ? when.toISOString() : now, byBattle: true });
    }
    if (when) {
      const day = jstDay(when);
      if (!byDay.has(day)) byDay.set(day, []);
      byDay.get(day).push(b);
    }
  }
  if (fresh.length) {
    state.lastKey = fresh[fresh.length - 1].t;
    state.lastStreak = s;
  }
  // プロフィールの連勝は公式の値。こちらの数え方とずれていても、最高記録には入れておく
  if (profileStreak != null) {
    state.maxWin = Math.max(state.maxWin, profileStreak);
    state.maxLose = Math.max(state.maxLose, -profileStreak);
  }
  // ランクマが解放されているか。プロフィールのリーグは解放前でも「1」が入っているので、
  // トロフィーが解放ラインに届いたか、ランクマを1戦でもしたときだけ本物として扱う
  const pol = p.currentPathOfLegendSeasonResult;
  state.rankedOpen = !!state.rankedOpen || (p.bestTrophies || 0) >= RANKED_UNLOCK || state.leagues.some((l) => l.byBattle);
  if (!state.rankedOpen) {
    state.leagues = state.leagues.filter((l) => l.byBattle);   // 前に入れてしまった「マスターI 到達」を消す
  } else if (pol && pol.leagueNumber && !state.leagues.some((l) => l.n === pol.leagueNumber)) {
    state.leagues.push({ n: pol.leagueNumber, at: now });
  }

  // その日の全試合ファイルに足す
  for (const [day, list] of byDay) {
    const key = prefix(tag) + `b-${day}.json`;
    const old = await readJson(env, key, []);
    await putJson(env, key, old.concat(list));
    if (!state.days.includes(day)) state.days.push(day);
  }
  state.days.sort();

  state.recent = state.recent.concat(fresh).slice(-RECENT_MAX);

  // 推移グラフ用。何か変わったときだけ点を足す
  const snap = snapOf(now, p);
  const last = state.snaps[state.snaps.length - 1];
  if (!last || snap.slice(1).some((v, i) => v !== last[i + 1])) state.snaps.push(snap);
  if (state.snaps.length > SNAP_MAX) {
    const half = Math.floor(state.snaps.length / 2);
    state.snaps = state.snaps.slice(0, half).filter((_, i) => i % 2 === 0).concat(state.snaps.slice(half));
  }

  state.name = p.name;
  state.updatedAt = now;
  state.player = {
    trophies: p.trophies, bestTrophies: p.bestTrophies, arena: p.arena ? p.arena.name : null,
    wins: p.wins, losses: p.losses, battleCount: p.battleCount, threeCrownWins: p.threeCrownWins,
    // いまの連勝はこちらで数えたもの(トロフィー戦+ランクマ)。プロフィールの連勝はトロフィー戦だけで、
    // ランクマに移ると止まったままになるので、ladderStreak として別に持つ
    streak: state.lastStreak ?? profileStreak, ladderStreak: profileStreak,
    kingTowerLevel: p.kingTowerLevel, expLevel: p.expLevel,
    clan: p.clan ? p.clan.name : null,
    pol: pol && state.rankedOpen ? { leagueNumber: pol.leagueNumber, trophies: pol.trophies, rank: pol.rank ?? null } : null,
    deck: deckIds(p.currentDeck, cards), tower: (p.currentDeckSupportCards || [])[0]?.id ?? null,
  };
  remember(cards, (p.currentDeckSupportCards || [])[0]);
  await putJson(env, prefix(tag) + "state.json", state);
  return fresh.length;
}

// cron から呼ぶ
export async function runChallenge(env) {
  if (env.CHALLENGE_DONE === "1") return;   // 企画は終わった。もう取らない
  for (const tag of challengeTags(env)) {
    try {
      const n = await collectOne(env, tag);
      console.log(`challenge ${tag}: +${n}`);
    } catch (e) {
      console.log(`challenge ${tag}: ${e && e.message || e}`);
    }
  }
}

const jsonRes = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
});

// /api/public/challenge(/day)
// 1分ごとの cron が動いていないとき(設定前など)の保険。見られたときにデータが古ければ取り直す
const REFRESH_AFTER_MS = 150e3;
let refreshing = 0;

export async function handleChallenge(url, env, ctx) {
  const p = url.pathname;
  if (p !== "/api/public/challenge" && p !== "/api/public/challenge/day") return null;
  const tags = challengeTags(env);
  const tag = cleanTag(url.searchParams.get("tag")) || tags[0];
  if (!tag || !tags.includes(tag)) return jsonRes({ error: "このアカウントは対象ではありません" }, 404);
  if (p === "/api/public/challenge") {
    const obj = await env.DATA.get(prefix(tag) + "state.json");
    const age = obj ? Date.now() - new Date(obj.customMetadata?.updatedAt || obj.uploaded).getTime() : Infinity;
    if (env.CHALLENGE_DONE !== "1" && age > REFRESH_AFTER_MS && Date.now() - refreshing > 60e3 && env.CR_API_TOKEN) {
      refreshing = Date.now();
      const job = collectOne(env, tag).catch((e) => console.log(`challenge ${tag}: ${e && e.message || e}`));
      if (!obj) { await job; return handleChallenge(url, env, ctx); }
      if (ctx) ctx.waitUntil(job);
    }
    if (!obj) return jsonRes({ error: "まだデータがありません。少し待ってから開き直してください", tags }, 404);
    return new Response(obj.body, { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  }
  const d = String(url.searchParams.get("d") || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return jsonRes({ error: "日付が正しくありません" }, 400);
  const obj = await env.DATA.get(prefix(tag) + `b-${d}.json`);
  if (!obj) return jsonRes([]);
  // 終わった日の分は変わらないので、ブラウザに取っておいてもらう
  const today = jstDay(new Date());
  return new Response(obj.body, { headers: {
    "content-type": "application/json; charset=utf-8",
    "cache-control": d < today ? "public, max-age=86400" : "no-store",
  } });
}
