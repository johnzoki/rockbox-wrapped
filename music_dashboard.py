#!/usr/bin/env python3
"""
Music dashboard for a Rockbox "database changelog" export.

Usage:
    python3 music_dashboard.py database_changelog.txt
    python3 music_dashboard.py database_changelog.txt --year 2025 -o stats.html
    python3 music_dashboard.py database_changelog.txt --no-open

It parses the changelog (standard library only), writes ONE self-contained
HTML file and opens it in your browser. No internet connection needed.

Notes on the data:
  * "Time listened" = Rockbox `playtime` (falls back to playcount * length).
  * "Added in <year>" = year of the file's modification time (`mtime`),
    because the changelog has no real "date added" field. If you re-copied
    your library, many songs will share the same year.
  * Albums are ranked by the summed playcount of their songs.
"""
import argparse
import datetime as dt
import json
import re
import sys
import webbrowser
from pathlib import Path

FIELD = re.compile(r'(\w+)="(.*?)" (?=\w+=")')


def num(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def parse(path):
    tracks = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith("artist="):
                continue
            d = dict(FIELD.findall(line.rstrip("\n") + ' x="" '))
            plays, length = num(d.get("playcount")), num(d.get("length"))
            played = num(d.get("playtime")) or plays * length
            mtime = num(d.get("mtime"))
            tracks.append({
                "t": d.get("title", ""),
                "a": d.get("canonicalartist") or d.get("artist", ""),
                "al": d.get("album", ""),
                "aa": d.get("albumartist") or d.get("artist", ""),
                "p": plays,
                "r": num(d.get("rating")),
                "pt": played,
                "y": dt.datetime.fromtimestamp(mtime).year if mtime > 0 else 0,
            })
    return tracks


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Music dashboard</title>
<style>
:root{
  --bg:#f4f5f3; --surface:#ffffff; --line:#dfe3e0; --text:#1c2226; --muted:#68737b;
  --accent:#1d8a7a; --accent-soft:#d7eeea; --new:#b8731c; --new-soft:#f6e6cf;
  color-scheme: light;
}
@media (prefers-color-scheme: dark){
  :root{
    --bg:#0f1317; --surface:#171d23; --line:#262f38; --text:#e6e9ec; --muted:#8c98a3;
    --accent:#6fd0be; --accent-soft:#1d3a38; --new:#f0b46a; --new-soft:#3b2e1b;
    color-scheme: dark;
  }
}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;padding:0 clamp(16px,4vw,48px) 64px;color:var(--text);
  font:15px/1.45 "Avenir Next","Segoe UI",system-ui,-apple-system,sans-serif;
  font-variant-numeric:tabular-nums;max-width:1200px;margin-inline:auto}
header{display:flex;flex-wrap:wrap;gap:16px 32px;align-items:flex-end;justify-content:space-between;
  padding:36px 0 20px}
