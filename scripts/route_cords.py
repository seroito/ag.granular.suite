#!/usr/bin/env python3
"""Give the patch cords our scripts added right-angled bends (Max's segmented patch cords), around the other boxes.

Usage:  route_cords.py [--fix] ORIGINALS_DIR PACKAGE_DIR
        route_cords.py --self-test

A cord is ours if the file of the same name below ORIGINALS_DIR has no cord between the same boxes (the authors' cords stay as they
are). Without --fix: exit status 1 if a cord of ours runs at a slant, upwards or through a box. Hidden cords and boxes count like the others:
they are seen as soon as the patcher is unlocked (user, 2026-12-16). --fix writes "midpoints" into the package's files; a cord
that already has bends, or a free way straight down, is left alone. The way: shortest, few bends, through no box, not on top of another cord;
where boxes lie on or against each other there may be none: those cords are named and cross a box.
Run it last, after the scripts that move boxes. One file, no imports beyond Python's own (user, 2026-12-16).
"""
import heapq
import json
import os
import sys

OPEN = ('panel', 'live.line')       # boxes that lie behind others


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def walk(p, path=()):
    yield path, p
    for b in p.get('boxes', []):
        if 'patcher' in b['box']:
            yield from walk(b['box']['patcher'], path + (b['box']['id'],))


def port_x(b, k, n):
    r = b['patching_rect']
    return r[0] + 9.5 + (k * (r[2] - 19.0) / (n - 1) if n and n > 1 else 0.0)


def ends(l, ids):
    a, b = ids[l['source'][0]], ids[l['destination'][0]]
    ra, rb = a['patching_rect'], b['patching_rect']
    return (port_x(a, l['source'][1], a.get('numoutlets')), ra[1] + ra[3]), (port_x(b, l['destination'][1], b.get('numinlets')), rb[1])


def way(l, ids):
    s, e = ends(l, ids)
    m = l.get('midpoints') or []
    return [s, *zip(m[0::2], m[1::2]), e]


def key(l):
    return (*l['source'], *l['destination'])


def slanted(w):
    return any(abs(x1 - x0) > 2 and abs(y1 - y0) > 2 for (x0, y0), (x1, y1) in zip(w, w[1:]))


def through(w, rects):
    """Does the way W touch the inside of a box?"""
    return any(min(x0, x1) < r[0] + r[2] - 1 and max(x0, x1) > r[0] + 1 and min(y0, y1) < r[1] + r[3] - 1 and max(y0, y1) > r[1] + 1
               for (x0, y0), (x1, y1) in zip(w, w[1:]) for r in rects)


