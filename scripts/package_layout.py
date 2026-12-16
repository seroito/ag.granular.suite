#!/usr/bin/env python3
"""The layout of a Max 9 package as Cycling '74 makes it: launch patcher, icon, folders. Builder and check.

Usage:  package_layout.py PACKAGE_DIR       check a built package; exit status 1 when there are problems
        package_layout.py --self-test

Model: only the packages Cycling '74 ships with Max 9 (resources/packages: BEAP, jit.mo, Jitter Tools, Node for Max,
RNBO, Vizzie, ableton-dsp, max-mxj, mira ...; user, 2026-12-13) and the user guide's page on packages:
  - extras/ holds one launch patcher; Max lists it in the Extras menu, and "homepatcher" in package-info.json names
    the same file (the Package Manager's Launch button);
  - demos are in examples/, pictures and sounds in media/, help in help/, what patchers load in patchers/;
  - icon.png (square) in the package folder for the Package Manager;
  - package-info.json: "extends" "", "extensible" 0, and "package_extra": {"forcerestart": 1} for a package with
    extensions (RNBO).
launch() builds the launch patcher: logo, title, what the package needs, and buttons in two columns that open
patchers and help files by name (Jamoma057's jcom.place: like pcontrol's "load", but on the display of the start
page and not larger than it; user test 9) or web pages. Both packages need Jamoma057 anyway. One look for both packages.
The ag.granular.suite has an identical copy of this file in scripts/.
"""
import json
import os
import struct
import sys

# folders Max 9 knows (user guide, "packages"), styles (RNBO) and licenses (third-party licences, not for Max)
FOLDERS = {'clippings', 'code', 'collections', 'default-definitions', 'default-settings', 'devices', 'docs',
           'examples', 'extensions', 'externals', 'extras', 'fonts', 'help', 'init', 'interfaces', 'java-classes',
           'javascript', 'jsextensions', 'jsui', 'licenses', 'media', 'misc', 'object-icons', 'object-prototypes',
           'patchers', 'projects', 'snippets', 'source', 'styles', 'support', 'templates'}
WIDTH, COLUMN, MARGIN = 680.0, 304.0, 24.0


