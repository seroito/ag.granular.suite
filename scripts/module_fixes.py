#!/usr/bin/env python3
"""Faults of the original /control and /modulate modules and of the demo's cue list, fixed in the package copies.

Usage:  module_fixes.py [--fix] PACKAGE_DIR     exit status 1 if a fault is (still) there
        module_fixes.py --self-test             the originals must fail, a fixed copy must pass

Found 2026-12-14 by reading the modulation part of the demo (play -> modulate -> engine~); all from the author's files
(since 2011), none from the port. make_package.py runs --fix on the copies; the originals stay unchanged.

modulate:  reverse "replace" wrote $revese, an FTM variable nobody defines; the toggle sets $reverse. (The parameter's
           own name, revese/writemode, stays: presets and cues use it.)
           stereo-out "add" and "multiply" took the recorded position as left level + left channel, so "add 0" moved
           output 1 to 2. Now left channel + right level / (left level + right level) = channel + pan.
           translate Hz ms: Max 9 knows the unit hz.
both:      send2-level with a gain other than 0 or 1 was send1-level * gain, and send1-level had the gain already.
           trigger/play/speedTranspose: the number box and the player listened to other names (speedTrans).
           all/list/multislider/view/step/min did not reach length and gain.
cue list:  /modulate/grain/window/p1/writemode 2 (multiply) with a value of 0 took the attack off every recorded grain;
           0 (bypass) as in the module's default preset, where the author corrected it (commit 4b28fbb).
           Cues 14 to 19 are the only ones with send levels and a gain other than 1. Their send2-level was in effect
           send1-level * gain * gain, all random for each grain. It stays random; its values are multiplied so that send 2
           is as loud on average (RMS) as before the fix: see loudness_factor().

presets:   (user test 11, 2026-12-15) /control presets 25 and 26 set <unit>/random/mode for ten units whose patcher deletes
           that parameter (argument 5 of control.unit is 0 or missing): "No message or parameter named ...". All are 0.
           /control: view/highlight is only in preset 1, so every mix with it reported a gap; now in all presets.

General checks for both modules: every FTM variable used is defined, every r #0/... .from has its s.
"""
import json
import math
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTROL, MODULATE = 'jmod.ag.granular.control', 'jmod.ag.granular.modulate'
CUES = 'fx_routing_cuelist.txt'
PAN = '($gr.params.fvec[14] + ($gr.params.fvec[15] / ($gr.params.fvec[13] + $gr.params.fvec[15] + 0.000001)))'
OLD_PAN = '($gr.params.fvec[13] + $gr.params.fvec[14])'
BOTH = (('_($send2-level = $send1-level * $gain);', '_($send2-level = $send2-level * $gain);'),
        ('s #0/trigger/play/speedTrans.from', 's #0/trigger/play/speedTranspose.from'),
        ('jcom.oscroute /on /speed /segment /speedTrans', 'jcom.oscroute /on /speed /segment /speedTranspose'))
TEXTS = {CONTROL: BOTH,
         MODULATE: BOTH + (('_($gr.params.fvec[12] = $revese);', '_($gr.params.fvec[12] = $reverse);'),
                           (f'_($stereo-out += {OLD_PAN})', f'_($stereo-out += {PAN})'),
                           (f'_($stereo-out *= {OLD_PAN})', f'_($stereo-out *= {PAN})'),
                           ('translate Hz ms', 'translate hz ms'))}
VIEW_MIN = 'jcom.message all/list/multislider/view/step/min '
VIEW_BOXES = (('gain', [829.0, 665.0]), ('length', [1029.0, 665.0]))
# send2-level factor of the cues, loudness_factor(largest random deviation)
CUE_FACTORS = {**{f'random_fx{n}': 4.0125 for n in (14, 15)}, **{f'random_fx{n}': 3.2369 for n in (16, 17, 18, 19)}}
SCALED = ('list/values', 'offset', 'random/maxdev')
P1 = re.compile(r'(/modulate/grain/window/p1/writemode) 2\b')
PRESET = re.compile(r"<preset number='(\d+)'.*?</preset>", re.S)
RANDOM_MODE = re.compile(r"[ \t]*<item name='([^'/]+)/random/mode'[^\n]*\n")
HIGHLIGHT = re.compile(r"[ \t]*<item name='view/highlight'[^\n]*\n")
LOCAL = {'row', 'index', 'idx', 'self', 'x'}        # FTM's own names and variables set inside an expression


