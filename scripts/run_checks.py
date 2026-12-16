#!/usr/bin/env python3
"""Every check of this repository in one command: before each push here, and on CI (.github/workflows/checks.yml).

Usage:  run_checks.py              the sources, then a package built into a temporary folder
        run_checks.py PACKAGE_DIR  also check this built package (with its videos; before it goes to the user)

A new check belongs into CHECKS or PACKAGE_CHECKS; a script with --self-test is found by itself. Prints one line per
command; exit status 1 if any fails. (User's rule, 2026-12-16: all checks, also the security check, are used always.)
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = [
    ['check_injection.py'],                                     # hidden instructions, planted commands, unpinned actions
    ['check_method_types.py', 'externals/randdist'],            # handlers take what Max passes
    ['find_messages.py', '--self-test'],                         # the tool: what patchers send to an object
    ['check_argc.py', 'externals/randdist'],                    # no argument is read that was not sent
    ['check_workflow.py', '.github/workflows/build-randdist.yml', '.github/workflows/checks.yml'],
    ['check_cli.py', 'scripts'],                                # unknown options are refused
]
PACKAGE_CHECKS = [['route_cords.py', '.'], ['module_fixes.py'], ['check_light_style.py'], ['package_layout.py'], ['check_contrast.py'], ['help_design.py'],
                  ['live_display.py'], ['module_docs.py', '--check'], ['local_objects.py', '--check'],
                  ['link_fixes.py', '--check']]


def run(args):
    r = subprocess.run([sys.executable, '-I', os.path.join('scripts', args[0])] + args[1:], cwd=REPO, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True)
    print('%s %s' % ('ok  ' if r.returncode == 0 else 'FAIL', ' '.join(args)[:110]), flush=True)
    if r.returncode:
        print((r.stdout + r.stderr)[-2500:])
    return r.returncode != 0


def main(argv):
    if len(argv) > 1 or any(a.startswith('-') or not os.path.isdir(a) for a in argv):
        print(__doc__)
        return 2
    results = []
    for name in sorted(os.listdir(os.path.join(REPO, 'scripts'))):
        if name.endswith('.py') and name != os.path.basename(__file__):
            with open(os.path.join(REPO, 'scripts', name), encoding='utf-8') as f:
                if "'--self-test'" in f.read().replace('"', "'"):
                    results.append(run([name, '--self-test']))
    results += [run(c) for c in CHECKS]
    with tempfile.TemporaryDirectory() as tmp:
        package = os.path.join(tmp, 'ag.granular.suite')
        results.append(run(['make_package.py', package]))
        results += [run(c + [package]) for c in PACKAGE_CHECKS]
    for package in argv:
        results += [run(c + [os.path.abspath(package)]) for c in PACKAGE_CHECKS + [['local_videos.py', '--check'], ['check_links.py']]]
    print('%d commands, %d failed' % (len(results), sum(results)))
    return 1 if any(results) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
