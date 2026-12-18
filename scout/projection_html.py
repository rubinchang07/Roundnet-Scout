"""Self-contained mobile projection with per-player ranking provenance."""
from html import escape as esc


def _team(t, ref):
    labels = []
    for p in t['players']:
        if p['rating'] is None:
            labels.append(f'{esc(p["name"])} · {p["status"]}, no rating · seed input {p["suggestion"]}')
        else:
            candidate, = p['candidates']
            labels.append(f'{esc(p["name"])} · {p["rating"]:.2f} · USAR row {candidate["source_row"]}')
    note = ''
    if ref and any(ref[k] != t[k] for k in ('seed', 'pool', 'display_value')):
        note = f'<em>Reference {ref["pool"]} · #{ref["seed"]} · {ref["display_value"]}</em>'
    if ref and ref.get('note'):
        note += f'<em>{esc(ref["note"])}</em>'
    if t['source_order_tie']:
        note += '<em>Order uncertain · no ratings</em>' if t['coverage']=='none' else '<em>Source order tie</em>'
    mark = '*' if t['coverage'] != 'both' else ''
    players = ' / '.join(esc(p['name']) for p in t['players'])
    return f'''<details><summary><b>#{t["seed"]}</b><span>{esc(t["team_name"])}
<small>{players}</small>{note}</span><strong>{t["display_value"]}{mark}</strong></summary>
<p>{"<br>".join(labels)}<br>Fwango line {t["source_line"]} · Seeding mean {t["seed_value"]}</p></details>'''


def render_projection(data):
    comparison = data.get('comparison', {})
    reference = comparison.get('teams', {})
    total = len(data['teams'])
    parts = [f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Projected pools · {esc(data['name'])}</title>
<style>
*{{box-sizing:border-box}}body{{background:#edf1f3;color:#132f40;font:15px/1.45 system-ui;margin:0}}
main{{margin:auto;max-width:1250px;padding:12px;overflow-wrap:anywhere}}header,section{{background:white;border-radius:16px;padding:16px}}
header{{background:#102c41;color:white}}h1{{font-size:clamp(22px,4vw,32px);line-height:1.12;margin:10px 0}}
h2{{font-size:19px;margin:0 0 8px}}header b,a{{color:#c3fb86}}nav{{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}}
a{{padding:10px;background:#20445b;border-radius:8px;text-decoration:none}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:12px;margin-top:12px;align-items:start}}
details{{border-top:1px solid #dce4e7}}summary{{cursor:pointer;display:grid;grid-template-columns:32px 1fr auto;gap:5px;padding:12px 0;font-weight:690}}
summary::-webkit-details-marker{{display:none}}summary b,strong{{color:#076958}}small,em{{display:block;font-weight:450;color:#506576}}
em{{color:#954309;font-style:normal;font-size:13px}}p{{margin:8px 0;font-size:14px}}details p{{background:#edf7f3;padding:9px;font-size:13px}}
</style><main><header><b>ROUNDNET SCOUT &nbsp; / &nbsp; PROJECTED POOLS</b>
<h1>{esc(data["name"])}</h1>{esc(data["division"])} · {total} teams · Fwango {data["roster_observed_on"]} · USAR {data["rankings_observed_on"]}
<p>Unofficial snake draw. Tap a team for provisional name matches. * Includes a suggested input. A zero suggestion is a seeding placeholder. Tied teams may move.</p>''']
    if comparison:
        m = comparison['matches']
        parts.append(f'<p>Reference matches out of {total} · {m["display_value"]} values · {m["seed"]} seeds · {m["pool"]} pools</p>')
    pools = sorted({t['pool'] for t in data['teams']})
    parts.append('<nav>'+''.join(f'<a href="#{k}">Pool {k}</a>' for k in pools)+'</nav></header><article>')
    for pool in pools:
        parts.append(f'<section id="{pool}"><h2>Pool {pool}</h2>')
        parts.extend(_team(t, reference.get(str(t['source_line']))) for t in data['teams'] if t['pool']==pool)
        parts.append('</section>')
    return ''.join(parts) + '</article></main></html>'