def loudness_factor(maxdev, n=20000):
    """Factor k for send2-level in cues 14 to 19: RMS of (k * level) * gain = RMS of level * gain * gain.
    Both are a list value 1, 2, 3 (weights 1:2:3) + offset (gain 0.6, level 1) + round((2 B - 1) * maxdev), B ~ beta(1, 2)."""
    def values(offset, k=1.0):
        steps = {}
        for i in range(n):
            s = math.floor((2 * (1 - math.sqrt(1 - (i + .5) / n)) - 1) * maxdev * k + .5)
            steps[s] = steps.get(s, 0) + 1 / n
        return [(v / 6 * p, k * (v + offset) + s) for v in (1, 2, 3) for s, p in steps.items()]

    def moment(d, e):
        return sum(p * x ** e for p, x in d)
    gain = values(.6)
    want = moment(values(1.), 2) * moment(gain, 4) / moment(gain, 2)
    lo, hi = .5, 8.
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if moment(values(1., mid), 2) < want else (lo, mid)
    return (lo + hi) / 2


def text(box):
    t = box.get('text', '')
    return t[0] if isinstance(t, list) and len(t) == 1 else ' '.join(map(str, t)) if isinstance(t, list) else str(t)


def boxes(p, args=None):
    """Every box with its patcher and the arguments of the bpatcher around it."""
    for b in (b['box'] for b in p.get('boxes', [])):
        yield p, b, args
        if isinstance(b.get('patcher'), dict):
            yield from boxes(b['patcher'], b.get('args') if b['maxclass'] == 'bpatcher' else args)


def module(p, name, fix):
    bad = []
    texts = [text(b) for _, b, _ in boxes(p)]
    for old, new in TEXTS[name]:
        if not {old, new} & set(texts):
            bad.append(f'{name}: neither "{old[:60]}" nor its correction found')
    for _, b, _ in boxes(p):
        for old, new in TEXTS[name]:
            if text(b) == old:
                bad.append(f'{name}: {old}')
                if fix:
                    b['text'] = [new] if isinstance(b['text'], list) else new
    for q, b, _ in list(boxes(p)):
        if not text(b).startswith(VIEW_MIN):
            continue
        have = {text(c['box']) for c in q['boxes']}
        for unit, pos in VIEW_BOXES:
            s = f's #0/{unit}/list/multislider/view/step/min.to'
            if s in have:
                continue
            bad.append(f'{name}: all/.../view/step/min does not reach {unit}')
            if fix:
                like = next(c['box'] for c in q['boxes'] if text(c['box']).startswith('s #0/position/list/multislider/view/'))
                n = max(int(c['box']['id'][4:]) for c in q['boxes']) + 1
                q['boxes'].append({'box': {**like, 'id': f'obj-{n}', 'text': s,
                                           'patching_rect': pos + like['patching_rect'][2:]}})
                q['lines'].append({'patchline': {'source': [b['id'], 1], 'destination': [f'obj-{n}', 0]}})
    return bad


