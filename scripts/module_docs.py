#!/usr/bin/env python3
"""Reference pages and help patchers for the suite's modules, written into a package copy.

Usage:  scripts/module_docs.py OUT            write OUT/docs/refpages/ag.granular.suite/<module>.maxref.xml,
                                              OUT/help/<module>.maxhelp (an existing help file is kept) and
                                              OUT/interfaces/ag.granular.suite-obj-qlookup.json (Max 9's lookup)
        scripts/module_docs.py --check OUT    check that every module has both and that they load

Why: the suite shipped one help file (jmod.ag.presetmixpad) and no reference pages; jcom.ui's menu items
"Open Help Patch" and "Open Reference Page" look up <module>.maxhelp and <module>.maxref.xml by the module's
file name (jcom.hub: classname_openhelp / classname_openrefpage, Jamoma057 since 2026-12-11). User test 6,
2026-12-11: "html files exist but no reference or help files".

Sources, all in this repository and unchanged:
  - the module's HTML page (jmod.*.html), written by Jamoma 0.5's own "documentation/generate" from the
    running module: parameters, messages and returns with type, range, clip mode, ramp, dataspace and
    description, including Jamoma's standard entries (view/*, preset/*, audio/* ...). Six modules have one.
  - for the two without (livebuffer~, livebuffer.display.control): the jcom.parameter / jcom.message /
    jcom.return boxes of the module patcher, plus Jamoma's standard entries of the same module type (those
    that every HTML page of that type lists).
  - jcom.hub @description and @module_type of the module patcher; the video tutorials are the ones the
    demo's "Video Tutorials" menu opens (ag.granular.suite.demo.all.maxpat, p louncher).
"""
import html
import html.parser
import json
import os
import re
import shlex
import sys
import xml.dom.minidom
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUB = 'ag.granular.suite'
AUTHOR = 'Adrian Gierakowski'
DEMO = 'ag.granular.suite.demo.all.maxpat'
LIVE_DEMO = 'ag.granular.suite.demo.all+live.maxpat'

VIMEO = {
    'intro': ('1. Introduction', 'https://vimeo.com/19109771'),
    'c2a': ('2a. Control Module', 'https://vimeo.com/24722830'),
    'c2b': ('2b. Control Module', 'https://vimeo.com/24723068'),
    'c2c': ('2c. Control Module', 'https://vimeo.com/24723138'),
    'rpm': ('3. Record, Play, Modulate', 'https://vimeo.com/24724634'),
    'mix': ('4. Presetmixpad', 'https://vimeo.com/24724712'),
}
# module folder -> (patcher, OSC name in the help file, tutorials, modules it works with)
QLOOKUP = 'ag.granular.suite-obj-qlookup.json'   # in OUT/interfaces
MODULES = {
    'jmod.ag.granular.engine~': ('jmod.ag.granular.engine~', 'help_engine~', ['intro'],
                                 ['jmod.ag.granular.control', 'jmod.ag.granular.livebuffer~']),
    'jmod.ag.granular.control': ('jmod.ag.granular.control', 'help_control', ['c2a', 'c2b', 'c2c'],
                                 ['jmod.ag.granular.engine~', 'jmod.ag.granular.record', 'jmod.ag.granular.modulate']),
    'jmod.ag.granular.record': ('jmod.ag.granular.record', 'help_record', ['rpm'],
                                ['jmod.ag.granular.control', 'jmod.ag.granular.play']),
    'jmod.ag.granular.play': ('jmod.ag.granular.play', 'help_play', ['rpm'],
                              ['jmod.ag.granular.record', 'jmod.ag.granular.engine~']),
    'jmod.ag.granular.modulate': ('jmod.ag.granular.modulate', 'help_modulate', ['rpm'],
                                  ['jmod.ag.granular.control', 'jmod.ag.granular.engine~']),
    'jmod.ag.presetmixpad': ('jmod.ag.presetmixpad', 'help_mixpad', ['mix'], []),
    'jmod.ag.granular.livebuffer~': ('jmod.ag.granular.livebuffer~', 'help_livebuffer~', ['intro'],
                                     ['jmod.ag.granular.engine~', 'jmod.ag.granular.livebuffer.display.control']),
    'jmod.ag.granular.livebuffer.display': ('jmod.ag.granular.livebuffer.display.control', 'help_display', ['intro'],
                                            ['jmod.ag.granular.livebuffer~']),
}
KINDS = ('Parameters', 'Messages', 'Return')
COLS = ('name', 'type', 'range/bounds', 'range/clipmode', 'ramp/drive', 'ramp/function', 'dataspace',
        'dataspace/unit/native', 'repetitions/allow', 'description')


