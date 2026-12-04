#!/usr/bin/env python3
"""Which objects the suite needs from Jamoma 0.5.7, following bpatchers and abstractions into Jamoma's patchers.

    python3 -I scripts/jamoma_closure.py SUITE_DIR JAMOMA_MODULAR_DIR

SUITE_DIR: this repo. JAMOMA_MODULAR_DIR: a checkout of the Jamoma 0.5.7.rc3 Modular tree (JamomaCore
commit 99c36245, see notes/jamoma-0.5.7-research.md for how to get it). Starting from every patcher of the
suite, each box whose class or bpatcher name is a patcher file found in either tree is followed; prints the
Jamoma patchers pulled in, the jcom.* classes still needed (with whether their source is in
implementations/MaxMSP and which file uses them) and all other classes. Files are only read.
"""
import json, os, sys, collections
suite, jam = sys.argv[1], sys.argv[2]
index = {}
for root in (suite, jam):
    for d, ds, fs in os.walk(root):
        if '.git' in d: continue
        for f in fs:
            if f.endswith(('.maxpat', '.pat', '.mxt', '.js')):
                index.setdefault(f, os.path.join(d, f))
binaries = {}
for d, ds, fs in os.walk(jam):
    for x in ds + fs:
        if x.endswith(('.mxo', '.mxe')): binaries[x.rsplit('.', 1)[0]] = d
srcdirs = set(os.listdir(os.path.join(jam, 'implementations/MaxMSP')))
def boxes(p):
    for e in p.get('boxes', []):
        b = e['box']; yield b
        if 'patcher' in b and b.get('maxclass') != 'bpatcher': yield from boxes(b['patcher'])
        elif 'patcher' in b: yield from boxes(b['patcher'])
seen, queue = set(), []
start = [os.path.join(d, f) for d, ds, fs in os.walk(suite) if '.git' not in d for f in fs if f.endswith(('.maxpat', '.maxhelp'))]
queue += start
classes = collections.defaultdict(set)
files_used = []
while queue:
    path = queue.pop()
    if path in seen: continue
    seen.add(path)
    if path.startswith(jam): files_used.append(os.path.relpath(path, jam))
    try: p = json.load(open(path, encoding='utf-8', errors='replace'))['patcher']
    except Exception as ex: print('UNREADABLE', path, ex); continue
    for b in boxes(p):
        m = b.get('maxclass')
        names = []
        if m == 'newobj':
            t = b.get('text') or ''
            t = ' '.join(map(str, t)) if isinstance(t, list) else str(t)
            if t.split(): names.append(t.split()[0])
        elif m == 'bpatcher' and b.get('name'): names.append(b['name'])
        elif m not in ('message', 'comment', 'inlet', 'outlet', 'panel', None): names.append(m)
        for n in names:
            fn = n if n.endswith(('.maxpat', '.js')) else n + '.maxpat'
            if fn in index:
                queue.append(index[fn])
            elif n == 'js' :
                pass
            else:
                classes[n].add(os.path.relpath(path, jam) if path.startswith(jam) else 'SUITE:' + os.path.relpath(path, suite))
print('JAMOMA PATCHERS PULLED IN:', len(files_used))
for f in sorted(files_used): print('  ', f)
print('CLASSES (non-abstraction):')
for c in sorted(classes):
    if c.startswith(('jcom.', 'tap.', 'te_', 'jalg')) or c in srcdirs or c in binaries:
        print(f'  {c:28s} src={"yes" if c in srcdirs else "no "} bin={"yes" if c in binaries else "no "} users={len(classes[c])}')
other = sorted(c for c in classes if not (c.startswith(('jcom.', 'tap.', 'te_', 'jalg')) or c in srcdirs or c in binaries))
print('OTHER CLASSES:', ' '.join(other))