def names(p, name):
    """Undefined FTM variables; r #0/... .from without its s."""
    defined, used, sent, received = set(), set(), set(), set()
    for _, b, args in boxes(p):
        def sub(t):
            for i, a in enumerate(args or [], 1):
                t = t.replace(f'#{i}', str(a))
            return t.replace('\\', '')
        t, w = sub(text(b)), sub(text(b)).split()
        if b['maxclass'] == 'ftm.object':
            defined.add(sub(str(b.get('name') or b.get('varname') or '')).lstrip('$'))
        if b['maxclass'] == 'comment' or not w:
            continue
        used.update(re.findall(r'\$([A-Za-z_][\w.%~-]*(?:\+off)?)', t))
        if len(w) > 1 and w[0] in ('s', 'send'):
            sent.add(w[1])
        if len(w) > 1 and w[0] in ('r', 'receive') and w[1].endswith('.from'):
            received.add(w[1])
    return ([f'{name}: FTM variable ${v} is not defined' for v in sorted(used - defined - LOCAL)]
            + [f'{name}: r {r}: nothing sends it' for r in sorted(received - sent)])


def units_without_mode(p):
    """Units of control.unit.maxpat that delete their random/mode parameter: argument 5 is 0 or missing."""
    units = [b.get('args') or [] for _, b, _ in boxes(p) if b.get('name') == 'control.unit.maxpat']
    return {a[1] for a in units if len(a) > 1 and not (len(a) > 4 and a[4])}


def presets(xml, name, without_mode, fix):
    """The preset file of a module: no item for a deleted parameter, view/highlight in all presets or in none."""
    bad = []
    line = HIGHLIGHT.search(xml)

    def one(m):
        t = m.group(0)
        for u in RANDOM_MODE.findall(t):
            if u in without_mode:
                bad.append(f'{name}.xml: preset {m.group(1)}: {u}/random/mode does not exist')
        t = RANDOM_MODE.sub(lambda i: '' if i.group(1) in without_mode else i.group(0), t)
        if line and not HIGHLIGHT.search(t):
            bad.append(f'{name}.xml: preset {m.group(1)}: view/highlight of preset 1 is missing')
            end = t.rindex('</preset>')
            start = t.rindex('\n', 0, end) + 1
            t = t[:start] + line.group(0) + t[start:]
        return t
    new = PRESET.sub(one, xml)
    return bad, new if fix else xml


def cues(lines, fix):
    """The cue list; scaled values carry no mark, so the level 1 2 3 of the original is what counts as unfixed."""
    bad, cue, out = [], None, []
    for line in lines:
        m = re.search(r'CUE\s+"([^"]+)"', line)
        cue = m.group(1) if m else cue
        if P1.search(line):
            bad.append(f'{CUES}: {cue}: modulate takes the attack off (p1 multiply by 0)')
            if fix:
                line = P1.sub(r'\1 0', line)
        m = re.match(r'(\s*/control/send2-level/(\S+) )(.*?)(\s*)$', line)
        if m and cue in CUE_FACTORS and m.group(2) in SCALED:
            v = [float(x) for x in m.group(3).split()]
            if all(x == round(x) for x in v):
                bad.append(f'{CUES}: {cue}: send2-level/{m.group(2)} not matched to the corrected gain')
                if fix:
                    line = m.group(1) + ' '.join(f'{x * CUE_FACTORS[cue]:.6f}' for x in v) + m.group(4)
        out.append(line)
    return bad, out


def run(root, fix=False):
    bad, found = [], set()
    for dp, _, fn in os.walk(root):
        for f in fn:
            path = os.path.join(dp, f)
            name = f[:-7] if f.endswith('.maxpat') else None
            if name in TEXTS:
                found.add(f)
                with open(path, encoding='utf-8') as fh:
                    data = json.load(fh)
                b = module(data['patcher'], name, fix)
                if b and fix:
                    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                        json.dump(data, fh, indent='\t', ensure_ascii=False)
                        fh.write('\n')
                bad += b + ([] if fix else names(data['patcher'], name))
                xml = os.path.join(dp, name + '.xml')
                if not os.path.isfile(xml):
                    bad.append(f'{name}.xml not found beside its patcher')
                    continue
                with open(xml, encoding='iso-8859-1', newline='') as fh:
                    old = fh.read()
                b, new = presets(old, name, units_without_mode(data['patcher']), fix)
                if new != old:
                    with open(xml, 'w', encoding='iso-8859-1', newline='') as fh:
                        fh.write(new)
                bad += b
            elif f == CUES:
                found.add(f)
                with open(path, encoding='utf-8', newline='') as fh:
                    b, lines = cues(fh.read().split('\n'), fix)
                if b and fix:
                    with open(path, 'w', encoding='utf-8', newline='') as fh:
                        fh.write('\n'.join(lines))
                bad += b
    return bad + [f'{f} not found' for f in sorted({f'{m}.maxpat' for m in TEXTS} | {CUES}) if f not in found]