# ---------------------------------------------------------------- reading
class _Tables(html.parser.HTMLParser):
    """h3 headings and the rows of the table after each."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections, self.head, self.text, self.row, self.cell = {}, None, None, None, None

    def _flush(self):
        if self.row and self.head is not None:
            self.sections[self.head].append(self.row)
        self.row = None

    def handle_starttag(self, tag, attrs):
        # Jamoma 0.5's generator ends rows with <tr> instead of </tr>: a new row ends the open one.
        if tag == 'h3':
            self._flush()
            self.text = ''
        elif tag == 'tr':
            self._flush()
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = ''

    def handle_endtag(self, tag):
        if tag == 'h3' and self.text is not None:
            self.head, self.text = self.text.strip(), None
            self.sections.setdefault(self.head, [])
        elif tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(self.cell.split()))
            self.cell = None
        elif tag in ('tr', 'table'):
            self._flush()

    def handle_data(self, data):
        if self.text is not None:
            self.text += data
        if self.cell is not None:
            self.cell += data


def read_html(path):
    """{'Configuration': {key: value}, 'Parameters'|'Messages'|'Return': [entry dicts]}."""
    with open(path, encoding='iso-8859-1') as f:
        p = _Tables()
        p.feed(f.read())
    out = {'Configuration': {}}
    for r in p.sections.get('Configuration', []):
        if len(r) >= 2:
            out['Configuration'][r[0].rstrip(':').strip()] = r[1]
    for k in KINDS:
        rows = [r for r in p.sections.get(k, []) if r and r[0] != '/name']
        out[k] = [dict(zip(COLS, r)) for r in rows if len(r) == len(COLS)]
    return out


def _tokens(text):
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def _attrs(words):
    """'name @a 1 2 @b x' -> (name, {'a': '1 2', 'b': 'x'})."""
    name, attrs, key = None, {}, None
    for w in words:
        if w.startswith('@'):
            key = w[1:]
            attrs[key] = []
        elif key:
            attrs[key].append(w)
        elif name is None:
            name = w
    return name, {k: ' '.join(v) for k, v in attrs.items()}


def read_patcher(path):
    """jcom.hub attributes, the jcom.ui size, and the module's own entries (top patcher and subpatchers,
    not inside bpatchers: those are other modules' or abstractions' interfaces)."""
    with open(path, encoding='utf-8') as f:
        top = json.load(f)['patcher']
    info = {'hub': {}, 'size': None, 'Parameters': [], 'Messages': [], 'Return': []}
    kind = {'jcom.parameter': 'Parameters', 'jcom.message': 'Messages', 'jcom.return': 'Return'}

    def walk(p):
        for b in p.get('boxes', []):
            b = b['box']
            if b.get('maxclass') == 'jcom.ui' and info['size'] is None:
                r = b.get('presentation_rect') or b.get('patching_rect')
                info['size'] = [r[2], r[3]]
            t = b.get('text')
            if b.get('maxclass') == 'newobj' and isinstance(t, str):
                w = _tokens(t)
                if w and w[0] == 'jcom.hub':
                    info['hub'] = _attrs(w[1:])[1]
                elif w and w[0] in kind:
                    name, a = _attrs(w[1:])
                    if name and '#' not in name:
                        e = {'name': name, 'type': a.get('type', 'generic'),
                             'range/bounds': a.get('range/bounds', 'N/A'),
                             'range/clipmode': a.get('range/clipmode', 'none'),
                             'ramp/drive': a.get('ramp/drive', 'none'),
                             'dataspace': a.get('dataspace', 'none'),
                             'description': a.get('description', '')}
                        lst = info[kind[w[0]]]
                        if all(x['name'] != name for x in lst):
                            lst.append(e)
            if isinstance(b.get('patcher'), dict) and b.get('maxclass') != 'bpatcher':
                walk(b['patcher'])
    walk(top)
    return info


def standard_entries():
    """Per module type: the entries every HTML page of that type lists (Jamoma's own, from jcom.ui and
    jcom.hub: view/*, preset/*, audio/* ...)."""
    common = {}
    for folder, (patcher, *_r) in MODULES.items():
        h = os.path.join(ROOT, folder, patcher + '.html')
        if not os.path.exists(h):
            continue
        d = read_html(h)
        t = d['Configuration'].get('Module Type', 'control')
        for k in KINDS:
            names = {e['name']: e for e in d[k]}
            if (t, k) not in common:
                common[(t, k)] = names
            else:
                common[(t, k)] = {n: e for n, e in common[(t, k)].items() if n in names}
    return common


def module_info(folder, std):
    patcher, osc, tutorials, related = MODULES[folder]
    p = read_patcher(os.path.join(ROOT, folder, patcher + '.maxpat'))
    h = os.path.join(ROOT, folder, patcher + '.html')
    info = {'name': patcher, 'folder': folder, 'osc': osc, 'tutorials': tutorials, 'related': related, 'size': p['size'] or [300, 70],
            'description': p['hub'].get('description', '').strip(),
            'type': p['hub'].get('module_type', 'control'), 'html': os.path.exists(h), 'added': 0}
    if info['html']:
        d = read_html(h)
        info['config'] = d['Configuration']
        for k in KINDS:
            info[k] = d[k]
        # The patcher is newer than its HTML page for some entries: those are added from the patcher.
        for k in KINDS:
            listed = {e['name'] for e in d[k]}
            new = [dict(e, newer=True) for e in p[k] if e['name'] not in listed]
            info['added'] += len(new)
            info[k] = sorted(info[k] + new, key=lambda e: e['name'].lower())
    else:
        info['config'] = {'Module Type': info['type']}
        for k in KINDS:
            own = {e['name'] for e in p[k]}
            info[k] = sorted(p[k] + [e for n, e in std.get((info['type'], k), {}).items() if n not in own],
                             key=lambda e: e['name'].lower())
    return info


# ---------------------------------------------------------------- reference page
# Entries the author left without a description (reference page audit, 2026-12-13); (pattern, text). The last three are the
# author's own words, which stand in the box without the word @description; the others are read from the patchers
# (control.unit, p set_gr.params_and_wrap) and the tutorials 2b and 2c.
TEXTS = [(re.compile(p), t) for p, t in (
    (r'.*/external/add', 'Added to the generated value of this parameter, e.g. from another module or a controller '
                         '(0 = no change)'),
    (r'.*/external/multi', 'The generated value of this parameter is multiplied by it, e.g. from another module or a '
                           'controller (1 = no change)'),
    (r'stereo-out/channelDistance', 'Distance between the two output channels a grain is panned between (1 = neighbours)'),
    (r'stereo-out/wrap/on', 'When on (1), channel numbers above stereo-out/wrap/channels start again at the first channel, '
                            'e.g. for a circle of loudspeakers; 0 is then the last channel instead of off'),
    (r'stereo-out/wrap/channels', 'Number of output channels stereo-out/wrap/on works with'),
    (r'trigger/play/speed', 'Playback speed of the trigger sequence (1: original speed, 2: double speed, 0.5: half speed)'),
    (r'trigger/external/trigger', 'This message can be used to map an external trigger source to the algorithm by means of '
                                  'Jamoma mappers or jcom.send'),
    (r'sequence/save', 'Save the recorded sequence to a text file. Opens a dialog'),
    (r'sequence/savedPath', 'Returns the full path of the file to which a sequence has just been saved'))]


