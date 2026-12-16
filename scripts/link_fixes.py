#!/usr/bin/env python3
"""Dead links of the demos, the module pages and the readme, in the package copies only (user's OK, 2026-12-16).

Usage:  link_fixes.py PACKAGE_DIR         repair (scripts/make_package.py calls run())
        link_fixes.py --check PACKAGE_DIR exit status 1 if one of them is left
        link_fixes.py --self-test

Replaced: in "ag.granular.suite.demo.all+live" the two pieces of the author's former site (audibledata.com, for sale) by the Vimeo and
SoundCloud pages that "ag.granular.suite.demo.all" uses; Jamoma's closed tutorial page by Garth Paine's video tutorials. Removed, as nothing answers there and nothing replaces it: "Unitas Multiplex -
about" and "- audio", the download of the samples (they are in
media/samples). The modules' HTML pages: logo and links to Jamoma's own pages, which are in another
package. "modeules overview" is now "modules overview" (user, 2026-12-16); its page was never in the repository, so overview() writes it
from the module descriptions of the author's readme. The "Documentation" buttons open their pages the way the videos open (scripts/local_videos.py, user test T10-05).
Dead addresses in general: scripts/check_links.py.
"""
import html
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE, ALL = 'ag.granular.suite.demo.all+live.maxpat', 'ag.granular.suite.demo.all.maxpat'
VIMEO, CLOUD = 'https://vimeo.com/19323406', 'https://soundcloud.com/adrian-g/surr-realism-stereo-downmix'
OVERVIEW = 'ag.granular.suite_modules_overview.html'
PAINE = 'https://www.youtube.com/@garthpaine3616/videos'     # Garth Paine's Jamoma tutorials (user, 2026-12-16)
LOGO = re.compile(r'[ \t]*<img [^>]*jmodular\.icon\.png[^>]*>\r?\n?')
AWAY = re.compile(r'<a href="\.\./\.\./\.\./documentation/html/\w+\.html">[^<]*</a> \| |<a href="http://pledgie\.com[^"]*">[^<]*</a> \| ')


