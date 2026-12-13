#!/usr/bin/env python3
"""Lay out the help files after the design guideline (port-notes/design-guideline.md; user's OK for all files, 2026-12-13).

Usage:  help_design.py [--fix] PACKAGE_DIR      without --fix: exit status 1 if a help file breaks the guideline
        help_design.py --self-test

Jamoma's help files are Verdana 10, sized for the screens of 2012, with many boxes lying on each other. Cycling '74's own
help files use Arial 13. --fix changes the package copies (every .maxhelp with its subpatchers, and the shared
abstractions jmod.*_params they show in bpatchers; module panels stay):
  - Arial; 13 for text and objects, 16 for headings (14 to 19 before), 24 for titles (20 and more before);
  - every box gets the size its text needs (widths of the real font, heights as in Cycling '74's help);
  - the boxes move apart until no text lies on another box: at least GAP pixels, in the authors' arrangement. Each axis
    is solved by itself as a longest path: a box starts no earlier than the authors had it after the box before it,
    and no earlier than the end of every box it has to clear. So the order of all boxes from left to right and from
    top to bottom stays, and with it the order in which Max sends messages (right to left) and the numbering of
    inlets and outlets. check() compares both with the state before (--fix refuses a file where one would change).
  - panels grow with what lies on them; bent patch cords follow;
  - the window grows with its contents, up to MAX_W x MAX_H (a 1920 x 1080 display), then it scrolls;
  - grey panels become lighter than the boxes on them.
The ag.granular.suite has identical copies of this file and of patcher_design.py in scripts/.
"""
import copy
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('patcher_design', os.path.join(HERE, 'patcher_design.py'))
pd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pd)

GAP = 6.0
MAX_W, MAX_H = 1800.0, 855.0
SIZES = (13.0, 16.0, 24.0)
HEADER, HEADER_H = 'jcom.maxhelpui.maxpat', 84.0
PARAMS = ('jmod.attr_params.maxpat', 'jmod.gain_params.maxpat', 'jmod.preset_params.maxpat', 'jmod.video_params.maxpat')
PANEL = [0.91, 0.91, 0.91, 1.0]
WRAPS = ('comment', 'message', 'newobj')
FIELDS = ('number', 'flonum', 'number~', 'umenu', 'textedit', 'attrui')
FONTED = WRAPS + FIELDS + ('textbutton', 'tab')
UNIT = (150.0, 35.0)         # jcom.ui
UNDER = ('panel', 'jcom.ui', 'fpic', 'ubutton')
LINE = {13.0: 15.0, 16.0: 18.0, 24.0: 27.0}
ONE = {'comment': {13.0: 21.0, 16.0: 24.0, 24.0: 33.0}}         # heights of one line in Cycling '74's help files
BOX = {13.0: 23.0, 16.0: 26.0, 24.0: 35.0}


def new_size(old):
    return 13.0 if old < 14 else 16.0 if old < 20 else 24.0


def face(box, patcher):
    f = box.get('fontface', patcher.get('default_fontface', 0))
    f = {'bold': 1, 'italic': 2, 'bold italic': 3}.get(f, f)
    return (f or 0) | (1 if 'bold' in str(box.get('fontname', '')).lower() else 0)


def wrapped(text, px, table, avail):
    """(lines, widest line) of text wrapped at avail pixels."""
    space = pd.text_width(' ', px, table)
    lines, widest = 0, 0.0
    for para in str(text).replace('\r', '\n').split('\n'):
        line, lines = 0.0, lines + 1
        for word in para.split():
            w = pd.text_width(word, px, table)
            if line and line + space + w > avail:
                widest, line, lines = max(widest, line), w, lines + 1
            else:
                line = line + space + w if line else w
        widest = max(widest, line)
    return max(lines, 1), widest


def text_of(box):
    t = box.get('text')
    return t if isinstance(t, str) else ' '.join(map(str, t)) if isinstance(t, list) else ''


