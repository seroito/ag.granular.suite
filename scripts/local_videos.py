#!/usr/bin/env python3
"""The author's tutorial videos in the package instead of their dead web links (user, 2026-12-13).

Usage:  local_videos.py PACKAGE_DIR VIDEO_DIR   copy the videos into PACKAGE_DIR/media/videos, repair the links
        local_videos.py --check PACKAGE_DIR     exit status 1 if a button opens a missing video or a dead link is left
        local_videos.py --self-test

scripts/make_package.py --videos DIR calls run(). The videos are the user's own copies: never in this repository.
The links were vimeo.com pages (start page, help files, reference pages, ag.granular.suite.demo.all) and pages of the
author's former site (ag.granular.suite.demo.all+live). Only the package copies change. In a patcher the message with
the link becomes the bare file name, as for all media; Max finds it in media/, and
    absolutepath -> conformpath slash boot -> regexp (file:///...) -> ";max launchbrowser $1"
opens it with the system's own player. The same chain opens the modules' HTML pages (scripts/module_docs.py).
Left as they are, because no local copy exists: "Unitas Multiplex" / "live performance" / "iPad interface", the
drum kit video and the SoundCloud page.
"""
import json
import os
import re
import shutil
import sys
import tempfile

OLD = r'http://www\.audibledata\.com/Podcast/Entries/[\d/]+_'
# name in the package (unique on Max's search path), the user's file, links it replaces
VIDEOS = [
    ('ag.granular.tutorial_01.mp4', 'tutorial_01.mp4', r'https?://vimeo\.com/19109771|' + OLD + r'Tutorial_1_\S*'),
    ('ag.granular.tutorial_02a.mp4', 'tutorial_02a.mp4', r'https?://vimeo\.com/24722830|' + OLD + r'Tutorial_2a_\S*'),
    ('ag.granular.tutorial_02b.mp4', 'tutorial_02b.mp4', r'https?://vimeo\.com/24723068|' + OLD + r'Tutorial_2b_\S*'),
    ('ag.granular.tutorial_02c.mp4', 'tutorial_02c.mp4', r'https?://vimeo\.com/24723138|' + OLD + r'Tutorial_2c_\S*'),
    ('ag.granular.tutorial_03.mp4', 'tutorial_03.mp4', r'https?://vimeo\.com/24724634|' + OLD + r'Tutorial_3_\S*'),
    ('ag.granular.tutorial_04.mp4', 'tutorial_04.mp4', r'https?://vimeo\.com/24724712|' + OLD + r'Tutorial_4_\S*'),
    ('ag.granular.demo-mixpad.mp4', 'demo-mixpad.mp4', r'https?://vimeo\.com/19108649|' + OLD + r'Improvisation\S*'),
]
CHAIN = [('absolutepath', 1, ['']), ('conformpath slash boot', 2, ['', 'int']),
         ('regexp ^/?(.*)$ @substitute file:///%1 @tosymbol 1', 5, [''] * 5)]


def video_of(text):
    """The package's video for a message that is nothing but one of the links, else None."""
    t = str(text).strip().strip('"')
    return next((name for name, _, links in VIDEOS if re.fullmatch(links, t)), None)


def relink(patcher, have):
    """Point the messages of this patcher and its subpatchers at the videos in HAVE; returns how many."""
    boxes = {b['box']['id']: b['box'] for b in patcher.get('boxes', [])}
    lines = patcher.get('lines', [])
    chains, n = {}, 0
    for b in list(boxes.values()):
        if isinstance(b.get('patcher'), dict):
            n += relink(b['patcher'], have)
        name = video_of(b.get('text', '')) if b.get('maxclass') == 'message' else None
        if name not in have:
            continue
        for l in lines:
            l = l['patchline']
            dst = boxes.get(l['destination'][0], {})
            if l['source'][0] != b['id'] or 'launchbrowser' not in str(dst.get('text', '')):
                continue
            if dst['id'] not in chains:
                chains[dst['id']] = add_chain(patcher, boxes, dst)
            l['destination'] = [chains[dst['id']], 0]
            l['hidden'] = 1
            b['text'] = name
            n += 1
    return n


