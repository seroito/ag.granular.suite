#!/usr/bin/env python3
"""Find (or fix) theme-dependent colours in a package: the fixed light look (user's choice "B", 2026-12-13).

Usage:  check_light_style.py [--fix] [--style NAME] PACKAGE_DIR
        check_light_style.py --self-test

Jamoma 0.5.7 and the ag.granular.suite were drawn for the light Max 5/6. With a dark Max 9 theme the authors'
black comments lay on a dark background, and object boxes had light syntax colours on a light grey fill (user's
screenshot of the jcom.ramp~ help, test 9). So a package looks the same in every theme, as its authors drew it:
light grey page, light boxes, dark text.

What --fix writes, in package copies only:
  - PACKAGE_DIR/styles/NAME.maxstyle (default NAME: the package folder's name) with a "default" section for all
    objects, as every style Cycling '74 ships with Max 9 has (RNBO's rnbolight is the model), and a section each
    for number, flonum, toggle, button, umenu and textedit: the 2014 look of these controls (user's choice "A",
    test 6). A section sets Max 9's colour slots, which objects map to their attributes (refpages,
    dynamiccolor_default). The first version had class sections only; Max then drew object boxes (which it did
    not name) in the style's grey too.
  - every patcher and subpatcher in patchers/, help/, examples/ and extras/ without a style of its own gets
    "style": NAME and carries the style in its "styles" list, as Max 9 saves it.
  - every patcher gets a page colour: "bgcolor" (locked) and "editing_bgcolor" (unlocked), as Cycling '74's own
    launch patchers have them. A patcher's own colour stays, also for the unlocked view.
  - every patcher gets syntax_objectcolor, syntax_objargcolor, syntax_attributecolor and syntax_attrargcolor:
    patcher attributes that override the theme's colours for the text in object boxes (patcher reference page).
    An object box's own "textcolor" does not win over syntax colouring (calibration, 2026-12-13).
  - panel and textbutton draw with Live colours (live_control_*), which a style cannot set: a panel without a fill
    and a textbutton without a bgcolor get light grey, black text and orange when on, explicitly.
  - a tab object without a tabcolor gets light grey tabs, the chosen one darker, black text, explicitly as in
    Cycling '74's help files: with the style alone Max drew them dark grey (0.39) under black text (look test L6).
  - a patcher with a dark page of its own gets light patch cords (patcher attribute patchlinecolor).
Colours set on an object keep priority, so the authors' own colours stay.

Without --fix: lists what is missing, exit status 1 if anything (run it on a built package). The
ag.granular.suite has an identical copy of this file in scripts/.
"""
import json
import os
import sys

# boxes 0.80 on a 0.95 page: 0.87 was "so light there is nearly no contrast to the background" (user, T8-02/03)
GREY, PAPER, BORDER = [0.80, 0.80, 0.80, 1.0], [0.97, 0.97, 0.97, 1.0], [0.39, 0.39, 0.39, 1.0]
PAGE = [0.95, 0.95, 0.95, 1.0]
BLACK, DARK, ORANGE = [0.0, 0.0, 0.0, 1.0], [0.2, 0.2, 0.2, 1.0], [1.0, 0.5, 0.0, 1.0]
_NUMBER = {'bgcolor': GREY, 'textcolor_inverse': BLACK, 'accentcolor': BORDER, 'selectioncolor': ORANGE}
_FILL = {'type': 'color', 'color': GREY, 'color1': GREY, 'color2': GREY, 'angle': 270.0, 'proportion': 0.39}
SECTIONS = {
    # color: 0.5, so that black text also reads on it (the chosen tab of a tab object)
    'default': {'bgcolor': GREY, 'bgfillcolor': _FILL, 'textcolor': BLACK, 'textcolor_inverse': BLACK,
                'locked_bgcolor': PAGE, 'editing_bgcolor': PAGE, 'clearcolor': [1.0, 1.0, 1.0, 0.0],
                'color': [0.5, 0.5, 0.5, 1.0], 'elementcolor': [0.7, 0.7, 0.7, 1.0], 'accentcolor': BORDER,
                'selectioncolor': ORANGE, 'stripecolor': [0.8, 0.8, 0.8, 1.0],
                'patchlinecolor': [0.4, 0.4, 0.4, 1.0]},
    'number': _NUMBER, 'flonum': dict(_NUMBER),
    'toggle': {'bgcolor': GREY, 'color': DARK, 'elementcolor': [0.65, 0.65, 0.65, 1.0]},
    'button': {'bgcolor': GREY, 'color': ORANGE, 'elementcolor': BORDER},
    'umenu': {'bgfillcolor': _FILL, 'textcolor_inverse': BLACK, 'color': BORDER, 'elementcolor': BORDER},
    'textedit': {'bgcolor': PAPER, 'textcolor_inverse': BLACK, 'elementcolor': BORDER},
}
TEXTBUTTON = {'bgcolor': [0.78, 0.78, 0.78, 1.0], 'textcolor': BLACK, 'bgoncolor': ORANGE, 'textoncolor': BLACK}
TAB = {'tabcolor': [0.78, 0.78, 0.78, 1.0], 'htabcolor': [0.64, 0.64, 0.64, 1.0], 'textcolor': BLACK, 'htextcolor': BLACK}

