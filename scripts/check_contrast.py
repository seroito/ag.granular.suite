#!/usr/bin/env python3
"""Check the readability of text in patchers: text colour against the colour behind it.

Usage:  check_contrast.py [--min RATIO] [--theme FILE.maxtheme]... [--list] [--fix] PACKAGE_OR_FILE...
        check_contrast.py --self-test

For every text (in the patching view, and in the presentation view where a patcher opens in it: comment,
message, number, flonum, attrui, textedit, umenu,
textbutton) the check works out the colour Max 9 draws the text in and the colour behind it, for several
Max 9 themes, and computes the WCAG 2 contrast ratio. Text below the minimum (default 4.5, WCAG AA for normal
text) in any theme is reported; exit status 1 when there is any.

Where a colour comes from, as in Max 9 (refpages, dynamiccolor_default, user test 7, 2026-12-11):
  - the box's own attribute, else the package style (styles/*.maxstyle of a package given as argument, used
    by a patcher whose "style" names it: the section of the class, else the slot in its "default" section),
    else the theme slot of that attribute:
      comment textcolor -> textcolor; number/flonum/attrui/textedit/umenu textcolor -> textcolor_inverse;
      message textcolor -> textcolor_inverse; number/flonum/attrui/textedit bgcolor -> bgcolor;
      message/umenu bgfillcolor -> bgfillcolor; textbutton textcolor -> live_control_fg_off, bgcolor ->
      live_control_bg; panel bgfillcolor -> live_control_bg.
  - behind a comment without its own opaque background: the topmost box below it in the same patcher whose
    presentation rectangle holds the comment's centre and that paints a background (panel, jcom.ui, bpatcher
    with a bgcolor): first the boxes after it in the file (Max draws a later box further back), then the
    background layer (jcom.ui, which Jamoma
    creates with JBOX_BACKGROUND, and boxes with background 1) wherever they are in the file; else the
    patcher's own background, else the theme's locked_bgcolor.
Text whose colour and background both come from the theme is the theme's own pair and is not reported.

--fix (package copies only; make_package.py): only adds colours, see fix(). The author's hue stays where the
text has one; it is moved towards black or white only as far as the ratio needs. A comment on a background that
changes with the theme gets a background of its own (light grey 0.949 for dark text, dark grey 0.3 for light
text, never black: user, test 7). The presentation view comes first; a text in the patching view is only changed when
that leaves the presentation view readable (a white label on a dark panel may lie on the light page while it is
edited; --list shows these, they do not count as errors).

Themes: without --theme, the built-in table of five Max 9 themes (values from Max 9.x's
resources/interfaces/themes and the user's followlivetheme.maxtheme, 2026-12-11): default, light, live-dark,
live-light and follow-live (the Ableton Live theme the user's Max follows).
"""
import glob
import json
import os
import sys