def resized(box, patcher, old):
    """(width, height, font size or None, lines) of a box after the change; old = its rectangle (text area)."""
    c, w, h = box['maxclass'], old[2], old[3]
    if c not in FONTED:
        return w, h, None, None
    before = pd.font_px(box, patcher)
    px = new_size(before)
    if c in WRAPS:
        text, table = text_of(box), pd.font_table('arial', face(box, patcher))
        pad = 12.0 if c == 'comment' else 18.0
        was = pd.font_table(box.get('fontname', patcher.get('default_fontname', 'Arial')), face(box, patcher))
        n_old, _ = wrapped(text, before, was, max(w - 8.0, 10.0))
        if h < 2.4 * before and '\n' not in text.strip():
            n_old = 1           # no room for a second line: the authors' width was only a little short
        _, full = wrapped(text, px, table, 1e9)
        if c == 'comment' and n_old > 1:
            width = max(w * px / before * 0.88, 60.0)           # as many lines as before, or fewer
        elif n_old > 1:
            width = max(w * 1.2, 60.0)
        else:
            width = full + pad
        width = min(width, full + pad)
        n, widest = wrapped(text, px, table, width - pad + 0.5)
        width = max(width, widest + pad)
        if c == 'newobj':
            ports = max(box.get('numinlets') or 0, box.get('numoutlets') or 0)
            width = max(width, 14.0 + 13.0 * (ports - 1), 30.0)
        if c == 'message':
            width = max(width, 32.0, w)
        if not text.strip() or '#' in text:     # the text comes at run time (set, #1): the authors' room for it
            width = max(width, w * (1.12 if px != before else 1.0))
        one = ONE.get(c, BOX)[px]
        return round(width + 0.5), one + (n - 1) * LINE[px], px, n
    if c == 'textbutton':
        return max(w * 1.15, pd.text_width(text_of(box), px, pd.font_table('arial')) + 16), max(h, BOX[px]), px, None
    if c == 'tab':
        return w * 1.2, max(h, BOX[px]), px, None
    if c == 'umenu':
        items = box.get('items') or []
        words = [' '.join(x) for x in _items(items)]
        need = max([pd.text_width(x, px, pd.font_table('arial')) for x in words] + [0.0]) + 30.0
        return max(w, min(need, w * 1.35)), BOX[px], px, None
    return round(max(w * 1.2, 50.0)), max(BOX[px], h if c == 'textedit' else 0.0), px, None


def _items(items):
    line = []
    for x in items if isinstance(items, list) else []:
        if x == ',':
            yield line
            line = []
        else:
            line.append(str(x))
    if line:
        yield line


def meet(a, b, axis, shrink=2.0):
    """How far the intervals of rectangles a and b overlap on an axis (0: x, 1: y)."""
    return min(a[axis] + a[axis + 2], b[axis] + b[axis + 2]) - max(a[axis], b[axis]) - shrink


def inside(a, b):
    """a lies on b (with its middle and most of its area)."""
    cx, cy = a[0] + a[2] / 2, a[1] + a[3] / 2
    return b[0] <= cx <= b[0] + b[2] and b[1] <= cy <= b[1] + b[3] and a[2] <= b[2] + 4 and a[3] <= b[3] + 4


def solve(starts, sizes, after, parents, margins, names):
    """Longest path on one axis. starts/sizes by name; after[j] = boxes that must end GAP before j starts;
    parents[c] = the containers of c; margins[(c, p)] = (distance start-start, distance end-end).
    Returns (start, end) by name."""
    order = sorted(names, key=lambda i: (starts[i], 0 if i in names.containers else 1))
    s, e = {}, {}
    kids = {}
    for c, ps in parents.items():
        for p in ps:
            kids.setdefault(p, []).append(c)

    def end(i, seen=()):
        if i in names.containers and i not in seen:
            own = [end(k, seen + (i,)) + margins[(k, i)][1] for k in kids.get(i, []) if k in s]
            return max([s[i] + sizes[i] if not own else s[i] + 10.0] + own)
        return s[i] + sizes[i]
    last, value = None, 0.0
    k = 0
    while k < len(order):
        group = [i for i in order[k:] if starts[i] == starts[order[k]]]
        k += len(group)
        at = starts[group[0]] if last is None else value + starts[group[0]] - last
        for i in group:
            for j in after.get(i, ()):
                if j in s:
                    at = max(at, end(j) + names.gap(j, i))
            for p in parents.get(i, ()):
                if p in s:
                    at = max(at, s[p] + margins[(i, p)][0])
        for i in group:
            s[i] = at
        last, value = starts[group[0]], at
    for i in order:
        e[i] = end(i)
    return s, e


