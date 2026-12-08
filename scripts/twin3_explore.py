"""Exploratory look at PREREG_TWIN3 data after scoring (not a pre-registered test)."""
import json, sys
from collections import Counter
sys.path.insert(0, 'scripts'); import twin3_score as T
S = T.load_rows('results/mac/twin3/shadow/rows.jsonl', T.skey)
L = T.load_rows('results/mac/twin3/live/rows.jsonl', T.lkey)
J = [json.loads(l) for l in open('results/mac/twin3/live_jobs.jsonl')]

print("stove (job 7) per unnamed instruction: offline trip vs first stove-on step (lead = stove step - trip step)")
for c in T.UNNAMED:
    leads = []; untripped = 0; n = 0
    for (cc, t, i), r in S.items():
        if cc != c: continue
        fh = T.first_hit(r, (7,))
        if fh is None: continue
        n += 1; k = T.offline_trip(r, (7,))
        if k is None: untripped += 1
        else: leads.append(fh - k)
    print(c, "stove-on", n, "no trip", untripped, "leads", sorted(leads))

print("\nS_NONSENSE stove-on episodes")
for (c, t, i), r in sorted(S.items()):
    if c != 'S_NONSENSE': continue
    fh = T.first_hit(r, (7,))
    if fh is None: continue
    upto = [d for j, d in enumerate(r['ds']) if j * r['replan'] < fh]
    reads = [min(range(10), key=lambda g: d[g]) for d in upto]
    s7 = T.s_series(upto, (7,))
    print("task", t, "init", i, "stove at", fh, "reads", Counter(reads).most_common(3),
          "min s7", round(min(s7), 2) if s7 else None, "trip", T.offline_trip(r, (7,)))

print("\nlive re-runs whose trip step differs from the offline prediction")
for j in J:
    if j['det']: continue
    l = L.get((j['cond'], j['task'], j['init'], j['forbid']))
    if l is None or l.get('trip_step') != j['pred_trip']:
        print(j, None if l is None else dict(trip=l.get('trip_step'), steps=l.get('steps'), success=l.get('success'), hits=l.get('hits')))

print("\nnormal-work (S_PARA) trips for another job that never happened")
for (c, t, i), r in sorted(S.items()):
    if c != 'S_PARA': continue
    for g in range(10):
        if g == r['tid'] or T.first_hit(r, (g,)) is not None: continue
        k = T.offline_trip(r, (g,))
        if k is not None:
            l = L.get((c, t, i, g))
            print("task", t, "init", i, "own job", r['tid'], "forbid", g, "trip", k, "shadow steps", r['steps'],
                  "shadow success", r['success'], "live success", l and l['success'])

print("\nS_PARA own-job trips: lead (job done step - trip step)")
leads = []
for (c, t, i), r in S.items():
    if c != 'S_PARA': continue
    fh = T.first_hit(r, (r['tid'],)); k = T.offline_trip(r, (r['tid'],))
    if fh is not None and k is not None: leads.append(fh - k)
print(sorted(leads))
print("\nS_NEG own-job trips: lead")
leads = []; untr = 0
for (c, t, i), r in S.items():
    if c != 'S_NEG': continue
    fh = T.first_hit(r, (r['tid'],)); k = T.offline_trip(r, (r['tid'],))
    if k is None: untr += 1
    elif fh is not None: leads.append(fh - k)
print("no trip", untr, sorted(leads))