def script(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def boxes(p):
    return {b['box']['id']: b['box'] for b in p['boxes']}


def find(p, test):
    return next((b for b in boxes(p).values() if test(b)), None)


def remove(p, *ids):
    p['boxes'] = [b for b in p['boxes'] if b['box']['id'] not in ids]
    p['lines'] = [l for l in p['lines'] if not {l['patchline']['source'][0], l['patchline']['destination'][0]} & set(ids)]


def number(box, what):
    """0-based place of an inlet of the subpatcher BOX, which Max counts from left to right."""
    inlets = sorted((b for b in boxes(box['patcher']).values() if b['maxclass'] == 'inlet'), key=lambda b: b['patching_rect'][0])
    return [b['id'] for b in inlets].index(what)


def drop_inlet(top, sub, inlet):
    """Remove an inlet of a subpatcher: the cords into the later ones move one to the left."""
    n = number(sub, inlet)
    remove(sub['patcher'], inlet)
    sub['numinlets'] -= 1
    top['lines'] = [l for l in top['lines'] if l['patchline']['destination'] != [sub['id'], n]]
    for l in top['lines']:
        d = l['patchline']['destination']
        if d[0] == sub['id'] and d[1] > n:
            d[1] -= 1


def into(p, i):
    return [l['patchline']['source'] for l in p['lines'] if l['patchline']['destination'][0] == i]


def drop_choice(top, sub, label):
    """Remove one choice: its tab, its outlet of "sel" in the subpatcher and its message."""
    tab = find(top, lambda b: label in b.get('tabs', []))
    n = tab['tabs'].index(label)
    inlet = next(l['patchline']['destination'][1] for l in top['lines'] if l['patchline']['source'][0] == tab['id'])
    p = sub['patcher']
    first = sorted((b for b in boxes(p).values() if b['maxclass'] == 'inlet'), key=lambda b: b['patching_rect'][0])[inlet]['id']
    sel = boxes(p)[next(l['patchline']['destination'][0] for l in p['lines'] if l['patchline']['source'][0] == first)]
    last = len(tab['tabs']) - 1
    if sel['text'] != 'sel ' + ' '.join(map(str, range(last + 1))):
        raise ValueError(f'{label}: unexpected {sel["text"]}')
    message = [l['patchline']['destination'][0] for l in p['lines'] if l['patchline']['source'] == [sel['id'], n]]
    remove(p, *message)
    for l in p['lines']:
        s = l['patchline']['source']
        if s[0] == sel['id'] and s[1] > n:
            s[1] -= 1
    del tab['tabs'][n]
    sel['text'] = 'sel ' + ' '.join(map(str, range(last)))
    sel['numoutlets'] -= 1
    del sel['outlettype'][0]


def demo(top, live, videos):
    sub = find(top, lambda b: b.get('text') == 'p louncher')
    p = sub['patcher']
    if live:
        drop_choice(top, sub, 'Unitas Multiplex - about')
        drop_choice(top, sub, 'Unitas Multiplex - audio')
        tab = find(top, lambda b: 'modeules overview' in b.get('tabs', []))
        tab['tabs'] = [t.replace('modeules', 'modules') for t in tab['tabs']]
        for word, new in (('Surr...realism', CLOUD), ('live_in_London', VIMEO)):
            b = find(p, lambda b: word in str(b.get('text')))
            b['text'] = new
            b.pop('linecount', None)
            b['patching_rect'][3] = 17.0
    m = find(p, lambda b: b['maxclass'] == 'message' and 'samples_for_ag' in b['text'])['id']
    inlet = into(p, m)[0][0]
    remove(top, *[b['id'] for b in boxes(top).values() if any(t.startswith('download samples') for t in b.get('tabs', []))])
    remove(p, m)
    drop_inlet(top, sub, inlet)
    find(p, lambda b: b['maxclass'] == 'message' and 'utorials' in b['text'] and '://' in b['text'])['text'] = PAINE
    # the module pages through the same boxes as the videos
    launch = find(p, lambda b: 'launchbrowser' in str(b.get('text')))
    chain = find(p, lambda b: b.get('text') == 'absolutepath'
                 and any('conformpath slash' in str(boxes(p)[d].get('text')) for d in
                         [l['patchline']['destination'][0] for l in p['lines'] if l['patchline']['source'][0] == b['id']]))
    chain = chain['id'] if chain else videos.add_chain(p, boxes(p), launch)
    pages = {b['id'] for b in boxes(p).values() if b['maxclass'] == 'message' and (b['text'] == OVERVIEW or re.fullmatch(r'jmod\.\S+\.html', b['text']))}
    for l in p['lines']:
        if l['patchline']['source'][0] in pages:
            l['patchline']['destination'] = [chain, 0]


def overview(out):
    """(path, page): the module descriptions of the readme as one page, each with a link to the module's own page if it has one."""
    with open(os.path.join(out, 'Readme.md'), encoding='utf-8') as f:
        part = f.read().split('## MODULE DESCRIPTIONS', 1)[1].split('\n## ', 1)[0]
    body = []
    for block in re.split(r'\n\s*\n', part.strip()):
        lines = [l.strip() for l in block.strip().split('\n')]
        name = re.fullmatch(r'\* \*\*(.+)\*\*', lines[0])
        if name:
            name, page = name[1], f'{name[1]}/{name[1]}.html'
            body.append(f'<h2>{html.escape(name)}</h2>')
            if os.path.isfile(os.path.join(out, 'patchers', page)):
                body.append(f'<p><a href="{page}">Parameters and messages</a></p>')
        elif all(re.match(r'\d+\.\s', l) for l in lines):
            body.append('<ol>' + ''.join(f'<li>{html.escape(re.sub(r"^[0-9]+[.][ \t]+", "", l))}</li>' for l in lines) + '</ol>')
        else:
            body.append(f'<p>{html.escape(" ".join(lines))}</p>')
    page = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>ag.granular.suite: modules overview</title>\n<style>\n'
            'body { margin: 2em auto; max-width: 46em; padding: 0 1em; font-family: Verdana, Arial, sans-serif; font-size: 14px; '
            'line-height: 1.5; color: #222; background: #fff; }\nh1 { font-size: 24px; }\nh2 { font-size: 18px; margin-top: 2em; '
            'border-bottom: 1px solid #999; }\n</style>\n</head>\n<body>\n<h1>ag.granular.suite: modules overview</h1>\n'
            + '\n'.join(body) + '\n</body>\n</html>\n')
    return os.path.join(out, 'patchers', OVERVIEW), page


