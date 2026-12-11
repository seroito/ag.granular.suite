#!/usr/bin/env python3
"""Inventory of everything Jamoma 0.5.7 in the suite's patchers, to plan the jcom.* -> j.* conversion.

    python3 -I scripts/jcom_inventory.py [ROOT] > notes/jcom-inventory.md

Reads every .maxpat/.maxhelp under ROOT (default: the repo) and writes a Markdown report:
  - jcom.* object boxes per class, split into boxes in the files themselves and copies inside embedded
    bpatchers (an embedded bpatcher stores a full copy of its file, so converting the file is not enough)
  - per class: arguments and attributes with their values
  - every parameter/message/return address with its type, per file
  - jcom.* UI objects (jcom.ui, jcom.meter~) and their saved attributes
  - bpatchers and abstractions that are not in the repo (Jamoma's own jmod.* modules etc.)
  - message boxes and other boxes that mention jcom / Jamoma names
Files are only read.
"""
import collections
import json
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..'))
if len(sys.argv) > 2 or not os.path.isdir(ROOT):   # an option or a wrong path: no empty inventory
    sys.exit(__doc__)
SKIP_ATTR_VALUES = {'description'}  # free text: only counted
STD_UI_KEYS = {'maxclass', 'id', 'patching_rect', 'presentation_rect', 'presentation', 'numinlets',
               'numoutlets', 'outlettype', 'fontname', 'fontsize', 'fontface', 'hidden', 'ignoreclick',
               'background', 'varname', 'parameter_enable', 'presentation_linecount', 'hint', 'annotation'}


def tokens(text):
    """Split box text like Max does: spaces, "double quoted" atoms, backslash escapes."""
    out, cur, quoted, i, have = [], '', False, 0, False
    while i < len(text):
        ch = text[i]
        if ch == '\\' and i + 1 < len(text):
            cur += text[i + 1]; i += 2; have = True; continue
        if ch == '"':
            quoted = not quoted; have = True
        elif ch.isspace() and not quoted:
            if have:
                out.append(cur)
            cur, have = '', False
        else:
            cur += ch; have = True
        i += 1
    if have:
        out.append(cur)
    return out


def box_text(b):
    t = b.get('text') or ''
    return ' '.join(map(str, t)) if isinstance(t, list) else str(t)


def split_args(toks):
    """(args, {attr: [values]}) from the tokens after the class name."""
    args, attrs, cur = [], collections.OrderedDict(), None
    for t in toks:
        if t.startswith('@') and len(t) > 1:
            cur = t[1:]; attrs[cur] = []
        elif cur is None:
            args.append(t)
        else:
            attrs[cur].append(t)
    return args, attrs


def walk(p, rel, path, embedded, rec):
    for e in p.get('boxes', []):
        b = e['box']
        rec(b, rel, path, embedded)
        if 'patcher' in b:
            is_bp = b.get('maxclass') == 'bpatcher'
            name = b.get('name') or box_text(b) or b.get('maxclass')
            walk(b['patcher'], rel, path + [('bpatcher ' if is_bp else '') + name], embedded or is_bp, rec)


