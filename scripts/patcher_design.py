#!/usr/bin/env python3
"""How Max 9 draws patchers: fonts, colours, contrast and overlapping boxes, for design reviews and checks.

Usage:  patcher_design.py survey [--themes FILE.json] [--theme NAME]... [--styles DIR]... [--min RATIO]
                                 [--list N] [--json OUT] [--fail] PACKAGE_OR_FILE...
        patcher_design.py themes MAX_THEMES_DIR [USER_THEME.maxtheme] OUT.json
        patcher_design.py calibrate OUT.maxpat
        patcher_design.py render [--themes FILE.json] [--theme NAME] [--view patching|unlocked|locked|presentation]
                                 [--fonts DIR] [--sub BOXTEXT]... [--styles DIR]... FILE OUT.png
        patcher_design.py --self-test

One file, no imports beyond Python's own, so other workspaces can call or copy it (written for the Jamoma057
port and ag.granular.suite, 2026-12-13; the user asked for a tool that also serves other Max projects).

survey   Every patcher of every .maxpat/.maxhelp below the given paths, subpatchers included, in the patching
         view (the view people read code in) and, for patchers that open in presentation or are shown in a
         bpatcher, the presentation view. Reports per package: patcher fonts and backgrounds, box fonts and
         sizes, files that mix many sizes, text whose contrast is below --min (WCAG 2, default 4.5; 3.0 for text
         of 18 px or more) in any of the themes, and boxes whose text overlaps another box. --list N shows the N
         worst cases of each kind; --json writes everything; --fail exits 1 when there is any contrast or
         overlap problem (for checks).
themes   Extracts the colours this tool needs from Max 9's resources/interfaces/themes/*.maxtheme and, if given,
         the user's own theme file (followlivetheme.maxtheme: the theme Max builds when it follows Ableton
         Live) into OUT.json, so the survey runs without a Max installation (CI). Without --themes the survey
         uses the built-in table (default, light, follow-live of 2026-12-11).
render   Draws one patcher (--sub "p panel" steps into subpatchers, repeatable) as this model predicts Max 9
         draws it, with the real fonts: --fonts DIR, else MAX_FONTS_DIR, else a Windows or macOS font folder it finds
         (without any: a warning, and texts may look cut off):
         text in a red frame is below --min contrast, text in an orange frame overlaps another box. Put it next
         to a screenshot of the same window in Max to see whether the model holds. Needs Pillow.
calibrate Writes a Max patcher that shows each case the model below cannot settle from files alone; a
         screenshot from Max 9 confirms or corrects it (see CALIBRATION).

The colour model (Max 9 refpages jbox.maxref.xml and the theme files; open points marked "calibrate"):
  - object box (newobj): "color" is the OUTLINE (jbox: "Sets the color for the object box outline"), never the
    text. Text with syntax colouring on (Max's default; "textcolor" does not win over it, calibration C3/C5):
    the patcher's own (patcher attributes of the same names), else the style's, else the theme's
    syntax_objectcolor for the class name, syntax_objargcolor for arguments, syntax_attributecolor for @names
    and syntax_attrargcolor for their values; with it off textcolor_inverse.
    Fill: box "bgcolor" or "bgfillcolor", else the style, else the theme's bgcolor.
  - message: text textcolor, else textcolor_inverse; fill bgfillcolor/bgcolor, else theme bgfillcolor.
  - comment: text textcolor, else the style, else the theme's textcolor; behind it its own bgcolor if opaque,
    else the first panel/painting box below it, else the patcher background.
  - drawing order: a box later in the "boxes" list is drawn further BACK (Max 9's own help files: every panel
    holding text comes after that text, 582 of 582); the background layer ("background" 1, jcom.ui) is below
    all others (calibrate C11).
  - number, flonum, attrui, textedit, umenu: text textcolor or the style's textcolor_inverse, else the theme's
    textcolor_inverse; fill bgcolor (umenu bgfillcolor), else style, else theme.
  - textbutton: text textcolor else live_control_fg_off; fill bgcolor else live_control_bg.
  - patcher background: locked view locked_bgcolor, patching view editing_bgcolor; a patcher saved by Max 5/6
    has only "bgcolor": taken for both (calibration C9), else the style's "default" section, else the theme's.
  - style: a patcher's "style" names a style; its class entries count where the box sets nothing (the style is
    looked up in the patcher's own "styles" list and in the styles/ folders given with --styles or found in a
    package path).
"""
import collections
import glob
import json
import os
import sys

# Built-in themes (Max 9.x resources/interfaces/themes, the user's followlivetheme.maxtheme, 2026-12-11/13).
BUILTIN_THEMES = {
    'default': {
        'textcolor': [0.85, 0.85, 0.85], 'textcolor_inverse': [0.9, 0.9, 0.9], 'bgcolor': [0.125, 0.125, 0.125],
        'locked_bgcolor': [0.235, 0.235, 0.235], 'editing_bgcolor': [0.235, 0.235, 0.235],
        'bgfillcolor': [0.172, 0.172, 0.172], 'live_control_bg': [0.262, 0.262, 0.262],
        'live_control_fg_off': [0.85, 0.85, 0.85], 'syntax_objectcolor': [0.957, 0.766, 0.453],
        'syntax_attributecolor': [0.575, 0.747, 1.0], 'syntax_attrargcolor': [0.988, 0.773, 0.724],
        'syntax_objargcolor': [0.9, 0.9, 0.9]},
    'light': {
        'textcolor': [0.0, 0.0, 0.0], 'textcolor_inverse': [0.0, 0.0, 0.0], 'bgcolor': [0.8, 0.8, 0.8],
        'locked_bgcolor': [0.949, 0.949, 0.949], 'editing_bgcolor': [0.949, 0.949, 0.949],
        'bgfillcolor': [0.8, 0.8, 0.8], 'live_control_bg': [0.647, 0.647, 0.647],
        'live_control_fg_off': [0.0, 0.0, 0.0], 'syntax_objectcolor': [0.0, 0.0, 0.0],
        'syntax_attributecolor': [0.0, 0.0, 0.0], 'syntax_attrargcolor': [0.0, 0.0, 0.0],
        'syntax_objargcolor': [0.0, 0.0, 0.0]},
    'follow-live': {
        'textcolor': [0.839, 0.792, 0.659], 'textcolor_inverse': [0.839, 0.792, 0.659],
        'bgcolor': [0.039, 0.094, 0.114], 'locked_bgcolor': [0.165, 0.212, 0.231],
        'editing_bgcolor': [0.165, 0.212, 0.231], 'bgfillcolor': [0.103, 0.151, 0.171],
        'live_control_bg': [0.039, 0.094, 0.114], 'live_control_fg_off': [0.839, 0.792, 0.659],
        'syntax_objectcolor': [0.97, 0.77, 0.43], 'syntax_attributecolor': [0.31, 0.83, 0.76],
        'syntax_attrargcolor': [1.0, 0.65, 0.57], 'syntax_objargcolor': [0.85, 0.79, 0.62]},
}
THEME_KEYS = ['textcolor', 'textcolor_inverse', 'bgcolor', 'locked_bgcolor', 'editing_bgcolor',
              'syntax_objectcolor', 'syntax_attributecolor', 'syntax_attrargcolor', 'syntax_objargcolor']