# Added to the author's description: what scripts/module_fixes.py changed in the package copies (user, 2026-12-16).
# (module, parameter): text for the reference page and the module's HTML page; NOTES: heading and text in the help file.
MODULATE = 'jmod.ag.granular.modulate'
ADDED = {(MODULATE, 'stereo-out/writemode'):
         '0 = bypass: the position and gain of the incoming grain stay as they are. 1 = add, 2 = multiply: the generated value '
         'is added to the grain\'s position or multiplied with it, and the grain\'s own gain is multiplied by the gain of this '
         'module (1 = no change), so quiet grains stay quiet. 3 = replace: position and gain both come from this module. '
         'Changed from the 2014 version, where add and multiply also replaced the grain\'s gain',
         (MODULATE, 'gain/offset'):
         'How the resulting gain acts on the stereo output depends on stereo-out/writemode: with add and multiply the grain\'s '
         'own gain is multiplied by it, with replace it becomes the grain\'s gain, with bypass it has no effect there'}
NOTES = {MODULATE: ('Stereo-out and gain',
                    'What the write mode of stereo-out does with a grain:\n'
                    '\u2022 bypass: position and gain stay as they are.\n'
                    '\u2022 add, multiply: the position changes. The grain keeps its own gain, multiplied by GAIN of this '
                    'module (1 = no change), so quiet grains stay quiet.\n'
                    '\u2022 replace: position and gain both come from this module, so all grains get its GAIN.\n'
                    'In the 2014 version add and multiply also replaced the gain.')}


def _with_added(info, e):
    """The entry's text, with the sentences of ADDED after the author's own."""
    d, more = _text(e), ADDED.get((info['name'], e['name']))
    return f'{d.rstrip(".")}. {more}' if more else d