class Names(list):
    """The box ids of a patcher, with what solve() needs to know about them."""
    def __init__(self, boxes, containers, old):
        super().__init__(boxes)
        self.boxes, self.containers, self.old, self.axis = boxes, containers, old, 0

    def gap(self, a, b):
        """GAP; between two comments the authors' own distance (a paragraph stays one), 2 to 10 pixels."""
        if self.boxes[a]['maxclass'] == self.boxes[b]['maxclass'] == 'comment' and self.axis:
            return min(max(self.old[b][1] - self.old[a][1] - self.old[a][3], 2.0), 10.0)
        if self.boxes[a]['maxclass'] == self.boxes[b]['maxclass'] in ('jcom.ui', 'jcom.paramui'):
            k = self.axis           # module frames and their rows stand side by side without a gap
            return min(max(self.old[b][k] - self.old[a][k] - self.old[a][k + 2], -2.0), GAP)
        return GAP


def layout(patcher, view, hosts=None):
    """Lay out one view of one patcher. Returns (map x, map y): functions from old to new coordinates."""
    key = 'patching_rect' if view == 'patching' else 'presentation_rect'
    boxes = {b['box']['id']: b['box'] for b in patcher.get('boxes', [])
             if view == 'patching' or b['box'].get('presentation')}
    boxes = {i: b for i, b in boxes.items() if b.get(key) or b.get('patching_rect')}
    if not boxes:
        return (lambda v: v), (lambda v: v)
    old, size = {}, {}
    for i, b in boxes.items():
        r = [float(v) for v in (b.get(key) or b['patching_rect'])]
        old[i] = pd.ink_rect(b, r, patcher) if text_of(b).strip() else r
        size[i] = resized(b, patcher, r)
        if b['maxclass'] == 'bpatcher':
            name = b.get('name')
            if name == HEADER:
                size[i] = (r[2], HEADER_H, None, None)
            elif hosts and name in hosts:       # shows the same part of a shared abstraction as before
                fx, fy = hosts[name]
                size[i] = (max(r[2], fx(r[2])), fy(r[3]), None, None)
    # boxes whose top edges lie within 3 px are one row: the same top edge afterwards
    tops, row = {}, None
    for i in sorted(boxes, key=lambda i: old[i][1]):
        if row is None or old[i][1] - row > 3.0:
            row = old[i][1]
        tops[i] = row
    containers = {i for i, b in boxes.items() if b['maxclass'] in UNDER}
    names = Names(boxes, containers, old)
    parents, margins = {}, ({}, {})
    ids = list(boxes)
    for a in ids:
        for p in containers:
            if a != p and inside(old[a], old[p]) and (a not in containers or old[a][2] * old[a][3] < old[p][2] * old[p][3]):
                parents.setdefault(a, []).append(p)
                for ax in (0, 1):
                    o, q = old[a], old[p]
                    start = (tops[a] if ax else o[0]) - (tops[p] if ax else q[0])
                    margins[ax][(a, p)] = (max(start, 0.0), max(min(q[ax] + q[ax + 2] - o[ax] - o[ax + 2], 40.0), 4.0))

    def related(a, b):
        return a in parents.get(b, ()) or b in parents.get(a, ())
    glued = set()
    after = ({}, {})
    pairs = []
    for n, a in enumerate(ids):
        for b in ids[n + 1:]:
            if related(a, b) or boxes[a].get('hidden') or boxes[b].get('hidden'):
                continue
            if (a in containers) != (b in containers) and meet(old[a], old[b], 0) > 0 and meet(old[a], old[b], 1) > 0:
                continue        # partly on a panel: left as the author drew it
            if pd.decoration(boxes[a]) or pd.decoration(boxes[b]):
                continue
            pairs.append((a, b))
            mx, my = meet(old[a], old[b], 0), meet(old[a], old[b], 1)
            if my <= 0:
                continue
            same_x, same_y = old[a][0] == old[b][0], tops[a] == tops[b]
            if mx > 0:          # lie on each other: part them along the axis where less is covered
                part_x = mx / min(old[a][2], old[b][2]) <= my / min(old[a][3], old[b][3])
                if same_x and same_y:
                    glued.add((a, b))
                    continue
                if (not part_x or same_x) and not same_y:
                    continue
            lo, hi = (a, b) if old[a][0] < old[b][0] else (b, a)
            after[0].setdefault(hi, []).append(lo)
    sx, ex = solve({i: old[i][0] for i in ids}, {i: size[i][0] for i in ids}, after[0], parents, margins[0], names)
    for a, b in pairs:
        if (a, b) in glued:
            continue
        if min(ex[a], ex[b]) - max(sx[a], sx[b]) > -2.0 and tops[a] != tops[b]:
            lo, hi = (a, b) if tops[a] < tops[b] else (b, a)
            after[1].setdefault(hi, []).append(lo)
    names.axis = 1
    sy, ey = solve(tops, {i: size[i][1] for i in ids}, after[1], parents, margins[1], names)

    def mapper(olds, news):
        pts = sorted({(olds[i], news[i]) for i in ids})

        def f(v):
            lo = [p for p in pts if p[0] <= v]
            hi = [p for p in pts if p[0] > v]
            if not lo:
                return v + pts[0][1] - pts[0][0]
            if not hi:
                return v + lo[-1][1] - lo[-1][0]
            (a, x), (b, y) = lo[-1], hi[0]
            return x + (v - a) * (y - x) / (b - a)
        return f
    fx = mapper({i: old[i][0] for i in ids}, sx)
    fy = mapper(tops, sy)
    flush = [i for i in containers if boxes[i]['maxclass'] == 'panel']
    for i in flush:                 # panels that ended at the same right edge do so again, if nothing is in the way
        edge = max(ex[j] for j in flush if abs(old[j][0] + old[j][2] - old[i][0] - old[i][2]) <= 4.0)
        if all(sx[j] >= edge or sx[j] < ex[i] or ey[j] <= sy[i] or sy[j] >= ey[i] for j in ids if j != i):
            ex[i] = edge
    if view == 'patching':
        bend(patcher, boxes, {i: b['patching_rect'] for i, b in boxes.items()},
             {i: [sx[i], sy[i], ex[i] - sx[i], ey[i] - sy[i]] for i in ids}, fx, fy)
    seen = [i for i in ids if not boxes[i].get('hidden')] or ids       # hidden helpers do not make the window larger
    right = max([old[i][0] + old[i][2] for i in seen if boxes[i].get('name') != HEADER] + [0.0])
    bottom = max(old[i][1] + old[i][3] for i in seen)
    for i in ids:
        b = boxes[i]
        b[key] = [round(sx[i], 1), round(sy[i], 1), round(ex[i] - sx[i], 1), round(ey[i] - sy[i], 1)]
    new_right = max([ex[i] for i in seen if boxes[i].get('name') != HEADER] + [0.0])
    new_bottom = max(ey[i] for i in seen)
    # beyond the last start the mapping follows the ends (for the size of windows and bpatchers)
    fx.end = lambda v: new_right + max(v - right, 0.0) if v >= right - 3 else fx(v)
    fy.end = lambda v: new_bottom + max(v - bottom, 0.0) if v >= bottom - 3 else fy(v)
    fx.right, fy.bottom = new_right, new_bottom
    return fx, fy