UI_DEFAULT = [0.933, 0.933, 0.933, 1.0]     # jcom.ui's bgcolor default (Jamoma jcom.ui.cpp)
TEXT_CLASSES = ('comment', 'newobj', 'message', 'number', 'flonum', 'attrui', 'textedit', 'umenu', 'textbutton')
# class -> (text attribute, theme slot of the text, fill attributes, theme slot of the fill; None: behind it)
MODEL = {
    'comment': ('textcolor', 'textcolor', ('bgcolor',), None),
    'newobj': ('textcolor', 'syntax', ('bgfillcolor', 'bgcolor'), 'bgcolor'),
    'message': ('textcolor', 'textcolor_inverse', ('bgfillcolor', 'bgcolor'), 'bgfillcolor'),
    'number': ('textcolor', 'textcolor_inverse', ('bgcolor',), 'bgcolor'),
    'flonum': ('textcolor', 'textcolor_inverse', ('bgcolor',), 'bgcolor'),
    'attrui': ('textcolor', 'textcolor_inverse', ('bgcolor',), 'bgcolor'),
    'textedit': ('textcolor', 'textcolor_inverse', ('bgcolor',), 'bgcolor'),
    'umenu': ('textcolor', 'textcolor_inverse', ('bgfillcolor', 'bgcolor'), 'bgfillcolor'),
    'textbutton': ('textcolor', 'live_control_fg_off', ('bgcolor',), 'live_control_bg'),
}


def usage():
    sys.stderr.write(__doc__)
    return 2


# ---------------------------------------------------------------- colours

def color(v):
    """RGBA from an attribute value: a list, or a bgfillcolor dict (its colour, or color1 of a gradient)."""
    if isinstance(v, dict):
        v = v.get('color') if v.get('type', 'color') == 'color' else (v.get('color1') or v.get('color'))
    if isinstance(v, list) and len(v) >= 3 and all(isinstance(x, (int, float)) for x in v[:4]):
        return [float(x) for x in v[:3]] + [float(v[3]) if len(v) > 3 else 1.0]
    return None


def over(fg, bg):
    """fg (RGBA) composited over the opaque bg (RGB)."""
    a = fg[3] if len(fg) > 3 else 1.0
    return [fg[i] * a + bg[i] * (1 - a) for i in range(3)]