h1{margin:0;font-size:clamp(26px,4vw,38px);letter-spacing:-.02em;font-weight:700}
.sub{color:var(--muted);margin-top:4px}
.controls{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.tabs{display:flex;gap:4px;padding:4px;background:var(--surface);border:1px solid var(--line);border-radius:12px}
.tabs button{all:unset;cursor:pointer;padding:8px 16px;border-radius:8px;color:var(--muted);font-weight:600}
.tabs button:hover{color:var(--text)}
.tabs button[aria-selected=true]{background:var(--accent);color:#fff}
.tabs button[data-tab=year][aria-selected=true]{background:var(--new);color:#fff}
.tabs button:focus-visible,select:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
select{font:inherit;color:var(--text);background:var(--surface);border:1px solid var(--line);
  border-radius:10px;padding:8px 10px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:8px 0 28px}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.stat b{display:block;font-size:26px;letter-spacing:-.02em}
.stat span{color:var(--muted);font-size:13px}
.grid{display:grid;gap:20px;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr))}
.grid.wide{grid-template-columns:1fr}
section{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:18px 18px 8px}
section.span{grid-column:1/-1}
h2{margin:0 0 12px;font-size:17px}
h2 small{color:var(--muted);font-weight:500;margin-left:6px}
ol{list-style:none;margin:0;padding:0}
li.row{position:relative;display:grid;grid-template-columns:28px 1fr auto;gap:10px;align-items:center;
  padding:9px 8px;border-radius:8px;overflow:hidden}
li.row::before{content:"";position:absolute;inset:0 auto 0 0;width:var(--w);background:var(--bar);opacity:.14}
li.row>*{position:relative}
.rank{color:var(--muted);text-align:right}
.name{min-width:0}
.name div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.name .by{color:var(--muted);font-size:13px}
.val{text-align:right;font-weight:650}
.val small{display:block;color:var(--muted);font-weight:400;font-size:12px}
.year li.row{--bar:var(--new)} .all li.row{--bar:var(--accent)}
.empty{color:var(--muted);padding:12px 8px 18px}
.chart{display:flex;align-items:flex-end;gap:clamp(6px,2vw,22px);height:260px;padding:20px 8px 0}
.col{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;min-width:0}
.col .bar{width:100%;max-width:64px;background:var(--accent);border-radius:8px 8px 0 0;min-height:2px}
.col .n{font-weight:650;margin-bottom:6px}
.col .lbl{margin:8px 0 12px;color:var(--muted)}
.split{display:flex;height:14px;border-radius:7px;overflow:hidden;background:var(--line);margin:6px 0 14px}
.split i{display:block;background:var(--accent)}
.legend{display:flex;justify-content:space-between;gap:12px;color:var(--muted);padding-bottom:14px}
.legend b{color:var(--text);font-size:20px;display:block}
[hidden]{display:none!important}
@media (prefers-reduced-motion:no-preference){.col .bar{transition:height .35s ease}}
</style>
</head>
<body>
<header>
  <div>
    <h1>Music dashboard</h1>
    <div class="sub" id="sub"></div>
  </div>
  <div class="controls">
    <label class="sub" for="year">Added in</label>
    <select id="year"></select>
    <div class="tabs" role="tablist">
      <button role="tab" data-tab="all">All time</button>
      <button role="tab" data-tab="year">Added this year</button>
      <button role="tab" data-tab="ratings">Ratings</button>
    </div>
  </div>
</header>

<main>
  <div class="stats" id="stats"></div>

  <div id="tab-all" class="grid all">
    <section class="span"><h2>Top 20 songs<small>by plays</small></h2><ol id="all-songs"></ol></section>
    <section><h2>Top 10 albums<small>by plays</small></h2><ol id="all-albums"></ol></section>
    <section><h2>Top 10 artists<small>by time listened</small></h2><ol id="all-artists"></ol></section>
  </div>

  <div id="tab-year" class="grid year" hidden>
    <section class="span"><h2>Top 5 songs<small>added in <span class="y"></span>, by plays</small></h2><ol id="y-songs"></ol></section>
    <section><h2>Top 5 albums<small>added in <span class="y"></span>, by plays</small></h2><ol id="y-albums"></ol></section>
    <section><h2>Top 5 artists<small>added in <span class="y"></span>, by time listened</small></h2><ol id="y-artists"></ol></section>
  </div>

  <div id="tab-ratings" class="grid wide" hidden>
    <section>
      <h2>Rating distribution<small>ratings 2 to 10</small></h2>
      <div class="chart" id="chart" role="img" aria-label="Bar chart of songs per rating"></div>
    </section>
    <section>
      <h2>Rated vs. unrated</h2>
      <div class="split" id="split"></div>
      <div class="legend" id="legend"></div>
    </section>
  </div>
</main>

<script id="data" type="application/json">__DATA__</script>
<script>
const T = JSON.parse(document.getElementById('data').textContent);
const DEFAULT_YEAR = __YEAR__;
const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString();
const dur = ms => {
  const m = Math.round(ms / 60000), h = Math.floor(m / 60);
  return h ? `${fmt(h)} h ${String(m % 60).padStart(2, '0')} min` : `${m} min`;
};
const clean = s => String(s).replace(/\s*\((ipod|rip)\)\s*$/i, '');
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function group(tracks, keyFn, labelFn) {
  const m = new Map();
  for (const t of tracks) {
    const k = keyFn(t);
    let g = m.get(k);
    if (!g) m.set(k, g = {...labelFn(t), plays: 0, ms: 0, songs: 0});
    g.plays += t.p; g.ms += t.pt; g.songs++;
  }
  return [...m.values()];
}
const albums  = ts => group(ts, t => t.aa + '\u0000' + clean(t.al), t => ({name: clean(t.al) || '(no album)', by: t.aa}));
const artists = ts => group(ts, t => t.a, t => ({name: t.a || '(unknown)', by: ''}));
const topSongs = (ts, n) => ts.filter(t => t.p > 0)
  .sort((a, b) => b.p - a.p || b.r - a.r || b.pt - a.pt).slice(0, n)
  .map(t => ({name: t.t, by: t.a + (t.al ? ' · ' + clean(t.al) : ''), value: t.p, label: fmt(t.p) + (t.p === 1 ? ' play' : ' plays'),
              extra: t.r ? 'rating ' + t.r : ''}));
const topAlbums = (ts, n) => albums(ts).filter(g => g.plays > 0).sort((a, b) => b.plays - a.plays || b.ms - a.ms).slice(0, n)
  .map(g => ({name: g.name, by: g.by, value: g.plays, label: fmt(g.plays) + ' plays', extra: dur(g.ms)}));
const topArtists = (ts, n) => artists(ts).filter(g => g.ms > 0).sort((a, b) => b.ms - a.ms).slice(0, n)
  .map(g => ({name: g.name, by: fmt(g.songs) + ' songs', value: g.ms, label: dur(g.ms), extra: fmt(g.plays) + ' plays'}));

function list(id, items) {
  const el = $(id);
  if (!items.length) { el.innerHTML = '<li class="empty">Nothing played yet.</li>'; return; }
  const max = items[0].value;
  el.innerHTML = items.map((x, i) => `
    <li class="row" style="--w:${(x.value / max * 100).toFixed(1)}%">
      <span class="rank">${i + 1}</span>
      <span class="name"><div title="${esc(x.name)}">${esc(x.name)}</div>${x.by ? `<div class="by">${esc(x.by)}</div>` : ''}</span>
      <span class="val">${x.label}${x.extra ? `<small>${esc(x.extra)}</small>` : ''}</span>
    </li>`).join('');
}

function render() {
  const year = +$('year').value;
  const added = T.filter(t => t.y === year);
  const all = T.reduce((s, t) => s + t.pt, 0);
  const addedMs = added.reduce((s, t) => s + t.pt, 0);
  const rated = T.filter(t => t.r > 0).length, unrated = T.length - rated;

  $('sub').textContent = `${fmt(T.length)} songs · ${dur(all)} listened in total`;
  document.querySelectorAll('.y').forEach(e => e.textContent = year);

  $('stats').innerHTML = [
    [dur(addedMs), `time listened to songs added in ${year}`],
    [fmt(added.length), `songs added in ${year}`],
    [fmt(rated), 'rated songs'],
    [fmt(unrated), 'unrated songs'],
  ].map(([b, s]) => `<div class="stat"><b>${b}</b><span>${s}</span></div>`).join('');

  list('all-songs', topSongs(T, 20));
  list('all-albums', topAlbums(T, 10));
  list('all-artists', topArtists(T, 10));
  list('y-songs', topSongs(added, 5));
  list('y-albums', topAlbums(added, 5));
  list('y-artists', topArtists(added, 5));

  const counts = Array.from({length: 9}, (_, i) => T.filter(t => t.r === i + 2).length);
  const max = Math.max(1, ...counts);
  $('chart').innerHTML = counts.map((c, i) =>
    `<div class="col"><div class="n">${fmt(c)}</div><div class="bar" style="height:${(c / max * 190).toFixed(0)}px"></div><div class="lbl">${i + 2}</div></div>`).join('');

  $('split').innerHTML = `<i style="width:${(rated / T.length * 100).toFixed(2)}%"></i>`;
  $('legend').innerHTML =
    `<div><b>${fmt(rated)}</b>rated (${(rated / T.length * 100).toFixed(1)}%)</div>` +
    `<div style="text-align:right"><b>${fmt(unrated)}</b>unrated (${(unrated / T.length * 100).toFixed(1)}%)</div>`;
}

function showTab(name) {
  for (const t of ['all', 'year', 'ratings']) $('tab-' + t).hidden = t !== name;
  document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === name));
  history.replaceState(null, '', '#' + name);
}