# text in object boxes: name, arguments, @attributes and their values; all at least 4.5:1 on GREY
SYNTAX = {'syntax_objectcolor': BLACK, 'syntax_objargcolor': DARK, 'syntax_attributecolor': [0.0, 0.2, 0.55, 1.0],
          'syntax_attrargcolor': [0.45, 0.1, 0.1, 1.0]}
PANEL = [0.91, 0.91, 0.91, 1.0]
PANEL_FILL = ('bgcolor', 'bgfillcolor', 'bgfillcolor_color', 'bgfillcolor_color1', 'grad1')


def style_file(name):
    return json.loads(json.dumps(dict({'name': name, 'parentstyle': '', 'multi': 0}, **SECTIONS)))


def embedded(patcher, name):
    """True if patcher carries the current style NAME (an older version of it does not count)."""
    return any(s == style_file(name) for s in patcher.get('styles') or [] if isinstance(s, dict))


def page(patcher):
    """The colours patcher lacks so that its page and object text do not depend on the theme."""
    new = {}
    own = patcher.get('bgcolor')
    if not own:
        new['bgcolor'] = list(PAGE)
    if not patcher.get('editing_bgcolor'):      # a transparent page (bpatcher) is light while it is edited
        new['editing_bgcolor'] = list(own) if own and (len(own) < 4 or own[3] >= 1.0) else list(PAGE)
    if own and (len(own) < 4 or own[3] >= 1.0) and luminance(own) < 0.2 and 'patchlinecolor' not in patcher:
        new['patchlinecolor'] = [0.75, 0.75, 0.75, 1.0]     # the style's dark cords vanish on a dark page
    for k, v in SYNTAX.items():
        if k not in patcher:
            new[k] = list(v)
    return new


def walk(patcher, where, found, name):
    if not patcher.get('style'):
        found.append(('patcher', where, patcher))
    elif patcher['style'] == name and not embedded(patcher, name):
        found.append(('embed', where, patcher))
    if page(patcher):
        found.append(('page', where, patcher))
    for b in patcher.get('boxes', []):
        b = b.get('box', {})
        if b.get('maxclass') == 'textbutton' and 'bgcolor' not in b:
            found.append(('textbutton', f'{where} {b.get("id")}', b))
        if b.get('maxclass') == 'tab' and 'tabcolor' not in b:
            found.append(('tab', f'{where} {b.get("id")}', b))
        if b.get('maxclass') == 'panel' and not any(k in b for k in PANEL_FILL):
            found.append(('panel', f'{where} {b.get("id")}', b))
        if isinstance(b.get('patcher'), dict):
            walk(b['patcher'], f'{where}/{str(b.get("text", b.get("maxclass")))[:30]}', found, name)


MISSING = {'patcher': 'no style', 'embed': 'style not embedded', 'page': 'page or object text in theme colours',
           'textbutton': 'textbutton without colours', 'panel': 'panel without a fill', 'tab': 'tab without colours'}


def apply(found, name):
    for kind, where, obj in found:
        if kind in ('patcher', 'embed'):
            obj['style'] = name
            if not embedded(obj, name):
                obj['styles'] = [s for s in obj.get('styles') or []
                                 if not (isinstance(s, dict) and s.get('name') == name)] + [style_file(name)]
        elif kind == 'page':
            obj.update(page(obj))
        elif kind == 'panel':
            obj['bgcolor'] = list(PANEL)     # lighter than the boxes that lie on it
        else:
            for k, v in (TAB if kind == 'tab' else TEXTBUTTON).items():
                obj.setdefault(k, list(v))


