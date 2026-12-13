#!/usr/bin/env python3
"""Two repairs in the copied patchers of the package (user test 9, 2026-12-13).

Usage:  local_objects.py --check PACKAGE_DIR    exit status 1 if something is wrong
        local_objects.py --self-test

1. ag.map: jmod.ag.granular.livebuffer~ turns its display mode (off, internal, external) into 0, 1, 2 with
   "ag.map @mapping off 0 internal 1 external 2". This object of the author was never published ("ag.map: No such
   object", once per live buffer), so the display mode did nothing. write_map() adds patchers/ag.map.maxpat, an
   abstraction with the same box text: it stores the pairs of @mapping in a coll and looks each word up.
2. "@type array": Jamoma 0.5.7 calls it deprecated, takes decimalArray instead and says so in the Max Console, five
   times when the demo opens. fix_array() writes decimalArray, which is what ran anyway.
"""
import json
import os
import re
import sys
import tempfile

MAP = 'ag.map.maxpat'
ARRAY = re.compile(r'(@type )array\b')


def map_patcher():
    boxes, lines = [], []

    def box(cls, x, y, w, ins=1, outs=1, **kw):
        boxes.append({'box': dict({'id': f'obj-{len(boxes) + 1}', 'maxclass': cls, 'numinlets': ins, 'numoutlets': outs,
                                   'patching_rect': [float(x), float(y), float(w), 22.0]},
                                  **({'outlettype': [''] * outs} if outs else {}), **kw)})
        return boxes[-1]['box']['id']

    def cord(a, ao, b, bi):
        lines.append({'patchline': {'source': [a, ao], 'destination': [b, bi]}})
    box('comment', 20, 12, 560, outs=0, text='ag.map @mapping off 0 internal 1 external 2: a word in, its number out')
    box('comment', 20, 34, 560, outs=0, text="Stands in for Adrian Gierakowski's own ag.map, which was never published.")
    word = box('inlet', 40, 80, 30, ins=0, comment='a word of the mapping')
    args = box('newobj', 190, 80, 80, outs=2, text='patcherargs')
    route = box('newobj', 251, 120, 100, ins=2, outs=2, text='route mapping')
    pairs = box('newobj', 251, 160, 80, ins=2, outs=2, text='zl.group 2')
    store = box('newobj', 251, 200, 90, text='prepend store')
    coll = box('newobj', 40, 250, 60, outs=4, text='coll')
    out = box('outlet', 40, 300, 30, outs=0, comment='its number')
    for a, ao, b, bi in ((word, 0, coll, 0), (args, 1, route, 0), (route, 0, pairs, 0), (pairs, 0, store, 0),
                         (store, 0, coll, 0), (coll, 0, out, 0)):
        cord(a, ao, b, bi)
    for b in boxes:
        if b['box']['maxclass'] in ('inlet', 'outlet'):
            b['box']['patching_rect'][3] = 30.0
    return {'patcher': {
        'fileversion': 1,
        'appversion': {'major': 9, 'minor': 0, 'revision': 0, 'architecture': 'x64', 'modernui': 1},
        'classnamespace': 'box', 'rect': [100.0, 100.0, 600.0, 360.0], 'openinpresentation': 0,
        'default_fontsize': 12.0, 'default_fontface': 0, 'default_fontname': 'Arial', 'gridsize': [15.0, 15.0],
        'boxes': boxes, 'lines': lines, 'dependency_cache': [], 'autosave': 0}}


def write_map(out):
    with open(os.path.join(out, 'patchers', MAP), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(map_patcher(), f, indent='\t', ensure_ascii=False)
        f.write('\n')


def _boxes(p):
    for b in p.get('boxes', []):
        yield b['box']
        if isinstance(b['box'].get('patcher'), dict):
            yield from _boxes(b['box']['patcher'])


def _patchers(out):
    for dp, _, fn in os.walk(out):
        for f in sorted(fn):
            if f.endswith(('.maxpat', '.maxhelp')):
                yield os.path.join(dp, f)


def fix_array(out):
    """Returns the number of objects changed."""
    n = 0
    for path in _patchers(out):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        old = n
        for b in _boxes(data.get('patcher', {})):
            t = b.get('text')
            if isinstance(t, str) and t.startswith('jcom.') and ARRAY.search(t):
                b['text'] = ARRAY.sub(r'\1decimalArray', t)
                n += 1
        if n != old:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(data, f, indent='\t', ensure_ascii=False)
                f.write('\n')
    return n


def check(out):
    bad = []
    for path in _patchers(out):
        with open(path, encoding='utf-8') as f:
            boxes = list(_boxes(json.load(f).get('patcher', {})))
        name = os.path.relpath(path, out)
        for b in boxes:
            t = str(b.get('text', ''))
            if t.startswith('jcom.') and ARRAY.search(t):
                bad.append(f'{name}: {t[:60]}: deprecated type array')
            if t.split()[:1] == ['ag.map'] and b.get('maxclass') == 'newobj' \
                    and not os.path.isfile(os.path.join(out, 'patchers', MAP)):
                bad.append(f'{name}: ag.map, but no patchers/{MAP}')
    return bad


def self_test():
    errors = []
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'patchers'))
        p = {'patcher': {'boxes': [{'box': {'maxclass': 'newobj', 'text': t}} for t in (
            'ag.map @mapping off 0', 'jcom.return a @type array @x 1', 'jcom.return b @type arrayOther')]}}
        with open(os.path.join(d, 'patchers', 'a.maxpat'), 'w') as f:
            json.dump(p, f)
        if len(check(d)) != 2:
            errors.append(f'old state: {check(d)}')
        write_map(d)
        if fix_array(d) != 1 or check(d):
            errors.append(f'after the fix: {check(d)}')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) != 2 or argv[0] != '--check' or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    bad = check(argv[1])
    for b in bad:
        print(b)
    print(f'local objects: {len(bad)} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