def port_x(rect, k, n):
    """x of inlet/outlet k of n on a box."""
    return rect[0] + 9.5 + (k * (rect[2] - 19.0) / (n - 1) if n and n > 1 else 0.0)


def bend(patcher, boxes, old, new, fx, fy):
    """Bent patch cords: their corners follow the boxes; straight-down parts stay below and above their ports."""
    for l in patcher.get('lines', []):
        l = l['patchline']
        m = l.get('midpoints')
        (a, o), (b, i) = l['source'], l['destination']
        if not m or a not in old or b not in old:
            continue
        x0, x1 = m[0], m[-2]
        n0 = port_x(new[a], o, boxes[a].get('numoutlets'))
        n1 = port_x(new[b], i, boxes[b].get('numinlets'))
        low, high = old[a][1] + old[a][3], old[b][1]
        out = []
        for k in range(0, len(m) - 1, 2):
            x, y = m[k], m[k + 1]
            out.append(round(n0 if abs(x - x0) < 1.0 else n1 if abs(x - x1) < 1.0 else fx(x), 1))
            if 0 <= y - low <= 20:
                y = new[a][1] + new[a][3] + min(y - low, 9.0)
            elif 0 <= high - y <= 20:
                y = new[b][1] - min(high - y, 9.0)
            else:
                y = fy(y)
            out.append(round(y, 1))
        l['midpoints'] = out


