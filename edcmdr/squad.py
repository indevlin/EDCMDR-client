"""Squad Goals: measures, amounts, the payout rule and what the leader types; no Qt.

METRICS mirrors the server: label, unit (t, cr, or a count's noun) and the extra filter it takes
(commodity, faction, power or None).
"""
import html
import re
from datetime import datetime, timezone

METRICS = {
    'bounty_value': ('Bounty value earned', 'cr', 'faction'),
    'bond_value': ('Combat bond value earned', 'cr', 'faction'),
    'kills': ('Kills for bounties and bonds', 'kills', 'faction'),
    'missions': ('Missions completed', 'missions', 'faction'),
    'mission_value': ('Credits from missions', 'cr', 'faction'),
    'massacre_kills': ('Kills for completed massacre missions', 'kills', 'faction'),
    'donated': ('Credits donated', 'cr', 'faction'),
    'mission_tons': ('Tons delivered for missions', 't', 'commodity'),
    'mined_tons': ('Tons refined', 't', 'commodity'),
    'sold_tons': ('Tons sold', 't', 'commodity'),
    'sold_value': ('Credits from sales', 'cr', 'commodity'),
    'trade_profit': ('Trade profit', 'cr', 'commodity'),
    'construction_tons': ('Tons delivered to construction', 't', 'commodity'),
    'exploration_value': ('Exploration data sold', 'cr', None),
    'bodies_mapped': ('Bodies mapped', 'bodies', None),
    'exobiology_value': ('Organic data sold', 'cr', None),
    'species_analysed': ('Species analysed', 'species', None),
    'merits': ('Powerplay merits', 'merits', 'power'),
    'rescue_value': ('Search and rescue rewards', 'cr', None),
    'rescue_items': ('Search and rescue items handed in', 'items', None),
}
#: Activity → its measures, in menu order.
ACTIVITIES = {
    'Combat': ('bounty_value', 'bond_value', 'kills'),
    'Missions': ('missions', 'mission_value', 'massacre_kills', 'donated', 'mission_tons'),
    'Mining': ('mined_tons',),
    'Trade': ('sold_tons', 'sold_value', 'trade_profit'),
    'Colonisation': ('construction_tons',),
    'Exploration': ('exploration_value', 'bodies_mapped'),
    'Exobiology': ('exobiology_value', 'species_analysed'),
    'Powerplay': ('merits',),
    'Rescue': ('rescue_value', 'rescue_items'),
}
COMMODITY_METRICS = frozenset(k for k, v in METRICS.items() if v[2] == 'commodity')
FACTION_METRICS = frozenset(k for k, v in METRICS.items() if v[2] == 'faction')
POWERS = ('Aisling Duval', 'Archon Delaine', 'Arissa Lavigny-Duval', 'Denton Patreus', 'Edmund Mahon',
          'Felicia Winters', 'Jerome Archer', 'Li Yong-Rui', 'Nakato Kaine', 'Pranav Antal', 'Yuri Grom',
          'Zemina Torval')
#: Events a leader can still change or act on.
LIVE = ('upcoming', 'open', 'settling', 'closing')

_STATE = {'upcoming': 'Starts in', 'open': 'Ends in', 'settling': 'Ended: reading late journal days',
          'closing': 'Ended: results being made final', 'closed': 'Final', 'cancelled': 'Cancelled'}


def credits(v) -> str:
    """103.3M cr, 1.2B cr, 250K cr, 900 cr."""
    v = int(v or 0)
    for div, suf in ((1_000_000_000, 'B'), (1_000_000, 'M'), (1_000, 'K')):
        if v >= div:
            return f'{v / div:.1f}{suf} cr'
    return f'{v:,} cr'


def amount(v, unit: str) -> str:
    return credits(v) if unit == 'cr' else f'{int(v or 0):,} {unit}'.rstrip()


def reward(v) -> str:
    """A payout: — for none."""
    return credits(v) if v else '—'


def time_left(ts, now: float | None = None) -> str:
    """6d 21h · 21h 02m · 45m, until the epoch second ``ts``."""
    secs = int(int(ts) - (now if now is not None else datetime.now(timezone.utc).timestamp()))
    if secs <= 0:
        return 'now'
    d, h, m = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
    if d:
        return f'{d}d {h:02d}h'
    return f'{h}h {m:02d}m' if h else f'{m}m'


