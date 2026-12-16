#!/usr/bin/env python3
"""Which patchers send a message or attribute to an object, and with or without a value? (For every Max project, one file.)

  find_messages.py [--no-value] OBJECT[,OBJECT...] NAME[,NAME...] DIR...     OBJECT and NAME may be *
  find_messages.py --self-test

Looks at .maxpat/.maxhelp: message boxes, loadmess, trigger constants and prepend with a cord to the object, and @attributes in its
box. Use it before changing what a handler does: a working patcher may need the old behaviour (2026-12-16: "no value = 0"
looked safe, and one caller needed the other). It does not see s/r, pattr, scripts and messages built at run time: search those as text.
Exit code 0 also with results; 2 for a wrong call."""
import json, os, re, sys

TYPES = set('b i f l s a bang int float list symbol anything'.split())


def first(box):
    if box.get('maxclass') != 'newobj':
        return box.get('maxclass', '')
    t = box.get('text', '')
    return (t.split() or [''])[0] if isinstance(t, str) else ''


def sent(box):
    """messages a box can send, as word lists; a value that follows at run time counts as one ('...')"""
    t = box.get('text', '')
    t = t if isinstance(t, str) else ''
    w = t.split()
    if box.get('maxclass') == 'message':
        return [m.split() for m in re.split(r'(?<!\\),', t) if m.strip()]
    if box.get('maxclass') == 'newobj' and w:
        if w[0] == 'loadmess':
            return [w[1:]] if w[1:] else []
        if w[0] == 'prepend':
            return [w[1:] + ['...']] if w[1:] else []
        if w[0] in ('t', 'trigger'):
            return [[x] for x in w[1:] if x not in TYPES]
    return []


def search(patcher, objects, names, no_value, where=''):
    boxes = {b['box'].get('id'): b['box'] for b in patcher.get('boxes', []) if 'box' in b}
    hit = lambda value, wanted: '*' in wanted or value in wanted
    for line in patcher.get('lines', []):
        p = line.get('patchline', {})
        a, b = boxes.get((p.get('source') or [None])[0]), boxes.get((p.get('destination') or [None])[0])
        if not a or not b or not hit(first(b), objects):
            continue
        for m in sent(a):
            name = m[0].lstrip('/')
            if re.match(r'^[-+.$]?\d|^\$', name) or not hit(name, names) or (no_value and len(m) > 1):
                continue
            yield first(b), ' '.join(m), where
    for b in boxes.values():
        if hit(first(b), objects) and b.get('maxclass') == 'newobj':
            w = b['text'].split()
            for i, x in enumerate(w):
                if x.startswith('@') and hit(x[1:], names):
                    value = []
                    for y in w[i + 1:]:
                        if y.startswith('@'):
                            break
                        value.append(y)
                    if not (no_value and value):
                        yield first(b), ' '.join([x] + value), where
        if isinstance(b.get('patcher'), dict):
            inner = (first(b) + ' ' + ' '.join(str(b.get('text', '')).split()[1:2])).strip()
            yield from search(b['patcher'], objects, names, no_value, where + '/' + inner)


def self_test():
    box = lambda i, c, t='', **k: {'box': dict(id=i, maxclass=c, text=t, **k)}
    cord = lambda a, b: {'patchline': {'source': [a, 0], 'destination': [b, 0]}}
    p = {'boxes': [box('1', 'message', 'gain 1, mute'), box('2', 'newobj', 'x.y~ @gain @mix 3'), box('3', 'newobj', 'prepend gain'),
                   box('4', 'newobj', 't b clear'), box('5', 'newobj', 'p in', patcher={
                       'boxes': [box('1', 'newobj', 'loadmess mute'), box('2', 'newobj', 'x.y~')], 'lines': [cord('1', '2')]}),
                   box('6', 'message', 'gain'), box('7', 'newobj', 'other')],
         'lines': [cord('1', '2'), cord('3', '2'), cord('4', '2'), cord('6', '7')]}
    get = lambda *a: sorted(x[1] for x in search(p, *a))
    good = (get({'x.y~'}, {'*'}, False) == ['@gain', '@mix 3', 'clear', 'gain ...', 'gain 1', 'mute', 'mute']
            and get({'x.y~'}, {'*'}, True) == ['@gain', 'clear', 'mute', 'mute']
            and get({'x.y~'}, {'mix'}, False) == ['@mix 3'] and get({'*'}, {'gain'}, True) == ['@gain', 'gain'])
    print('self-test: %s' % ('passed' if good else 'FAILED'))
    return 0 if good else 1


def main(args):
    if args == ['--self-test']:
        return self_test()
    no_value = '--no-value' in args
    args = [a for a in args if a != '--no-value']
    if len(args) < 3 or any(a.startswith('-') for a in args):
        print(__doc__)
        return 2
    objects, names = set(args[0].split(',')), {n.lstrip('/') for n in args[1].split(',')}
    found = {}
    for root in args[2:]:
        if not os.path.isdir(root):
            print('no such folder: ' + root)
            return 2
        for folder, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in ('build', '.git'))
            for f in sorted(files):
                if f.endswith(('.maxpat', '.maxhelp')):
                    try:
                        with open(os.path.join(folder, f), encoding='utf-8', errors='replace') as h:
                            patcher = json.load(h).get('patcher', {})
                    except ValueError:
                        print('unreadable: ' + f)
                        continue
                    for o, m, where in search(patcher, objects, names, no_value):
                        found.setdefault((o, m), []).append(f + where)
    for (o, m), places in sorted(found.items()):
        print('%s  %s  (%d)\n    %s' % (o, m, len(places), '\n    '.join(sorted(set(places))[:8])))
    print('%d messages' % len(found))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