def add_chain(patcher, boxes, launch):
    """Boxes name -> file:/// address, below everything else, into LAUNCH; returns the first box's id."""
    num = max([int(m.group(1)) for m in (re.fullmatch(r'obj-(\d+)', i) for i in boxes) if m] + [0])
    y = max(b['patching_rect'][1] + b['patching_rect'][3] for b in boxes.values()) + 20.0
    if launch.get('hidden') and launch['patching_rect'][1] + launch['patching_rect'][3] == y - 20.0:       # the last of the hidden boxes: stays the last
        y = launch['patching_rect'][1]
        launch['patching_rect'][1] += 30.0 * len(CHAIN)
    ids = []
    for k, (text, outs, types) in enumerate(CHAIN):
        box = {'id': f'obj-{num + k + 1}', 'maxclass': 'newobj', 'text': text, 'hidden': 1,
               'numinlets': 2 if text.startswith('regexp') else 1, 'numoutlets': outs, 'outlettype': types,
               'patching_rect': [launch['patching_rect'][0], y + 30.0 * k, 310.0, 22.0]}
        patcher['boxes'].append({'box': box})
        boxes[box['id']] = box
        ids.append(box['id'])
    for a, b in zip(ids, ids[1:] + [launch['id']]):
        patcher['lines'].append({'patchline': {'source': [a, 0], 'destination': [b, 0], 'hidden': 1}})
    return ids[0]


def patchers(out):
    for dp, _, fn in os.walk(out):
        for f in sorted(fn):
            if f.endswith(('.maxpat', '.maxhelp')):
                yield os.path.join(dp, f)


def refpages(out):
    for dp, _, fn in os.walk(os.path.join(out, 'docs')):
        for f in sorted(fn):
            if f.endswith('.maxref.xml'):
                yield os.path.join(dp, f)


def run(out, src):
    """Copy and relink. Returns (videos copied, links repaired, missing source files)."""
    have, missing = set(), []
    dst = os.path.join(out, 'media', 'videos')
    for name, source, _ in VIDEOS:
        path = os.path.join(src, source)
        if not os.path.isfile(path):
            missing.append(source)      # its link stays as it is
            continue
        os.makedirs(dst, exist_ok=True)
        shutil.copyfile(path, os.path.join(dst, name))
        have.add(name)
    links = 0
    for path in patchers(out):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        n = relink(data.get('patcher', {}), have)
        if n:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(data, f, indent='\t', ensure_ascii=False)
                f.write('\n')
            links += n
    for path in refpages(out):
        with open(path, encoding='utf-8') as f:
            text = new = f.read()
        for name, _, pattern in VIDEOS:
            if name in have:
                new, n = re.subn(rf'(?:{pattern})(?=[\s<])', f"{name} (in the package's media/videos folder)", new)
                links += n
        if new != text:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(new)
    return len(have), links, missing


def check(out):
    """Problems as text lines: dead links to a video that could be local, buttons to a missing video, and a
    video name that does not pass through absolutepath."""
    bad = []
    files = {f for _, _, fn in os.walk(os.path.join(out, 'media')) for f in fn}

    def walk(p, where):
        boxes = {b['box']['id']: b['box'] for b in p.get('boxes', [])}
        for b in boxes.values():
            if isinstance(b.get('patcher'), dict):
                walk(b['patcher'], where)
            if b.get('maxclass') != 'message':
                continue
            t = str(b.get('text', ''))
            if video_of(t):
                bad.append(f'{where}: dead link {t}')
            if t in {v[0] for v in VIDEOS}:
                if t not in files:
                    bad.append(f'{where}: opens {t}, which is not in media/')
                to = [boxes[l['patchline']['destination'][0]].get('text') for l in p['lines']
                      if l['patchline']['source'][0] == b['id']]
                if to != ['absolutepath']:
                    bad.append(f'{where}: {t} goes to {to}, not to absolutepath')
    for path in patchers(out):
        with open(path, encoding='utf-8') as f:
            walk(json.load(f).get('patcher', {}), os.path.relpath(path, out))
    for path in refpages(out):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        bad += [f'{os.path.relpath(path, out)}: dead link to {v[0]}' for v in VIDEOS if re.search(v[2], text)]
    return bad