def fonts(patcher):
    """Arial and the guideline's sizes on every box with text, and as the patcher's default."""
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if b['maxclass'] in FONTED:
            f, px = face(b, patcher), new_size(pd.font_px(b, patcher))
            b['fontname'], b['fontsize'] = 'Arial', px
            if f:
                b['fontface'] = f
            else:
                b.pop('fontface', None)
        elif 'fontname' in b and b['maxclass'] != 'bpatcher':
            b['fontname'] = 'Arial'
        if b['maxclass'] in WRAPS:
            r = b.get('presentation_rect') if b.get('presentation') and patcher.get('openinpresentation') else None
            r = r or b['patching_rect']
            pad = 12.0 if b['maxclass'] == 'comment' else 18.0
            n, _ = wrapped(text_of(b), b['fontsize'], pd.font_table('arial', f), r[2] - pad + 0.5)
            b.pop('linecount', None)
            if n > 1:
                b['linecount'] = n
    patcher['default_fontname'], patcher['default_fontsize'], patcher['default_fontface'] = 'Arial', 13.0, 0


def lighten(patcher):
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if b['maxclass'] != 'panel':
            continue
        for k in ('bgcolor', 'bgfillcolor'):
            c = pd.color(b.get(k))
            if c and c[3] >= 1.0 and max(c[:3]) - min(c[:3]) < 0.03 and 0.6 < c[0] < 0.91:
                b[k] = list(PANEL)


def drawn(rect):
    """The frame jcom.ui really draws: whole units of 150 x 35 pixels, rounded (jcom.ui.cpp, ui_oksize)."""
    return [rect[0], rect[1]] + [max(int(v / u + 0.5), 1) * u for v, u in ((rect[2], UNIT[0]), (rect[3], UNIT[1]))]


def on_frame(patcher, key, ui):
    """The visible boxes whose middle lies on a jcom.ui."""
    r = ui.get(key) or ui['patching_rect']
    for b in (b['box'] for b in patcher.get('boxes', [])):
        q = b.get(key)
        if q and b['maxclass'] in FONTED and not b.get('hidden') and (key == 'patching_rect' or b.get('presentation')) \
                and r[0] <= q[0] + q[2] / 2 <= r[0] + r[2] and r[1] <= q[1] + q[3] / 2 <= r[1] + r[3]:
            yield b


def frames(patcher, view):
    """jcom.ui gets the size it draws anyway, around its contents; a box for text at run time ends at the frame."""
    key = 'patching_rect' if view == 'patching' else 'presentation_rect'
    ends = [0.0, 0.0]
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if b['maxclass'] != 'jcom.ui' or not b.get(key):
            continue
        r = b[key]
        on = list(on_frame(patcher, key, b))
        edge = r[0] + drawn(r)[2]
        for c in on:
            q = c[key]
            if c['maxclass'] == 'message' and not text_of(c).strip() and q[0] + q[2] > edge - 4 and edge - 4 - q[0] >= 100:
                q[2] = round(edge - 4 - q[0], 1)
        need = [max([c[key][a] + c[key][a + 2] for c in on] + [0.0]) - r[a] for a in (0, 1)]
        b[key] = r[:2] + [max(drawn(r)[a + 2], math.ceil(need[a] / UNIT[a]) * UNIT[a]) for a in (0, 1)]
        ends = [max(ends[a], b[key][a] + b[key][a + 2]) for a in (0, 1)]
    return ends


def views(patcher):
    v = ['patching']
    if patcher.get('openinpresentation'):
        v.append('presentation')
    return v


def design(patcher, hosts=None, only=None):
    """The whole change on one patcher and its subpatchers. Returns the mapping of its main view."""
    main = None
    for v in only or views(patcher):
        main = layout(patcher, v, hosts)
        right, bottom = frames(patcher, v)
        if hasattr(main[0], 'right'):
            main[0].right, main[1].bottom = max(main[0].right, right), max(main[1].bottom, bottom)
    fonts(patcher)
    lighten(patcher)
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if isinstance(b.get('patcher'), dict) and b['maxclass'] != 'bpatcher':
            fx, fy = design(b['patcher'], hosts)
            window(b['patcher'], fx, fy)
    return main


