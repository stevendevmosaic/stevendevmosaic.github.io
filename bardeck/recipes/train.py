#!/usr/bin/python3
"""BarDeck live-data script: the next train from one station, optionally only trains that call at another.

    train.py CBL GLC      next train from Cambuslang that calls at Glasgow Central
    train.py KKH          next train from Kirkhill, any destination

Use any National Rail three-letter station codes (Great Britain). Example only, not supported by BarDeck.

Prints {"label","value","detail","color"} for a BarDeck live button.
Data: National Rail live departures through community proxies (unofficial; can change or stop).
"""
import json, sys, time, urllib.request, urllib.parse, os, datetime

PROXIES = [('https://national-rail-api.davwheat.dev/departures/{c}', 'https://national-rail-api.davwheat.dev/service/{s}'),
           ('https://huxley2.azurewebsites.net/staffdepartures/{c}/8', 'https://huxley2.azurewebsites.net/service/{s}')]
CACHE = os.path.expanduser('~/.cache/bardeck-trains.json')


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'BarDeck-trains'})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def cached(key, fetch, ttl=25):
    try: db = json.load(open(CACHE))
    except Exception: db = {}
    hit = db.get(key)
    if hit and time.time() - hit[0] < ttl: return hit[1]
    val = fetch()
    db = {k: v for k, v in db.items() if time.time() - v[0] < 300}
    db[key] = [time.time(), val]
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(db, open(CACHE, 'w'))
    return val


def hm(t):
    return t[11:16] if t and 'T' in t else t


def minutes(t):
    h, m = t.split(':'); return int(h) * 60 + int(m)


def board_for(crs):
    last = None
    for board, _ in PROXIES:
        try: return cached('dep:' + crs, lambda: get(board.format(c=crs)))
        except Exception as e: last = e
    raise last


def detail(s):
    for _, svc in PROXIES:
        try:
            return cached('svc:' + s['serviceIdPercentEncoded'], lambda: get(svc.format(s=urllib.parse.quote(s['serviceIdPercentEncoded']))), ttl=40)
        except Exception: pass
    return None


def late_by(std, etd):
    if not etd or not etd[:1].isdigit(): return 0
    return (minutes(hm(etd)) - minutes(hm(std)) + 1440) % 1440


def out(label, value, detail, color):
    print(json.dumps({'label': label, 'value': value, 'detail': detail, 'color': color}))


def main():
    frm = sys.argv[1].upper(); to = sys.argv[2].upper() if len(sys.argv) > 2 else None
    label = f"{frm}→{to}" if to else frm
    if not (len(frm) == 3 and frm.isalpha() and (not to or (len(to) == 3 and to.isalpha()))):
        return out('Trains', 'Bad code', 'use 3-letter station codes', 'red')
    try: services = board_for(frm).get('trainServices') or []
    except Exception: return out(label, 'No data', 'train data unavailable', 'red')
    shown = 0
    for s in services:
        arrive = None
        if to:
            d = detail(s)
            stops = [p for g in (d or {}).get('subsequentCallingPoints') or [] for p in g.get('callingPoint') or []]
            hit = [p for p in stops if p.get('crs') == to]
            if not hit: continue
            arrive = hit[0]
        std = hm(s['std']); etd = hm(s.get('etd')); late = late_by(s['std'], s.get('etd'))
        cancelled = bool(s.get('isCancelled')) or 'cancel' in (etd or '').lower()
        dest = s['destination'][0]['locationName']
        plat = s.get('platform')
        if cancelled:
            return out(label, f'{std} cancelled', (s.get('cancelReason') or dest)[:60], 'red')
        value = f'{std} +{late}' if late else std
        bits = [f'p{plat}' if plat else None]
        if arrive:
            t = hm(arrive.get('et') if (arrive.get('et') or '')[:1].isdigit() else arrive.get('st'))
            bits.append(f"arr {arrive.get('locationName') or to} {t}")
        else:
            bits.append(f'to {dest}')
        color = 'red' if late >= 10 else 'orange' if late >= 1 else 'green'
        return out(label, value, ' · '.join(b for b in bits if b), color)
    out(label, 'None', 'no trains listed' + (f' to {to}' if to else ''), 'white')


main()