THEMES = {
    'default': {
        'textcolor': [0.85, 0.85, 0.85], 'textcolor_inverse': [0.9, 0.9, 0.9], 'bgcolor': [0.125, 0.125, 0.125],
        'locked_bgcolor': [0.235, 0.235, 0.235], 'bgfillcolor': [0.172, 0.172, 0.172],
        'live_control_bg': [0.262, 0.262, 0.262], 'live_control_fg_off': [0.85, 0.85, 0.85]},
    'light': {
        'textcolor': [0.0, 0.0, 0.0], 'textcolor_inverse': [0.0, 0.0, 0.0], 'bgcolor': [0.8, 0.8, 0.8],
        'locked_bgcolor': [0.949, 0.949, 0.949], 'bgfillcolor': [0.8, 0.8, 0.8],
        'live_control_bg': [0.647, 0.647, 0.647], 'live_control_fg_off': [0.0, 0.0, 0.0]},
    'live-dark': {
        'textcolor': [0.71, 0.71, 0.71], 'textcolor_inverse': [0.71, 0.71, 0.71], 'bgcolor': [0.118, 0.118, 0.118],
        'locked_bgcolor': [0.212, 0.212, 0.212], 'bgfillcolor': [0.164, 0.164, 0.164],
        'live_control_bg': [0.118, 0.118, 0.118], 'live_control_fg_off': [0.71, 0.71, 0.71]},
    'live-light': {
        'textcolor': [0.071, 0.071, 0.071], 'textcolor_inverse': [0.071, 0.071, 0.071],
        'bgcolor': [0.812, 0.812, 0.812], 'locked_bgcolor': [0.647, 0.647, 0.647],
        'bgfillcolor': [0.729, 0.729, 0.729], 'live_control_bg': [0.812, 0.812, 0.812],
        'live_control_fg_off': [0.071, 0.071, 0.071]},
    'follow-live': {
        'textcolor': [0.839, 0.792, 0.659], 'textcolor_inverse': [0.839, 0.792, 0.659],
        'bgcolor': [0.039, 0.094, 0.114], 'locked_bgcolor': [0.165, 0.212, 0.231],
        'bgfillcolor': [0.103, 0.151, 0.171], 'live_control_bg': [0.039, 0.094, 0.114],
        'live_control_fg_off': [0.839, 0.792, 0.659]},
}
UI_DEFAULT = [0.933, 0.933, 0.933, 1.0]     # jcom.ui's bgcolor default (jcom.ui.cpp)

# class -> (text attribute, its theme slot, background attribute, its theme slot)
TEXT = {
    'comment': ('textcolor', 'textcolor', 'bgcolor', None),
    'message': ('textcolor', 'textcolor_inverse', 'bgfillcolor', 'bgfillcolor'),
    'number': ('textcolor', 'textcolor_inverse', 'bgcolor', 'bgcolor'),
    'flonum': ('textcolor', 'textcolor_inverse', 'bgcolor', 'bgcolor'),
    'attrui': ('textcolor', 'textcolor_inverse', 'bgcolor', 'bgcolor'),
    'textedit': ('textcolor', 'textcolor_inverse', 'bgcolor', 'bgcolor'),
    'umenu': ('textcolor', 'textcolor_inverse', 'bgfillcolor', 'bgfillcolor'),
    'textbutton': ('textcolor', 'live_control_fg_off', 'bgcolor', 'live_control_bg'),
    'tab': ('textcolor', 'textcolor_inverse', 'tabcolor', None),
}
TAB_FILL = [0.39, 0.39, 0.39, 1.0]     # what Max 9 drew for a tab without a tabcolor (look test L6, 2026-12-13)


def usage():
    sys.stderr.write(__doc__)
    return 2


def color(v):
    """An RGBA list from an attribute value (list or bgfillcolor dict), else None."""
    if isinstance(v, dict):
        v = v.get('color') if v.get('type', 'color') == 'color' else v.get('color1') or v.get('color')
    if isinstance(v, list) and len(v) >= 3 and all(isinstance(x, (int, float)) for x in v[:4]):
        return [float(x) for x in v[:3]] + [float(v[3]) if len(v) > 3 else 1.0]
    return None


def over(fg, bg):
    """Composite fg (RGBA) over the opaque bg (RGB)."""
    a = fg[3]
    return [fg[i] * a + bg[i] * (1 - a) for i in range(3)]