def html_page(path, name):
    """The sentences of ADDED in the package copy of the module's HTML page, after the author's description."""
    with open(path, encoding='iso-8859-1', newline='') as f:
        page = f.read()
    for (module, entry), more in ADDED.items():
        more = escape(more) + '.'
        if module != name or more in page:
            continue
        cell = re.compile(r'(<td class="instructionName"> ' + re.escape(entry) +
                          r' </td>(?:(?!<tr>).)*?<td class ="instructionDescription">)([^<]*?)\s*(</td>)', re.S)
        page, n = cell.subn(lambda m: f'{m.group(1)}{m.group(2).rstrip(". ")}. {more} {m.group(3)}', page)
        if n != 1:
            sys.exit(f'{path}: {n} descriptions of {entry}, not 1')
    with open(path, 'w', encoding='iso-8859-1', newline='') as f:
        f.write(page)


def _text(e):
    own = _fix(e.get('description', ''))
    if own and own.lower() != e['name'].lower():
        return own
    return next((t for p, t in TEXTS if p.fullmatch(e['name'])), e['name'])


def _sentence(s):
    s = ' '.join(s.split())
    m = re.match(r'(.+?[.!?])(\s|$)', s)
    return (m.group(1) if m else s).rstrip('.') or s


def _fix(s):
    s = ' '.join(s.split())
    return (s[0].upper() + s[1:]) if s else s


def _details(e):
    bits = [f'type {e.get("type", "generic")}']
    if e.get('range/bounds', 'N/A') not in ('N/A', ''):
        bits.append(f'range {e["range/bounds"]}')
    if e.get('range/clipmode', 'none') not in ('none', ''):
        bits.append(f'clipped: {e["range/clipmode"]}')
    if e.get('ramp/drive', 'none') not in ('none', ''):
        bits.append(f'ramp: {e["ramp/drive"]}')
    if e.get('dataspace', 'none') not in ('none', ''):
        bits.append(f'dataspace: {e["dataspace"]}')
    return ', '.join(bits)


ARGTYPE = {'integer': 'int', 'decimal': 'float', 'boolean': 'int', 'string': 'symbol', 'array': 'list',
           'integerArray': 'list', 'decimalArray': 'list', 'generic': 'list', 'msg_int': 'int',
           'msg_float': 'float', 'msg_symbol': 'symbol', 'msg_list': 'list', 'msg_generic': 'list'}


def _box_name(b):
    t = b.get('text')
    return t if isinstance(t, str) else str(b.get('maxclass', ''))


def _port_text(kind, partners):
    """What an inlet or outlet of a module carries, from the box it is connected to inside the module."""
    for n in partners:
        w = n.split()
        first = w[0] if w else ''
        if first == 'jcom.hub':
            return ('OSC messages to the module: the parameters and messages below' if kind == 'inlet'
                    else 'OSC returns and messages from the module')
        if first == 'jcom.in~':
            return 'audio input (jcom.in~)'
        if first == 'jcom.in':
            return "messages to the module's algorithm (jcom.in)"
        if first == 'jcom.oscroute':
            return f'OSC messages for {w[1] if len(w) > 1 else "the module"}'
        if first.startswith('jalg.sur.multi') or first == 'jcom.out~':
            return 'audio output'
        if 'engine_data_sync' in n:
            return 'engine data: connect the data outlet of jmod.ag.granular.engine~'
        if 'engineUID' in n or 'sample_replaced' in n or 'samplesSizeChanged' in n:
            return 'engine data, for the engine data inlet of the other ag.granular modules'
    rest = [n for n in partners if n]
    return (f'to {rest[0]} inside the module' if kind == 'inlet' else f'from {rest[0]} inside the module') \
        if rest else 'not connected inside the module (no output)' if kind == 'outlet' else 'not used inside the module'


def ports(name, folder):
    """(inlets, outlets): the module patcher's inlet and outlet boxes left to right, each described by the
    box it connects to inside (the boxes have no comments)."""
    try:
        with open(os.path.join(ROOT, folder, name + '.maxpat'), encoding='utf-8') as f:
            p = json.load(f)['patcher']
    except (OSError, ValueError, KeyError):
        return [], []
    boxes = {b['box']['id']: b['box'] for b in p.get('boxes', [])}
    lines = [l['patchline'] for l in p.get('lines', [])]
    res = []
    for kind in ('inlet', 'outlet'):
        own = sorted((b for b in boxes.values() if b.get('maxclass') == kind),
                     key=lambda b: (b.get('patching_rect') or [0])[0])
        texts = []
        for b in own:
            if kind == 'inlet':
                partners = [_box_name(boxes[l['destination'][0]]) for l in lines if l['source'][0] == b['id']]
            else:
                partners = [_box_name(boxes[l['source'][0]]) for l in lines if l['destination'][0] == b['id']]
            texts.append(b.get('comment') or _port_text(kind, partners))
        res.append(texts)
    return res[0], res[1]