def window(patcher, fx, fy):
    r = patcher.get('rect')
    if not r or not hasattr(fx, 'right'):
        return
    w, h = max(fx.right + 20.0, 300.0), max(fy.bottom + 20.0, 150.0)
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if b.get('name') == HEADER:
            w = max(w, 560.0)       # the header's five links beside the description
            b['patching_rect'] = [0.0, 0.0, min(w, MAX_W), HEADER_H]
    if w > MAX_W or h > MAX_H:
        patcher['enablehscroll'] = patcher['enablevscroll'] = 1
    patcher['rect'] = [r[0], r[1], round(min(w, MAX_W)), round(min(h, MAX_H))]
    if 'defrect' in patcher:        # Max 5's "default" rectangle wins in Max 9 (test 10: the windows stayed small)
        patcher['defrect'] = list(patcher['rect'])


def header(patcher):
    """jcom.maxhelpui: title 24, description and links 13, in a header of HEADER_H pixels."""
    n = 0
    swaps = (('@fontsize 20 @fontface regular', '@fontsize 24 @fontface regular'), ('name logo 1 2 -40', 'name logo 1 2 -55'),
             ('@orderfront 1 @fontsize 11 @fontname Arial', '@orderfront 1 @fontsize 13 @fontname Arial'),
             ('description logo 1 2 -20', 'description logo 1 2 -23'),
             ('script move redminetext $1 50', 'script move redminetext $1 60'))
    for b in (b['box'] for b in patcher['boxes']):
        t = b.get('text')
        if isinstance(t, str):
            for a, c in swaps:
                if a in t:
                    t = t.replace(a, c)
                    n += 1
            if t == '- 220':
                t, n = '- 262', n + 1
            b['text'] = t
        if b.get('varname') == 'redminetext':
            b['fontsize'], b['patching_rect'] = 13.0, b['patching_rect'][:2] + [262.0, 22.0]
        if b['maxclass'] == 'panel':
            b['patching_rect'][3] = HEADER_H
    return n


def order(patcher):
    """What must not change: boxes from left to right, the numbering of inlets and outlets, and the order of the
    destinations of every outlet (right to left, by box and by inlet)."""
    boxes = {b['box']['id']: b['box'] for b in patcher.get('boxes', [])}
    x = {i: b['patching_rect'][0] for i, b in boxes.items()}
    ports = [sorted((i for i, b in boxes.items() if b['maxclass'] == c), key=lambda i: (x[i], boxes[i]['patching_rect'][1]))
             for c in ('inlet', 'outlet')]
    outs = {}
    for l in patcher.get('lines', []):
        l = l['patchline']
        if l['destination'][0] in boxes and l['source'][0] in boxes:
            outs.setdefault(tuple(l['source']), []).append(tuple(l['destination']))
    sends = {o: sorted(d, key=lambda t: (x[t[0]], boxes[t[0]]['patching_rect'][1], t[1])) for o, d in outs.items()
             if len(d) > 1}
    subs = [order(b['patcher']) for b in boxes.values() if isinstance(b.get('patcher'), dict)]
    return ports, sends, subs


def cords(patcher):
    """Set of cords, to prove that none was lost or moved."""
    c = sorted((tuple(l['patchline']['source']), tuple(l['patchline']['destination'])) for l in patcher.get('lines', []))
    return c, [cords(b['box']['patcher']) for b in patcher.get('boxes', []) if isinstance(b['box'].get('patcher'), dict)]


def overlaps(patcher, view):
    """Pairs of boxes with text on another box (panels and the like lie under text on purpose)."""
    key = 'patching_rect' if view == 'patching' else 'presentation_rect'
    v = [b['box'] for b in patcher.get('boxes', []) if not b['box'].get('hidden')
         and (view == 'patching' or b['box'].get('presentation'))]
    v = [(b, b.get(key) or b['patching_rect']) for b in v if b['maxclass'] not in UNDER and not pd.decoration(b)]
    v = [(b, pd.ink_rect(b, r, patcher)) for b, r in v if b['maxclass'] != 'comment' or text_of(b).strip()]
    return [(a['id'], b['id']) for n, (a, r) in enumerate(v) for b, q in v[n + 1:]
            if (a['maxclass'] in FONTED or b['maxclass'] in FONTED) and pd.overlap(r, q)]