def self_test():
    errors = []
    old = 'http://www.audibledata.com/Podcast/Entries/2011/6/6_Tutorial_2a__the_control_module.html'
    for text, want in ((old, 'ag.granular.tutorial_02a.mp4'), ('https://vimeo.com/24724712', 'ag.granular.tutorial_04.mp4'),
                       ('https://vimeo.com/27190010', None), ('http://www.jamoma.org/tutorials/', None)):
        if video_of(text) != want:
            errors.append(f'video_of({text}) = {video_of(text)}')
    with tempfile.TemporaryDirectory() as d:
        out, src = os.path.join(d, 'p'), os.path.join(d, 'v')
        os.makedirs(os.path.join(out, 'examples'))
        os.makedirs(os.path.join(out, 'docs'))
        os.makedirs(src)
        for s in ('tutorial_02a.mp4', 'tutorial_04.mp4'):
            open(os.path.join(src, s), 'wb').close()

        def msg(i, text, cls='message'):
            return {'box': {'id': f'obj-{i}', 'maxclass': cls, 'text': text, 'patching_rect': [0.0, 30.0 * i, 90.0, 20.0]}}
        sub = {'boxes': [msg(1, old), msg(2, 'https://vimeo.com/24724712'), msg(3, 'https://vimeo.com/27190010'),
                         msg(4, ';\rmax launchbrowser $1')],
               'lines': [{'patchline': {'source': [f'obj-{i}', 0], 'destination': ['obj-4', 0]}} for i in (1, 2, 3)]}
        demo = {'patcher': {'boxes': [{'box': dict(msg(1, 'p louncher', 'newobj')['box'], patcher=sub)}], 'lines': []}}
        with open(os.path.join(out, 'examples', 'demo.maxpat'), 'w') as f:
            json.dump(demo, f)
        with open(os.path.join(out, 'docs', 'x.maxref.xml'), 'w') as f:
            f.write('<d>4: https://vimeo.com/24724712</d>')
        if len(check(out)) != 3:        # counter-test: the old state must be found
            errors.append(f'old state: {check(out)}')
        copied, links, missing = run(out, src)
        if (copied, links, len(missing)) != (2, 3, 5) or check(out):
            errors.append(f'after run: {copied}, {links}, {missing}, {check(out)}')
        with open(os.path.join(out, 'examples', 'demo.maxpat')) as f:
            p = json.load(f)['patcher']['boxes'][0]['box']['patcher']
        if len(p['boxes']) != 7 or p['boxes'][2]['box']['text'] != 'https://vimeo.com/27190010':
            errors.append('one chain for both videos, other links unchanged: failed')
        os.remove(os.path.join(out, 'media', 'videos', 'ag.granular.tutorial_04.mp4'))
        if len(check(out)) != 1:
            errors.append(f'missing video: {check(out)}')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) == 2 and argv[0] == '--check' and os.path.isdir(argv[1]):
        bad = check(argv[1])
        for b in bad:
            print(b)
        print(f'local videos: {len(bad)} problems')
        return 1 if bad else 0
    if len(argv) != 2 or argv[0].startswith('-') or argv[1].startswith('-') or not all(map(os.path.isdir, argv)):
        print(__doc__)
        return 2
    copied, links, missing = run(*argv)
    print(f'media/videos: {copied} videos, {links} links repaired' + (f'; missing: {", ".join(missing)}' if missing else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