def refpage(info):
    q = {"'": '&apos;'}
    name, desc = info['name'], _fix(info['description']) or info['name']
    cfg = info['config']
    long = (f'{desc}. A Jamoma 0.5.7 module of the ag.granular.suite (needs the Jamoma057 package). Send it '
            f'OSC messages such as /name value in its left inlet; the parameters and messages are below, '
            f'the returns come out of its left outlet.').replace('.. ', '. ')
    x = ["<?xml version='1.0' encoding='utf-8' standalone='yes'?>", '',
         '<!-- Generated by scripts/module_docs.py from the module patcher and its Jamoma HTML page. -->', '',
         f"<c74object name='{escape(name, q)}' module='ag.granular.suite' category='ag.granular.suite'>", '',
         f'\t<digest>{escape(_fix(_sentence(desc)))}</digest>',
         f'\t<description>{escape(long)}</description>', '',
         '\t<metadatalist>',
         f"\t\t<metadata name='author'>{AUTHOR}</metadata>",
         "\t\t<metadata name='tag'>ag.granular.suite</metadata>",
         "\t\t<metadata name='tag'>Jamoma module</metadata>",
         '\t</metadatalist>', '', '\t<objarglist>',
         "\t\t<objarg name='OSC-name' optional='1' type='symbol'>",
         '\t\t\t<digest>Name of the module in the OSC namespace (bpatcher argument)</digest>',
         '\t\t</objarg>', '\t</objarglist>', '']
    ins, outs = ports(name, info['folder'])
    for kind, texts in (('inlet', ins), ('outlet', outs)):
        if texts:
            x.append(f'\t<{kind}list>')
            for i, t in enumerate(texts):
                typ = 'signal' if 'audio' in t else 'anything'
                x += [f"\t\t<{kind} id='{i}' type='{typ}'>", f'\t\t\t<digest>{escape(t)}</digest>', f'\t\t</{kind}>']
            x += [f'\t</{kind}list>', '']
    x += ['\t<methodlist>']
    for kind, label in (('Parameters', 'Parameter'), ('Messages', 'Message')):
        for e in info[kind]:
            t = e.get('type', 'generic')
            x.append(f"\t\t<method name='/{escape(e['name'], q)}'>")
            if t not in ('none', ''):
                x += ['\t\t\t<arglist>',
                      f"\t\t\t\t<arg name='value' optional='0' type='{ARGTYPE.get(t, 'list')}' />",
                      '\t\t\t</arglist>']
            d = _with_added(info, e)
            x += [f'\t\t\t<digest>{escape(_fix(_sentence(d)))}</digest>',
                  f'\t\t\t<description>{escape(d.rstrip(".") + ".")} {label}: {escape(_details(e))}.'
                  f'{" (Not on the module&apos;s 2014 HTML page.)" if e.get("newer") else ""}</description>',
                  '\t\t</method>']
    x += ['\t</methodlist>', '', '\t<attributelist>', '\t</attributelist>', '']
    if info['Return']:
        x.append("\t<misc name='Returns'>")
        for e in info['Return']:
            d = _text(e)
            x += [f"\t\t<entry name='/{escape(e['name'], q)}'>",
                  f'\t\t\t<description>{escape(d.rstrip(".") + ".")} Out of the left outlet as /{escape(e["name"])} '
                  f'value; {escape(_details(e))}.'
                  f'{" (Not on the module&apos;s 2014 HTML page.)" if e.get("newer") else ""}</description>', '\t\t</entry>']
        x += ['\t</misc>', '']
    x.append("\t<misc name='Configuration'>")
    for k, v in cfg.items():
        x += [f"\t\t<entry name='{escape(k, q)}'>", f'\t\t\t<description>{escape(v)}</description>', '\t\t</entry>']
    x += ['\t</misc>', '', "\t<misc name='More'>"]
    for t in info['tutorials']:
        label, url = VIMEO[t]
        x += [f"\t\t<entry name='Video tutorial'>",
              f'\t\t\t<description>{escape(label)}: {escape(url)}</description>', '\t\t</entry>']
    x += ["\t\t<entry name='Demo'>",
          f'\t\t\t<description>{escape(DEMO)} shows how the modules are connected.</description>',
          '\t\t</entry>', '\t</misc>', '', '\t<seealsolist>']
    for s in info['related'] + ['jcom.hub', 'jcom.ui']:
        x.append(f"\t\t<seealso name='{escape(s, q)}' />")
    x += ['\t</seealsolist>', '', '</c74object>', '']
    return '\n'.join(x)