def problems(patcher, where, only=None):
    bad = []
    for b in (b['box'] for b in patcher.get('boxes', [])):
        if b['maxclass'] in FONTED:
            f, px = b.get('fontname', patcher.get('default_fontname')), pd.font_px(b, patcher)
            if f != 'Arial' or px not in SIZES:
                bad.append(f'{where} {b["id"]}: {f} {px:g}')
            elif b['maxclass'] == 'comment' and not only and not b.get('presentation_rect'):
                n, _ = wrapped(text_of(b), px, pd.font_table('arial', face(b, patcher)), b['patching_rect'][2] - 11.0)
                if n > b.get('linecount', 1):       # Max draws as many lines as linecount says (test 9)
                    bad.append(f'{where} {b["id"]}: text cut off')
        if isinstance(b.get('patcher'), dict) and b['maxclass'] != 'bpatcher':
            bad += problems(b['patcher'], f'{where} > {text_of(b)[:30]}')
    for v in only or views(patcher):
        bad += [f'{where}: {a} and {b} overlap' for a, b in overlaps(patcher, v)]
        key = 'patching_rect' if v == 'patching' else 'presentation_rect'
        for u in (b['box'] for b in patcher.get('boxes', []) if b['box']['maxclass'] == 'jcom.ui' and b['box'].get(key)):
            f = drawn(u[key])
            bad += [f'{where}: {c["id"]} hangs over the frame of jcom.ui {u["id"]}' for c in on_frame(patcher, key, u)
                    if c[key][0] + c[key][2] > f[0] + f[2] or c[key][1] + c[key][3] > f[1] + f[3]]
    r = patcher.get('rect')
    d = patcher.get('defrect')
    if r and not only and d and [round(v) for v in d[2:]] != [round(v) for v in r[2:]]:
        bad.append(f'{where}: Max opens the window with defrect {d[2]:g} x {d[3]:g}, not {r[2]:g} x {r[3]:g}')
    if r and not only and (r[2] > MAX_W or r[3] > MAX_H):
        bad.append(f'{where}: window {r[2]:g} x {r[3]:g}')
    return bad


def find(pkg, test):
    for sub in ('help', 'patchers'):
        for dp, _, fn in os.walk(os.path.join(pkg, sub)):
            for f in sorted(fn):
                if test(f):
                    yield os.path.join(dp, f)


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(path, data):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent='\t', ensure_ascii=False)
        f.write('\n')


def run(pkg, fix=False):
    """Returns (help files, problems)."""
    bad, n, hosts = [], 0, {}
    for path in find(pkg, lambda f: f in PARAMS):
        data, name = load(path), os.path.basename(path)
        view = ['presentation'] if data['patcher'].get('openinpresentation') else ['patching']
        if fix:
            fx, fy = design(data['patcher'], only=view)
            hosts[name] = (fx.end, fy.end)
            save(path, data)
        bad += problems(data['patcher'], name, view)
    for path in find(pkg, lambda f: f == HEADER) if fix else ():
        data = load(path)
        if header(data['patcher']) != 6:
            bad.append(f'{HEADER}: changed, the header cannot be set')
        save(path, data)
        js = path.replace(HEADER, 'jcom.maxhelpuiResize.js')
        with open(js, encoding='utf-8', newline='') as f:
            t = f.read()
        with open(js, 'w', encoding='utf-8', newline='') as f:
            f.write(t.replace('[0,0,x,70]', f'[0,0,x,{HEADER_H:g}]'))
    for path in find(pkg, lambda f: f.endswith('.maxhelp')):
        try:
            data = load(path)
        except ValueError:
            continue
        n += 1
        p, name = data['patcher'], os.path.basename(path)
        if fix:
            before = copy.deepcopy(p)
            fx, fy = design(p, hosts)
            window(p, fx, fy)
            if order(before) != order(p) or cords(before) != cords(p):
                bad.append(f'{name}: the order of inlets, outlets or messages would change; left as it was')
                continue
            save(path, data)
        bad += problems(p, name)
    return n, bad


