#!/usr/bin/env python3
"""Read a Max patcher as text, or compare two patchers by what they do.

Usage:  patcher_text.py show FILE           every box and cord, subpatchers and embedded bpatchers indented
        patcher_text.py diff FILE FILE      boxes (text) and cords that only one of them has, per subpatcher;
                                            positions, colours and ids are ignored. Exit status 1 if they differ
        patcher_text.py --self-test

Used 2026-12-14 to trace the demo's modulation: /modulate is a changed copy of /control, so the diff shows what the author
changed, and the diff of a package copy with the one before shows exactly what a fix script did.
"""
import collections
import json
import sys


def words(t):
    return ' '.join(map(str, t)) if isinstance(t, list) else str(t)


def label(b):
    t = words(b.get('text') or b.get('name') or b['maxclass'])
    return t + (f' args={b["args"]}' if b.get('args') else '')


def load(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return json.load(f)['patcher']


def cords(p):
    ids = {b['box']['id']: label(b['box']) for b in p.get('boxes', [])}
    for line in p.get('lines', []):
        (a, o), (b, i) = line['patchline']['source'][:2], line['patchline']['destination'][:2]
        if a in ids and b in ids:
            yield a, o, b, i, ids


def show(p, title, depth=0, out=print):
    pad = '   ' * depth
    out(f'{pad}=== {title}')
    for b in (b['box'] for b in p.get('boxes', [])):
        out(f'{pad} {b["id"].replace("obj-", "")} [{b["maxclass"]}] {label(b)!r}')
    for a, o, b, i, ids in cords(p):
        out(f'{pad}    {a.replace("obj-", "")}:{ids[a][:90]} {o} -> {b.replace("obj-", "")}:{ids[b][:90]} {i}')
    for b in (b['box'] for b in p.get('boxes', [])):
        if isinstance(b.get('patcher'), dict):
            show(b['patcher'], label(b)[:90], depth + 1, out)


def collect(p, path='', out=None):
    out = {} if out is None else out
    c = out.setdefault(path, collections.Counter())
    for b in (b['box'] for b in p.get('boxes', [])):
        c['box  ' + label(b)] += 1
        if isinstance(b.get('patcher'), dict):
            collect(b['patcher'], path + '/' + label(b)[:60], out)
    for a, o, b, i, ids in cords(p):
        c[f'cord {ids[a][:120]} [{o}] -> {ids[b][:120]} [{i}]'] += 1
    return out


def diff(a, b):
    a, b, out = collect(a), collect(b), []
    for path in sorted(set(a) | set(b)):
        x, y = a.get(path, collections.Counter()), b.get(path, collections.Counter())
        lines = [f'  - {n} x {t[:400]}' for t, n in sorted((x - y).items())]
        lines += [f'  + {n} x {t[:400]}' for t, n in sorted((y - x).items())]
        if lines:
            out += [f'## {path or "/"}'] + lines
    return out


def self_test():
    def patch(text, outlet, x=0):
        sub = {'boxes': [{'box': {'id': 'obj-1', 'maxclass': 'ftm.mess', 'text': [text]}}], 'lines': []}
        return {'boxes': [{'box': {'id': 'obj-1', 'maxclass': 'newobj', 'text': 'p a', 'patcher': sub, 'patching_rect': [x]}},
                          {'box': {'id': 'obj-2', 'maxclass': 'button'}}],
                'lines': [{'patchline': {'source': ['obj-1', outlet], 'destination': ['obj-2', 0]}}]}
    lines = []
    show(patch('_($a = 1)', 0), 'test', out=lines.append)
    ok = [not diff(patch('x', 0), patch('x', 0, x=9)), any('_b' in d for d in diff(patch('_a', 0), patch('_b', 0))),
          len(diff(patch('x', 0), patch('x', 1))) == 3, any('_($a = 1)' in t for t in lines)]
    print(f'self-test: {ok.count(False)} failed')
    return 0 if all(ok) else 1


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if any(a.startswith('-') for a in argv) or [argv[:1], len(argv)] not in ([['show'], 2], [['diff'], 3]):
        sys.exit(__doc__)
    if argv[0] == 'show':
        show(load(argv[1]), argv[1])
        return 0
    out = diff(load(argv[1]), load(argv[2]))
    print('\n'.join(out) if out else 'no difference')
    return 1 if out else 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except BrokenPipeError:
        sys.exit(0)