def luminance(c):
    def ch(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hexc(c):
    return '#%02x%02x%02x' % tuple(int(round(max(0.0, min(1.0, x)) * 255)) for x in c[:3])


# ---------------------------------------------------------------- themes

def extract_themes(theme_dir, user_theme=None):
    """{name: {slot: RGB}} from Max's .maxtheme files (and the user's own theme as 'user:<file name>')."""
    out = {}
    paths = sorted(glob.glob(os.path.join(theme_dir, '*.maxtheme')))
    if user_theme:
        paths.append(user_theme)
    for p in paths:
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        s = d.get('styledefaults', {})
        ids = {e.get('id'): e.get('oncolor') or e.get('color') for e in d.get('colors', []) if isinstance(e, dict)}
        t = {}
        for k in THEME_KEYS:
            c = color(s.get(k))
            if c:
                t[k] = [round(x, 4) for x in c[:3]]
        c = color(s.get('bgfillcolor_color')) or color(s.get('bgfillcolor_color1')) or color(s.get('bgcolor'))
        if c:
            t['bgfillcolor'] = [round(x, 4) for x in c[:3]]
        for k in ('live_control_bg', 'live_control_fg_off'):
            c = color(ids.get(k))
            if c:
                t[k] = [round(x, 4) for x in c[:3]]
        t.setdefault('editing_bgcolor', t.get('locked_bgcolor'))
        for k in ('syntax_objectcolor', 'syntax_attributecolor', 'syntax_attrargcolor', 'syntax_objargcolor'):
            t.setdefault(k, t.get('textcolor_inverse'))
        name = os.path.splitext(os.path.basename(p))[0]
        if p == user_theme:
            name = 'follow-live' if name == 'followlivetheme' else 'user:' + name
        missing = [k for k in THEME_KEYS + ['bgfillcolor', 'live_control_bg', 'live_control_fg_off'] if not t.get(k)]
        if missing:
            sys.stderr.write('%s: no %s, left out\n' % (p, ', '.join(missing)))
            continue
        out[name] = t
    return out


def load_themes(path, names):
    themes = BUILTIN_THEMES
    if path:
        with open(path, encoding='utf-8') as f:
            themes = json.load(f)
    if names:
        unknown = [n for n in names if n not in themes]
        if unknown:
            raise SystemExit('unknown theme(s): %s (have: %s)' % (', '.join(unknown), ', '.join(sorted(themes))))
        themes = {n: themes[n] for n in names}
    return themes


# ---------------------------------------------------------------- model

def style_value(box, attr, style):
    """A colour for attr from the style's entry for the box's class (or its "default" entry), else None."""
    if not style:
        return None
    cls = box.get('maxclass')
    for key in (cls, 'default'):
        if key == 'default':    # its entries are colour slots: use the one the class maps attr to (refpages)
            if cls in ('panel', 'textbutton'):      # live_control_* slots, which a style does not set
                return None
            if cls == 'comment' and attr == 'bgcolor':
                return color((style.get(key) or {}).get('clearcolor'))
        s = style.get(key) or {}
        c = color(s.get(attr)) or color(s.get(attr + '_color'))
        if attr == 'textcolor' and box.get('maxclass') != 'comment' and s.get('textcolor_inverse'):
            c = color(s.get('textcolor_inverse'))       # "textcolor" in a style is the comments' slot
        if c is None and attr == 'bgfillcolor' and s.get('bgfillcolor_type') == 'color':
            c = color(s.get('bgfillcolor_color'))
        if c:
            return c
    return None


def own_fill(box, attrs, style):
    for a in attrs:
        c = color(box.get(a))
        if c is None and a == 'bgfillcolor' and box.get('bgfillcolor_type') == 'color':
            c = color(box.get('bgfillcolor_color'))
        if c:
            return c
    for a in attrs:
        c = style_value(box, a, style)
        if c:
            return c
    return None


def painter(box, style, th):
    """The colour (RGBA) a box paints behind boxes drawn over it, or None."""
    c = box.get('maxclass')
    if c == 'panel':
        return own_fill(box, ('bgfillcolor', 'bgcolor'), style) or th['live_control_bg'] + [1.0]
    if c == 'jcom.ui':
        return color(box.get('bgcolor')) or UI_DEFAULT
    return None


def patcher_bg(patcher, view, th, style=None):
    """(RGB, from the theme?) of the patcher's background in view 'patching' (unlocked) or 'locked'."""
    key = 'editing_bgcolor' if view == 'patching' else 'locked_bgcolor'
    c = color(patcher.get(key)) or color(patcher.get('bgcolor'))     # Max 5/6 files: bgcolor only (calibrate)
    s = color(((style or {}).get('default') or {}).get(key))
    if c:
        return over(c, s or th[key]), False
    return (s[:3], False) if s else (th[key], True)


def object_parts(text):
    """The syntax classes present in an object box's text: class name, arguments, @attributes, their values."""
    words = str(text or '').split()
    parts = set()
    if words:
        parts.add('syntax_objectcolor')
    attr = False
    for w in words[1:]:
        if w.startswith('@'):
            parts.add('syntax_attributecolor')
            attr = True
        else:
            parts.add('syntax_attrargcolor' if attr else 'syntax_objargcolor')
    return parts or {'syntax_objectcolor'}


def rect_of(box, view):
    return box.get('presentation_rect') if view == 'presentation' else box.get('patching_rect')


def text_colours(patcher, boxes, i, style, th, view, syntax=True):
    """[(text RGB, fill RGB, both from the theme)] for boxes[i] in theme th: one pair per coloured part."""
    b = boxes[i]
    c = b.get('maxclass')
    tattr, tslot, fattrs, fslot = MODEL[c]
    # object boxes: textcolor does not win over syntax colouring (calibration C3, C5, 2026-12-13)
    tc = None if tslot == 'syntax' and syntax else color(b.get(tattr)) or style_value(b, tattr, style)
    fill = own_fill(b, fattrs, style)
    bgv = 'patching' if view == 'patching' else 'locked'
    base, base_theme = patcher_bg(patcher, bgv, th, style)
    # what is drawn behind a box without an opaque fill of its own
    behind = None
    r = rect_of(b, view)
    if r and (fill[3] < 1.0 if fill else fslot is None):     # also a see-through number box on a dark panel
        cx, cy = r[0] + r[2] / 2, r[1] + r[3] / 2
        # below b: the boxes AFTER it in the file (a later box is drawn further back: in Max 9's own help
        # files every panel under text comes after that text, 582 of 582, 2026-12-13), then the background
        # layer (jcom.ui, which Jamoma creates as JBOX_BACKGROUND, and boxes with "background" 1)
        back = lambda o: o.get('maxclass') == 'jcom.ui' or bool(o.get('background'))
        order = [o for o in boxes[i + 1:] if not back(o)] + [o for o in boxes if back(o) and o is not b]
        for o in order:
            if view == 'presentation' and not o.get('presentation'):
                continue
            orc = rect_of(o, view)
            p = painter(o, style, th) if orc and not o.get('hidden') else None
            if p and orc[0] <= cx < orc[0] + orc[2] and orc[1] <= cy < orc[1] + orc[3]:
                behind = over(p, base)
                break
    under = behind or base
    if fill is not None:
        bg = over(fill, under)
        bg_theme = False
    elif fslot:
        bg, bg_theme = th[fslot], True
    else:
        bg, bg_theme = under, behind is None and base_theme
    if tc:
        return [(over(tc, bg), bg, False)]
    if tslot == 'syntax':
        slots = object_parts(b.get('text')) if syntax else {'textcolor_inverse'}
        own = {s: color(patcher.get(s)) or color(((style or {}).get('default') or {}).get(s)) for s in slots}
        return [(own[s][:3] if own[s] else th[s], bg, bg_theme and not own[s]) for s in sorted(slots)]
    return [(th[tslot], bg, bg_theme)]


def font_px(box, patcher):
    return float(box.get('fontsize', patcher.get('default_fontsize', 12.0)))


# Advance widths in 1/1000 em of the characters 32..126, from Windows 10/11's verdana.ttf, verdanab.ttf, arial.ttf,
# arialbd.ttf and tahoma.ttf (hmtx, read with fontTools 2026-12-13). Fonts not listed: Geneva -> Verdana (close
# widths; not on Windows), Helvetica/Lato/others -> Arial. Other characters: the font's width of "n".
WIDTHS = {
    'verdana': '352 394 459 818 636 1076 727 269 454 454 636 818 364 454 364 454 636 636 636 636 636 636 636 636 636 '
               '636 454 454 818 818 818 545 1000 684 686 698 771 632 575 775 751 421 455 693 557 843 748 787 603 787 '
               '695 684 616 732 684 989 685 615 685 454 454 454 818 636 636 601 623 521 623 596 352 623 633 274 344 '
               '592 274 973 633 607 623 623 427 521 394 633 592 818 592 592 525 635 454 635 818',
    'verdana bold': '342 402 587 867 711 1272 862 332 543 543 711 867 361 480 361 689 711 711 711 711 711 711 711 '
                    '711 711 711 402 402 867 867 867 617 964 776 762 724 830 683 650 811 837 546 555 771 637 948 847 '
                    '850 733 850 782 710 682 812 764 1128 764 737 692 543 689 543 867 711 711 668 699 588 699 664 422 '
                    '699 712 342 403 671 342 1058 712 687 699 699 497 593 456 712 650 979 669 651 597 711 543 711 867',
    'arial': '278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 '
             '278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 '
             '667 611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 '
             '833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584',
    'arial bold': '278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 '
                  '556 556 333 333 584 584 584 611 975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 '
                  '667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 556 333 556 611 556 611 556 333 611 '
                  '611 278 278 556 278 889 611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584',
    'tahoma': '312 332 401 728 546 977 674 211 383 383 546 728 303 363 303 382 546 546 546 546 546 546 546 546 546 '
              '546 354 354 728 728 728 474 909 600 589 601 678 561 521 667 675 373 417 588 498 771 667 708 551 708 '
              '621 557 584 656 597 902 581 576 559 383 382 383 728 546 546 525 553 461 553 526 318 553 558 229 282 '
              '498 229 840 558 543 553 553 360 446 334 558 498 742 495 498 444 480 382 480 728',
}
WIDTHS = {k: [int(x) for x in v.split()] for k, v in WIDTHS.items()}
INSET = 4.0         # comment text inset in px on each side (Max draws comments with a small margin)


def font_table(font, face=0):
    f = str(font or 'arial').lower()
    bold = 'bold' in f or face in (1, 3)
    base = 'verdana' if ('verdana' in f or 'geneva' in f) else 'tahoma' if 'tahoma' in f else 'arial'
    return WIDTHS[base + ' bold'] if bold and base + ' bold' in WIDTHS else WIDTHS[base]


def text_width(text, px, table):
    n = table[ord('n') - 32]
    return sum(table[ord(ch) - 32] if 32 <= ord(ch) < 127 else n for ch in text) * px / 1000.0


def ink_rect(box, rect, patcher):
    """The part of a comment's rectangle its text covers: words wrapped at the box width (estimated widths),
    as many lines as fit. Other boxes draw their whole rectangle."""
    if box.get('maxclass') != 'comment':
        return rect
    px = font_px(box, patcher)
    table = font_table(box.get('fontname', patcher.get('default_fontname', 'Arial')),
                       box.get('fontface', patcher.get('default_fontface', 0)))
    cw = text_width(' ', px, table)
    avail = max(rect[2] - 2 * INSET, cw)
    widest, lines = 0.0, 0
    for para in str(box.get('text', '')).split('\n'):
        line = 0.0
        lines += 1
        for w in para.split():
            ww = text_width(w, px, table)
            if line and line + cw + ww > avail:
                widest, line, lines = max(widest, line), ww, lines + 1
            else:
                line = line + cw + ww if line else ww
        widest = max(widest, min(line, avail))
    h = min(rect[3], lines * px * 1.25 + 2 * INSET / 2)
    return [rect[0], rect[1], min(rect[2], widest + 2 * INSET), h]


def decoration(box):
    """A comment drawn as a rule or frame (only _ - = | . characters): meant to touch other boxes."""
    t = str(box.get('text', '')).strip()
    return box.get('maxclass') == 'comment' and bool(t) and set(t) <= set('_-=|.~* ')


# Boxes made to lie under or over text: backgrounds (panel; jcom.ui, which Jamoma creates as JBOX_BACKGROUND;
# fpic pictures) and ubutton, an invisible click area usually laid over its label.
UNDER_TEXT = ('panel', 'jcom.ui', 'fpic', 'ubutton')


def overlap(a, b, margin=2.0):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return w > margin and h > margin


# ---------------------------------------------------------------- survey

class Survey:
    def __init__(self, themes, styles, minimum, syntax=True):
        self.themes, self.styles, self.minimum, self.syntax = themes, styles, minimum, syntax
        self.files = self.patchers = 0
        self.pfont = collections.Counter()
        self.pbg = collections.Counter()
        self.font = collections.Counter()
        self.sizes = collections.defaultdict(set)
        self.low = []           # (ratio, theme, file, where, view, class, text, fg hex, bg hex)
        self.low_theme = collections.Counter()
        self.overlaps = []      # (file, where, view, class a, text a, class b, text b)

    def walk(self, patcher, path, where, shown, style_name=None):
        self.patchers += 1
        style_name = patcher.get('style') or style_name
        style = None
        for s in patcher.get('styles') or []:
            if isinstance(s, dict) and s.get('name') == style_name:
                style = s
        style = style or self.styles.get(style_name or '')
        self.pfont[(patcher.get('default_fontname', 'Arial'), float(patcher.get('default_fontsize', 12.0)))] += 1
        pb = color(patcher.get('locked_bgcolor')) or color(patcher.get('bgcolor'))
        self.pbg[hexc(pb) if pb else 'theme'] += 1
        shown = shown or bool(patcher.get('openinpresentation'))
        boxes = [b['box'] for b in patcher.get('boxes', []) if isinstance(b, dict) and 'box' in b]
        views = ['patching'] + (['presentation'] if shown else [])
        for i, b in enumerate(boxes):
            c = b.get('maxclass')
            if isinstance(b.get('patcher'), dict):
                self.walk(b['patcher'], path, where + ' > ' + str(b.get('text', c))[:40],
                          shown and c == 'bpatcher', style_name)
            if c not in MODEL or b.get('hidden'):
                continue
            if c == 'comment' and not str(b.get('text', '')).strip():
                continue
            px = font_px(b, patcher)
            self.font[(c if c in ('comment', 'newobj') else 'control', b.get('fontname', patcher.get(
                'default_fontname', 'Arial')), round(px, 1))] += 1
            self.sizes[path].add(round(px))
            need = 3.0 if px >= 18 else self.minimum
            for view in views:
                if view == 'presentation' and not b.get('presentation'):
                    continue
                worst = None
                for name, th in self.themes.items():
                    for fg, bg, theme_pair in text_colours(patcher, boxes, i, style, th, view, self.syntax):
                        if theme_pair:
                            continue        # the theme's own pair: the theme's business
                        q = ratio(fg, bg)
                        if q < need:
                            self.low_theme[name] += 1
                            if worst is None or q < worst[0]:
                                worst = (q, name, fg, bg)
                if worst:
                    self.low.append((round(worst[0], 2), worst[1], path, where, view, c,
                                     str(b.get('text', ''))[:50], hexc(worst[2]), hexc(worst[3]), b.get('id')))
        for view in views:
            vis = [b for b in boxes if not b.get('hidden') and rect_of(b, view)
                   and (view == 'patching' or b.get('presentation')) and not decoration(b)
                   and b.get('maxclass') not in UNDER_TEXT and not b.get('background')
                   and not (b.get('maxclass') == 'comment' and not str(b.get('text', '')).strip())]
            for k, a in enumerate(vis):
                for o in vis[k + 1:]:
                    if not ({a.get('maxclass'), o.get('maxclass')} & {'comment', 'message', 'newobj'}):
                        continue
                    if 'comment' not in (a.get('maxclass'), o.get('maxclass')) and view == 'patching':
                        continue        # object over object in the patching view: wiring, not text
                    if overlap(ink_rect(a, rect_of(a, view), patcher), ink_rect(o, rect_of(o, view), patcher)):
                        self.overlaps.append((path, where, view, a.get('maxclass'), str(a.get('text', ''))[:30],
                                              o.get('maxclass'), str(o.get('text', ''))[:30], a.get('id'), o.get('id')))

    def add_file(self, f, root):
        try:
            with open(f, encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError) as e:
            sys.stderr.write('%s: not read (%s)\n' % (f, e))
            return
        if not isinstance(d.get('patcher'), dict):
            return
        self.files += 1
        rel = os.path.relpath(f, root) if os.path.isdir(root) else os.path.basename(f)
        self.walk(d['patcher'], rel, os.path.basename(f), False)

    def report(self, title, n):
        out = ['== %s: %d files, %d patchers' % (title, self.files, self.patchers)]
        out.append('patcher fonts: ' + ', '.join('%s %g (%d)' % (k[0], k[1], v) for k, v in self.pfont.most_common(6)))
        out.append('patcher backgrounds: ' + ', '.join('%s (%d)' % kv for kv in self.pbg.most_common(6)))
        out.append('box fonts: ' + ', '.join('%s %s %g (%d)' % (k + (v,)) for k, v in self.font.most_common(12)))
        mixed = sorted((len(v), k) for k, v in self.sizes.items() if len(v) > 3)
        out.append('files with more than 3 font sizes: %d of %d' % (len(mixed), len(self.sizes)))
        for cnt, k in sorted(mixed, reverse=True)[:n]:
            out.append('   %d sizes %s: %s' % (cnt, k, sorted(self.sizes[k])))
        byview = collections.Counter(x[4] for x in self.low)
        out.append('low-contrast text (< %g, 3 for 18 px): %d boxes (%s); per theme %s' % (
            self.minimum, len(self.low), ', '.join('%s %d' % kv for kv in sorted(byview.items())),
            dict(self.low_theme)))
        byfile = collections.Counter(x[2] for x in self.low)
        for k, v in byfile.most_common(n):
            out.append('   %4d %s' % (v, k))
        for x in sorted(self.low)[:n]:
            out.append('   %.2f %-11s %-12s %s %s [%s] %s on %s' % (x[0], x[1], x[4], x[3], x[5], x[6], x[7], x[8]))
        ov = collections.Counter(x[2] for x in self.overlaps)
        out.append('overlapping text boxes: %s' % (', '.join('%s %d' % kv for kv in sorted(ov.items())) or 'none'))
        for x in self.overlaps[:n]:
            out.append('   %s %s: %s [%s] / %s [%s]' % (x[2], x[1], x[3], x[4], x[5], x[6]))
        return '\n'.join(out)

    def as_json(self):
        return {'files': self.files, 'patchers': self.patchers,
                'patcher_fonts': [[k[0], k[1], v] for k, v in self.pfont.most_common()],
                'patcher_backgrounds': self.pbg.most_common(),
                'box_fonts': [list(k) + [v] for k, v in self.font.most_common()],
                'sizes': {k: sorted(v) for k, v in self.sizes.items()},
                'low_contrast': self.low, 'overlaps': self.overlaps}


def find_styles(paths, extra):
    styles = {}
    for p in list(paths) + list(extra):
        for f in glob.glob(os.path.join(p, 'styles', '*.maxstyle')) + glob.glob(os.path.join(p, '*.maxstyle')):
            with open(f, encoding='utf-8') as h:
                s = json.load(h)
            styles[s.get('name', os.path.splitext(os.path.basename(f))[0])] = s
    return styles


def files_below(p):
    if os.path.isfile(p):
        yield p
        return
    for dp, dn, fn in os.walk(p):
        dn.sort()
        for f in sorted(fn):
            if f.endswith(('.maxpat', '.maxhelp')):
                yield os.path.join(dp, f)


def survey_main(args):
    themes_file, names, style_dirs, minimum, n, json_out, fail, paths = None, [], [], 4.5, 10, None, False, []
    it = iter(args)
    for a in it:
        if a == '--themes':
            themes_file = next(it, None)
        elif a == '--theme':
            names.append(next(it, ''))
        elif a == '--styles':
            style_dirs.append(next(it, ''))
        elif a == '--min':
            minimum = float(next(it, '4.5'))
        elif a == '--list':
            n = int(next(it, '10'))
        elif a == '--json':
            json_out = next(it, None)
        elif a == '--fail':
            fail = True
        elif a.startswith('-'):
            return usage()
        else:
            paths.append(a)
    if not paths or any(not os.path.exists(p) for p in paths):
        return usage()
    themes = load_themes(themes_file, names)
    styles = find_styles(paths, style_dirs)
    total, results = 0, {}
    for p in paths:
        s = Survey(themes, styles, minimum)
        for f in files_below(p):
            s.add_file(f, p)
        print(s.report(p, n))
        total += len(s.low) + len(s.overlaps)
        results[p] = s.as_json()
    if json_out:
        with open(json_out, 'w', encoding='utf-8') as f:
            json.dump({'themes': sorted(themes), 'minimum': minimum, 'packages': results}, f, indent=1)
    return 1 if fail and total else 0


# ---------------------------------------------------------------- render

FONT_FILES = {'verdana': 'verdana.ttf', 'verdana bold': 'verdanab.ttf', 'arial': 'arial.ttf',
              'arial bold': 'arialbd.ttf', 'tahoma': 'tahoma.ttf'}


# Where the real fonts may be when --fonts is not given: MAX_FONTS_DIR, Windows, a mounted Windows drive, macOS
FONT_DIRS = ('C:/Windows/Fonts', '/media/*/*/Windows/Fonts', '/mnt/*/Windows/Fonts', '/run/media/*/*/Windows/Fonts',
             '/usr/share/fonts/truetype/msttcorefonts', '/System/Library/Fonts/Supplemental')


def real_fonts(places=None):
    """The first folder with the real Arial, or None: then the drawing uses a substitute whose letters are wider, and
    texts look cut off although they are not (2026-12-13)."""
    for p in places if places is not None else [os.environ.get('MAX_FONTS_DIR', '')] + list(FONT_DIRS):
        for d in sorted(glob.glob(p)) if p else []:
            if {'arial.ttf', 'arialbd.ttf'} <= {x.lower() for x in os.listdir(d)}:
                return d
    return None


def find_patcher(patcher, subs):
    for want in subs:
        nxt = None
        for b in patcher.get('boxes', []):
            b = b.get('box', {})
            if isinstance(b.get('patcher'), dict) and str(b.get('text', b.get('maxclass'))).startswith(want):
                nxt = b['patcher']
                break
        if nxt is None:
            raise SystemExit('no subpatcher "%s"' % want)
        patcher = nxt
    return patcher


def render_main(args):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        sys.stderr.write('render needs Pillow (python3-pil)\n')
        return 1
    themes_file, theme, view, fonts, subs, style_dirs, minimum, rest = None, 'follow-live', 'locked', None, [], [], \
        4.5, []
    it = iter(args)
    for a in it:
        if a == '--themes':
            themes_file = next(it, None)
        elif a == '--theme':
            theme = next(it, '')
        elif a == '--view':
            view = next(it, '')
        elif a == '--fonts':
            fonts = next(it, None)
        elif a == '--sub':
            subs.append(next(it, ''))
        elif a == '--styles':
            style_dirs.append(next(it, ''))
        elif a.startswith('-'):
            return usage()
        else:
            rest.append(a)
    if len(rest) != 2 or view not in ('patching', 'unlocked', 'locked', 'presentation') or not os.path.isfile(rest[0]):
        return usage()
    fonts = fonts or real_fonts()
    if not fonts:
        sys.stderr.write('WARNING: no real Arial found (--fonts DIR or MAX_FONTS_DIR): drawn with a substitute, texts may '
                         'look cut off although they are not\n')
    th = load_themes(themes_file, [theme])[theme]
    with open(rest[0], encoding='utf-8') as f:
        top = json.load(f)['patcher']
    patcher = find_patcher(top, subs)
    if view == 'unlocked':      # what the user sees after unlocking: the hidden boxes and cords too
        view = 'patching'
        for x in [b['box'] for b in patcher.get('boxes', [])] + [l['patchline'] for l in patcher.get('lines', [])]:
            x.pop('hidden', None)
    styles = find_styles([os.path.dirname(os.path.dirname(os.path.abspath(rest[0])))], style_dirs)
    s = Survey({theme: th}, styles, minimum)
    style_name = patcher.get('style') or top.get('style')
    style = next((x for x in patcher.get('styles') or top.get('styles') or []
                  if isinstance(x, dict) and x.get('name') == style_name), None) or styles.get(style_name or '')
    rview = 'presentation' if view == 'presentation' else 'patching'
    boxes = [b['box'] for b in patcher.get('boxes', []) if 'box' in b]
    shown = [b for b in boxes if rect_of(b, rview) and not b.get('hidden')
             and (rview == 'patching' or b.get('presentation'))]
    if not shown:
        raise SystemExit('nothing to draw in the %s view' % view)
    x0 = min(rect_of(b, rview)[0] for b in shown) - 10
    y0 = min(rect_of(b, rview)[1] for b in shown) - 10
    W = int(max(rect_of(b, rview)[0] + rect_of(b, rview)[2] for b in shown) - x0 + 10)
    H = int(max(rect_of(b, rview)[1] + rect_of(b, rview)[3] for b in shown) - y0 + 10)
    scale = 2
    bgv = 'patching' if view == 'patching' else 'locked'
    img = Image.new('RGB', (W * scale, H * scale), tuple(int(c * 255) for c in patcher_bg(patcher, bgv, th, style)[0]))
    d = ImageDraw.Draw(img)
    fcache = {}
    files = {x.lower(): os.path.join(fonts, x) for x in os.listdir(fonts)} if fonts else {}

    def font(box):
        name = str(box.get('fontname', patcher.get('default_fontname', 'Arial'))).lower()
        face = box.get('fontface', 0)
        base = 'verdana' if ('verdana' in name or 'geneva' in name) else 'tahoma' if 'tahoma' in name else 'arial'
        key = base + (' bold' if ('bold' in name or face in (1, 3)) and base + ' bold' in FONT_FILES else '')
        px = int(round(font_px(box, patcher) * scale))
        if (key, px) not in fcache:
            try:
                fcache[(key, px)] = ImageFont.truetype(files[FONT_FILES[key]], px) if fonts else None
            except (OSError, KeyError):
                fcache[(key, px)] = None
            fcache[(key, px)] = fcache[(key, px)] or ImageFont.load_default(px)
        return fcache[(key, px)]

    def R(r):
        return [(r[0] - x0) * scale, (r[1] - y0) * scale, (r[0] + r[2] - x0) * scale, (r[1] + r[3] - y0) * scale]

    def col(c):
        return tuple(int(max(0.0, min(1.0, x)) * 255) for x in c[:3])

    back = [b for b in boxes if b in shown and (b.get('maxclass') == 'jcom.ui' or b.get('background'))]
    order = back + [b for b in reversed(boxes) if b in shown and b not in back]     # back to front
    s.walk(patcher, 'x', 'x', view == 'presentation')
    low = {x[9] for x in s.low if x[4] == rview}
    ovl = {x[7] for x in s.overlaps if x[2] == rview} | {x[8] for x in s.overlaps if x[2] == rview}
    if rview == 'patching':     # patch cords with their bends, above the panels as Max draws them
        for b in [x for x in order if painter(x, style, th)]:
            d.rectangle(R(rect_of(b, rview)), fill=col(over(painter(b, style, th), patcher_bg(patcher, bgv, th, style)[0])))
        order = [x for x in order if not painter(x, style, th)]
        ids = {b.get('id'): b for b in order}
        cord = color(patcher.get('patchlinecolor')) or style_value({'maxclass': ''}, 'patchlinecolor', style) or [0.5, 0.5, 0.5]
        for pl in patcher.get('lines', []):
            (si, so), (di, dn) = pl['patchline']['source'][:2], pl['patchline']['destination'][:2]
            if pl['patchline'].get('hidden') or si not in ids or di not in ids:
                continue
            a, z = rect_of(ids[si], rview), rect_of(ids[di], rview)
            put = lambda r, k, n: r[0] + 9.5 + ((r[2] - 19) * k / (n - 1) if n > 1 else 0) - x0
            bends = [(v - (y0 if k % 2 else x0)) * scale for k, v in enumerate(pl['patchline'].get('midpoints') or [])]
            d.line([put(a, so, ids[si].get('numoutlets', 1)) * scale, (a[1] + a[3] - y0) * scale, *bends,
                    put(z, dn, ids[di].get('numinlets', 1)) * scale, (z[1] - y0) * scale], fill=col(cord), width=scale)
    for b in order:
        c, r = b.get('maxclass'), rect_of(b, rview)
        paint = painter(b, style, th)
        if paint:
            d.rectangle(R(r), fill=col(over(paint, patcher_bg(patcher, bgv, th, style)[0])))
            continue
        if c == 'fpic':
            pkg = os.path.dirname(os.path.dirname(os.path.abspath(rest[0])))
            pic = next((os.path.join(dp, b['pic']) for dp, _, fn in os.walk(pkg) if b.get('pic') in fn), None)
            if pic:
                q = [int(v) for v in R(r)]
                with Image.open(pic) as im:
                    im = im.convert('RGBA').resize((max(1, q[2] - q[0]), max(1, q[3] - q[1])))
                    img.paste(im, (q[0], q[1]), im)
                continue
        if c in ('inlet', 'outlet', 'toggle', 'button', 'bpatcher') or c.endswith(('scope~', 'meter~', 'pwindow', 'slider')):
            # controls without text: their shape, so the picture can be compared with Max at a glance
            q = R(r)
            fill = style_value(b, 'bgcolor', style) or th['bgcolor']
            mark = col(style_value(b, 'elementcolor', style) or [0.5, 0.5, 0.5])
            m = min(q[2] - q[0], q[3] - q[1]) * 0.22
            cx = (q[0] + q[2]) / 2
            if c in ('inlet', 'outlet'):
                cy = (q[1] + q[3]) / 2
                d.ellipse(q, fill=col(fill), outline=mark, width=scale)
                d.polygon([(cx - m, cy - m * 0.6), (cx + m, cy - m * 0.6), (cx, cy + m)], fill=(60, 60, 60))
            elif c == 'toggle':
                d.rectangle(q, fill=col(fill), outline=mark, width=scale)
                d.line([q[0] + m, q[1] + m, q[2] - m, q[3] - m], fill=mark, width=scale * 2)
                d.line([q[0] + m, q[3] - m, q[2] - m, q[1] + m], fill=mark, width=scale * 2)
            elif c == 'button':
                d.rectangle(q, fill=col(fill), outline=mark, width=scale)
                d.ellipse([q[0] + m, q[1] + m, q[2] - m, q[3] - m], outline=mark, width=scale)
            else:       # what is inside comes from another file or from the running patch: its name
                d.rectangle(q, fill=col(color(b.get('bgcolor')) or fill), outline=mark, width=scale)
                name = str(b.get('name') or c)
                if d.textlength(name, font=font({'fontsize': 9.0})) < q[2] - q[0]:
                    d.text((q[0] + 3 * scale, q[1] + scale), name, fill=(128, 128, 128), font=font({'fontsize': 9.0}))
            continue
        if c not in MODEL:      # not modelled (e.g. ftm.mess): its own fill if set, text in grey, no judgement
            fill = color(b.get('bgcolor'))
            d.rectangle(R(r), fill=col(over(fill, patcher_bg(patcher, bgv, th, style)[0])) if fill else None,
                        outline=(128, 128, 128), width=1)
            if b.get('text'):
                d.text(((r[0] - x0 + 3) * scale, (r[1] - y0 + 2) * scale), str(b['text']), fill=(128, 128, 128),
                       font=font(b))
            continue
        i = boxes.index(b)
        parts = text_colours(patcher, boxes, i, style, th, rview)
        fg, bg = parts[0][0], parts[0][1]
        if c != 'comment':
            d.rectangle(R(r), fill=col(bg), outline=col(color(b.get('color')) or [0.5, 0.5, 0.5]), width=scale)
        f = font(b)
        text = str(b.get('text', ''))
        tx, ty = (r[0] - x0 + INSET) * scale, (r[1] - y0 + 2) * scale
        if c == 'newobj':
            words, attr = text.split(), False
            left = tx
            for k, w in enumerate(words):
                if k and tx + d.textlength(w, font=f) > (r[0] + r[2] - x0 - INSET) * scale:
                    tx, ty = left, ty + font_px(b, patcher) * 1.25 * scale      # Max wraps long object text
                slot = 'syntax_objectcolor' if k == 0 else 'syntax_attributecolor' if w.startswith('@') else \
                    'syntax_attrargcolor' if attr else 'syntax_objargcolor'
                attr = attr or w.startswith('@')
                own = color(patcher.get(slot)) or color(((style or {}).get('default') or {}).get(slot))
                d.text((tx, ty), w + ' ', fill=col(own or th[slot]), font=f)
                tx += d.textlength(w + ' ', font=f)
        else:
            lines = []
            avail = (r[2] - 2 * INSET) * scale
            for para in text.split('\n'):
                line = ''
                for w in para.split():
                    t = (line + ' ' + w) if line else w
                    if line and d.textlength(t, font=f) > avail:
                        lines.append(line)
                        line = w
                    else:
                        line = t
                lines.append(line)
            lh = font_px(b, patcher) * 1.25 * scale
            for k, line in enumerate(lines):
                if (k + 1) * lh > r[3] * scale + lh * 0.5 and c == 'comment':
                    break
                d.text((tx, ty + k * lh), line, fill=col(fg), font=f)
        if b.get('id') in low:
            d.rectangle(R(r), outline=(230, 30, 30), width=2 * scale)
        if b.get('id') in ovl:
            d.rectangle([v + (2 if k < 2 else -2) for k, v in enumerate(R(r))], outline=(255, 140, 0), width=scale)
    img.save(rest[1])
    print('wrote %s (%s view, theme %s): %d boxes, %d low contrast, %d overlapping' % (
        rest[1], view, theme, len(order), len(low), len(ovl)))
    return 0


# ---------------------------------------------------------------- calibration patcher

CALIBRATION = [
    # (case id, question, box)
    ('C1', 'object box, nothing set: text in syntax colours on the theme fill',
     {'maxclass': 'newobj', 'text': 'print calib @popup 1'}),
    ('C2', 'object box with only "color" (lime): lime OUTLINE, text unchanged',
     {'maxclass': 'newobj', 'text': 'print calib @popup 1', 'color': [0.67, 0.88, 0.17, 1.0]}),
    ('C3', 'object box with "textcolor" black: does it win over syntax colouring?',
     {'maxclass': 'newobj', 'text': 'print calib @popup 1', 'textcolor': [0.0, 0.0, 0.0, 1.0]}),
    ('C4', 'object box with "bgcolor" light grey only: fill light, text from the theme (light: hard to read?)',
     {'maxclass': 'newobj', 'text': 'print calib @popup 1', 'bgcolor': [0.9, 0.9, 0.9, 1.0]}),
    ('C5', 'object box with "bgcolor" light grey and "textcolor" black',
     {'maxclass': 'newobj', 'text': 'print calib @popup 1', 'bgcolor': [0.9, 0.9, 0.9, 1.0],
      'textcolor': [0.0, 0.0, 0.0, 1.0]}),
    ('C6', 'comment, nothing set: theme text on the patcher background',
     {'maxclass': 'comment', 'text': 'comment without colours'}),
    ('C7', 'comment with "textcolor" black',
     {'maxclass': 'comment', 'text': 'comment in black', 'textcolor': [0.0, 0.0, 0.0, 1.0]}),
    ('C8', 'message box with "bgcolor" light grey only',
     {'maxclass': 'message', 'text': 'message light', 'bgcolor': [0.9, 0.9, 0.9, 1.0]}),
]


def calibrate_main(args):
    if len(args) != 1 or args[0].startswith('-') or not args[0].endswith('.maxpat'):
        return usage()
    out = args[0]
    if os.path.exists(out):
        sys.stderr.write('%s exists; not overwritten\n' % out)
        return 1
    boxes, lines, y = [], [], 70
    boxes.append({'box': {'id': 'title', 'maxclass': 'comment', 'patching_rect': [20, 15, 700, 40],
                          'text': 'patcher_design.py calibration: take one screenshot of this window and one of '
                                  'the window "legacy_bg" that opens with it (no need to unlock anything).',
                          'textcolor': [0.0, 0.0, 0.0, 1.0], 'bgcolor': [0.949, 0.949, 0.949, 1.0]}})
    for n, (cid, q, box) in enumerate(CALIBRATION):
        b = dict(box)
        b.update({'id': 'case-%d' % n, 'patching_rect': [90, y, 200, 22]})
        if b['maxclass'] == 'newobj':
            b.update({'numinlets': 1, 'numoutlets': 0})
        elif b['maxclass'] == 'message':
            b.update({'numinlets': 2, 'numoutlets': 1, 'outlettype': ['']})
        boxes.append({'box': b})
        boxes.append({'box': {'id': 'label-%d' % n, 'maxclass': 'comment', 'patching_rect': [20, y, 60, 20],
                              'text': cid, 'textcolor': [0.0, 0.0, 0.0, 1.0],
                              'bgcolor': [0.949, 0.949, 0.949, 1.0]}})
        boxes.append({'box': {'id': 'q-%d' % n, 'maxclass': 'comment', 'patching_rect': [310, y, 520, 20],
                              'text': q, 'textcolor': [0.0, 0.0, 0.0, 1.0], 'bgcolor': [0.949, 0.949, 0.949, 1.0]}})
        lines.append('%s  %s' % (cid, q))
        y += 34
    sub = {'fileversion': 1, 'rect': [120, 120, 520, 260], 'bgcolor': [1.0, 1.0, 1.0, 1.0],
           'boxes': [
               {'box': {'id': 'in', 'maxclass': 'inlet', 'patching_rect': [20, 140, 30, 30], 'numinlets': 0,
                        'numoutlets': 1, 'outlettype': [''], 'index': 1, 'comment': 'open'}},
               {'box': {'id': 's1', 'maxclass': 'comment', 'patching_rect': [20, 20, 460, 20],
                        'text': 'C9 legacy bgcolor (white) only: is this window white? (theme text on it)'}},
               {'box': {'id': 's2', 'maxclass': 'newobj', 'patching_rect': [20, 60, 160, 22],
                        'text': 'print calib @popup 1', 'numinlets': 1, 'numoutlets': 0}},
               {'box': {'id': 's3', 'maxclass': 'comment', 'patching_rect': [20, 100, 460, 20],
                        'text': 'C10 black comment on the legacy background', 'textcolor': [0.0, 0.0, 0.0, 1.0]}}],
           'lines': []}
    boxes.append({'box': {'id': 'legacy', 'maxclass': 'newobj', 'patching_rect': [90, y + 40, 120, 22],
                          'text': 'p legacy_bg', 'numinlets': 1, 'numoutlets': 0, 'patcher': sub}})
    boxes.append({'box': {'id': 'lb', 'maxclass': 'newobj', 'patching_rect': [90, y, 60, 22], 'text': 'loadbang',
                          'numinlets': 1, 'numoutlets': 1, 'outlettype': ['bang']}})
    boxes.append({'box': {'id': 'open', 'maxclass': 'message', 'patching_rect': [160, y, 40, 22], 'text': 'open',
                          'numinlets': 2, 'numoutlets': 1, 'outlettype': ['']}})
    boxes.append({'box': {'id': 'pc', 'maxclass': 'newobj', 'patching_rect': [220, y, 60, 22], 'text': 'pcontrol',
                          'numinlets': 1, 'numoutlets': 1, 'outlettype': ['']}})
    lines_ = [{'patchline': {'source': ['lb', 0], 'destination': ['open', 0]}},
              {'patchline': {'source': ['open', 0], 'destination': ['pc', 0]}},
              {'patchline': {'source': ['pc', 0], 'destination': ['legacy', 0]}}]
    boxes.append({'box': {'id': 'c11-text', 'maxclass': 'comment', 'patching_rect': [330, y + 40, 300, 20],
                          'text': 'C11 this text comes before the panel in the file', 'textcolor': [0, 0, 0, 1.0]}})
    boxes.append({'box': {'id': 'c11-panel', 'maxclass': 'panel', 'patching_rect': [320, y + 35, 330, 60],
                          'bgcolor': [1.0, 0.85, 0.4, 1.0]}})
    boxes.append({'box': {'id': 'c11-hidden', 'maxclass': 'comment', 'patching_rect': [330, y + 65, 300, 20],
                          'text': 'C11 this text comes after the panel', 'textcolor': [0, 0, 0, 1.0]}})
    lines.append('C11 yellow panel: which of its two texts can be seen (expected: only the first)')
    # C12: fonts Windows does not have (Max 9's resources/init/max-fontmappings.txt maps only the generic names);
    # the same text in each, beside Arial and Verdana, shows which font Max falls back to and how wide it is
    fy = y + 110
    for k, fname in enumerate(('Helvetica Neue Light', 'Helvetica', 'Geneva', 'Lucida Grande', 'Arial', 'Verdana')):
        boxes.append({'box': {'id': 'c12-%d' % k, 'maxclass': 'comment', 'patching_rect': [90, fy + 22 * k, 560, 20],
                              'fontname': fname, 'fontsize': 12.0, 'textcolor': [0, 0, 0, 1.0],
                              'bgcolor': [0.949, 0.949, 0.949, 1.0],
                              'text': 'C12 %s: jcom.array~ 3 @class filter 0123456789' % fname}})
    lines.append('C12 six font lines: which look alike on Windows (fallback font) and how long each line is')
    lines.append('C9  legacy bgcolor only (Max 5/6 files): does Max 9 paint it?')
    lines.append('C10 black comment on it')
    doc = {'patcher': {'fileversion': 1, 'appversion': {'major': 9, 'minor': 0, 'revision': 0},
                       'rect': [60, 80, 860, y + 260], 'default_fontname': 'Arial', 'default_fontsize': 12.0,
                       'boxes': boxes, 'lines': lines_}}
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1)
    print('wrote %s; cases:\n  %s' % (out, '\n  '.join(lines)))
    return 0