def self_test():
    errors = []

    def box(i, cls, rect, **kw):
        return {'box': dict({'id': i, 'maxclass': cls, 'patching_rect': rect, 'numinlets': 1, 'numoutlets': 1}, **kw)}
    sub = {'rect': [0, 0, 100, 100], 'boxes': [box('i1', 'inlet', [12.0, 5.0, 15.0, 15.0]),
                                               box('i0', 'inlet', [10.0, 8.0, 15.0, 15.0])], 'lines': []}
    p = {'rect': [0, 0, 300, 200], 'defrect': [0, 0, 250, 150], 'default_fontname': 'Verdana', 'default_fontsize': 10.0, 'boxes': [
        box('title', 'comment', [10.0, 5.0, 200.0, 30.0], text='Title', fontsize=18.0),
        box('a', 'message', [10.0, 40.0, 60.0, 17.0], text='a message'),
        box('b', 'message', [10.0, 56.0, 60.0, 17.0], text='b message'),
        box('c', 'comment', [60.0, 41.0, 150.0, 19.0], text='lies on the first message'),
        box('late', 'message', [300.0, 80.0, 120.0, 17.0], text=''),
        box('p', 'newobj', [10.0, 80.0, 40.0, 19.0], text='p x', patcher=sub),
        box('panel', 'panel', [5.0, 36.0, 210.0, 70.0], bgcolor=[0.8, 0.8, 0.8, 1.0])],
        'lines': [{'patchline': {'source': ['a', 0], 'destination': ['p', 0],
                                 'midpoints': [19.5, 62.0, 100.0, 62.0, 100.0, 75.0, 19.5, 75.0]}}]}
    if len(problems(p, 't')) < 6:
        errors.append(f'old state: {problems(p, "t")}')
    before = copy.deepcopy(p)
    window(p, *design(p))
    if problems(p, 't'):
        errors.append(f'left: {problems(p, "t")}')
    if order(before) != order(p) or cords(before) != cords(p):
        errors.append('order changed')
    r = {b['box']['id']: b['box']['patching_rect'] for b in p['boxes']}
    if not all(inside(r[i], r['panel']) for i in 'abcp'):
        errors.append(f'panel does not cover its boxes: {r}')
    if r['late'][2] < 120:
        errors.append('no room for a text set at run time')
    if r['b'][1] < r['a'][1] + r['a'][3] + GAP:
        errors.append('rows too close')
    once = copy.deepcopy(p)
    window(p, *design(p))
    if max(abs(x - y) for b, c in zip(p['boxes'], once['boxes'])
           for x, y in zip(b['box']['patching_rect'], c['box']['patching_rect'])) > 8:
        errors.append(f'a second run changes the layout: {[(b["box"]["id"], b["box"]["patching_rect"], c["box"]["patching_rect"]) for b, c in zip(p["boxes"], once["boxes"])]}')
    cut = {'default_fontname': 'Arial', 'boxes': [box('x', 'comment', [0.0, 0.0, 60.0, 50.0], text='much too long for one',
                                                      fontsize=13.0)]}
    if problems(cut, 't') != ['t x: text cut off']:
        errors.append(f'a cut-off text is not seen: {problems(cut, "t")}')
    ui = {'default_fontname': 'Arial', 'boxes': [
        box('ui', 'jcom.ui', [0.0, 0.0, 339.0, 103.0]), box('m', 'message', [120.0, 60.0, 210.0, 23.0], text='', fontsize=13.0),
        box('n', 'comment', [10.0, 80.0, 60.0, 30.0], text='name', fontsize=13.0)]}
    if [x.split()[1] for x in problems(ui, 't')] != ['m', 'n']:     # test 10: wider than the frame jcom.ui draws
        errors.append(f'boxes over the frame of jcom.ui: {problems(ui, "t")}')
    frames(ui, 'patching')
    if problems(ui, 't') or ui['boxes'][0]['box']['patching_rect'][2:] != [300.0, 140.0]:
        errors.append(f'jcom.ui after the fix: {problems(ui, "t")} {ui["boxes"]}')
    swapped = copy.deepcopy(once)
    i = swapped['boxes'][5]['box']['patcher']['boxes']
    i[0]['box']['patching_rect'][0] = 0.0       # counter-test: the first inlet would become the second
    if order(swapped) == order(once):
        errors.append('a changed inlet order is not seen')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main(argv):
    sys.stdout.reconfigure(errors='replace')
    if argv == ['--self-test']:
        return self_test()
    fix = argv[:1] == ['--fix']
    argv = argv[1:] if fix else argv
    if len(argv) != 1 or argv[0].startswith('-') or not os.path.isdir(argv[0]):
        print(__doc__)
        return 2
    n, bad = run(argv[0], fix)
    for b in bad[:60]:
        print(b)
    if len(bad) > 60:
        print(f'... {len(bad) - 60} more')
    print(f'help design: {n} help files, {len(bad)} problems' + (' left' if fix else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
