"""Offline dashboard. All imported strings pass through HTML escaping."""
from html import escape as esc
from pathlib import Path

from .models import STAGES

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#edf1f3;color:#14293b;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:780px;margin:auto;padding:22px 16px 54px;overflow-wrap:anywhere}
header,.card,.audit{border-radius:18px;background:white;border:1px solid #dae2e6;margin-bottom:10px}
header{background:#102c41;color:white;padding:23px;border:0;position:relative;overflow:hidden}
header:before{content:"";position:absolute;right:-58px;top:-62px;width:198px;height:198px;transform:rotate(22deg);
border:8px solid #bdf27b;border-radius:50%;opacity:.14;
background:repeating-linear-gradient(90deg,#bdf27b 0 1px,transparent 1px 15px),repeating-linear-gradient(#bdf27b 0 1px,transparent 1px 15px)}
header>*{position:relative}
h1,h2,p{margin:0}h1{font-size:clamp(28px,6vw,42px);letter-spacing:-.045em;line-height:1.12;margin:10px 0 5px}
h2{font-size:19px;letter-spacing:-.03em;margin:23px 0 3px}
small,.tag{font-size:11px;letter-spacing:.09em;font-weight:750;text-transform:uppercase}
header small{color:#c3fb86}
.meta{font-size:13px;color:#506576}header .meta{color:#c1d2dc;margin-top:6px}
.metrics,.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-top:15px}
.metrics div{background:#203f54;color:#dcebfc;padding:9px 1px;border-radius:10px;font-size:12px}
.metrics b,.stats b{display:block;font-size:23px;line-height:1.2;color:#c3fb86}
summary{cursor:pointer;list-style:none;min-height:44px;padding:12px 0;font-weight:650}
summary::-webkit-details-marker{display:none}
summary:after{content:"+";float:right;color:#147566;font-weight:600}
details[open]>summary:after{content:"−"}
summary:focus-visible{outline:3px solid #3889df;outline-offset:-3px}
.card{scroll-margin-top:8px}.card>summary{position:relative;padding:16px 42px 16px 17px}
.card>summary:after{position:absolute;right:16px;top:15px;font-size:21px}
.card[open]{border-color:#459587}
.card[open]>summary{background:#f1fbf7;border-radius:18px 18px 0 0}
.title{font-size:19px;font-weight:760;letter-spacing:-.025em}
.seed{color:#106c60;font-size:15px;margin-right:9px}
.names{font-size:14px;font-weight:450;display:block;margin-top:2px}
.chip{display:inline-block;background:#e1f4ed;color:#086454;padding:4px 8px;border-radius:6px;margin:9px 6px 0 0;font-size:12px}
.neutral{background:#eef2f6;color:#465a69}.warn{background:#fff0d7;color:#864e09}
.body,.audit{padding:0 17px 9px}.section{padding:15px 0}
.body>details,.section,.game{border-top:1px solid #dfe7eb}
.tag{color:#096d60;display:block;margin-bottom:6px}
.stats{margin:10px 0}.stats div{padding:8px 2px;background:#eff4f6;font-size:12px;border-radius:9px}
.stats b{color:#163b51;font-size:19px}
.game{padding:9px 0;font-size:14px}.game:first-of-type{border:0}
.score{display:inline-block;white-space:nowrap;color:#09695a;font-weight:780;margin-right:7px}
.loss{color:#ac4132}.event{padding:0 9px;border-left:3px solid #dfe7eb;margin-bottom:7px}
.event summary{font-size:14px}.event .meta{display:block;font-weight:450}
.audit p{margin:6px 0}footer{color:#526777;text-align:center;font-size:12px;margin-top:16px}
@media(max-width:480px){main{padding:10px 9px 36px}header{padding:17px}header p{font-size:14px}.chip{font-size:11px}.card>summary{padding-left:13px;padding-right:32px}.body{padding:0 13px 6px}.metrics div{font-size:11px}.meta{font-size:12px}}
"""

KINDS = {'exact':'Exact rematch', 'partial':'Partial rematch',
         'teammates_opposed':'Your teammates opposed each other'}


def _names(players):
    return esc(' / '.join(players))


def _game(g, sources):
    style = 'score loss' if g['pf'] < g['pa'] else 'score'
    refs = ', '.join(f'{esc(Path(sources[str(i)][0]).name)}:{sources[str(i)][1]}' for i in g['rows'])
    return (f'<div class="game"><span class="{style}">{g["pf"]}–{g["pa"]}</span>'
            f'{_names(g["left"])} vs {_names(g["right"])}'
            f'<div class="meta">{esc(g["date"])} · {esc(g["event"])} · {esc(g["division"])}'
            f' · {esc(g["round"] or "Round unknown")} · <abbr title="{refs}">{esc(g["id"])}</abbr></div></div>')


def _wl(record):
    return f'{record["wins"]}–{record["losses"]}' if record['games'] else '—'


def _latest(history):
    e = history['events'][0]
    pool = e['stages']['pool']
    line = (f'Pool {_wl(pool)} · {pool["average_margin"]:+.2f} pts/game'
            if pool['games'] else 'No labeled pool games')
    return (f'<div class="game"><b>{_names(e["players"])}</b><br>{line}'
            f'<div class="meta">{esc(e["date"])} · {esc(e["event"])} · {esc(e["division"])}</div></div>')


def _events(history, sources):
    parts = []
    for e in history['events']:
        line = ' · '.join(f'{s.title()} {_wl(e["stages"][s])}' for s in STAGES)
        parts.append(f'<details class="event"><summary>{esc(e["date"])} · {esc(e["event"])}'
                     f'<span class="meta">{esc(e["division"])} · {_names(e["players"])}</span>'
                     f'<span class="meta">{line}</span></summary>')
        parts.extend(_game(g, sources) for g in e['games'])
        parts.append('</details>')
    return ''.join(parts)


def _card(c, sources):
    pair = c['pair']
    seed = f'#{c["seed"]}' if c["seed"] is not None else '—'
    players = ' &amp; '.join(esc(p['name']) for p in c['players'])
    chips = []
    for kind, label in KINDS.items():
        matches = [m for m in c['meetings'] if m['kind']==kind]
        if matches:
            scores = ' · '.join(f'{m["pf"]}–{m["pa"]}' for m in matches)
            chips.append(f'<span class="chip">{label} · {scores}</span>')
    if not chips:
        chips.append('<span class="chip neutral">No meeting found</span>')
    if pair['total']:
        chips.append(f'<span class="chip neutral">{pair["total"]} together · {pair["last_played"]}</span>')
    else:
        chips.append('<span class="chip neutral">Pair history unknown</span>')
    for p in c['players']:
        if not p['covered']:
            chips.append(f'<span class="chip warn">{esc(p["name"])} · unresolved profile</span>')
    parts = [f'<details class="card" name="opponents"><summary><span class="seed">{seed}</span>'
             f'<span class="title">{esc(c["name"])}</span><span class="names">{players}</span>'
             f'{"".join(chips)}</summary><div class="body">']
    if c['meetings']:
        parts.append('<section class="section"><span class="tag">Previous meetings · scores in listed order</span>')
        for m in c['meetings']:
            parts.append(f'<b>{KINDS[m["kind"]]}</b>' + _game(m, sources))
        parts.append('</section>')
    recent = [pair] if pair['total'] else [p['other'] for p in c['players'] if p['other']['total']]
    if recent:
        label = 'Last together' if pair['total'] else 'Latest events · other partners'
        parts.append(f'<section class="section"><span class="tag">{label}</span>')
        parts.extend(_latest(h) for h in recent)
        parts.append('</section>')
    if pair['total']:
        parts.append(f'<section class="section"><span class="tag">Together · {pair["event_count"]} events</span>'
                     '<div class="stats">')
        for stage, r in pair['stages'].items():
            parts.append(f'<div>{stage.title()}<b>{_wl(r)}</b>{r["games"]} games</div>')
        parts.append('</div><p class="meta">All levels · Game wins–losses · Dash means no labeled sample.</p></section>')
        parts.append('<details><summary>Pair results by event</summary>'+_events(pair, sources)+'</details>')
    if c['common']:
        parts.append('<details><summary>Same opponents at the same event</summary>')
        for link in c['common']:
            parts.extend(_game(g, sources) for g in [*link['ours'], link['theirs']])
        parts.append('</details>')
    for p in c['players']:
        h = p['other']
        if h['total']:
            parts.append(f'<details><summary>{esc(p["name"])} · {h["total"]} with other partners</summary>'
                         + _events(h, sources) + '</details>')
    if not pair['total'] and not any(p['other']['total'] for p in c['players']):
        parts.append('<p>No eligible results available.</p>')
    return ''.join(parts) + '<a href="#guide" style="display:block;color:#09695a;padding:12px 0">↑ Opponent guide</a></div></details>'


def render_dashboard(data, title):
    team, cards, audit = data['team'], data['opponents'], data['diagnostics']
    counts = data['meeting_counts']
    status = f'{team["pool_status"].title()} pool {team["pool"]}'
    page = [f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(status)}</title><style>{CSS}</style></head><body><main>
<header><small>Roundnet Scout &nbsp; / &nbsp; {esc(status)}</small><h1>{esc(title)}</h1>
<p>{esc(team["team_name"])} · {_names(data["players"])}</p>
<p class="meta">{esc(team["division"])} · Roster {team["snapshot_date"]}</p>
<div class="metrics"><div><b>{len(cards)}</b>Opponents</div>
<div><b>{counts.get("exact",0)}</b>Exact games</div>
<div><b>{counts.get("partial",0)}</b>Partial rematches</div></div></header>
<h2 id="guide">Opponent guide</h2><p class="meta" style="margin-bottom:12px">Your score first in rematches. Tap a team for evidence.</p>''']
    page.extend(_card(c, audit['sources']) for c in cards)
    if not cards:
        page.append('<p>No other teams in this pool.</p>')
    reasons = ' · '.join(f'{n} {esc(reason.replace("_"," "))}' for reason,n in sorted(audit['counts'].items()))
    page.append(f'''<details class="audit"><summary>Sources &amp; checks</summary>
<p>USAR Open Player Pages · Observed {data["observed_on"]} · Before {data["before"]}.</p>
<p>{audit["rows"]} rows → {audit["games"]} provisional games. {reasons}</p>
<p>{audit["unknown_rounds"]} games without a known stage stay out of stage records.</p>
<p>Missing profiles — {esc(", ".join(audit["missing"]) or "none")}.</p>
<p>Local name matches and inferred game IDs. Missing history is unknown. Historical divisions are shown as recorded.</p>
</details><footer>Private scouting copy · {esc(status)} · USAR observed {data["observed_on"]}</footer>
</main>
<script type="module">
for (const card of document.querySelectorAll(".card")) {{
    card.addEventListener("toggle", () => {{
        if (card.open) card.scrollIntoView({{block: "start"}});
    }});
}}
</script></body></html>''')
    return ''.join(page)
