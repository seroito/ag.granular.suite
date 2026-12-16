#!/usr/bin/env python3
"""Assemble the Max package `ag.granular.suite` from this repository.

Usage:  scripts/make_package.py [--samples DIR] [--videos DIR] [OUT]    (default OUT: build/package/ag.granular.suite)

--samples DIR  the demo's samples (downloaded from the link in Readme.md, not in this repository): copied
               into OUT/media/samples. Max searches a package's media/ folder with its subfolders, so the
               bare file names in jmod.ag.granular.engine~/example_sample_collection.txt are found. A folder
               of the user's own in the package's patchers/ was left out of Max's file database (user test 5,
               2026-12-10: "cannot open audio file", reason not found). Every name in the collection file is
               checked; missing ones are listed.

--videos DIR   the author's tutorial videos (the user's own copies, not in this repository): copied into
               OUT/media/videos, and the dead web links to them open these files (scripts/local_videos.py).

Why: Max searches only a package's standard folders (patchers/, help/, externals/, media/ ...), not other
top-level folders. A copy of this repository in Packages leaves the module folders jmod.ag.granular.* off
the search path, and the demo's bpatchers print "bpatcher: error loading patcher jmod.ag.granular.*"
(user test 2, 2026-12-09; seen in Max's file database). The repository and its patchers stay unchanged;
this script only copies (user's decision: a package script). In the copies, module labels on jcom.ui get
the background behind them and, if they have none, Jamoma's black text (`color_labels`; Max 9 themes draw
unset labels light on light, and black alone would not read on the dark editing background).
Windows that would open partly off the screen are moved onto it (top >= 100, left >= 60), and thispatcher objects lose
their saved Mac window state (`fix_windows`). Every thispatcher that gets "front" gets a hidden jcom.place (Jamoma057) left of it,
so the window opens on the display of its parent window (`place_windows`).

Layout:
  extras/     ag.granular.suite.maxpat, the start page (Max's Extras menu, Package Manager's Launch button)
  examples/   the two demo patchers
  icon.png, media/ag.granular.suite.logo.png   logo (scripts/make_logo.py)
  patchers/   every module folder (jmod.ag.granular.*, jmod.ag.presetmixpad,
              jmod.Zfreeverb~) with presets (.xml), html, text files, abstractions and example sounds;
              misc/fx_routing_cuelist.txt
  help/       *.maxhelp of the modules: jmod.ag.presetmixpad's own, the others written by scripts/module_docs.py
              (the module in a bpatcher, its HTML page, video tutorials, the demo)
  docs/refpages/ag.granular.suite/   <module>.maxref.xml for the 8 modules (scripts/module_docs.py, from
              the module's Jamoma HTML page and patcher); jcom.ui's "Open Reference Page" opens them
  interfaces/ ag.granular.suite-obj-qlookup.json: the modules in Max 9's autocomplete and object browser
              (scripts/module_docs.py)
  styles/     ag.granular.suite.maxstyle: the fixed light look, the same in every Max theme (every patcher
              copy gets this style, a light page and dark text in its object boxes: check_light_style.py)
  License.txt, Readme.md, package-info.json
Left out: Mac-only binaries (*.mxo), C sources and Xcode projects (dependencies/, freeverb~ sources), the
randdist help (part of CNMAT Externals), scripts/, notes/, externals/ (build sources).
Needed beside it in Packages: Jamoma057, FTM 2.6 (64-bit), CNMAT Externals with randdist; freeverb~ only
for jmod.Zfreeverb~.

Then copy OUT into Max 9's Packages folder (Documents/Max 9/Packages) and remove any other copy of the
suite there, so no name is twice on the search path.
"""
import importlib.util
import json
import re
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULES = ('jmod.ag.granular.control', 'jmod.ag.granular.engine~', 'jmod.ag.granular.livebuffer~',
           'jmod.ag.granular.livebuffer.display', 'jmod.ag.granular.modulate', 'jmod.ag.granular.play',
           'jmod.ag.granular.record', 'jmod.ag.presetmixpad')
LIVE_DEMO = 'ag.granular.suite.demo.all+live.maxpat'
LOGO = 'ag.granular.suite.logo.png'
FREEVERB = os.path.join('misc', 'jmod.Zfreeverb~_from_Jamoma_UserLib_Z')
KEEP = ('.maxpat', '.maxhelp', '.xml', '.html', '.txt', '.wav', '.aif', '.aiff', '.js', '.png', '.jpg')