def self_test():
    errors = []

    def want(ok, what):
        if not ok:
            errors.append(what)
    with tempfile.TemporaryDirectory() as tmp:
        for m in TEXTS:
            shutil.copy(os.path.join(ROOT, m, m + '.maxpat'), tmp)
            shutil.copy(os.path.join(ROOT, m, m + '.xml'), tmp)
        shutil.copy(os.path.join(ROOT, 'misc', CUES), tmp)
        old = run(tmp)
        for what in ('$revese is not', 'speedTranspose.from: nothing', 'does not reach gain', '$send1-level * $gain',
                     'translate Hz', 'preset 25: delay/random/mode', 'preset 26: transposition/random/mode',
                     'control.xml: preset 2: view/highlight',
                     'random_fx19: send2-level/offset', 'random_fx19: modulate'):
            want(any(what in x for x in old), f'the originals pass: {what}')
        with open(os.path.join(tmp, CUES)) as fh:
            before = fh.read().split('\n')
        run(tmp, fix=True)
        left = run(tmp)
        want(not left, f'left after the fix: {left[:5]}')
        want(not any('length/random/mode' in x for x in old), 'length/random/mode exists and is reported')
        for m in TEXTS:
            def items(folder):
                with open(os.path.join(folder, m + '.xml'), encoding='iso-8859-1') as fh:
                    return {p.group(1): re.findall(r'<item.*', p.group(0)) for p in PRESET.finditer(fh.read())}
            a, b = items(os.path.join(ROOT, m)), items(tmp)
            for n in a:
                kept = [x for x in a[n] if 'view/highlight' not in x and x in b[n]]
                gone = [x for x in a[n] if x not in b[n]]
                want(list(a) == list(b) and len(kept) + 1 == len(b[n]) and all('/random/mode' in x for x in gone)
                     and len(gone) == (10 if m == CONTROL and n in ('25', '26') else 0), f'{m} preset {n}: other items changed')
        with open(os.path.join(tmp, CUES)) as fh:
            after = fh.read().split('\n')
        changed = sum(a != b for a, b in zip(before, after))
        want(len(before) == len(after) and changed == 19 + 6 * 3, f'{changed} cue lines changed, not 37')
        want(not run(tmp, fix=True), 'a second --fix changes something')
        want(run(os.path.join(tmp, 'none')), 'an empty folder passes')
    for maxdev, cue in ((3., 'random_fx14'), (1., 'random_fx16')):
        want(abs(loudness_factor(maxdev) - CUE_FACTORS[cue]) < 2e-3, f'{cue}: factor {loudness_factor(maxdev)}')
    for channel, pan, gain in ((1, 0, 1), (1, .25, 1), (3, .5, .5), (2, .75, 4.6), (2, 0, -1.4)):
        left, right = (1 - pan) * gain, pan * gain
        want(abs(channel + right / (left + right + 1e-6) - channel - pan) < 1e-5, f'pan of {channel + pan}')
    print(f'self-test: {len(errors)} failed')
    print('\n'.join(errors), end='\n' if errors else '')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    fix = argv[:1] == ['--fix']
    args = argv[1:] if fix else argv
    if len(args) != 1 or args[0].startswith('-') or not os.path.isdir(args[0]):
        sys.exit(__doc__)
    if fix:
        print(f'{len(run(args[0], fix=True))} fixed')
    bad = run(args[0])
    print('\n'.join(bad + [f'{len(bad)} problems']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