def main():
    files = sorted(os.path.relpath(os.path.join(d, f), ROOT)
                   for d, ds, fs in os.walk(ROOT) if '.git' not in d.split(os.sep)
                   for f in fs if f.endswith(('.maxpat', '.maxhelp')))
    in_repo = {os.path.basename(f) for f in files}

    cls_own, cls_emb = collections.Counter(), collections.Counter()
    per_file = collections.defaultdict(collections.Counter)
    args_seen = collections.defaultdict(collections.Counter)
    attr_vals = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    addresses = []          # (file, class, address, type, embedded, where)
    ui = []                 # (file, maxclass, extra keys, embedded)
    missing = collections.defaultdict(set)  # name -> files
    mentions = collections.Counter()        # (file, maxclass, text)

    def rec(b, rel, path, embedded):
        m = b.get('maxclass', '')
        text = box_text(b)
        where = ' / '.join(path)
        if m == 'newobj':
            toks = tokens(text)
            if not toks:
                return
            c = toks[0]
            if c.startswith('jcom.'):
                (cls_emb if embedded else cls_own)[c] += 1
                if not embedded:
                    per_file[rel][c] += 1
                args, attrs = split_args(toks[1:])
                args_seen[c][' '.join(args) or '(none)'] += 1
                for a, v in attrs.items():
                    attr_vals[c][a]['(text)' if a in SKIP_ATTR_VALUES else ' '.join(v)] += 1
                if c in ('jcom.parameter', 'jcom.message', 'jcom.return'):
                    addresses.append((rel, c, args[0] if args else '?', ' '.join(attrs.get('type', ['(default)'])),
                                      embedded, where))
            elif '.' in c and not c.startswith(('ftm.', 'gbr.', 'mnm.')) and c.split('.')[0] in ('jmod', 'jalg', 'jcom'):
                missing[c + ' (abstraction)'].add(rel)
            if 'jcom' in text and not c.startswith('jcom.'):
                mentions[(rel, m, text[:100])] += 1
        elif m.startswith('jcom.'):
            extra = sorted(k for k in b if k not in STD_UI_KEYS and k not in ('text', 'patcher'))
            ui.append((rel, m, ', '.join(f'{k}={json.dumps(b[k])[:40]}' for k in extra), embedded))
            (cls_emb if embedded else cls_own)['[' + m + ']'] += 1
            if not embedded:
                per_file[rel]['[' + m + ']'] += 1
        elif m == 'bpatcher':
            n = b.get('name', '')
            if n and n not in in_repo:
                missing[n + (' (embedded copy present)' if b.get('embed') else '')].add(rel)
        elif m in ('message', 'comment') and ('jcom' in text or 'jmod' in text or 'jamoma' in text.lower()):
            if m == 'message':
                mentions[(rel, m, text[:100])] += 1

    for rel in files:
        with open(os.path.join(ROOT, rel), encoding='utf-8', errors='replace') as fh:
            walk(json.load(fh)['patcher'], rel, [], False, rec)

    w = print
    w('# Jamoma (jcom.*) inventory\n')
    w('Generated by `scripts/jcom_inventory.py` from the original patchers (read only). '
      '"own" = boxes in the file itself; "embedded" = copies inside embedded bpatchers '
      '(saved with `embed 1`, so the copy in the host file must be converted as well).\n')
    w('## Classes\n')
    w('| Class | own | embedded | total |\n|---|--:|--:|--:|')
    for c in sorted(set(cls_own) | set(cls_emb), key=lambda c: -(cls_own[c] + cls_emb[c])):
        w(f'| `{c}` | {cls_own[c]} | {cls_emb[c]} | {cls_own[c] + cls_emb[c]} |')
    w(f'| **all** | {sum(cls_own.values())} | {sum(cls_emb.values())} | '
      f'{sum(cls_own.values()) + sum(cls_emb.values())} |\n')

    w('## Per file (own boxes only)\n')
    for rel in files:
        if per_file[rel]:
            w(f'- `{rel}`: ' + ', '.join(f'{c} {n}' for c, n in per_file[rel].most_common()))
    w('')

    w('## Arguments and attributes per class (own + embedded)\n')
    for c in sorted(args_seen, key=lambda c: -sum(args_seen[c].values())):
        w(f'### `{c}`\n')
        a = args_seen[c]
        if c in ('jcom.parameter', 'jcom.message', 'jcom.return'):
            w(f'- arguments: {len(a)} distinct addresses (see the address list)')
        else:
            w('- arguments: ' + '; '.join(f'`{k}` ×{n}' for k, n in a.most_common()))
        for attr, vals in sorted(attr_vals[c].items(), key=lambda x: -sum(x[1].values())):
            w(f'- `@{attr}` ({sum(vals.values())}): ' + '; '.join(f'`{v or "(empty)"}` ×{n}' for v, n in vals.most_common(12))
              + (f'; … {len(vals) - 12} more' if len(vals) > 12 else ''))
        w('')

    w('## Addresses (jcom.parameter / message / return, own boxes)\n')
    cur = None
    for rel, c, addr, typ, emb, where in sorted(addresses):
        if emb:
            continue
        if rel != cur:
            cur = rel
            w(f'\n### `{rel}`\n\n| Address | Class | @type | Subpatcher |\n|---|---|---|---|')
        w(f'| `{addr}` | {c.split(".")[1]} | {typ} | {where or "—"} |')
    w('')

    w('## jcom UI objects\n')
    for rel, m, extra, emb in sorted(set(ui)):
        w(f'- `{rel}`{" (embedded)" if emb else ""}: `{m}` {extra}')
    w('')

    w('## Bpatchers / abstractions not in this repo\n')
    for n in sorted(missing):
        w(f'- `{n}` in ' + ', '.join(f'`{f}`' for f in sorted(missing[n])))
    w('')

    w('## Other boxes that mention jcom / Jamoma\n')
    for (rel, m, text), n in sorted(mentions.items()):
        w(f'- `{rel}` {m}: `{text}`' + (f' ×{n}' if n > 1 else ''))


if __name__ == '__main__':
    main()
