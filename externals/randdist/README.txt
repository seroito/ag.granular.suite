randdist 2.1.6 for Max 9 on macOS (universal: Apple Silicon + Intel)

Built by the ag.granular.suite fork (https://github.com/seroito/ag.granular.suite) from CNMAT's source
(https://github.com/CNMAT/CNMAT-Externs, src/randdist, commit 400fd3b4), because no CNMAT Externals
release contains a macOS randdist for current Max. Changed from that source (2026-12-16, randdist.c only):
the message handlers take the number of arguments as long, as Max passes it (was short), and loadbang
is registered as a method that only Max calls (A_CANT). Compiled with -fcommon.

Install: copy randdist.mxo into "Documents/Max 9/Packages/CNMAT Externals/externals/" (the CNMAT
Externals package already has the randdist help file and reference page).
The bundle is signed ad hoc only. If macOS blocks it, run in Terminal:
    xattr -dr com.apple.quarantine "<path to>/randdist.mxo"

Licences: randdist (c) 2006-13 Regents of the University of California, see LICENSE-CNMAT.txt.
It is statically linked with the GNU Scientific Library 2.8 (GPL-3.0-or-later, COPYING-GSL.txt),
so this binary is distributed under the GPL; source: the links above and https://www.gnu.org/software/gsl/.