def run(pkg, name=None, do_fix=False):
    """Returns (problems, counts): problems = text lines left after the run."""
    name = name or os.path.basename(os.path.normpath(pkg))
    problems, counts = [], dict({k: 0 for k in MISSING}, files=0)
    sf = os.path.join(pkg, 'styles', name + '.maxstyle')
    try:
        with open(sf, encoding='utf-8') as f:
            st = json.load(f)
        want = style_file(name)
        missing = [k for k in want if st.get(k) != want[k]]
    except (OSError, ValueError):
        missing = ['file']
    if missing and do_fix:
        os.makedirs(os.path.dirname(sf), exist_ok=True)
        with open(sf, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(style_file(name), f, indent='\t')
            f.write('\n')
    elif missing:
        problems.append(f'{sf}: missing or old: {", ".join(missing)}')
    for sub in ('patchers', 'help', 'examples', 'extras'):
        for dp, dn, fn in os.walk(os.path.join(pkg, sub)):
            for fname in sorted(fn):
                if not fname.endswith(('.maxpat', '.maxhelp')):
                    continue
                path = os.path.join(dp, fname)
                try:
                    with open(path, encoding='utf-8') as f:
                        data = json.load(f)
                except (OSError, ValueError):
                    continue
                found = []
                walk(data.get('patcher', {}), os.path.relpath(path, pkg), found, name)
                if not found:
                    continue
                counts['files'] += 1
                for kind, where, obj in found:
                    counts[kind] += 1
                    if not do_fix:
                        problems.append(f'{where}: {MISSING[kind]}')
                if do_fix:
                    apply(found, name)
                    with open(path, 'w', encoding='utf-8', newline='\n') as f:
                        json.dump(data, f, indent='\t', ensure_ascii=False)
                        f.write('\n')
    return problems, counts


def summary(c):
    return (f"{c['patcher']} patchers without a style, {c['embed']} with the style missing or old, {c['page']} with "
            f"page or object text in theme colours, {c['panel']} panels, {c['tab']} tabs and {c['textbutton']} textbuttons without "
            f"colours, in {c['files']} files")


def luminance(c):
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3]]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def self_test():
    """Counter-test: the state before B (class-only style, theme page) must be found, and nothing after the fix."""
    old = {'name': 'S', 'parentstyle': '', 'multi': 0, 'number': _NUMBER}
    p = {'style': 'S', 'styles': [old], 'boxes': [
        {'box': {'id': 'a', 'maxclass': 'panel'}}, {'box': {'id': 'b', 'maxclass': 'textbutton'}},
        {'box': {'id': 'c', 'maxclass': 'panel', 'bgcolor': [0.2, 0.2, 0.2, 1.0]}},
        {'box': {'id': 'd', 'maxclass': 'newobj', 'text': 'p x', 'patcher': {'bgcolor': [1.0, 1.0, 1.0, 1.0],
                                                                             'boxes': []}}},
        {'box': {'id': 'f', 'maxclass': 'tab', 'htabcolor': [0.9, 0.9, 0.9, 1.0]}},
        {'box': {'id': 'e', 'maxclass': 'bpatcher', 'patcher': {'bgcolor': [1.0, 1.0, 1.0, 0.0], 'boxes': []}}}]}
    errors = []
    found = []
    walk(p, 't', found, 'S')
    kinds = sorted(k for k, _, _ in found)
    if kinds != ['embed', 'page', 'page', 'page', 'panel', 'patcher', 'patcher', 'tab', 'textbutton']:
        errors.append(f'old state: {kinds}')
    apply(found, 'S')
    found = []
    walk(p, 't', found, 'S')
    if found:
        errors.append(f'left after the fix: {[(k, w) for k, w, _ in found]}')
    b = [x['box'] for x in p['boxes']]
    if b[2]['bgcolor'][0] != 0.2 or b[3]['patcher']['bgcolor'][0] != 1.0 or b[5]['patcher']['bgcolor'][3] != 0.0 \
            or b[4]['htabcolor'][0] != 0.9:
        errors.append("an author's own colour was changed")
    if b[3]['patcher']['editing_bgcolor'][0] != 1.0 or b[5]['patcher']['editing_bgcolor'] != PAGE:
        errors.append('page colour of the unlocked view')
    if page({'bgcolor': [0.36, 0.36, 0.36, 1.0]}).get('patchlinecolor', [0])[0] < 0.7 or 'patchlinecolor' in page({}):
        errors.append('cords on a dark page')       # the suite's demo (2026-12-13)
    if [s['name'] for s in p['styles']] != ['S'] or 'default' not in p['styles'][0]:
        errors.append('old style not replaced')
    for k, c in SYNTAX.items():
        if (luminance(GREY) + 0.05) / (luminance(c) + 0.05) < 4.5:
            errors.append(f'{k} below 4.5:1 on the box fill')
    for e in errors:
        print('FAIL', e)
    print(f'self-test: {len(errors)} failed')
    return 1 if errors else 0


def main():
    sys.stdout.reconfigure(errors='replace')
    args = sys.argv[1:]
    if args == ['--self-test']:
        return self_test()
    do_fix = '--fix' in args
    args = [a for a in args if a != '--fix']
    name = None
    if '--style' in args:
        i = args.index('--style')
        if i + 1 >= len(args) or args[i + 1].startswith('-'):
            print(__doc__)
            return 2
        name = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1 or args[0].startswith('-'):
        print(__doc__)
        return 2
    if not os.path.isdir(os.path.join(args[0], 'patchers')):
        print(f'check_light_style.py: {args[0]}: not a package (no patchers folder)')
        return 2
    problems, c = run(args[0], name, do_fix)
    for p in problems[:50]:
        print(p)
    if len(problems) > 50:
        print(f'... {len(problems) - 50} more')
    print(('fixed' if do_fix else 'to fix') + ': ' + summary(c))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