def day(ts) -> str:
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime('%d %b %Y')


def event_html(ev: dict, me_pub: str | None, now: float | None = None) -> str:
    """One event with its standings, for the Events tab."""
    e = html.escape
    unit = ev.get('unit') or ''
    f = ev.get('filters') or {}
    kv = []

    def row(k, v):
        if v:
            kv.append(f"<tr><td class='k'>{e(k)}</td><td>{e(str(v))}</td></tr>")

    row('Measure', ev.get('metric_label') or METRICS.get(ev.get('metric'), (ev.get('metric'),))[0])
    row('Where', ', '.join(s.get('name', '') for s in f.get('systems') or []))
    at = [m.get('name') or f"market {m.get('market_id')}" for m in f.get('stations') or []] \
        or [f'market {m}' for m in f.get('markets') or []]
    row('Station' if len(at) == 1 else 'Stations', ', '.join(at))
    row('Commodities', ', '.join(f.get('commodity_names') or f.get('commodities') or []))
    row('Factions', ', '.join(f.get('factions') or []))
    row('Power', f.get('power'))
    if ev.get('starts'):
        row('Days (UTC)', f"{day(ev['starts'])} to {day(ev['ends'])}")
    state = ev.get('state') or ''
    if state == 'upcoming':
        row(_STATE[state], time_left(ev['starts'], now))
    elif state == 'open':
        row(_STATE[state], time_left(int(ev['ends']) + 1, now))
    else:
        row('Status', _STATE.get(state, state))
    row('Squadron total', amount(ev.get('total'), unit))
    payout = ev.get('payout') or {}
    if payout.get('pool'):
        tiers = payout.get('tiers') or []
        pool = credits(ev.get('pool'))
        if tiers:
            reached = ev.get('tier')
            nxt = None
            if reached is None:
                nxt = tiers[0]
            elif reached + 1 < len(tiers):
                nxt = tiers[reached + 1]
            pool += f" of {credits(payout['pool'])}"
            if nxt:
                pool += f" · next at {amount(nxt['target'], unit)}"
        row('Prize pool', pool)
    out = [f"<h3>{e(ev.get('title') or 'Squad Goal')}</h3>"]
    if ev.get('note'):
        out.append(f"<p class='dim'>{e(ev['note'])}</p>")
    out.append('<table>' + ''.join(kv) + '</table>')
    if state == 'settling' and ev.get('finalizes'):
        out.append(f"<p class='dim'>Final in {time_left(ev['finalizes'], now)}</p>")
    standings = ev.get('standings') or []
    if not standings:
        out.append("<p class='dim'>No one has scored yet.</p>")
        return ''.join(out)
    me = ev.get('me')
    shown = standings[:10]
    if me and all(r.get('pub_id') != me.get('pub_id') for r in shown):
        shown = shown + [me]
    lines = ["<table class='st'><tr><th>#</th><th>Commander</th><th>Amount</th><th>Payout</th></tr>"]
    for r in shown:
        mine = me_pub is not None and r.get('pub_id') == me_pub
        cls = " class='me'" if mine else ''
        lines.append(f"<tr{cls}><td>{e(str(r.get('rank', '')))}</td><td>CMDR {e(r.get('name', ''))}</td>"
                     f"<td align='right'>{e(amount(r.get('value'), unit))}</td>"
                     f"<td align='right'>{e(reward(int(r.get('credits') or 0)))}</td></tr>")
    lines.append('</table>')
    if me:
        n = len(standings)
        lines.append(f"<p>You: #{me.get('rank')} of {n}, {e(amount(me.get('value'), unit))}"
                     + (f" → {e(credits(me['credits']))}" if me.get('credits') else '') + '</p>')
    out.extend(lines)
    return ''.join(out)


# ── The leader's payout preview ─────────────────────────────────────────────