const years = [...new Set(T.map(t => t.y).filter(Boolean))].sort((a, b) => b - a);
$('year').innerHTML = years.map(y => `<option value="${y}">${y}</option>`).join('');
$('year').value = years.includes(DEFAULT_YEAR) ? DEFAULT_YEAR : years[0];
$('year').onchange = render;
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => showTab(b.dataset.tab));
const fromHash = () => { const h = location.hash.slice(1); return ['all', 'year', 'ratings'].includes(h) ? h : 'all'; };
window.addEventListener('hashchange', () => showTab(fromHash()));
render();
showTab(fromHash());
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Build an HTML music dashboard from a Rockbox database changelog.")
    ap.add_argument("changelog", help="path to database_changelog.txt")
    ap.add_argument("-o", "--output", default="music_dashboard.html", help="output HTML file")
    ap.add_argument("--year", type=int, default=dt.date.today().year, help='year used for "added this year"')
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    args = ap.parse_args()

    if not Path(args.changelog).is_file():
        sys.exit(f"File not found: {args.changelog}")
    tracks = parse(args.changelog)
    if not tracks:
        sys.exit("No songs found. Is this a Rockbox database changelog?")

    data = json.dumps(tracks, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML.replace("__DATA__", data).replace("__YEAR__", str(args.year))
    out = Path(args.output)
    out.write_text(html, encoding="utf-8")
    print(f"{len(tracks)} songs -> {out.resolve()}")
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