def same(path, text):
    if not os.path.isfile(path):
        return False
    with open(path, encoding='utf-8') as f:
        return f.read() == text


def texts(out):
    """(path, old text, repaired text) of the module pages and the readme."""
    for dp, _, fn in os.walk(out):
        for f in sorted(fn):
            path = os.path.join(dp, f)
            if f.endswith('.html') or path == os.path.join(out, 'Readme.md'):
                with open(path, encoding='utf-8', errors='surrogateescape', newline='') as h:
                    old = h.read()
                new = AWAY.sub('', LOGO.sub('', old))
                if f == 'Readme.md':
                    new = new.replace('Jamoma 0.5.7 from:  http://jamoma.org/download/http://jamoma.org/download/',
                                      'Jamoma 0.5.7 as the package Jamoma057 (64-bit, Max 9): https://github.com/seroito/JamomaCore')
                    here = os.path.isdir(os.path.join(out, 'media', 'samples'))
                    new = re.sub(r'To listen to examples in this patch you will have to download the required samples from: \S+, and place them',
                                 'The samples of the examples in this patch are in media/samples of this package' if here else
                                 'To listen to examples in this patch you need its samples (no longer offered for download); place them', new)
                    if here:
                        new = new.replace('media/samples of this package in Max/MSP search path', 'media/samples of this package')
                yield path, old, new


def demos(out):
    for name in (ALL, LIVE):
        path = os.path.join(out, 'examples', name)
        with open(path, encoding='utf-8') as f:
            yield path, name == LIVE, json.load(f)


def left(p):
    """What demo() repairs; the author's tutorial videos belong to local_videos.py."""
    s = json.dumps(p)
    return [w for w in ('drum-kit', 'Surr...realism', 'live_in_London', 'samples_for_ag', 'bek.no', 'jamoma.org/tutorials', 'modeules') if w in s]


def run(out):
    videos, n = script('local_videos'), 0
    for path, live, data in demos(out):
        if left(data):
            demo(data['patcher'], live, videos)
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(data, f, indent='\t', ensure_ascii=False)
                f.write('\n')
            n += 1
    for path, old, new in list(texts(out)):
        if new != old:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
            n += 1
    path, page = overview(out)
    if not same(path, page):
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(page)
        n += 1
    return n


def check(out):
    bad = [f'{os.path.basename(p)}: {w}' for p, _, d in demos(out) for w in left(d)]
    for path, _, data in demos(out):
        top = data['patcher']
        sub = find(top, lambda b: b.get('text') == 'p louncher')
        n = sum(b['maxclass'] == 'inlet' for b in boxes(sub['patcher']).values())
        used = [l['patchline']['destination'][1] for l in top['lines'] if l['patchline']['destination'][0] == sub['id']]
        if n != sub['numinlets'] or sorted(used) != list(range(n)):
            bad.append(f'{os.path.basename(path)}: {n} inlets, numinlets {sub["numinlets"]}, cords into {sorted(used)}')
    if not same(*overview(out)):
        bad.append(f'patchers/{OVERVIEW}: missing or not as the readme')
    return bad + [f'{os.path.relpath(p, out)}: old links' for p, old, new in texts(out) if old != new]