def launch(title, subtitle, needs, logo, sections):
    """A patcher (dict) from sections = [(heading, [(button text, 'file.maxpat' or 'https://...'), ...]), ...];
    sections go left, right, left, right ..."""
    boxes, lines, hidden = [], [], []

    def box(cls, rect, **kw):
        b = dict({'id': f'obj-{len(boxes) + 1}', 'maxclass': cls, 'patching_rect': rect, 'numinlets': 1,
                  'numoutlets': 0}, **kw)
        boxes.append({'box': b})
        if b.get('hidden'):
            hidden.append(b)
        return b['id']

    def cord(a, b):
        lines.append({'patchline': {'source': [a, 0], 'destination': [b, 0], 'hidden': 1}})

    text_x = MARGIN + 84
    box('fpic', [MARGIN, 20.0, 68.0, 68.0], pic=logo, autofit=1, numoutlets=1, outlettype=['jit_matrix'])
    box('comment', [text_x, 22.0, WIDTH - text_x - MARGIN, 34.0], text=title, fontsize=24.0)
    box('comment', [text_x, 58.0, WIDTH - text_x - MARGIN, 22.0], text=subtitle, fontsize=13.0)
    box('comment', [MARGIN, 104.0, WIDTH - 2 * MARGIN, 36.0], text=needs, fontsize=12.0, linecount=2)
    load = box('newobj', [0.0, 0.0, 80.0, 22.0], text='jcom.place', hidden=1)
    web = box('message', [0.0, 0.0, 200.0, 36.0], text=';\rmax launchbrowser $1', numinlets=2, numoutlets=1,
              outlettype=[''], hidden=1)
    y = [160.0, 160.0]
    for k, (heading, buttons) in enumerate(sections):
        c = k % 2
        x = MARGIN + c * (COLUMN + WIDTH - 2 * MARGIN - 2 * COLUMN)
        box('comment', [x, y[c], COLUMN, 24.0], text=heading, fontsize=15.0, fontface=1)
        y[c] += 30.0
        for label, target in buttons:
            b = box('textbutton', [x, y[c], COLUMN, 26.0], text=label, fontsize=13.0, numoutlets=3,
                    outlettype=['', '', 'int'], parameter_enable=0, rounded=4.0)
            url = target.startswith('https://')
            m = box('message', [0.0, 0.0, 300.0, 22.0], text=target if url else f'load {target}', numinlets=2,
                    numoutlets=1, outlettype=[''], hidden=1)
            cord(b, m)
            cord(m, web if url else load)
            y[c] += 32.0
        y[c] += 14.0
    height = max(y) + 4.0
    for n, b in enumerate(hidden):      # hidden helpers below the visible part (seen only while editing)
        r = b['patching_rect']
        b['patching_rect'] = [MARGIN + (n % 2) * 330.0, height + 40.0 + (n // 2) * 40.0, r[2], r[3]]
    return {'patcher': {
        'fileversion': 1,
        'appversion': {'major': 9, 'minor': 0, 'revision': 0, 'architecture': 'x64', 'modernui': 1},
        'classnamespace': 'box', 'rect': [100.0, 100.0, WIDTH, height], 'openinpresentation': 0,
        'default_fontsize': 12.0, 'default_fontface': 0, 'default_fontname': 'Arial', 'gridsize': [15.0, 15.0],
        'enablehscroll': 0, 'enablevscroll': 0, 'boxes': boxes, 'lines': lines, 'dependency_cache': [],
        'autosave': 0}}


def write(pkg, name, patcher):
    """Write the launch patcher as PKG/extras/NAME."""
    os.makedirs(os.path.join(pkg, 'extras'), exist_ok=True)
    with open(os.path.join(pkg, 'extras', name), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(patcher, f, indent='\t', ensure_ascii=False)
        f.write('\n')


def png_size(path):
    with open(path, 'rb') as f:
        h = f.read(24)
    return struct.unpack('>II', h[16:24]) if h[:8] == b'\x89PNG\r\n\x1a\n' else None


def check(pkg):
    """Problems of a built package, as text lines."""
    bad = []
    try:
        with open(os.path.join(pkg, 'package-info.json'), encoding='utf-8') as f:
            info = json.load(f)
    except (OSError, ValueError) as e:
        return [f'package-info.json: {e}']
    for d in sorted(os.listdir(pkg)):
        if os.path.isdir(os.path.join(pkg, d)) and d not in FOLDERS:
            bad.append(f'{d}/: no folder Max 9 knows')
    home = info.get('homepatcher') or ''
    launcher = os.path.join(pkg, 'extras', home)
    if not home or not os.path.isfile(launcher):
        bad.append(f'homepatcher "{home}" is not in extras/')
    icon = os.path.join(pkg, 'icon.png')
    size = png_size(icon) if os.path.isfile(icon) else None
    if not size or size[0] != size[1] or size[0] < 120:
        bad.append(f'icon.png: {size or "missing"} (square PNG of at least 120 pixels)')
    if os.path.isdir(os.path.join(pkg, 'extensions')) and not (info.get('package_extra') or {}).get('forcerestart'):
        bad.append('package-info.json: a package with extensions needs package_extra forcerestart 1')
    for k in ('extends', 'extensible'):
        if k not in info:
            bad.append(f'package-info.json: no "{k}"')
    files = {}
    for dp, dn, fn in os.walk(pkg):
        for f in fn:
            files.setdefault(f, []).append(os.path.relpath(os.path.join(dp, f), pkg))
    for f, where in sorted(files.items()):
        if f.endswith(('.maxpat', '.maxhelp', '.js')) and len(where) > 1:
            bad.append(f'{f} more than once: {", ".join(where)}')
    if os.path.isfile(launcher):
        with open(launcher, encoding='utf-8') as f:
            boxes = [b['box'] for b in json.load(f)['patcher']['boxes']]
        buttons = [b for b in boxes if b['maxclass'] == 'textbutton']
        if not buttons:
            bad.append(f'extras/{home}: no buttons')
        if any(b.get('text') == 'pcontrol' for b in boxes):
            bad.append(f'extras/{home}: pcontrol opens windows on the main display (jcom.place does not)')
        for b in boxes:
            t = str(b.get('text', ''))
            if b['maxclass'] == 'message' and t.startswith('load ') and t[5:] not in files:
                bad.append(f'extras/{home}: opens {t[5:]}, which is not in the package')
            if b['maxclass'] == 'fpic' and b.get('pic') not in files:
                bad.append(f'extras/{home}: picture {b.get("pic")} is not in the package')
    return bad


def self_test():
    import tempfile
    errors = []
    with tempfile.TemporaryDirectory() as d:
        def put(rel, data):
            os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
            with open(os.path.join(d, rel), 'wb') as f:
                f.write(data if isinstance(data, bytes) else data.encode())
        png = b'\x89PNG\r\n\x1a\n' + b'\0\0\0\rIHDR' + struct.pack('>II', 128, 128)
        # the layout before 2026-12-13: demo in patchers/ as homepatcher, no icon, extensions without restart
        put('package-info.json', json.dumps({'homepatcher': 'demo.maxpat'}))
        put('patchers/demo.maxpat', '{}')
        put('extensions/x.mxe64', b'')
        put('stuff/x', b'')
        if len(check(d)) != 6:
            errors.append(f'old layout: {check(d)}')
        put('package-info.json', json.dumps({'homepatcher': 'P.maxpat', 'extends': '', 'extensible': 0,
                                             'package_extra': {'forcerestart': 1}}))
        os.remove(os.path.join(d, 'stuff', 'x'))
        os.rmdir(os.path.join(d, 'stuff'))
        put('icon.png', png)
        put('media/logo.png', png)
        write(d, 'P.maxpat', launch('T', 's', 'n', 'logo.png', [('Start', [('Demo', 'demo.maxpat'),
                                                                          ('Web', 'https://example.org')])]))
        if check(d):
            errors.append(f'new layout: {check(d)}')
        old = launch('T', 's', 'n', 'logo.png', [('Start', [('Demo', 'demo.maxpat')])])
        next(b['box'] for b in old['patcher']['boxes'] if b['box'].get('text') == 'jcom.place')['text'] = 'pcontrol'
        write(d, 'P.maxpat', old)
        if len(check(d)) != 1:
            errors.append(f'pcontrol: {check(d)}')
        write(d, 'P.maxpat', launch('T', 's', 'n', 'no.png', [('Start', [('Demo', 'gone.maxpat')])]))
        if len(check(d)) != 2:
            errors.append(f'dead button and picture: {check(d)}')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) != 1 or argv[0].startswith('-') or not os.path.isdir(argv[0]):
        print(__doc__)
        return 2
    bad = check(argv[0])
    for b in bad:
        print(b)
    print(f'package layout: {len(bad)} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')   # Windows console: names with ≈
    sys.exit(main(sys.argv[1:]))