# ---------------------------------------------------------------- self-test

def self_test():
    th = BUILTIN_THEMES
    errors = []

    def expect(name, cond):
        if not cond:
            errors.append(name)
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        expect('no real font in an empty folder', real_fonts([t, t + '/none']) is None)
        for x in ('Arial.ttf', 'arialbd.ttf'):
            open(os.path.join(t, x), 'w').close()
        expect('the folder with the real fonts', real_fonts(['', t + '/none', t]) == t)

    def pairs(box, patcher=None, theme='follow-live'):
        patcher = patcher or {}
        return text_colours(patcher, [box], 0, None, th[theme], 'patching')

    lime = [0.67, 0.88, 0.17, 1.0]
    # counter-test of the first draft's mistake: "color" of an object box is its outline, not its text
    p = pairs({'maxclass': 'newobj', 'text': 'sel 0', 'color': lime})
    expect('newobj color is not text', all(fg != lime[:3] for fg, _, _ in p) and all(t for _, _, t in p))
    # light box fill with theme text: unreadable in a dark theme
    p = pairs({'maxclass': 'newobj', 'text': 'sel 0', 'bgcolor': [0.9, 0.9, 0.9, 1.0]})
    expect('light fill, theme text low', min(ratio(a, b) for a, b, _ in p) < 4.5)
    p = pairs({'maxclass': 'newobj', 'text': 'sel 0', 'bgcolor': [0.9, 0.9, 0.9, 1.0],
               'textcolor': [0, 0, 0, 1.0]})
    expect('textcolor does not win over syntax colours (C5)', min(ratio(a, b) for a, b, _ in p) < 4.5)
    p = pairs({'maxclass': 'newobj', 'text': 'sel 0 @a 1', 'bgcolor': [0.9, 0.9, 0.9, 1.0]},
              {k: [0, 0, 0, 1.0] for k in THEME_KEYS if k.startswith('syntax_')})
    expect("the patcher's syntax colours win over the theme's", min(ratio(a, b) for a, b, _ in p) > 10)
    q = text_colours({}, [{'maxclass': 'comment', 'text': 'x', 'patching_rect': [0, 0, 50, 20]}], 0,
                     {'default': {'textcolor': [0, 0, 0, 1.0], 'editing_bgcolor': [0.95, 0.95, 0.95, 1.0]}},
                     th['follow-live'], 'patching')
    expect('default section of a style: page and comment text', ratio(q[0][0], q[0][1]) > 10)
    st = {'default': {'bgcolor': [0.87, 0.87, 0.87, 1.0], 'editing_bgcolor': [0.95, 0.95, 0.95, 1.0]}}
    q = text_colours({}, [{'maxclass': 'comment', 'text': 'x', 'patching_rect': [0, 0, 50, 20]}], 0, st,
                     th['follow-live'], 'patching')
    expect("a style's object fill is not the comments' background", abs(q[0][1][0] - 0.95) < 0.01)
    # legacy patcher bgcolor white: theme comment text on it is unreadable in a dark theme, black is fine
    white = {'bgcolor': [1.0, 1.0, 1.0, 1.0]}
    p = pairs({'maxclass': 'comment', 'text': 'x', 'patching_rect': [0, 0, 50, 20]}, white)
    expect('theme comment on white low', ratio(p[0][0], p[0][1]) < 4.5 and not p[0][2])
    p = pairs({'maxclass': 'comment', 'text': 'x', 'textcolor': [0, 0, 0, 1.0], 'patching_rect': [0, 0, 50, 20]},
              white)
    expect('black comment on white fine', ratio(p[0][0], p[0][1]) >= 4.5)
    # a comment on a panel takes the panel as its background
    panel = {'maxclass': 'panel', 'patching_rect': [0, 0, 100, 100], 'bgcolor': [0.95, 0.95, 0.95, 1.0]}
    com = {'maxclass': 'comment', 'text': 'x', 'textcolor': [0, 0, 0, 1.0], 'patching_rect': [10, 10, 50, 20]}
    q = text_colours({}, [com, panel], 0, None, th['follow-live'], 'patching')
    expect('panel after the comment is behind it', abs(q[0][1][0] - 0.95) < 0.01)
    q = text_colours({}, [panel, com], 1, None, th['follow-live'], 'patching')
    expect('panel before the comment is in front, not behind', abs(q[0][1][0] - 0.95) > 0.1)
    # syntax parts
    expect('syntax parts', object_parts('jcom.parameter x @type 1') ==
           {'syntax_objectcolor', 'syntax_objargcolor', 'syntax_attributecolor', 'syntax_attrargcolor'})
    # style entries count where the box sets nothing
    st = {'number': {'bgcolor': [0.87, 0.87, 0.87, 1.0], 'textcolor_inverse': [0, 0, 0, 1.0]}}
    q = text_colours({}, [{'maxclass': 'number'}], 0, st, th['follow-live'], 'patching')
    expect('style number black on grey', ratio(q[0][0], q[0][1]) > 10)
    # overlaps
    expect('overlap yes', overlap([0, 0, 50, 20], [40, 10, 50, 20]))
    expect('overlap no (touching)', not overlap([0, 0, 50, 20], [50, 0, 50, 20]))
    # a wide comment rectangle with short text does not cover its neighbour (jcom.balance~ help, 2026-12-13)
    short = {'maxclass': 'comment', 'text': 'Left inlet:', 'fontsize': 10.0, 'fontname': 'Verdana'}
    expect('ink of short text', ink_rect(short, [0, 0, 200, 18], {})[2] < 80)
    expect('ink of long text wraps', ink_rect({'maxclass': 'comment', 'text': 'word ' * 40, 'fontsize': 10.0},
                                             [0, 0, 100, 200], {})[3] > 60)
    left = {'maxclass': 'comment', 'text': 'Left outlet:', 'fontname': 'Verdana', 'fontsize': 10.0}
    right = {'maxclass': 'comment', 'text': 'Balanced signal.', 'fontname': 'Verdana', 'fontsize': 10.0}
    expect('jcom.balance~ help labels apart', not overlap(ink_rect(left, [54, 189, 78, 19], {}),
                                                          ink_rect(right, [117, 189, 96, 19], {})))
    expect('Verdana wider than Arial', text_width('Left outlet:', 10, WIDTHS['verdana']) >
           text_width('Left outlet:', 10, WIDTHS['arial']))
    expect('rule is decoration', decoration({'maxclass': 'comment', 'text': '__________'}))
    s = Survey(th, {}, 4.5)
    s.walk({'boxes': [
        {'box': {'maxclass': 'comment', 'text': 'Left inlet:', 'patching_rect': [0, 0, 200, 18]}},
        {'box': {'maxclass': 'comment', 'text': 'Signal to balance.', 'patching_rect': [90, 0, 150, 18]}},
        {'box': {'maxclass': 'comment', 'text': '____________', 'patching_rect': [0, 5, 200, 18]}}]},
        't.maxpat', 't', False)
    expect('no overlap of short text in wide box, rule ignored', not s.overlaps)
    s = Survey(th, {}, 4.5)
    s.walk({'openinpresentation': 1, 'boxes': [
        {'box': {'maxclass': 'jcom.ui', 'patching_rect': [0, 0, 300, 70], 'presentation': 1,
                 'presentation_rect': [0, 0, 300, 70]}},
        {'box': {'maxclass': 'comment', 'text': 'roomsize', 'patching_rect': [400, 0, 60, 18], 'presentation': 1,
                 'presentation_rect': [10, 30, 60, 18]}}]}, 't.maxpat', 't', False)
    expect('comment on jcom.ui is no overlap', not s.overlaps)
    # survey end to end on a tiny patcher
    s = Survey(th, {}, 4.5)
    s.walk({'bgcolor': [1, 1, 1, 1], 'boxes': [
        {'box': {'maxclass': 'comment', 'text': 'grey on white', 'patching_rect': [0, 0, 80, 20]}},
        {'box': {'maxclass': 'comment', 'text': 'over it', 'patching_rect': [10, 5, 80, 20],
                 'textcolor': [0, 0, 0, 1]}}]}, 't.maxpat', 't', False)
    expect('survey finds low contrast', len(s.low) == 1 and s.low[0][6] == 'grey on white')
    expect('survey finds overlap', len(s.overlaps) == 1)
    # the command line refuses unknown options
    expect('unknown option refused', main(['survey', '--chek', '.']) == 2)
    expect('calibrate refuses option', main(['calibrate', '--x']) == 2)
    expect('render refuses option', main(['render', '--x', 'a', 'b']) in (1, 2))
    for e in errors:
        print('FAIL', e)
    print('self-test: %d failed' % len(errors))
    return 1 if errors else 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if not argv:
        return usage()
    cmd, rest = argv[0], argv[1:]
    if cmd == 'survey':
        return survey_main(rest)
    if cmd == 'calibrate':
        return calibrate_main(rest)
    if cmd == 'render':
        return render_main(rest)
    if cmd == 'themes':
        if len(rest) not in (2, 3) or any(a.startswith('-') for a in rest) or not os.path.isdir(rest[0]):
            return usage()
        out = rest[-1]
        themes = extract_themes(rest[0], rest[1] if len(rest) == 3 else None)
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(themes, f, indent=1, sort_keys=True)
        print('%d themes -> %s' % (len(themes), out))
        return 0
    return usage()


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')   # Windows console: names with ≈
    sys.exit(main(sys.argv[1:]))