# ---------------------------------------------------------------- help patcher
def _box(i, cls, rect, **kw):
    b = {'id': f'obj-{i}', 'maxclass': cls, 'patching_rect': rect, 'numinlets': 1, 'numoutlets': 0}
    b.update(kw)
    return {'box': b}


def _line(a, ao, b, bi):
    """A cord between hidden helper boxes: hidden itself, else Max draws it in the locked view too (test 9)."""
    return {'patchline': {'source': [a, ao], 'destination': [b, bi], 'hidden': 1}}


def _lines(text, width):
    """Lines of an Arial 13 comment WIDTH wide: 6.6 px per character on average, 10 px of margins. Max draws as many
    lines as linecount says; with 1 a long text ran on over the buttons beside it (test 9)."""
    lines, room = 1, 0.0
    for word in text.split():
        w = 6.6 * (len(word) + 1)
        if room + w > width - 10 and room:
            lines, room = lines + 1, 0.0
        room += w
    return lines


def helppatcher(info):
    w, h = info['size']
    width = max(760, 40 + max(w, 320) + 360)
    boxes, lines, n = [], [], [0]
    hy = [0]

    def hidden_rect(width_=220):
        """Hidden helpers stack below the visible area (shown only when editing); placed at the end."""
        hy[0] += 1
        return ['HIDDEN', hy[0], width_]

    def nid():
        n[0] += 1
        return n[0]

    def comment(text, rect, size=12, **kw):
        i = nid()
        kw.setdefault('linecount', max(1, text.count('\n') + 1))
        boxes.append(_box(i, 'comment', rect, text=text, fontsize=size, **kw))
        return f'obj-{i}'

    comment(info['name'], [20, 12, width - 40, 33], 24)
    comment(_fix(info['description']) or info['name'], [20, 48, width - 40, 24], 16)
    comment('A Jamoma 0.5.7 module of the ag.granular.suite by Adrian Gierakowski (2014). Needs the Jamoma057 '
            'package; the granular modules also need FTM.', [20, 76, width - 40, 36], 13, linecount=2)
    bp = nid()
    boxes.append(_box(bp, 'bpatcher', [20, 122, w, h], name=info['name'] + '.maxpat', args=[info['osc']],
                      numinlets=1, numoutlets=1, outlettype=[''], embed=0, offset=[0.0, 0.0]))
    y = 122 + h + 16
    texts = [f'This help file names the module /{info["osc"]}. The module menu (top left of the module) '
             'opens its reference page and this help file; "+" opens its panel, if it has one.']
    if info['related']:
        texts.append('Works with: ' + ', '.join(info['related']) + '. The demo shows how they are connected.')
    for text in texts:
        n_lines = _lines(text, max(w, 320))
        comment(text, [20, y, max(w, 320), 6 + 15 * n_lines], 13, linecount=n_lines)
        y += 6 + 15 * n_lines + 8

    # right column: buttons
    x0, yb = 40 + max(w, 320) + 20, 122
    launch = nid()
    boxes.append(_box(launch, 'message', ['HIDDEN', 1000, 220], text=';\rmax launchbrowser $1',       # the last one: all cords go down to it
                      numinlets=2, numoutlets=1, outlettype=[''], hidden=1))

    def button(label, rect):
        i = nid()
        boxes.append(_box(i, 'textbutton', rect, text=label, fontsize=13, numinlets=1, numoutlets=3,
                          outlettype=['', '', 'int'], parameter_enable=0))
        return f'obj-{i}'

    comment('Documentation', [x0, yb, 300, 24], 16)
    yb += 29
    if info['html']:
        b = button('Module page (HTML)', [x0, yb, 300, 23])
        m = nid()
        boxes.append(_box(m, 'message', hidden_rect(), text=info['name'] + '.html',
                          numinlets=2, numoutlets=1, outlettype=[''], hidden=1))
        ap, cp, rx = nid(), nid(), nid()
        boxes.append(_box(ap, 'newobj', hidden_rect(), text='absolutepath',
                          numoutlets=1, outlettype=[''], hidden=1))
        boxes.append(_box(cp, 'newobj', hidden_rect(), text='conformpath slash boot',
                          numoutlets=2, outlettype=['', 'int'], hidden=1))
        # Windows "D:/x.html" and macOS "/Users/x.html" both become file:///...
        boxes.append(_box(rx, 'newobj', hidden_rect(),
                          text='regexp ^/?(.*)$ @substitute file:///%1 @tosymbol 1', numinlets=2, numoutlets=5,
                          outlettype=['', '', '', '', ''], hidden=1))
        lines += [_line(b, 0, f'obj-{m}', 0), _line(f'obj-{m}', 0, f'obj-{ap}', 0),
                  _line(f'obj-{ap}', 0, f'obj-{cp}', 0), _line(f'obj-{cp}', 0, f'obj-{rx}', 0),
                  _line(f'obj-{rx}', 0, f'obj-{launch}', 0)]
        yb += 29
    for t in info['tutorials']:
        label, url = VIMEO[t]
        b = button(f'Video tutorial: {label}', [x0, yb, 300, 23])
        m = nid()
        boxes.append(_box(m, 'message', hidden_rect(), text=url, numinlets=2, numoutlets=1,
                          outlettype=[''], hidden=1))
        lines += [_line(b, 0, f'obj-{m}', 0), _line(f'obj-{m}', 0, f'obj-{launch}', 0)]
        yb += 29
    yb += 10
    comment('Demo', [x0, yb, 300, 24], 16)
    yb += 29
    demos = [DEMO] + ([LIVE_DEMO] if 'livebuffer' in info['name'] else [])
    pc = nid()
    boxes.append(_box(pc, 'newobj', hidden_rect(), text='pcontrol', numinlets=1, numoutlets=1,
                      outlettype=[''], hidden=1))
    for d in demos:
        b = button(f'Open {d[:-7]}', [x0, yb, 300, 23])
        m = nid()
        boxes.append(_box(m, 'message', hidden_rect(), text=f'load {d}', numinlets=2,
                          numoutlets=1, outlettype=[''], hidden=1))
        lines += [_line(b, 0, f'obj-{m}', 0), _line(f'obj-{m}', 0, f'obj-{pc}', 0)]
        yb += 29
    if info['name'] in NOTES:
        title, text = NOTES[info['name']]
        yb += 10
        comment(title, [x0, yb, 300, 24], 16)
        yb += 29
        n_lines = sum(_lines(t, 345) for t in text.split('\n'))
        comment(text, [x0, yb, 345, 6 + 15 * n_lines], 13, linecount=n_lines)
        yb += 6 + 15 * n_lines
    height = max(y + 12, yb + 20)
    for b in boxes:
        r = b['box']['patching_rect']
        if r[0] == 'HIDDEN':
            row = min(r[1], hy[0] + 1)
            b['box']['patching_rect'] = [20.0, float(height + 10 + 30 * (row - 1)), 300.0, 22.0 if row == r[1] else 37.0]
    return {'patcher': {
        'fileversion': 1,
        'appversion': {'major': 9, 'minor': 0, 'revision': 0, 'architecture': 'x64', 'modernui': 1},
        'classnamespace': 'box', 'rect': [100.0, 100.0, float(width), float(height)],
        'bglocked': 0, 'openinpresentation': 0, 'default_fontsize': 12.0, 'default_fontface': 0,
        'default_fontname': 'Arial', 'gridonopen': 1, 'gridsize': [15.0, 15.0], 'gridsnaponopen': 1,
        'objectsnaponopen': 1, 'statusbarvisible': 2, 'toolbarvisible': 1, 'boxanimatetime': 200,
        'enablehscroll': 1, 'enablevscroll': 1, 'devicewidth': 0.0, 'description': '', 'digest': '',
        'tags': '', 'style': '', 'subpatcher_template': '', 'assistshowspatchername': 0,
        'boxes': boxes, 'lines': lines, 'dependency_cache': [], 'autosave': 0}}