def payouts(values: dict, p: dict) -> dict:
    """The server's payout rule, for the leader's preview."""
    vals = {k: v for k, v in values.items() if v > 0}
    order = sorted(vals, key=lambda k: -vals[k])
    total = sum(vals.values())
    tiers = p.get('tiers') or []
    tier, pct = None, (0 if tiers else 100)
    for i, t in enumerate(tiers):
        if total >= int(t['target']):
            tier, pct = i, int(t['pct'])
    pool = int(p.get('pool') or 0) * pct // 100
    floor = max(1, int(p.get('min') or 0))
    places = [float(x) for x in p.get('places') or []]
    bands = p.get('bands') or []
    n = sum(1 for k in order if vals[k] >= floor)
    w = []
    for i in range(n):
        if not places and not bands:
            w.append(float(vals[order[i]]))
        elif i < len(places):
            w.append(places[i])
        else:
            at = (i - len(places) + 1) / max(1, n - len(places)) * 100
            w.append(next((float(b['w']) for b in bands if at <= float(b['pct']) + 1e-9), 0.0))
    rows, i = [], 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        span = range(i, j + 1)
        q = [k for k in span if k < n]
        avg = sum(w[k] for k in q) / len(span) if q else 0.0
        for k in span:
            rows.append({'cid': order[k], 'value': vals[order[k]], 'rank': i + 1, 'weight': avg if k < n else 0.0})
        i = j + 1
    s = sum(r['weight'] for r in rows)
    for r in rows:
        r['credits'] = int(pool * r['weight'] // s) if s > 0 else 0
    return {'total': total, 'tier': tier, 'pool': pool, 'standings': rows,
            'remainder': pool - sum(r['credits'] for r in rows)}


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def preview(p: dict, people: int = 10) -> str:
    """What each place would be paid with ``people`` commanders one apart, every tier reached."""
    if not int(p.get('pool') or 0):
        return 'No prize pool: standings only.'
    floor = max(1, int(p.get('min') or 0))
    vals = {f'#{i + 1}': floor + (people - i) * 1000 for i in range(people)}
    res = payouts(vals, dict(p, tiers=[]))
    by_place = [r['credits'] for r in res['standings']]
    paid = [c for c in by_place if c > 0]
    parts = [f'{_ordinal(i + 1)} {reward(c)}' for i, c in enumerate(paid[:5])]
    if len(paid) > 5:
        rest = sorted(set(paid[5:]), reverse=True)
        parts.append(f'{_ordinal(6)} to {_ordinal(len(paid))} '
                     + (reward(rest[0]) if len(rest) == 1 else f'{reward(rest[-1])} to {reward(rest[0])}')
                     + ' each')
    line = f'With {people} commanders taking part: ' + ', '.join(parts) + '.'
    if len(paid) < len(by_place):
        line += (' Nobody below ' + _ordinal(len(paid)) + ' is paid.') if paid else ' Nobody is paid.'
    tiers = p.get('tiers') or []
    if tiers:
        line += ' That is the full pool; ' + '; '.join(
            f"{int(t['pct'])}% of it once the squadron reaches {int(t['target']):,}" for t in tiers) + '.'
    return line


# ── What the leader types ───────────────────────────────────────────────────

def parse_credits(s) -> int:
    """'100M', '1.5B', '250k', '100,000', '25000 t' or blank (0)."""
    t = str(s or '').strip().replace(',', '').replace(' ', '').lower().removesuffix('cr').removesuffix('t')
    if not t:
        return 0
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([kmb]?)', t)
    if not m:
        raise ValueError(f"'{s}' is not an amount such as 100M or 25,000.")
    return int(float(m.group(1)) * {'': 1, 'k': 1e3, 'm': 1e6, 'b': 1e9}[m.group(2)])


def parse_weights(s) -> list[float]:
    """'50, 30, 20' as shares."""
    try:
        return [float(x) for x in str(s or '').replace(';', ',').split(',') if x.strip()]
    except ValueError:
        raise ValueError(f"'{s}' should be numbers with commas, such as 50, 30, 20.") from None


def payout_of(pool: str, tiers: list[tuple], places: str, bands: list[tuple], floor: str) -> dict:
    """The form's payout fields as the server takes them; tiers kept lowest target first."""
    t = sorted(({'target': parse_credits(a), 'pct': int(float(b))} for a, b in tiers), key=lambda x: x['target'])
    return {'pool': parse_credits(pool), 'places': parse_weights(places),
            'bands': [{'pct': float(a), 'w': float(b)} for a, b in bands], 'min': parse_credits(floor), 'tiers': t}


def utc_day(y: int, m: int, d: int) -> int:
    return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())
