#!/usr/bin/env python3
"""The waveforms of the live demo fill their displays in the package copy (user test 10, 2026-12-13).

Usage:  live_display.py [--fix] PACKAGE_DIR     exit status 1 if a display is (still) wrong
        live_display.py --self-test

The livebuffer display is drawn by one ftm.editor of 123 x 101 pixels, the size of the module's own window. The demo
(p LIVE_BUFFERS) shows the same module in two larger frames, 628 x 179 and 927 x 211: the waveform filled a corner, the
rest stayed grey. Now the waveform is as large as the first frame allows and the second frame has the same size.
make_package.py runs --fix on the copies; the originals and the FTM package stay unchanged.
"""
import json
import os
import sys

MODULE = 'jmod.ag.granular.livebuffer.display.maxpat'
DEMO = 'ag.granular.suite.demo.all+live.maxpat'
FRAME = (628.0, 179.0)
EDITOR = [3.0, 25.0, FRAME[0] - 6.0, FRAME[1] - 28.0]


def frames(p):
    for b in (b['box'] for b in p.get('boxes', [])):
        if b.get('name') == MODULE:
            yield b
        if isinstance(b.get('patcher'), dict):
            yield from frames(b['patcher'])


def module(p, fix):
    bad = []
    for b in (b['box'] for b in p['boxes']):
        if b['maxclass'] == 'ftm.editor' and b['presentation_rect'] != EDITOR:
            bad.append(f'{MODULE}: waveform {b["presentation_rect"][2]:g} x {b["presentation_rect"][3]:g} in a frame of '
                       f'{FRAME[0]:g} x {FRAME[1]:g}')
            if fix:
                b['presentation_rect'] = list(EDITOR)
                for k in ('rect', 'defrect'):
                    if k in p:
                        p[k] = p[k][:2] + list(FRAME)
    return bad


def demo(p, fix):
    bad = []
    for b in frames(p):
        if tuple(b['patching_rect'][2:]) != FRAME:
            bad.append(f'{DEMO}: {b["id"]} is {b["patching_rect"][2]:g} x {b["patching_rect"][3]:g}')
            if fix:
                b['patching_rect'][2:] = FRAME
    return bad


def run(root, fix=False):
    bad, seen = [], set()
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('build', '.git')]
        for f in fn:
            if f in (MODULE, DEMO):
                seen.add(f)
                path = os.path.join(dp, f)
                with open(path, encoding='utf-8') as fh:
                    data = json.load(fh)
                new = (module if f == MODULE else demo)(data['patcher'], fix)
                if new and fix:
                    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                        json.dump(data, fh, indent='\t', ensure_ascii=False)
                        fh.write('\n')
                bad += new
    return bad + [f'{f}: not found' for f in (MODULE, DEMO) if f not in seen]


def self_test():
    """Counter-test: the originals have both faults; a fixed copy has none."""
    import shutil
    import tempfile
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    errors = [] if len(run(root)) == 2 else [f'originals: {run(root)}']
    with tempfile.TemporaryDirectory() as t:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in ('build', '.git')]
            for f in fn:
                if f in (MODULE, DEMO):
                    shutil.copy(os.path.join(dp, f), t)
        run(t, fix=True)
        if run(t):
            errors.append(f'after the fix: {run(t)}')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    fix = argv[:1] == ['--fix']
    argv = argv[1:] if fix else argv
    if len(argv) != 1 or argv[0].startswith('-') or not os.path.isfile(os.path.join(argv[0], 'package-info.json')):
        print(__doc__)
        return 2
    bad = run(argv[0], fix)
    for x in bad if not fix else []:
        print(x)
    print(f'live displays: {len(bad)} ' + ('fixed' if fix else 'problems'))
    return 1 if bad and not fix else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
