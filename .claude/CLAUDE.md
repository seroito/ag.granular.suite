# This fork (seroito/ag.granular.suite, branch `dev`)

Fork of [adrian-gierakowski/ag.granular.suite](https://github.com/adrian-gierakowski/ag.granular.suite)
(granular synthesis modules for Max by Adrian Gierakowski, 2014, BSD licence, `License.txt`). Upstream
has been inactive since 2014; `master` is its only branch followed (`gh-pages` and `sequencer` were not
forked).

## Aim

Run the suite's patchers in **Max 9 on Windows**, then macOS. They were written for:

| Needs | Boxes | Way |
|---|---|---|
| Jamoma 0.5.7 `jcom.*` (parameter 582, message 215, oscroute 148, return 12, hub 10, in 8, init 6, initialized 5, send 4, out~ 3, in~ 2) + GUI `jcom.meter~` 32, `jcom.ui` 10; the demos also load Jamoma's own 0.5.7 modules (filter~, degrade~, multidelay~, cueManager, sur.*) | 1037 | **route B (user, 2026-12-09): port Jamoma 0.5.7 itself to 64-bit Max 9 as the Max package `Jamoma057`**, in its own fork/workspace: seroito/JamomaCore, `<DATA>/DATA/DEV/git/JamomaCore-0.5.7`, branch `jamoma057` (plan approved; state, rules and tools in `.claude/CLAUDE.md` there; after a reboot: `port-notes/restart-prompt.md` there). Current state only in JamomaCore-0.5.7 `port-notes/restart-prompt.md`, section "State now". Lasting facts: all externals build; user test 2 fixed (crash opening the demo in jcom.return, help, media); the suite's module folders were not on Max's search path in a repository copy, so the suite is installed as the package from `scripts/make_package.py` (user's decision); user test 3: demo opens without crash; test 4: FTM works with the VC++ 2010 runtime; module labels on jcom.ui get the background behind them and black text in the package copies (`scripts/make_package.py` `color_labels`, same rule as JamomaCore's `port-tools/check_label_colors.py`); test 5: the demo's samples were not found in a folder of the user's own in the package's patchers/ (Max's file database left it out), so `scripts/make_package.py --samples DIR` copies them into the package's `media/samples` and checks every name of `example_sample_collection.txt` (the samples are a download, see Readme.md, never in this repository); test 6 (2026-12-11): the "+" windows of /control and /modulate opened above the screen (Mac rects, saved thispatcher window states), fixed in the package copies (`fix_windows`); colours: user's choice B (2026-12-13), a fixed light look, the same in every Max theme (`scripts/check_light_style.py`), and the package layout of Cycling '74's own packages (start page in `extras/`, demos in `examples/`, icon: `scripts/package_layout.py`); both files identical in JamomaCore's `port-tools/`; reference pages (docs/refpages/ag.granular.suite, from the Jamoma HTML pages plus the patchers) and help files for the 7 modules without one (`scripts/module_docs.py`, `--check`); same-display opening of windows (user's go, 2026-12-11, after LitterPower's lp.mrsnorris worked): Jamoma057's new `jcom.place`, put hidden left of every thispatcher that gets "front" (`place_windows`, 8 in the suite); old-code audit in Jamoma057 (Max 5 leftovers fixed, dead 32-bit audio code removed after proof; user rule: nothing with a working function is removed); history of all tests: JamomaCore-0.5.7 `port-notes/first-test-windows.md`; Max 9 autocomplete/object browser: `interfaces/ag.granular.suite-obj-qlookup.json` (`scripts/module_docs.py`). Readability (fix 3, 2026-12-13): JamomaCore's `port-tools/patcher_design.py` surveys and renders patchers (real Max 9 themes and font widths); the suite uses only Verdana/Arial (both systems); a box later in a patcher file is drawn further back (`scripts/check_contrast.py` fixed). The suite's patchers stay unchanged; no `jcom.*` → `j.*` conversion. Earlier research: `notes/jamoma-0.5.7-research.md`, inventory: `notes/jcom-inventory.md`. |
| FTM 2.6 / Gabor (gbr.copy, ftm.iter, gbr.wind=, gbr.timer~, ftm.play, gbr.resample, gbr.ola~, gbr.fire~, ftm.inter, gbr.dline~, ftm.record) | 35 | installed: the user's 64-bit FTM 2.8.1 package has them all; on Windows 68 of its 88 externals need the **Visual C++ 2010 x64 runtime** (`MSVCR100.dll`, via `support/pthreadVC2.dll`), else "Error 126 loading external" (user test 3, 2026-12-10; check: JamomaCore-0.5.7 `port-tools/check_dll_deps.py`) |
| CNMAT `randdist` | 53 | Windows: CNMAT's v1.0.4e build works (user, 2026-12-09); macOS: own build, see below |
| `freeverb~` (only the demo's `jmod.Zfreeverb~`) | 2 | later; Mac binary only in `dependencies/` |

## randdist

- Used in `jmod.ag.granular.control` (incl. `control.abstractions/embedded/`) and
  `jmod.ag.granular.modulate`: only inlet 0 and outlet 0; input bang (`uzi`, `gate`), distribution
  messages (`uniform 0 1` by `loadmess`, the menu in `randist_params+type.maxpat`, `nonparametric` with
  weights from `ftm.mess`); output to `zl 512 group 512`, `gate 3 1` and `ftm.mess`.
- **Step 1 (2026-12-04):** CNMAT's own Windows build from the pre-release v1.0.4e
  (`CNMAT_Externals-Max-Win64-v1.0.4e-3-g2626bdfb-main.zip`, release `v1.0.4e` of CNMAT/CNMAT-Externs):
  MinGW (GCC 9.2/11.2), GSL linked in, imports only MaxAPI, MaxAudio, KERNEL32, msvcrt; sha256
  `57901b6f2a5a3a73d41d1c2f2aca97003175630f5be68473c75470fb9532e8cd`. CNMAT removed randdist from its
  Makefile five days later ("removing randdist (for now)", commit 9c67a2de, no reason given), so
  v1.0.5 (the user's installed CNMAT Externals) has its help and refpage but no binary. The user tests
  it: copy `randdist.mxe64` into `Packages/CNMAT Externals/externals/`, open the `randdist` help, then
  the suite's control and modulate modules.
  **Result (user, 2026-12-09): works in Max 9 on Windows. Windows needs no build of our own.**
- **Step 2, for macOS** (step 1 worked on Windows) (no CNMAT release has a universal
  `randdist.mxo`): build it here like `smooth-biquad~` in the user's oldbus repo (`externals/`
  with CMake + `max-sdk-base` submodule + GitHub Actions artifact), from CNMAT's current source
  (`src/randdist/` in CNMAT-Externs, version 2.1.6, already has a Windows branch for timing; the copy
  in `dependencies/randdist.c` is older and Mac-only). Extra: GSL as a static library in CI (vcpkg or
  from source), per Mac architecture, then `lipo`. GSL is GPL, so that binary is GPL.
- **macOS build prepared (2026-12-04); first run (47328382692) got no GitHub macOS runner (capacity) and was cancelled, re-run 2026-12-09 also got no runner. Since 2026-12-04 ~10:14 no `macos-latest` job of the user's repos got a runner (GitHub: "not acquired ... capacity constraints"); to check: Actions billing/limits, another label (`macos-15-intel`, `macos-14`), or a local Mac:** `externals/CMakeLists.txt`,
  `externals/randdist/` (CNMAT's source from CNMAT-Externs commit 400fd3b4, since 2026-12-16 with the argument counts as long, + `version.h`,
  `report_compiler.h`, CNMAT licence, README for the download), `externals/build-gsl.sh` (GSL 2.8 from
  ftp.gnu.org, sha256 checked, static, arm64 + x86_64, `lipo`), `.github/workflows/build-randdist.yml`
  (manual start only since 2026-12-09, see below; artifact `randdist-macos-universal`). Needs `-fcommon`:
  `libranddist.h` defines its `ps_*` globals in the header, which GCC >= 10 / Clang >= 11 refuse to link.
  Linux test build (compiles and links; not a Max binary): `externals/build-gsl.sh <tmp>/gsl`, then
  `cmake -S externals -B <tmp>/ext -DGSL_ROOT=<tmp>/gsl/universal -DCMAKE_C_FLAGS="-I<tmp>/stub"` where
  `<tmp>/stub/mach/mach.h` is empty and `<tmp>/stub/mach/mach_time.h` declares
  `uint64_t mach_absolute_time(void);`. A Windows
  build of our own works locally since 2026-12-16 (MinGW, as CNMAT's): GSL 2.8 with `./configure --host=x86_64-w64-mingw32 --disable-shared
  --prefix=$PWD/build/local/randdist-win/gsl/universal`, then `cmake -S externals -B build/local/randdist-win/build
  -DCMAKE_TOOLCHAIN_FILE=<JamomaCore>/port-tools/mingw-w64.cmake -DGSL_ROOT=<that prefix> -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_C_FLAGS=-I<JamomaCore>/port-tools/mingw-stubs`. Not yet tested in Max.

## User tests

- Tracked in the test case workbook of JamomaCore-0.5.7, `build/local/testcases/test-cases-jamoma057.ods`
  (gitignored; rules in JamomaCore's `.claude/CLAUDE.md`). Suite cases there too (component "ag.granular.suite").

## Sources outside the repository

- **The author's 2011 tutorial videos** (Max 5, Mac): `<DATA>/DATA/EDU/software/MAX/ag.granular/`: `demo-mixpad.mp4`,
  `tutorial_01` … `tutorial_04.mp4` (04 = Presetmixpad). They show how the suite worked (2026-12-12: the working mixpad,
  2x2 zones by default, lines from the dot to its zone's corners while dragging). Frames: `ffmpeg -i V -vf
  "fps=1/8,scale=480:-1,tile=3x5" -frames:v 1 OUT.png`. Speech: whisper.cpp (user's OK, 2026-12-12), built in
  `build/local/whisper.cpp` (gitignored; rebuild: `git clone --depth 1 https://github.com/ggml-org/whisper.cpp.git`,
  `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release`, `cmake --build build -j8 --target whisper-cli`,
  `sh ./models/download-ggml-model.sh small`); then `scripts/transcribe_videos.sh <video folder>` writes the missing
  transcripts to `build/local/video-transcripts/` (tutorial_04 read 2026-12-12: matches the readme; demo-mixpad is
  music only).

## Rules

- **"prepare for restart"** (user, 2026-12-10, refined 2026-12-11): save everything useful for both repos
  (scripts and checks committed, problems and solutions in the History, lasting facts in both CLAUDE.md, the
  current state only in JamomaCore-0.5.7 `port-notes/restart-prompt.md` "State now", memory updated), run
  `port-tools/check_restart_prompt.py`, check that both repos are clean and pushed, list running CI runs and
  background tasks (start no long background work right before a restart), then print the restart prompt.
- **"save state"** (user, 2026-12-11): the saving part only (no clean git, no prompt printed); Claude also does it
  on its own when the conversation gets long. Mid-task, "State now" names the last step done and the next step.
- **No macOS builds until the user says "build for macos, too"** (user, 2026-12-09): Windows only.
  `build-randdist.yml` is manual-only for that reason.

- **All checks, also the security check, are used always** (user, 2026-12-16): `python3 -I scripts/run_checks.py` before every push
  (also on CI for every push, `.github/workflows/checks.yml`), with the built package as argument before it goes to the user
  (`scripts/run_checks.py build/package/ag.granular.suite`). A new check goes into its list. At the start of a session also
  `scripts/check_injection.py --claude`. Shared with JamomaCore's `port-tools/`, keep the copies the same: check_injection,
  check_argc, check_cli, check_links, check_workflow, patcher_text, check_light_style, package_layout, patcher_design.
- **Message types** (2026-12-16): after a change to `randdist.c` run `python3 scripts/check_method_types.py
  externals/randdist` (handlers against their registration; the same file is in all the user's Max projects, keep the
  copies the same). Fixed 2026-12-16: four handlers took `short argc`, `loadbang` was registered without A_CANT.
- Push only to `origin` (the fork); nothing goes upstream. Follow only `upstream/master`.
- **Originals stay**: converted patchers go beside the originals or on `dev` as separate commits that
  can be compared; the existing upstream clone `<DATA>/DATA/DEV/git/ag.granular.suite` stays untouched.
- The user tests in Max 9 (Windows first, then macOS) and copies packages into Max's `Packages` folder
  by hand; Claude gives the steps and never writes into the Max installation. "Converted" or "builds"
  is not "works in Max".
- **Install in Max = the built package** (user's decision 2026-12-09): `python3 -I scripts/make_package.py`
  builds `build/package/ag.granular.suite` (gitignored): modules in `patchers/`, demos in `examples/`, start page in `extras/`, help in `help/`,
  `package-info.json`; with `--samples DIR` the demo's samples in `media/samples`. With `--videos DIR` the author's videos in `media/videos`, opened by the former vimeo/audibledata links
  (`scripts/local_videos.py`). `scripts/local_objects.py`: a stand-in for the author's unpublished `ag.map`, `@type array` -> `decimalArray`.
  `scripts/module_fixes.py`: faults of the original /control, /modulate and cue list (2026-12-14), with check and `--self-test`.
  `scripts/link_fixes.py` (2026-12-16): dead links of the demos, module pages and readme replaced or removed; "modules overview" opens a page
  built from the readme's module descriptions. `scripts/check_links.py` (copy of JamomaCore's, `--online` before a release).
  Every build for the user needs both options. A plain copy of this repository in Packages does not work: Max does not search a
  package's own top-level folders, so the demo's bpatchers fail ("error loading patcher jmod.ag.granular.*",
  user test 2). Only one copy of the suite in Packages.
- `scripts/patcher_text.py show FILE | diff FILE FILE | trace [--up] FILE TEXT`: a patcher as text, what differs between two, or what a box
  sends on in Max's order (2026-12-16). The same file in all Max projects. After every fix script: `diff` old package, new package.
- `scripts/route_cords.py` (2026-12-16, same file as JamomaCore's): last step of `make_package.py`; cords our scripts added get right-angled bends, hidden ones too.
- What `module_fixes.py` changes in a module is also said in its help file, reference page and HTML page: `ADDED` and `NOTES` in
  `scripts/module_docs.py` (its `--check` fails without them). `play_stereo()` in module_fixes.py runs the cords of stereo-out with numbers.
- While the user tests `build/package`, build into another folder: `make_package.py ... build/package-next/ag.granular.suite`.
- FTM expressions (`ftm.mess`, `_(...)`): look the syntax up in the installed FTM package (read only: `help/ftm.mess.maxhelp`,
  `examples/ftm/FTMTutorial-Dobrian/f02-FTMmessagebox.html`; spaces around every operator) before writing one.
- Tools for patchers: `scripts/legacy-inventory/patch_tools.py` in the TapTools-Max repo (`objects`,
  `wiring FILE --name NAME`); here `scripts/jcom_inventory.py` and `scripts/jamoma_closure.py`.
- **Private data:** never commit local paths, machine or user names (placeholders `<DATA>`,
  `<WINDOWS>`, `<user>`); the local hooks in `.git/hooks` check every commit and push.