PACKAGE_INFO = {
    "name": "ag.granular.suite",
    "displayname": "ag.granular.suite (Max 9 fork)",
    "version": "1.0.0",
    "author": "Adrian Gierakowski",
    "authors": ["Adrian Gierakowski"],
    "description": "Granular synthesis modules for Max (2014), packaged for Max 9. Needs the Jamoma057, "
                   "FTM and CNMAT Externals packages.",
    "tags": ["granular", "jamoma", "ftm"],
    "homepatcher": "ag.granular.suite.maxpat",
    "extends": "",
    "extensible": 0,
    "package_extra": {"copyright": "Copyright (c) Adrian Gierakowski"},
    "max_version_min": "9.0",
    "max_version_max": "none",
    "os": {"windows": {"platform": ["x64"], "min_version": "10"}},
    "filetype": "package",
    "website": "https://github.com/adrian-gierakowski/ag.granular.suite",
}


UI_DEFAULT = [0.933, 0.933, 0.933, 1.0]     # jcom.ui's bgcolor default


def _opaque(color):
    return isinstance(color, list) and len(color) == 4 and color[3] >= 1.0


def _light(color):
    return 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2] >= 0.5


def _overlaps(box, boxes):
    """True if box overlaps (more than 1 pixel each way) another box shown in presentation, other than the
    backgrounds it sits on (jcom.ui, panel). Same rule as JamomaCore-0.5.7 port-tools/check_label_colors.py."""
    r = box.get('presentation_rect')
    if not r:
        return False
    for o in boxes:
        q = o.get('presentation_rect')
        if o is box or not o.get('presentation') or not q or o.get('maxclass') in ('jcom.ui', 'panel'):
            continue
        if min(r[0] + r[2], q[0] + q[2]) - max(r[0], q[0]) > 1 and min(r[1] + r[3], q[1] + q[3]) - max(r[1], q[1]) > 1:
            return True
    return False


def color_labels(patcher):
    """Give module labels on jcom.ui their own colours; returns how many. Same rule as
    port-tools/check_label_colors.py in JamomaCore-0.5.7: a comment shown in presentation, on jcom.ui,
    without a bgcolor, and without its own light textcolor. It gets the background actually behind it
    (jcom.ui's bgcolor if opaque, else the patcher's, else jcom.ui's default 0.933 grey), so it also reads
    on Max 9's dark editing background, and, if it has no textcolor, black (white on a dark background).
    Max 5 drew such comments black; Max 9 takes the theme's text colour, which with a dark theme is light
    grey on jcom.ui's light grey (user test 4, 2026-12-10)."""
    boxes = [b['box'] for b in patcher.get('boxes', [])]
    uis = []
    for b in boxes:
        r = b.get('presentation_rect') or b.get('patching_rect')
        if b.get('maxclass') == 'jcom.ui' and r:
            bg = b.get('bgcolor') if _opaque(b.get('bgcolor')) else \
                 patcher.get('bgcolor') if _opaque(patcher.get('bgcolor')) else UI_DEFAULT
            uis.append((r, list(bg)))
    n = 0
    for b in boxes:
        if 'patcher' in b:
            n += color_labels(b['patcher'])
        if b.get('maxclass') != 'comment' or not b.get('presentation') or 'bgcolor' in b:
            continue
        if 'textcolor' in b and _light(b['textcolor']):
            continue
        x, y = (b.get('presentation_rect') or [0, 0])[:2]
        for r, bg in uis:
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]:
                # a label over another box gets no background, which would cover that box (Max 5 drew labels
                # transparent; user test 7: /mixpad "column:" and "ROWS:" hid their number boxes)
                if not _overlaps(b, boxes):
                    b['bgcolor'] = list(bg)
                if 'textcolor' not in b:
                    b['textcolor'] = [0.0, 0.0, 0.0, 1.0] if _light(bg) else [1.0, 1.0, 1.0, 1.0]
                n += 1
                break
    return n


TOP, LEFT, RIGHT, BOTTOM = 100.0, 60.0, 1870.0, 1000.0


def _placed(r):
    """The window rectangle r, moved onto a 1920 x 1080 display with room for Max's tool bars and frame."""
    return [max(min(r[0], RIGHT - r[2]), LEFT), max(min(r[1], BOTTOM - r[3]), TOP), r[2], r[3]]


