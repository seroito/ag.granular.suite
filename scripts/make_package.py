#!/usr/bin/env python3
"""Assemble the Max package `ag.granular.suite` from this repository.

Usage:  scripts/make_package.py [OUT]          (default OUT: build/package/ag.granular.suite)

Why: Max searches only a package's standard folders (patchers/, help/, externals/, media/ ...), not other
top-level folders. A copy of this repository in Packages leaves the module folders jmod.ag.granular.* off
the search path, and the demo's bpatchers print "bpatcher: error loading patcher jmod.ag.granular.*"
(user test 2, 2026-12-09; seen in Max's file database). The repository and its patchers stay unchanged;
this script only copies (user's decision: a package script). In the copies, module labels on jcom.ui get
the background behind them and, if they have none, Jamoma's black text (`color_labels`; Max 9 themes draw
unset labels light on light, and black alone would not read on the dark editing background).

Layout:
  patchers/   the demo patcher and every module folder (jmod.ag.granular.*, jmod.ag.presetmixpad,
              jmod.Zfreeverb~) with presets (.xml), html, text files, abstractions and example sounds;
              misc/fx_routing_cuelist.txt
  help/       *.maxhelp of the modules
  License.txt, Readme.md, package-info.json
Left out: Mac-only binaries (*.mxo), C sources and Xcode projects (dependencies/, freeverb~ sources), the
randdist help (part of CNMAT Externals), scripts/, notes/, externals/ (build sources).
Needed beside it in Packages: Jamoma057, FTM 2.6 (64-bit), CNMAT Externals with randdist; freeverb~ only
for jmod.Zfreeverb~.

Then copy OUT into Max 9's Packages folder (Documents/Max 9/Packages) and remove any other copy of the
suite there, so no name is twice on the search path.
"""
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULES = ('jmod.ag.granular.control', 'jmod.ag.granular.engine~', 'jmod.ag.granular.livebuffer~',
           'jmod.ag.granular.livebuffer.display', 'jmod.ag.granular.modulate', 'jmod.ag.granular.play',
           'jmod.ag.granular.record', 'jmod.ag.presetmixpad')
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
    "homepatcher": "ag.granular.suite.demo.all.maxpat",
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
                b['bgcolor'] = list(bg)
                if 'textcolor' not in b:
                    b['textcolor'] = [0.0, 0.0, 0.0, 1.0] if _light(bg) else [1.0, 1.0, 1.0, 1.0]
                n += 1
                break
    return n


def color_package_labels(out):
    """Apply color_labels to every copied patcher and help file (the originals stay unchanged)."""
    total = files = 0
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
            n = color_labels(data.get('patcher', {}))
            if n:
                with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                    json.dump(data, fh, indent='\t', ensure_ascii=False)
                    fh.write('\n')
                total += n
                files += 1
    return total, files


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


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build', 'package', 'ag.granular.suite'))
    shutil.rmtree(out, ignore_errors=True)
    patchers, helps = os.path.join(out, 'patchers'), os.path.join(out, 'help')
    os.makedirs(patchers)
    os.makedirs(helps)

    shutil.copy2(os.path.join(ROOT, 'ag.granular.suite.demo.all.maxpat'), patchers)
    total = 1
    for m in MODULES:
        n = copy_module(os.path.join(ROOT, m), os.path.join(patchers, m), helps)
        print(f'patchers/{m}: {n} files')
        total += n
    n = copy_module(os.path.join(ROOT, FREEVERB), os.path.join(patchers, 'jmod.Zfreeverb~'), helps)
    print(f'patchers/jmod.Zfreeverb~: {n} files (freeverb~ itself is not included)')
    total += n
    os.makedirs(os.path.join(patchers, 'misc'))
    shutil.copy2(os.path.join(ROOT, 'misc', 'fx_routing_cuelist.txt'), os.path.join(patchers, 'misc'))
    total += 1

    n, files = color_package_labels(out)
    print(f'module labels on jcom.ui given background and text colour: {n} in {files} files')

    for f in ('License.txt', 'Readme.md'):
        shutil.copy2(os.path.join(ROOT, f), out)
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
    sys.exit(main())
