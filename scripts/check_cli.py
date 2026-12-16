#!/usr/bin/env python3
"""Check that every script refuses an unknown option instead of taking it for a folder.

Usage:  check_cli.py [DIR...]     (default: port-tools; the suite fork's scripts/ can be checked the same way)

Each DIR/*.py runs with one unknown option ("--no-such-option") in an empty temporary folder. Reported (exit
status 1): a script that exits 0 or creates anything there. Found 2026-12-11: module_docs.py --check (without
its folder) wrote into ./--check and reported success; make_package.py deleted and rebuilt any folder named
as its output, so a wrong argument (the samples folder without --samples) would have deleted it.
Known exceptions: scripts that take no path at all (they always read the repository) and ignore arguments.
"""
import os
import subprocess
import sys
import tempfile

NO_PATHS = {'check_def_exports.py', 'class_closure.py', 'externals_list.py', 'check_cli.py',
            'reference_texts.py', 'help_contents.py'}        # only data


def main():
    dirs = sys.argv[1:] or [os.path.dirname(os.path.abspath(__file__))]
    if any(d.startswith('-') or not os.path.isdir(d) for d in dirs):
        print(__doc__)
        return 2
    bad = n = 0
    for d in dirs:
        for f in sorted(os.listdir(d)):
            if not f.endswith('.py') or f in NO_PATHS:
                continue
            n += 1
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    r = subprocess.run([sys.executable, '-I', os.path.abspath(os.path.join(d, f)), '--no-such-option'],
                                       cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
                    code = r.returncode
                except subprocess.TimeoutExpired:
                    code = 'timeout'
                made = os.listdir(tmp)
            if code == 0 or code == 'timeout' or made:
                bad += 1
                print(f'{os.path.join(d, f)}: exit {code}, created {made}')
    print(f'{n} scripts checked, {bad} take an unknown option')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
