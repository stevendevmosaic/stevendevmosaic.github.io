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
    # The backup service writes "no time" as 0001-01-01T00:00:00, which must not be read as midnight.
    if not t or t.startswith('0001'): return None
    return t[11:16] if 'T' in t else t


def words(v):
    # The backup service sends reasons as codes rather than words.
    return v if isinstance(v, str) else None


def minutes(t):
    h, m = t.split(':'); return int(h) * 60 + int(m)


def board_for(crs, to=None):
    last = None
    for i, (board, _) in enumerate(PROXIES):
        url = board.format(c=crs)
        # The backup can filter by destination, which matters at a busy station where the next few go elsewhere.
        if i == 1 and to: url = url.replace(f'/{crs}/', f'/{crs}/to/{to}/')
        try: return cached('dep:' + url, lambda: get(url))
        except Exception as e: last = e
    raise last


def calls_after(s, frm):
    """The stops this train makes after `frm`, as {crs, st, et, locationName}. The two services describe them differently."""
    if s.get('serviceIdPercentEncoded'):
        key, proxies = s['serviceIdPercentEncoded'], [p for _, p in PROXIES]
    else:                                   # a board from the backup service only has its own id
        key, proxies = s.get('rid'), [PROXIES[1][1]]
    if not key: return []
    for svc in proxies:
        try: d = cached('svc:' + key, lambda: get(svc.format(s=urllib.parse.quote(key, safe='%'))), ttl=40)
        except Exception: continue
        if 'locations' not in d:
            return [p for g in d.get('subsequentCallingPoints') or [] for p in g.get('callingPoint') or []]
        stops, passed = [], False
        for p in d['locations']:
            if passed and p.get('crs') and not p.get('isPass') and not p.get('isCancelled'):
                stops.append({'crs': p['crs'], 'locationName': p.get('locationName'), 'st': p.get('sta'), 'et': p.get('eta')})
            if p.get('crs') == frm: passed = True
        return stops
    return []


def late_by(std, etd):
    etd = hm(etd)
    if not etd or not etd[:1].isdigit(): return 0
    late = (minutes(etd) - minutes(hm(std)) + 1440) % 1440
    return 0 if late > 720 else late        # more than 12 hours "late" means it is running early


def out(label, value, detail, color):
    print(json.dumps({'label': label, 'value': value, 'detail': detail, 'color': color}))


def main():
    frm = sys.argv[1].upper(); to = sys.argv[2].upper() if len(sys.argv) > 2 else None
    label = f"{frm}→{to}" if to else frm
    if not (len(frm) == 3 and frm.isalpha() and (not to or (len(to) == 3 and to.isalpha()))):
        return out('Trains', 'Bad code', 'use 3-letter station codes', 'red')
    try: services = board_for(frm, to).get('trainServices') or []
    except Exception: return out(label, 'No data', 'train data unavailable', 'red')
    shown = 0
    for s in services:
        arrive = None
        if to:
            hit = [p for p in calls_after(s, frm) if p.get('crs') == to]
            if not hit: continue
            arrive = hit[0]
        if not hm(s.get('std')): continue
        if s.get('departureType') == 1: continue      # backup service: already gone
        std = hm(s['std']); etd = hm(s.get('etd')); late = late_by(s['std'], s.get('etd'))
        delayed = 'delay' in (etd or '').lower() or (not etd and s.get('departureType') == 3)
        cancelled = bool(s.get('isCancelled')) or 'cancel' in (etd or '').lower()
        dest = s['destination'][0]['locationName']
        plat = s.get('platform')
        if cancelled:
            return out(label, f'{std} cancelled', (words(s.get('cancelReason')) or dest)[:60], 'red')
        value = f'{std} delayed' if delayed else f'{std} +{late}' if late else std
        bits = [f'p{plat}' if plat else None]
        if arrive:
            et = hm(arrive.get('et'))
            t = et if (et or '')[:1].isdigit() else hm(arrive.get('st'))
            bits.append(f"arr {arrive.get('locationName') or to} {t}")
        else:
            bits.append(f'to {dest}')
        color = 'red' if late >= 10 else 'orange' if late >= 1 or delayed else 'green'
        return out(label, value, ' · '.join(b for b in bits if b), color)
    out(label, 'None', 'no trains listed' + (f' to {to}' if to else ''), 'white')


main()