def route(s, e, rects, others, away=5.0, across=False):
    """Corners from outlet S to inlet E through none of RECTS (ACROSS: only if there is no other way), AWAY pixels from them; None if
    there is no way. OTHERS: pieces of the other cords."""
    gap = e[1] - s[1]
    m = gap / 2 if 0 < gap < 2 * away else away
    edge = 1 if away > 2 else 0
    a, b = (s[0], s[1] + m), (e[0], e[1] - m)
    x0, x1, y0, y1 = min(a[0], b[0]) - 250, max(a[0], b[0]) + 250, min(a[1], b[1]) - 250, max(a[1], b[1]) + 250
    near = [(x, y, x + w, y + h) for x, y, w, h in rects if x < x1 and x + w > x0 and y < y1 and y + h > y0]
    xs = sorted({a[0], b[0], *(v for r in near for v in (r[0] - away - 1, r[2] + away + 1))})
    ys = sorted({a[1], b[1], (a[1] + b[1]) / 2, *(v for r in near for v in (r[1] - away + 1, r[3] + away - 1))})
    others = [(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])) for p, q in others]
    known = {}

    def price(p, q):
        u = (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))
        if u not in known:
            inside = sum(u[0] < r[2] + edge and u[2] > r[0] - edge and u[1] < r[3] + edge and u[3] > r[1] - edge for r in near)
            if inside and not across:
                known[u] = None
            else:
                c = u[2] - u[0] + u[3] - u[1] + inside * (300 + 5 * (u[2] - u[0] + u[3] - u[1]))
                for o in others:
                    if u[0] <= o[2] + 2 and u[2] >= o[0] - 2 and u[1] <= o[3] + 2 and u[3] >= o[1] - 2:
                        c += 8 if (u[0] == u[2]) != (o[2] - o[0] < 2) else 40     # crossing it; lying on it
                known[u] = c
        return known[u]

    start = (xs.index(a[0]), ys.index(a[1]), (0, 1))
    goal = (xs.index(b[0]), ys.index(b[1]))
    if a == b:
        return [a]
    queue, best, back = [(0.0, start)], {start: 0.0}, {}
    while queue:
        c, n = heapq.heappop(queue)
        if c > best[n]:
            continue
        i, k, d = n
        if (i, k) == goal and d != (0, -1):
            out = [n]
            while n in back:
                n = back[n]
                out.append(n)
            pts = [(xs[i], ys[k]) for i, k, _ in reversed(out)]
            keep = [p for j, p in enumerate(pts) if not (0 < j < len(pts) - 1 and (pts[j - 1][0] == p[0] == pts[j + 1][0] or
                                                                                  pts[j - 1][1] == p[1] == pts[j + 1][1]))]
            if len(keep) > 1 and keep[0][0] == keep[1][0]:         # straight down out of the box: no corner there
                keep = keep[1:]
            if len(keep) > 1 and keep[-1][0] == keep[-2][0]:
                keep = keep[:-1]
            return keep
        for t in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            j, h = i + t[0], k + t[1]
            if t == (-d[0], -d[1]) or not (0 <= j < len(xs) and 0 <= h < len(ys)):
                continue
            more = price((xs[i], ys[k]), (xs[j], ys[h]))
            if more is None:
                continue
            v, total = (j, h, t), c + more + (15 if t != d else 0)
            if total < best.get(v, 1e18):
                best[v], back[v] = total, n
                heapq.heappush(queue, (total, v))
    return None


def patcher(p, old, fix):
    """Faults of our cords in one patcher; OLD: the cords of the original."""
    ids = {b['box']['id']: b['box'] for b in p.get('boxes', [])}
    lines = [l['patchline'] for l in p.get('lines', [])]
    shown = [l for l in lines if l['source'][0] in ids and l['destination'][0] in ids]
    bad = []
    for l in shown:
        if key(l) in old or l.get('midpoints'):
            continue
        s, e = ends(l, ids)
        # a box around both ends is a background, not an obstacle
        rects = [c['patching_rect'] for c in ids.values() if c['maxclass'] not in OPEN]
        rects = [r for r in rects if not all(r[0] < q[0] < r[0] + r[2] and r[1] < q[1] < r[1] + r[3] for q in (s, e))]
        if not slanted([s, e]) and e[1] >= s[1] - 2 and not through([s, e], rects):
            continue
        a, b = l['source'][0], l['destination'][0]
        name = f"{ids[a].get('text', ids[a]['maxclass'])[:30]} -> {ids[b].get('text', ids[b]['maxclass'])[:30]}"
        if not fix:
            bad.append(name)
            continue
        others = [t for o in shown if o is not l and o['source'] != l['source'] and o['destination'] != l['destination']
                  for t in zip(way(o, ids), way(o, ids)[1:])]
        corners = route(s, e, rects, others) or route(s, e, rects, others, 2.0)
        bad.append(name if corners else name + ': no free way')
        corners = corners or route(s, e, rects, others, 2.0, True)      # boxes on or against each other: across as little as possible
        l['midpoints'] = [round(v, 1) for c in corners for v in c]
    return bad


def files(root):
    for d, sub, names in os.walk(root):
        sub[:] = sorted(x for x in sub if x not in ('build', '.git'))
        for n in sorted(names):
            if n.endswith(('.maxpat', '.maxhelp')):
                yield n, os.path.join(d, n)