def luminance(c):
    def ch(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def prect(box, view='presentation'):
    return (box.get('presentation_rect') if view == 'presentation' else None) or box.get('patching_rect')


def styled(box, attr, style):
    """(colour, True) from the box or the style, else (None, False)."""
    c = color(box.get(attr))
    if c is None and attr == 'bgfillcolor':
        c = color(box.get('bgcolor'))
    if c is None and style:
        s = style.get(box.get('maxclass'), {})
        c = color(s.get(attr)) or color(s.get(attr + '_color')) or \
            (color(s.get('textcolor_inverse')) if attr == 'textcolor' and box.get('maxclass') != 'comment' else None)
        if c is None and box.get('maxclass') in TEXT:
            t = TEXT[box['maxclass']]
            slot = t[1] if attr == t[0] else t[3] if attr == t[2] else None
            c = color(style.get('default', {}).get(slot)) if slot else None
    return c


def painter(box, style, theme):
    """The background colour (RGBA) a box paints behind others, or None."""
    c = box.get('maxclass')
    if c == 'panel':
        return styled(box, 'bgfillcolor', style) or theme['live_control_bg'] + [1.0]
    if c == 'jcom.ui':
        return color(box.get('bgcolor')) or UI_DEFAULT
    if c == 'bpatcher':
        return color(box.get('bgcolor'))
    return None


def colours(patcher, boxes, i, style, th, view='presentation'):
    """(text RGB, background RGB, text from theme, background from theme) of boxes[i] in theme th."""
    b = boxes[i]
    c = b.get('maxclass')
    tattr, tslot, battr, bslot = TEXT[c]
    tc = styled(b, tattr, style)
    own_bg = styled(b, battr, style)
    if c == 'tab' and own_bg is None:
        own_bg = TAB_FILL
    pb = (color(patcher.get('editing_bgcolor')) if view == 'patching' else None) or \
        color(patcher.get('locked_bgcolor')) or color(patcher.get('bgcolor'))
    # behind a see-through page (a bpatcher's) lies another patcher of the package: the style's page, if it has one
    under = color(((style or {}).get('default') or {}).get('locked_bgcolor')) or th['locked_bgcolor']
    page = over(pb, under) if pb else th['locked_bgcolor']
    behind = None
    r = prect(b, view)
    if r and (own_bg is None or own_bg[3] < 1.0):
        cx, cy = r[0] + r[2] / 2, r[1] + r[3] / 2
        # front to back: the normal layer below b, which is the boxes AFTER b in the file (a later box is drawn
        # further back: in Max 9's own help files every panel under text comes after that text, 582 of 582,
        # 2026-12-13; the first version took the boxes before b and missed 10 suite and 22 Jamoma057 texts),
        # then the background layer (jcom.ui is JBOX_BACKGROUND, boxes with background 1), wherever they are
        back = lambda o: o.get('maxclass') == 'jcom.ui' or bool(o.get('background'))
        order = [o for o in boxes[i + 1:] if not back(o)] + [o for o in boxes if back(o) and o is not b]
        for o in order:
            orc = prect(o, view) if view == 'patching' or o.get('presentation') else None
            p = painter(o, style, th) if orc else None
            if p and orc[0] <= cx < orc[0] + orc[2] and orc[1] <= cy < orc[1] + orc[3]:
                behind = over(p, page)      # a see-through panel mixes with the patcher's page
                break
    if behind is None and pb:
        behind = page
    bg_theme = behind is None and own_bg is None
    base = behind or th['locked_bgcolor']
    if own_bg is not None:
        bg = over(own_bg, base)
        bg_theme = own_bg[3] < 1.0 and behind is None
    elif bslot and c != 'comment':
        bg, bg_theme = th[bslot], True
    else:
        bg = base
    text = over(tc, bg) if tc else th[tslot]
    return text, bg, tc is None, bg_theme


def readable(text, bg, minimum):
    """text (RGB) moved towards black or white, whichever reads better on bg, until the ratio is reached."""
    target = [0.0, 0.0, 0.0] if ratio([0, 0, 0], bg) >= ratio([1, 1, 1], bg) else [1.0, 1.0, 1.0]
    for k in range(21):
        t = [text[j] + (target[j] - text[j]) * k / 20 for j in range(3)]
        if ratio(t, bg) >= minimum:
            return [round(x, 3) for x in t] + [1.0]
    return target + [1.0]


LIGHT_BG, DARK_BG = [0.949, 0.949, 0.949, 1.0], [0.3, 0.3, 0.3, 1.0]   # no black (user, test 7)


def fix(b, patcher, boxes, i, style, themes, minimum, view='presentation'):
    """Give b colours that read in every theme. Only adds colours: the text keeps its hue where it has one.
      - background the same in every theme: the text colour, moved towards black or white as far as needed;
      - background from the theme: a comment gets a background of its own (light grey for dark text, dark
        grey for light text, whichever reads better with the text's own colour), other boxes the same
        background; then the text as above. Text without a colour of its own gets plain black or white."""
    c = b.get('maxclass')
    tattr, tslot, battr, bslot = TEXT[c]
    per = [colours(patcher, boxes, i, style, th, view) for th in themes.values()]
    bgs = {tuple(round(x, 3) for x in p[1]) for p in per}
    if len(bgs) > 1:
        t0 = per[0][0] if not per[0][2] else [0.0, 0.0, 0.0]     # theme text: Max 5's black
        new_bg = LIGHT_BG if ratio(t0, LIGHT_BG) >= ratio(t0, DARK_BG) else DARK_BG
        b['bgfillcolor' if battr == 'bgfillcolor' else 'bgcolor'] = list(new_bg)
        if battr == 'bgfillcolor':
            b['bgfillcolor'] = {'type': 'color', 'color': list(new_bg), 'color1': list(new_bg),
                                'color2': list(new_bg), 'angle': 270.0, 'proportion': 0.39}
        per = [colours(patcher, boxes, i, style, th, view) for th in themes.values()]
    text, bg = per[0][0], per[0][1]
    if all(ratio(p[0], p[1]) >= minimum for p in per):
        return
    if per[0][2]:       # no colour of its own: plain black or white, as Max 5 drew it
        b[tattr] = [0.0, 0.0, 0.0, 1.0] if ratio([0, 0, 0], bg) >= ratio([1, 1, 1], bg) else [1.0, 1.0, 1.0, 1.0]
    else:
        b[tattr] = readable(text, bg, minimum)
    if c == 'textbutton':
        on_bg = color(b.get('bgoncolor'))
        on_t = color(b.get('textoncolor'))
        if on_bg and on_t and ratio(on_t[:3], on_bg[:3]) < minimum:
            b['textoncolor'] = readable(on_t[:3], on_bg[:3], minimum)


def worst_of(patcher, boxes, i, style, themes, minimum, view):
    """(theme, ratio, text, background) of the theme in which boxes[i] reads worst, if below minimum."""
    worst = None
    for name, th in themes.items():
        text, bg, t_theme, bg_theme = colours(patcher, boxes, i, style, th, view)
        if t_theme and bg_theme:
            continue                    # the theme's own pair
        q = ratio(text, bg)
        if q < minimum and (worst is None or q < worst[1]):
            worst = (name, q, text, bg)
    return worst


def check(patcher, where, styles, themes, minimum, found, shown=False, do_fix=False, editing=None):
    """Append (where, box, worst) to found; texts low only while a patcher is edited, whose colours the
    presentation view needs, go to the list editing."""
    shown = shown or bool(patcher.get('openinpresentation'))
    style = styles.get(patcher.get('style', ''))
    boxes = [b['box'] for b in patcher.get('boxes', []) if 'box' in b]
    for i, b in enumerate(boxes):
        if isinstance(b.get('patcher'), dict):
            check(b['patcher'], where + ' > ' + str(b.get('text', b.get('id'))), styles, themes, minimum, found,
                  shown and b.get('maxclass') == 'bpatcher', do_fix, editing)
        c = b.get('maxclass')
        if c not in TEXT or b.get('hidden') or (c == 'comment' and not str(b.get('text', '')).strip()):
            continue
        presented = shown and bool(b.get('presentation'))
        for view in (['presentation'] if presented else []) + ['patching']:
            worst = worst_of(patcher, boxes, i, style, themes, minimum, view)
            if not worst:
                continue
            if view == 'patching' and presented:
                trial = dict(b)
                tb = boxes[:i] + [trial] + boxes[i + 1:]
                fix(trial, patcher, tb, i, style, themes, minimum, view)
                if any(worst_of(patcher, tb, i, style, themes, minimum, v) for v in ('presentation', 'patching')):
                    if editing is not None:
                        editing.append((where, b, worst))
                    continue
            if do_fix:
                fix(b, patcher, boxes, i, style, themes, minimum, view)
            if not any(x[1] is b for x in found[-1:]):
                found.append((where, b, worst))


def load_styles(paths):
    styles = {}
    for p in paths:
        for f in glob.glob(os.path.join(p, 'styles', '*.maxstyle')):
            with open(f, encoding='utf-8') as h:
                s = json.load(h)
            styles[s.get('name', os.path.splitext(os.path.basename(f))[0])] = s
    return styles


def load_theme(path):
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    s = d['styledefaults']
    ids = {e['id']: e.get('oncolor') or e.get('color') for e in d.get('colors', [])}
    t = {k: s[k][:3] for k in ('textcolor', 'textcolor_inverse', 'bgcolor', 'locked_bgcolor')}
    t['bgfillcolor'] = s.get('bgfillcolor_color', s['bgcolor'])[:3]
    for k in ('live_control_bg', 'live_control_fg_off'):
        t[k] = ids[k][:3]
    return t


def files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for dp, dn, fn in os.walk(p):
            dn.sort()
            for f in sorted(fn):
                if f.endswith(('.maxpat', '.maxhelp')):
                    yield os.path.join(dp, f)


def self_test():
    """The user's test 7 cases in small: a theme-coloured label on a light panel (control's panel+algorithm),
    a red label on a theme background (sur.speaker.delay~), a textbutton with white text on grey; each must
    be found, and nothing after --fix. Also the theme's own pair (no colours at all) must not be found."""
    def box(i, **kw):
        return {'box': dict({'id': f'obj-{i}', 'presentation': 1}, **kw)}
    # boxes in file order as Max saves them: a panel comes after the text it holds (drawn further back)
    patcher = {'openinpresentation': 1, 'boxes': [
        box(2, maxclass='comment', text='parameters:', presentation_rect=[10, 10, 80, 20]),
        box(3, maxclass='textbutton', text='FREEZE', bgcolor=[0.83, 0.83, 0.83, 1.0],
            textcolor=[1.0, 1.0, 1.0, 1.0], presentation_rect=[10, 40, 60, 20]),
        box(4, maxclass='comment', text='B', textcolor=[1.0, 0.0, 0.0, 1.0], presentation_rect=[400, 10, 20, 20]),
        box(5, maxclass='comment', text='theme pair', presentation_rect=[400, 40, 80, 20]),
        box(1, maxclass='panel', bgcolor=[0.95, 0.95, 0.95, 1.0], presentation_rect=[0, 0, 300, 200]),
        # counter-test of the first version's order: this panel comes BEFORE its comment, so it is in front
        # of it, not behind; the black comment then lies on the theme background (dark: unreadable)
        box(6, maxclass='panel', bgcolor=[0.95, 0.95, 0.95, 1.0], presentation_rect=[0, 300, 300, 100]),
        box(7, maxclass='comment', text='Map from', textcolor=[0.0, 0.0, 0.0, 1.0],
            presentation_rect=[10, 310, 80, 20]),
    ]}
    found = []
    check(patcher, 'self-test', {}, THEMES, 4.5, found)
    ids = sorted(b['id'] for _, b, _ in found)
    ok = ids == ['obj-2', 'obj-3', 'obj-4', 'obj-7']
    fixed = []
    check(patcher, 'self-test', {}, THEMES, 4.5, [], do_fix=True)
    check(patcher, 'self-test', {}, THEMES, 4.5, fixed)
    ok = ok and not fixed
    # fixed light look (2026-12-13): the "default" section counts, and the patching view is checked too
    light = {'S': {'default': {'textcolor': [0.0, 0.0, 0.0, 1.0]}}}
    p2 = {'style': 'S', 'bgcolor': [0.95, 0.95, 0.95, 1.0], 'editing_bgcolor': [0.95, 0.95, 0.95, 1.0], 'boxes': [
        {'box': {'id': 'black', 'maxclass': 'comment', 'text': 'x', 'patching_rect': [0, 0, 50, 20]}},
        {'box': {'id': 'yellow', 'maxclass': 'comment', 'text': 'x', 'textcolor': [1.0, 1.0, 0.0, 1.0],
                 'patching_rect': [0, 30, 50, 20]}}]}
    # a see-through panel on the light page stays light (jcom.hub help, 2026-12-13)
    p2['boxes'] += [{'box': {'id': 'on-panel', 'maxclass': 'comment', 'text': 'x', 'patching_rect': [0, 60, 50, 20]}},
                    {'box': {'id': 'pan', 'maxclass': 'panel', 'bgcolor': [0.9, 0.9, 0.9, 0.1],
                             'patching_rect': [0, 55, 90, 40]}}]
    found = []
    check(p2, 'self-test', light, THEMES, 4.5, found)
    ok = ok and [b['id'] for _, b, _ in found] == ['yellow']
    # the jcom.ramp~ help as the user saw it: black comment on the theme's page, patching view only
    found = []
    check({'boxes': [{'box': {'id': 'h', 'maxclass': 'comment', 'text': 'x', 'textcolor': [0.0, 0.0, 0.0, 1.0],
                              'patching_rect': [0, 0, 50, 20]}}]}, 'self-test', {}, THEMES, 4.5, found)
    ok = ok and len(found) == 1
    print(f'self-test: found {ids}, after --fix {len(fixed)}: {"ok" if ok else "FAILED"}')
    return 0 if ok else 1


def main(argv):
    minimum, themes, paths, listing, do_fix = 4.5, {}, [], False, False
    it = iter(argv)
    for a in it:
        if a == '--self-test':
            return self_test()
        if a == '--min':
            try:
                minimum = float(next(it, 'x'))
            except ValueError:
                return usage()
        elif a == '--theme':
            t = next(it, None)
            if not t:
                return usage()
            themes[os.path.splitext(os.path.basename(t))[0]] = load_theme(t)
        elif a == '--list':
            listing = True
        elif a == '--fix':
            do_fix = True
        elif a.startswith('-'):
            return usage()
        elif not os.path.exists(a):
            sys.stderr.write(f'check_contrast.py: {a}: not found\n')
            return 2
        else:
            paths.append(a)
    if not paths:
        return usage()
    themes = themes or THEMES
    styles = load_styles([p for p in paths if os.path.isdir(p)])
    found, editing = [], []
    for f in files(paths):
        try:
            with open(f, encoding='utf-8') as h:
                d = json.load(h)
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(d.get('patcher'), dict):
            continue
        n = len(found)
        check(d['patcher'], f, styles, themes, minimum, found, do_fix=do_fix, editing=editing)
        if do_fix and len(found) > n:
            with open(f, 'w', encoding='utf-8', newline='\n') as h:
                json.dump(d, h, indent='\t', ensure_ascii=False)
                h.write('\n')
    for where, b, (theme, q, text, bg) in found + (editing if listing else []):
        if listing:
            t = str(b.get('text', ''))[:40].replace('\n', ' ')
            print(f'{where}: {b.get("maxclass")} {b.get("id")} "{t}": {q:.2f} in {theme} '
                  f'(text {[round(x, 2) for x in text]}, behind {[round(x, 2) for x in bg]})')
    print(f'{len(found)} texts below contrast {minimum}' + (' fixed' if do_fix else '') +
          (f'; {len(editing)} more only while the patcher is edited, kept for the presentation view' if editing else ''))
    return 1 if found and not do_fix else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')   # Windows console: names with ≈
    sys.exit(main(sys.argv[1:]))