# ---------------------------------------------------------------- package
def write(out):
    """Write the pages and the missing help files into the package OUT. Returns (pages, helps, added): added
    = entries taken from the patcher because the module's HTML page is older."""
    std = standard_entries()
    ref = os.path.join(out, 'docs', 'refpages', SUB)
    os.makedirs(ref, exist_ok=True)
    os.makedirs(os.path.join(out, 'help'), exist_ok=True)
    pages = helps = 0
    added = 0
    lookup = {}
    for folder in MODULES:
        info = module_info(folder, std)
        added += info['added']
        lookup[info['name']] = {'digest': _fix(_sentence(_fix(info['description']) or info['name'])),
                                'module': 'ag.granular.suite', 'category': ['ag.granular.suite']}
        with open(os.path.join(ref, info['name'] + '.maxref.xml'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(refpage(info))
        pages += 1
        page = os.path.join(out, 'patchers', folder, info['name'] + '.html')
        if any(m == info['name'] for m, _e in ADDED):
            html_page(page, info['name'])
        hp = os.path.join(out, 'help', info['name'] + '.maxhelp')
        if not os.path.exists(hp):
            with open(hp, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(helppatcher(info), f, indent='\t', ensure_ascii=False)
                f.write('\n')
            helps += 1
    # Max 9's object lookup (autocomplete, object browser), as Jamoma057's interfaces/ (user, 2026-12-11)
    os.makedirs(os.path.join(out, 'interfaces'), exist_ok=True)
    with open(os.path.join(out, 'interfaces', QLOOKUP), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(lookup, f, indent='\t', ensure_ascii=False, sort_keys=True)
        f.write('\n')
    return pages, helps, added


def check(out):
    """Problems: a module without a reference page or help file, one that does not load, a help file
    without the module in it, a reference page without parameters or messages."""
    bad = []
    q = os.path.join(out, 'interfaces', QLOOKUP)
    try:
        with open(q, encoding='utf-8') as f:
            lookup = json.load(f)
        names = [patcher for patcher, *_r in MODULES.values()]
        bad += [f'{q}: no entry for {n}' for n in names if n not in lookup]
        bad += [f'{q}: entry {n} is no module' for n in lookup if n not in names]
        bad += [f'{q}: {n} has no digest' for n, e in lookup.items() if not e.get('digest')]
    except (OSError, ValueError, AttributeError) as e:
        bad.append(f'{q}: {e}')
    for folder, (patcher, *_r) in MODULES.items():
        r = os.path.join(out, 'docs', 'refpages', SUB, patcher + '.maxref.xml')
        h = os.path.join(out, 'help', patcher + '.maxhelp')
        try:
            dom = xml.dom.minidom.parse(r)
            root = dom.documentElement
            if root.tagName != 'c74object' or root.getAttribute('name') != patcher:
                bad.append(f'{r}: root is not <c74object name="{patcher}">')
            if not dom.getElementsByTagName('method'):
                bad.append(f'{r}: no parameters or messages')
            for m in dom.getElementsByTagName('method') + [e for e in dom.getElementsByTagName('entry')
                                                           if e.getAttribute('name').startswith('/')]:
                n = m.getAttribute('name').strip('/')
                d = m.getElementsByTagName('description')[0].firstChild.data
                if d.lower().startswith(n.lower() + '.'):
                    bad.append(f'{r}: {n} has no text of its own')
            if not dom.getElementsByTagName('inlet'):
                bad.append(f'{r}: no inlets (Max reference pages list them; user test 7)')
        except (OSError, Exception) as e:  # noqa: BLE001 - any parse error is a finding
            bad.append(f'{r}: {e}')
        for (module, entry), more in ADDED.items():
            for path in (r, os.path.join(out, 'patchers', folder, patcher + '.html')) if module == patcher else ():
                with open(path, encoding='iso-8859-1') as f:
                    if escape(more) not in f.read():
                        bad.append(f'{path}: {entry}: the text about the changed behaviour is missing')
        try:
            with open(h, encoding='utf-8') as f:
                p = json.load(f)['patcher']
            if patcher in NOTES and NOTES[patcher][1] not in [b['box'].get('text') for b in p['boxes']]:
                bad.append(f'{h}: the note "{NOTES[patcher][0]}" is missing')
            hidden = {b['box']['id'] for b in p['boxes'] if b['box'].get('hidden')}
            seen = [l for l in p['lines'] if not l['patchline'].get('hidden')
                    and hidden & {l['patchline']['source'][0], l['patchline']['destination'][0]}]
            if seen:
                bad.append(f'{h}: {len(seen)} cords of hidden boxes are visible in the locked view')
            if not any(b['box'].get('maxclass') == 'bpatcher' and b['box'].get('name') == patcher + '.maxpat'
                       for b in p.get('boxes', [])):
                bad.append(f'{h}: no bpatcher of {patcher}.maxpat')
        except (OSError, ValueError, KeyError) as e:
            bad.append(f'{h}: {e}')
    return bad


def main():
    args = sys.argv[1:]
    if args[:1] == ['--check'] and len(args) == 2:
        bad = check(args[1])
        for b in bad:
            print(b)
        print(f'module docs: {len(bad)} problems in {len(MODULES)} modules')
        return 1 if bad else 0
    if len(args) != 1 or args[0].startswith('-'):
        # an option alone (e.g. --check without OUT, --help) is no output folder (it once wrote into ./--check)
        print(__doc__)
        return 2
    pages, helps, added = write(args[0])
    print(f'module docs: {pages} reference pages ({added} entries newer than the HTML pages), {helps} help files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