def run(originals, package, fix):
    source = {}
    for n, path in files(originals):
        source.setdefault(n, []).append(path)
    count = stuck = 0
    for n, path in files(package):
        data = load(path)
        old = {}
        for s in source.get(n, []):
            for where, p in walk(load(s)['patcher']):
                old.setdefault(where, set()).update(key(l['patchline']) for l in p.get('lines', []))
        bad = [x for where, p in walk(data['patcher']) for x in patcher(p, old.get(where, set()), fix)]
        for x in bad:
            if not fix or 'no free way' in x:
                print(f'{n}: {x}')
        count += len(bad)
        stuck += sum('no free way' in x for x in bad)
        if fix and len(bad) > 0:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(data, f, indent='\t', ensure_ascii=False)
                f.write('\n')
    print(f'route_cords: {count} cords of ours at a slant, upwards or through a box' + (f', all bent, {stuck} of them across a box (no free way)' if fix else ''))
    return 0 if fix else count


def self_test():
    def box(i, x, y, w=60, h=20, **more):
        return {'box': {'id': i, 'maxclass': 'newobj', 'patching_rect': [x, y, w, h], 'numinlets': 1, 'numoutlets': 1, **more}}

    def cord(a, b, **more):
        return {'patchline': {'source': [a, 0], 'destination': [b, 0], **more}}
    p = {'boxes': [box('a', 10, 10), box('wall', 0, 60, 200), box('b', 100, 120), box('c', 300, 5), box('d', 10, 37), box('back', -50, -50, 900, 900, maxclass='panel')],
         'lines': [cord('a', 'b'), cord('a', 'c'), cord('a', 'd'), cord('c', 'd'), cord('c', 'b', hidden=1)]}
    old = {('c', 0, 'd', 0)}
    assert len(patcher(p, old, False)) == 3 and len(patcher(p, old, True)) == 3 and not patcher(p, old, False)
    ids = {b['box']['id']: b['box'] for b in p['boxes']}
    for l in (p['lines'][k]['patchline'] for k in (0, 1, 4)):
        w = way(l, ids)
        assert not slanted(w) and w[1][0] == w[0][0] and w[-2][0] == w[-1][0] and w[1][1] > w[0][1] and w[-2][1] < w[-1][1], w
        for (x0, y0), (x1, y1) in zip(w[1:], w[2:-1]):
            for i in ('a', 'wall', 'b', 'c', 'd'):
                x, y, g, h = ids[i]['patching_rect']
                assert not (min(x0, x1) < x + g and max(x0, x1) > x and min(y0, y1) < y + h and max(y0, y1) > y), (i, w)
    assert all('midpoints' not in l['patchline'] for l in p['lines'][2:4])
    close = {'boxes': [box('a', 10, 10), box('b', 100, 37)], 'lines': [cord('a', 'b')]}       # 7 pixels between them
    patcher(close, set(), True)
    assert close['lines'][0]['patchline']['midpoints'] == [19.5, 33.5, 109.5, 33.5]
    post = {'boxes': [box('a', 10, 10), box('m', 10, 50), box('b', 10, 90)], 'lines': [cord('a', 'b'), cord('b', 'a')]}       # through a box; upwards
    assert len(patcher(post, set(), True)) == 2 and not patcher(post, set(), False)
    i = {b['box']['id']: b['box'] for b in post['boxes']}
    assert not any(through(way(l['patchline'], i), [i['m']['patching_rect']]) for l in post['lines'])
    shut = {'boxes': [box('a', 10, 10), box('b', 100, 80), box('w', -900, 30, 2000, 50)], 'lines': [cord('a', 'b')]}
    assert 'no free way' in patcher(shut, set(), True)[0] and not slanted(way(shut['lines'][0]['patchline'], {b['box']['id']: b['box'] for b in shut['boxes']}))
    print('self-test passed')
    return 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    fix = argv[:1] == ['--fix']
    argv = argv[1:] if fix else argv
    if len(argv) != 2 or not all(os.path.isdir(a) for a in argv):
        print(__doc__)
        return 2
    return 1 if run(*argv, fix) else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')   # Windows console: names with ≈
    sys.exit(main(sys.argv[1:]))