def _saved_window_state(box):
    """A thispatcher whose saved list replays a window state (window size, flags, savewindow) at load."""
    t = box.get('text')
    return (box.get('maxclass') == 'newobj' and isinstance(t, str) and t.split()[:1] == ['thispatcher']
            and any(x in ('window', 'savewindow') for x in box.get('save', [])))


def fix_windows(patcher, window=True):
    """Same rule as JamomaCore-0.5.7 port-tools/check_windows.py: a window saved on a Mac at top 44 has
    its title bar above the screen on Windows and cannot be moved (user test 6, 2026-12-11: the +
    subpatcher in /control and /modulate). Windows get top >= 100, left >= 60 (at left 0 Max's
    tool bar lay on the display to the left, test 9) and end on the display; thispatcher objects lose
    their saved window state. Returns (windows moved, saved states removed)."""
    moved = states = 0
    d = patcher.get('defrect')      # Max 5's default rectangle wins over rect in Max 9 (test 10)
    r = d if isinstance(d, list) and len(d) == 4 and d[2] > 0 and d[3] > 0 else patcher.get('rect')
    if window and isinstance(r, list) and len(r) == 4 and (_placed(r) != r or patcher.get('rect') != r):
        patcher['rect'] = _placed(r)
        if 'defrect' in patcher:
            patcher['defrect'] = _placed(r)
        moved += 1
    for b in patcher.get('boxes', []):
        b = b.get('box', {})
        if _saved_window_state(b):
            b['save'] = ['#N', 'thispatcher', ';', '#Q', 'end', ';']
            states += 1
        if isinstance(b.get('patcher'), dict):
            m, s = fix_windows(b['patcher'], window=b.get('maxclass') != 'bpatcher')
            moved += m
            states += s
    return moved, states


# Windows brought up with thispatcher "front" open at the saved position, on the main display; Jamoma057's
# jcom.place (left of the thispatcher, Max sends right to left, so it runs after the window is open) moves
# the window to its parent window's display. Same rule as JamomaCore-0.5.7 port-tools/check_window_place.py
# (user's request 2026-12-11, after lp.mrsnorris did this in their LitterPower fork).
def _words(box):
    t = box.get('text')
    return t.split() if isinstance(t, str) else []


def _sends_front(box, outlet, depth=0):
    """True if outlet `outlet` of box sends the message front (message box, trigger argument, or a
    subpatcher outlet fed by one)."""
    w = _words(box)
    if box.get('maxclass') == 'message':
        text = box.get('text') if isinstance(box.get('text'), str) else ''
        return any(part.split()[:1] == ['front'] for part in text.split(';')[0].split(','))
    if w and w[0] in ('t', 'trigger'):
        return outlet < len(w) - 1 and w[1 + outlet] == 'front'
    sub = box.get('patcher')
    if isinstance(sub, dict) and box.get('maxclass') != 'bpatcher' and depth < 8:
        bs = {b['box']['id']: b['box'] for b in sub.get('boxes', [])}
        outs = sorted((b for b in bs.values() if b.get('maxclass') == 'outlet'),
                      key=lambda b: (b.get('patching_rect') or [0])[0])
        if outlet >= len(outs):
            return False
        oid = outs[outlet]['id']
        return any(l['patchline']['destination'][0] == oid and l['patchline']['source'][0] in bs
                   and _sends_front(bs[l['patchline']['source'][0]], l['patchline']['source'][1], depth + 1)
                   for l in sub.get('lines', []))
    return False