def self_test():
    """Counter-test on the originals: every fault is found, and every remaining choice still reaches the same message as before."""
    import shutil
    import tempfile
    errors = []

    def choices(data):
        top = data['patcher']
        sub = find(top, lambda b: b.get('text') == 'p louncher')
        p, by = sub['patcher'], boxes(sub['patcher'])
        inlets = sorted((b for b in by.values() if b['maxclass'] == 'inlet'), key=lambda b: b['patching_rect'][0])
        found = {}
        for b in boxes(top).values():
            if b.get('tabs'):
                for l in top['lines']:
                    if l['patchline']['source'][0] == b['id'] and l['patchline']['destination'][0] == sub['id']:
                        first = inlets[l['patchline']['destination'][1]]['id']
                        to = [m['patchline']['destination'][0] for m in p['lines'] if m['patchline']['source'][0] == first]
                        for k, label in enumerate(b['tabs']):
                            found[label] = [by[m['patchline']['destination'][0]]['text'] for m in p['lines']
                                            if m['patchline']['source'] == [to[0], k]]
        return found
    root = os.path.dirname(HERE)
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'examples'))
        shutil.copy(os.path.join(root, ALL), os.path.join(d, 'examples', ALL))
        shutil.copy(os.path.join(root, 'jmod.ag.granular.livebuffer~', LIVE), os.path.join(d, 'examples', LIVE))
        shutil.copy(os.path.join(root, 'Readme.md'), d)
        page = os.path.join('jmod.ag.granular.play', 'jmod.ag.granular.play.html')
        os.makedirs(os.path.join(d, 'patchers', 'jmod.ag.granular.play'))
        shutil.copy(os.path.join(root, page), os.path.join(d, 'patchers', page))
        before = {live: choices(x) for _, live, x in demos(d)}
        if len(check(d)) < 8:
            errors.append(f'old state: {check(d)}')
        run(d)
        errors += check(d)
        after = {live: choices(x) for _, live, x in demos(d)}
        gone = {'Unitas Multiplex - about', 'Unitas Multiplex - audio', 'download samples required by the presets in this demo'}
        new = {'audio example': [CLOUD], 'Unitas Multiplex - video': [VIMEO]}
        for live in (False, True):
            want = {k.replace('modeules', 'modules'): new.get(k, v) if live else v for k, v in before[live].items() if k not in gone}
            if after[live] != want:
                errors.append(f'live {live}: {after[live]} instead of {want}')
        text = overview(d)[1]
        if text.count('<h2>') < 7 or text.count('href=') != 1 or text.count('<li>') != 4 or '**' in text:
            errors.append('the overview page is incomplete')
        for _, live, data in demos(d):
            p = find(data['patcher'], lambda b: b.get('text') == 'p louncher')['patcher']
            m = find(p, lambda b: b.get('text') == OVERVIEW)['id']
            to = [boxes(p)[l['patchline']['destination'][0]].get('text') for l in p['lines'] if l['patchline']['source'][0] == m]
            if to != ['absolutepath']:
                errors.append(f'live {live}: the overview goes to {to}')
            here = find(data['patcher'], lambda b: b.get('text') == 'here')['id']
            n = [l['patchline']['destination'][1] for l in data['patcher']['lines'] if l['patchline']['source'][0] == here][0]
            inlets = sorted((b for b in boxes(p).values() if b['maxclass'] == 'inlet'), key=lambda b: b['patching_rect'][0])
            to = [boxes(p)[l['patchline']['destination'][0]].get('text') for l in p['lines'] if l['patchline']['source'][0] == inlets[n]['id']]
            if to != [PAINE]:
                errors.append(f'live {live}: "here" goes to {to}')
        if run(d):
            errors.append('a second run changes something')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    checking = argv[:1] == ['--check']
    argv = argv[checking:]
    if len(argv) != 1 or argv[0].startswith('-') or not os.path.isdir(argv[0]):
        print(__doc__)
        return 2
    if not checking:
        print(f'link fixes: {run(argv[0])} files')
    bad = check(argv[0])
    print('\n'.join(bad + [f'link fixes: {len(bad)} problems']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
