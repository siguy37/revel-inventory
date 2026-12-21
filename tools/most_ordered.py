#!/usr/bin/env python3
"""Builds most-ordered.json for the inventory apps from the order queue.

  python3 most_ordered.py --orders orders.json --items items.json --aliases aliases.json --out most-ordered.json [--old most-ordered.json]

orders.json  : saved Carly query result (rows with location, item, days, qtys)
items.json   : saved Google Sheets result of the pars sheet's first tab (header row with ID and Item)
aliases.json : saved Google Sheets result of its "Order Names" tab (Written in order, Item ID)
The output holds only item IDs, how many days each was ordered, and the usual amount. No names.
"""
import argparse, json, re, sys
from collections import Counter, defaultdict
from datetime import date

nz = lambda s: re.sub(r'[^a-z0-9]', '', re.sub(r'\s*\|\s*\w+\s*$', '', str(s or '')).lower())
UNIT = {'cs': 'cs', 'case': 'cs', 'cases': 'cs', 'ca': 'cs', 'bag': 'bag', 'bags': 'bag', 'lb': 'lb', 'lbs': 'lb', '#': 'lb', 'each': 'each', 'ea': 'each',
        'tub': 'tub', 'tubs': 'tub', 'jar': 'jar', 'jars': 'jar', 'box': 'box', 'boxes': 'box', 'gallon': 'gal', 'gallons': 'gal', 'gal': 'gal'}
PLURAL = {'bag': 'bags', 'tub': 'tubs', 'jar': 'jars', 'box': 'boxes'}

def grid(p):
    d = json.load(open(p)); return d if isinstance(d, list) else d.get('values', [])

def usual(qs):
    got = defaultdict(list)
    for q in qs:
        m = re.match(r'\s*(\d+(?:\.\d+)?)\s*(#|[a-z]+)?', str(q).lower())
        if m and 0 < float(m[1]) < 1000: got[UNIT.get(m[2] or '', '')].append(float(m[1]))
    if not got: return '—'
    u = max(got, key=lambda k: (len(got[k]), k != '')); v = sorted(got[u])
    if len(v) >= 6: v = v[1:-1]
    a, b = v[0], v[-1]; n = f'{a:g}' if a == b else f'{a:g}–{b:g}'
    return (n + ' ' + (PLURAL.get(u, u) if b > 1 else u)).strip()

ap = argparse.ArgumentParser()
for a in ('orders', 'items', 'aliases', 'out'): ap.add_argument('--' + a, required=True)
ap.add_argument('--old'); ap.add_argument('--today', default=date.today().isoformat()); o = ap.parse_args()
it = grid(o.items); h = [str(c).strip() for c in it[0]]; a, b = h.index('ID'), h.index('Item')
names = {nz(r[b]): r[a].strip() for r in it[1:] if len(r) > max(a, b) and r[a]}
ids = set(names.values())
for r in grid(o.aliases)[1:]:
    if len(r) > 1 and str(r[1]).strip() in ids: names[nz(r[0])] = str(r[1]).strip()
d = json.load(open(o.orders))
if d.get('truncated'): sys.exit('STOP: the order query was cut short')
days, qty, miss = defaultdict(set), defaultdict(list), Counter()
for r in d['rows']:
    ds = {x for x in str(r['days'] or '').split(',') if x}; i = names.get(nz(r['item']))
    if not i: miss[r['item']] += len(ds); continue
    k = (r['location'], i); days[k] |= ds; qty[k] += str(r['qtys'] or '').split('~')
lists = defaultdict(list)
for (loc, i), ds in days.items(): lists[loc].append((-len(ds), -int(max(ds).replace('-', '')), i, {'id': i, 'n': len(ds), 'usual': usual(qty[(loc, i)])}))
lists.pop('Unknown', None)
out = {'updated': o.today, 'weeks': 8, 'lists': {l: [x[3] for x in sorted(v, key=lambda x: x[:3])[:50]] for l, v in sorted(lists.items())}}
small = [l for l, v in out['lists'].items() if len(v) < 10]
if not out['lists'] or small: sys.exit(f'STOP: too few items ({small or "no locations"}), keep the old list')
json.dump(out, open(o.out, 'w'), ensure_ascii=False, separators=(',', ':'))
print('items per location:', {l: len(v) for l, v in out['lists'].items()})
if o.old:
    try: old = json.load(open(o.old))['lists']
    except Exception: old = {}
    for l, v in out['lists'].items():
        x, y = {i['id'] for i in old.get(l, [])}, {i['id'] for i in v}; print(l, 'new on list:', len(y - x), 'dropped:', len(x - y))
print('ordered 2+ days but not matched to an item:', {k: v for k, v in miss.most_common() if v > 1})
print('all unmatched:', len(miss))