def place_windows(patcher):
    """Add a hidden jcom.place left of every thispatcher that gets front, fed by the same outlet.
    Returns the number added."""
    added = 0
    bs = {b['box']['id']: b['box'] for b in patcher.get('boxes', [])}
    lines = [l['patchline'] for l in patcher.get('lines', [])]
    for l in list(lines):
        dst, src = bs.get(l['destination'][0]), bs.get(l['source'][0])
        if not dst or not src or _words(dst)[:1] != ['thispatcher'] or not _sends_front(src, l['source'][1]):
            continue
        r = dst.get('patching_rect') or [0, 0, 0, 0]
        if any(m['source'] == l['source'] and _words(bs.get(m['destination'][0], {}))[:1] == ['jcom.place']
               and (bs[m['destination'][0]].get('patching_rect') or [0])[0] < r[0] for m in lines):
            continue
        x = r[0] - 80.0 if r[0] >= 80.0 else 0.0
        if x >= r[0]:
            print(f'warning: thispatcher {dst.get("id")} at x {r[0]}: no room for jcom.place left of it')
            continue
        n = max([int(i[4:]) for i in bs if re.fullmatch(r'obj-\d+', i)] + [0]) + 1
        box = {'id': f'obj-{n}', 'maxclass': 'newobj', 'text': 'jcom.place', 'hidden': 1,
               'numinlets': 1, 'numoutlets': 0, 'patching_rect': [x, r[1], 70.0, 22.0]}
        patcher['boxes'].append({'box': box})
        bs[box['id']] = box
        line = {'source': list(l['source']), 'destination': [box['id'], 0]}
        patcher['lines'].append({'patchline': line})
        lines.append(line)
        added += 1
    for b in bs.values():
        if isinstance(b.get('patcher'), dict):
            added += place_windows(b['patcher'])
    return added


def fix_package_patchers(out):
    """Apply color_labels and fix_windows to every copied patcher and help file (the originals stay
    unchanged). Returns {'labels', 'windows', 'states', 'files'}."""
    c = dict(labels=0, windows=0, states=0, placed=0, files=0)
    for dp, dn, fn in os.walk(out):
        for f in fn:
            if not f.endswith(('.maxpat', '.maxhelp')):
                continue
            path = os.path.join(dp, f)
            try:
                with open(path, encoding='utf-8') as fh:
                    data = json.load(fh)
            except ValueError:
                continue
            p = data.get('patcher', {})
            old = p.get('dependency_cache')
            p['dependency_cache'] = []       # 2014 paths of the author's Mac; Max finds the files by name
            n = color_labels(p)
            m, s = fix_windows(p)
            pl = place_windows(p)
            if n or m or s or pl or old:
                with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                    json.dump(data, fh, indent='\t', ensure_ascii=False)
                    fh.write('\n')
                c['labels'] += n
                c['windows'] += m
                c['states'] += s
                c['placed'] += pl
                c['files'] += 1
    return c


def copy_module(src, dst, helps):
    """Copy a module folder: patchers and their files to patchers/, .maxhelp to help/."""
    n = 0
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if not d.endswith(('.mxo', '.xcodeproj', 'CVS', 'build')) and 'freeverb~1.2.2' not in d]
        for f in fn:
            if not f.endswith(KEEP):
                continue
            s = os.path.join(dp, f)
            if f.endswith('.maxhelp'):
                d = os.path.join(helps, f)
            else:
                d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            n += 1
    return n


def copy_samples(src, out):
    """Copy the demo's samples into media/samples; return the collection names that are missing."""
    dst = os.path.join(out, 'media', 'samples')
    n = 0
    for dp, dn, fn in os.walk(src):
        for f in fn:
            if f.lower().endswith(('.wav', '.aif', '.aiff', '.txt')):
                d = os.path.join(dst, os.path.relpath(os.path.join(dp, f), src))
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copy2(os.path.join(dp, f), d)
                n += 1
    have = {f for _, _, fn in os.walk(dst) for f in fn}
    with open(os.path.join(ROOT, 'jmod.ag.granular.engine~', 'example_sample_collection.txt'), encoding='latin-1') as fh:
        want = re.findall(r'^#mess 2 row \d+ "([^"]+)"', fh.read(), re.M)
    print(f'media/samples: {n} files; collection names: {len(want)}, missing: {len([w for w in want if w not in have])}')
    return [w for w in want if w not in have]



def is_own_package(folder, name):
    """True if FOLDER is missing, empty, or a package whose package-info.json carries NAME (every Max 9 package
    has a package-info.json, so the file alone proves nothing; its name does). Guards the deletes below."""
    if not os.path.isdir(folder) or not os.listdir(folder):
        return True
    try:
        with open(os.path.join(folder, 'package-info.json'), encoding='utf-8') as f:
            return json.load(f).get('name') == name
    except (OSError, ValueError, AttributeError):
        return False


def make_launcher(out, docs):
    """Launch patcher (Extras menu, Package Manager), logo and icon: scripts/package_layout.py, the same file as in
    JamomaCore-0.5.7 port-tools. The logo is drawn by scripts/make_logo.py."""
    spec = importlib.util.spec_from_file_location('package_layout', os.path.join(ROOT, 'scripts', 'package_layout.py'))
    layout = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(layout)
    layout.write(out, PACKAGE_INFO['homepatcher'], layout.launch(
        'ag.granular.suite', 'Granular synthesis modules by Adrian Gierakowski (2014), packaged for Max 9',
        'Needs the packages Jamoma057, FTM (64-bit) and CNMAT Externals (with randdist). Start with the demo: it '
        'shows all modules connected.', LOGO, [
            ('Start', [('Demo: all modules', docs.DEMO), ('Demo: all modules + live input', LIVE_DEMO)]),
            ('Video tutorials (2011)', [docs.VIMEO[k] for k in docs.VIMEO]),
            ('Help for modules', [(p, p + '.maxhelp') for p, *_ in docs.MODULES.values()])]))
    logo = os.path.join(ROOT, 'scripts', 'assets', LOGO)
    os.makedirs(os.path.join(out, 'media'), exist_ok=True)
    shutil.copy2(logo, os.path.join(out, 'media', LOGO))
    shutil.copy2(logo, os.path.join(out, 'icon.png'))


def main():
    args = sys.argv[1:]
    given = {'--samples': None, '--videos': None}
    while args[:1] and args[0] in given and len(args) >= 2:
        given[args[0]], args = args[1], args[2:]
    samples, videos = given['--samples'], given['--videos']
    for folder in (samples, videos):
        if folder and not os.path.isdir(folder):
            sys.exit(f'{folder} is no folder: nothing built')
    if len(args) > 1 or any(a.startswith('-') for a in args):
        sys.exit(__doc__)   # unknown option or a lone --samples: never taken for the output folder
    out = os.path.abspath(args[0] if args else os.path.join(ROOT, 'build', 'package', 'ag.granular.suite'))
    # OUT is deleted and rebuilt: only a folder this script made (a wrong argument, e.g. the samples folder
    # without --samples, must not be deleted)
    if not is_own_package(out, PACKAGE_INFO['name']):
        sys.exit(f'{out} is not an {PACKAGE_INFO["name"]} package (package-info.json with that name): not deleted')
    shutil.rmtree(out, ignore_errors=True)
    patchers, helps = os.path.join(out, 'patchers'), os.path.join(out, 'help')
    os.makedirs(patchers)
    os.makedirs(helps)

    # demos in examples/, as in Cycling '74's own packages (scripts/package_layout.py); all refer to them by name
    examples = os.path.join(out, 'examples')
    os.makedirs(examples)
    shutil.copy2(os.path.join(ROOT, 'ag.granular.suite.demo.all.maxpat'), examples)
    total = 1
    for m in MODULES:
        n = copy_module(os.path.join(ROOT, m), os.path.join(patchers, m), helps)
        print(f'patchers/{m}: {n} files')
        total += n
    shutil.move(os.path.join(patchers, 'jmod.ag.granular.livebuffer~', LIVE_DEMO), examples)
    n = copy_module(os.path.join(ROOT, FREEVERB), os.path.join(patchers, 'jmod.Zfreeverb~'), helps)
    print(f'patchers/jmod.Zfreeverb~: {n} files (freeverb~ itself is not included)')
    total += n
    os.makedirs(os.path.join(patchers, 'misc'))
    shutil.copy2(os.path.join(ROOT, 'misc', 'fx_routing_cuelist.txt'), os.path.join(patchers, 'misc'))
    total += 1

    if samples:
        for w in copy_samples(samples, out):
            print(f'warning: sample of example_sample_collection.txt missing: {w}')
    # Reference pages and the missing help files of the modules (scripts/module_docs.py)
    spec = importlib.util.spec_from_file_location('module_docs', os.path.join(ROOT, 'scripts', 'module_docs.py'))
    docs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(docs)
    pages, nhelp, added = docs.write(out)
    print(f'docs/refpages/{docs.SUB}: {pages} reference pages ({added} entries newer than the HTML pages); '
          f'help: {nhelp} help files written')
    for problem in docs.check(out):
        print(f'warning: {problem}')

    make_launcher(out, docs)
    # the author's unpublished ag.map and the deprecated type name: scripts/local_objects.py
    spec = importlib.util.spec_from_file_location('local_objects', os.path.join(ROOT, 'scripts', 'local_objects.py'))
    objects = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(objects)
    objects.write_map(out)
    print(f'patchers/{objects.MAP} added; @type array -> decimalArray: {objects.fix_array(out)}')
    for problem in objects.check(out):
        print(f'warning: {problem}')
    if videos:
        spec = importlib.util.spec_from_file_location('local_videos', os.path.join(ROOT, 'scripts', 'local_videos.py'))
        local = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(local)
        copied, links, missing = local.run(out, videos)
        print(f'media/videos: {copied} videos, {links} links repaired')
        for m in missing:
            print(f'warning: video missing in {videos}: {m}')
        for problem in local.check(out):
            print(f'warning: {problem}')
    for f in ('License.txt', 'Readme.md'):
        shutil.copy2(os.path.join(ROOT, f), out)
    # dead links of the demos, module pages and readme: scripts/link_fixes.py (after the videos, whose boxes it uses)
    spec = importlib.util.spec_from_file_location('link_fixes', os.path.join(ROOT, 'scripts', 'link_fixes.py'))
    links = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(links)
    print(f'link fixes: {links.run(out)} files')
    for problem in links.check(out):
        print(f'warning: {problem}')
    # help files after the design guideline: scripts/help_design.py, the same file as in JamomaCore-0.5.7 port-tools
    spec = importlib.util.spec_from_file_location('help_design', os.path.join(ROOT, 'scripts', 'help_design.py'))
    hdesign = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hdesign)
    n, left = hdesign.run(out, fix=True)
    print(f'help design: {n} help files laid out, {len(left)} problems left' + ''.join('\n  ' + x for x in left[:20]))
    spec = importlib.util.spec_from_file_location('live_display', os.path.join(ROOT, 'scripts', 'live_display.py'))
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)
    print(f'live displays: {len(live.run(out, fix=True))} fixed, {len(live.run(out))} left')
    # faults of the original control and modulate modules and of the cue list: scripts/module_fixes.py
    spec = importlib.util.spec_from_file_location('module_fixes', os.path.join(ROOT, 'scripts', 'module_fixes.py'))
    fixes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixes)
    print(f'module fixes: {len(fixes.run(out, fix=True))} done')
    for problem in fixes.run(out):
        print(f'warning: {problem}')
    c = fix_package_patchers(out)
    print(f"module labels on jcom.ui given background and text colour: {c['labels']}; windows moved on "
          f"screen: {c['windows']}; saved window states removed: {c['states']}; jcom.place beside "
          f"thispatcher front: {c['placed']}; in {c['files']} files")
    # The fixed light look: page, object boxes and text the same in every Max theme, as the author drew them
    # (user's choice "B", 2026-12-13): scripts/check_light_style.py, the same file as in JamomaCore-0.5.7 port-tools
    spec = importlib.util.spec_from_file_location('check_light_style',
                                                  os.path.join(ROOT, 'scripts', 'check_light_style.py'))
    light = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(light)
    _, n = light.run(out, PACKAGE_INFO['name'], do_fix=True)
    print(f'fixed light look: {light.summary(n)}')
    # Text readable in every view and every Max 9 theme (WCAG 4.5:1; user test 7): scripts/check_contrast.py,
    # the same file as JamomaCore-0.5.7 port-tools/check_contrast.py (check_restart_prompt.py --suite compares them)
    spec = importlib.util.spec_from_file_location('check_contrast', os.path.join(ROOT, 'scripts', 'check_contrast.py'))
    contrast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contrast)
    contrast.main(['--fix', out])

    # cords these scripts added: right-angled bends, the hidden ones too: scripts/route_cords.py, the same file as in JamomaCore-0.5.7 port-tools
    spec = importlib.util.spec_from_file_location('route_cords', os.path.join(ROOT, 'scripts', 'route_cords.py'))
    cords = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cords)
    cords.run(ROOT, out, True)
    with open(os.path.join(out, 'package-info.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(PACKAGE_INFO, f, indent='\t', ensure_ascii=False)
        f.write('\n')

    names = {}
    for dp, dn, fn in os.walk(out):
        for f in fn:
            if f.endswith(('.maxpat', '.maxhelp', '.txt', '.wav', '.xml')) and dp != out:
                names.setdefault(f, []).append(os.path.relpath(os.path.join(dp, f), out))
    dups = {k: v for k, v in names.items() if len(v) > 1}
    print(f'{out}: {total} files, help: {len(os.listdir(helps))}')
    for k, v in sorted(dups.items()):
        print(f'warning: {k} more than once: {", ".join(v)}')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')   # Windows console: names with ≈
    sys.exit(main())
