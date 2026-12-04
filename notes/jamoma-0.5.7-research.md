# Jamoma 0.5.7: where the old code is, and the ways to run the suite in Max 9

Research of 4 December 2026. No decision yet: the user decides later between route A and route B (below).

## Requirements (the user's, 4 December 2026)

1. The **old Jamoma GUI objects** are needed as they were (`jcom.ui`, `jcom.meter~`, and `jcom.textslider`
   in the demo's modules), not look-alikes.
2. The **old demo patchers** (`ag.granular.suite.demo.all.maxpat`, `ag.granular.suite.demo.all+live.maxpat`)
   must work, including the Jamoma modules they load.
3. `jcom.cuemanager` need not be ported only if `j.cue` (JamomaMax3) can replace it **completely** and the
   suite's patchers can be rewritten for it.

## Sources

| What | Where |
|---|---|
| Jamoma 0.5.7.rc3 release (2013-01-11) | umbrella repo `jamoma/Jamoma`, tag `0.5.7.rc3`: only submodule pointers |
| its Core (Foundation, DSP, Graph, AudioGraph, `Shared/max`) | `jamoma/JamomaCore` commit `a3a4e3a2` |
| its Modular part (`implementations/MaxMSP/jcom.*` sources, `library/`, `Max/` with modules, components, help) | `jamoma/JamomaCore` commit `99c36245` (the separate repo JamomaModular no longer exists; its history is merged into JamomaCore) |
| last classic snapshot of the Modular part before it was removed | `jamoma/JamomaCore` commit `3f4790f0` (2013-02-07) |
| documentation of 0.5.7 | `jamoma/JamomaDoc`, tag `0.5.7.rc3`: textile tutorials, incl. `Max/tutorials/Modular/components/jcom.{hub,ui,meter~,parameter,oscroute,dataspace}.textile`, module tutorials, cue/state saving |
| later generation (`j.*`, 0.6/1.0, 2013-2016) | `jamoma/JamomaMax` master; on 2013-06-09 (`356042f9`) `jcom.*` was renamed `j.*`. From 2013-02-27 on, JamomaMax's `jcom.hub` was a stub that only says "jcom.hub is not part of jamoma 0.6. Please use jcom.model instead": **a later version is the wrong one** |
| licence | New BSD (`License.txt` of the Modular tree) |

Fetch (outside this repo; blobless, blobs come on demand):

    git clone --filter=blob:none --no-checkout https://github.com/jamoma/JamomaCore.git
    git -C JamomaCore worktree add --detach <dir>/mod057 99c36245     # Modular 0.5.7.rc3
    git -C JamomaCore worktree add --detach <dir>/core057 a3a4e3a2    # Core 0.5.7.rc3

## What the suite and its demos need from 0.5.7

`scripts/jamoma_closure.py . <dir>/mod057` (starting from all the suite's patchers, following bpatchers and
abstractions into the 0.5.7 tree):

- **21 Jamoma patchers** are pulled in: the modules `filter~`, `degrade~`, `multidelay~`, `cueManager`,
  `sur.input~`, `sur.meters~`, `sur.multi.in~`, `sur.multi.out~`, `sur.output~` (each `jmod.*` + `jalg.*`),
  `input.timeDisplay`, and the components `jcom.audioOnOff`, `jcom.initialized`, `jcom.meter_receive`, `jcom.thru`.
- **Externals** (source in 0.5.7 Modular `implementations/MaxMSP` unless noted): `jcom.hub`, `parameter`
  (also builds `jcom.message`), `return`, `oscroute`, `in`, `in~`, `out`, `out~`, `init`, `remote`, `route`,
  `pass`, `stats`, `textslider`, `ui`, `meter~`, `cuemanager`; `jcom.send`/`jcom.receive` (in `library/Internals`);
  `jcom.limiter~` (Core `DSP/implementations/MaxMSP`); the multichannel objects `jcom.gain≈`, `info≈`,
  `limiter≈`, `offset≈`, `pack≈`, `unpack≈` (Core `AudioGraph/implementations/MaxMSP`, used by the `sur.*` modules).
- Not Jamoma: `freeverb~` (demo's `jmod.Zfreeverb~`; only a Mac binary exists), FTM/Gabor, `randdist`.

Size of the C/C++ code (lines, incl. headers):

| Part | Lines |
|---|--:|
| the Modular externals above, without cuemanager | 14,537 |
| `jcom.cuemanager` | 2,990 |
| Modular `library/` (Jamoma.h, RampLib, FunctionLib, send/receive, ...) | 4,339 |
| Foundation, own code (`library/source`, `includes`) | 16,157 |
| third-party in Foundation: boost (regex, filesystem, unordered_map), libxml2, libiconv | (libraries) |
| DSP library / AudioGraph library / Graph library | 8,072 / 2,705 / 1,611 |
| extensions likely needed: DataspaceLib / FunctionLib / EffectsLib / FilterLib | 5,302 / 4,895 / 2,119 / 9,602 |
| the six `≈` externals and `jcom.limiter~` | 866 |

`jcom.ui` (2,194 lines) talks to its hub only by messages and callbacks (`/preset/store`, `/view/panel`,
`subscribe`, `setcallback`, ...), and uses Max's jgraphics; from the framework only `TTLogMessage` and `TTLimit`.
`jcom.meter~` (568 lines) uses only `TTClip`, `TTLimit`, `TTGainMidiPowerInv`. The attributes the suite uses
(`range/clipmode`, `range/bounds`, `ramp/drive`, `repetitions/allow`, `priority`, `mix/weight`,
`decimalArray`, `integerArray`; `jcom.ui` `has_mute/has_panel/has_gain/has_meters/has_mix/has_bypass/prefix`;
`jcom.meter~` `orientation`) are all in the 0.5.7 source.

## cueManager: can `j.cue` replace it completely? No.

How the demos use it: `jmod.cueManager` as a bpatcher named `CueManager` in the subpatcher `p FX`; after
`jcom.initialized /CueManager` it gets `/load fx_routing_cuelist.txt, /select 1`. The file
`misc/fx_routing_cuelist.txt` (13,984 lines) holds **19 KEYCUEs** (`KEYCUE "random_fx"` ...), each a full state
of all 16 modules (suite's and Jamoma's: `/control`, `/engine~`, `/filter~`, `/multidelay~`, ...), with a
`/CONFIG` line (module order/priority), `/AUTOFOLLOW 0`, and `view/*` lines.
The module offers (0.5.7): `cue`, `next`, `previous`, `select`, `trigger`, `create/cue`, `create/keycue`,
`update/cue`, `update/keycue`, `copy`, `move`, `rename`, `remove`, `comment`, `load`, `write`, `writeagain`,
`new`, `open`, `edit`, `autofollow/enable|active|time`, `ramp/enable|time`, `debug`, `update`; returns
`cuelist`, `cuelist/size`, `cues`, `current/id|name|comment`, `operation`; and its own GUI.

JamomaMax3's `j.cue` (its `docs/inventory/j.cue.md`, `docs/later.md`) differs:
- it reads `CUE <name>` text files (and XML); **no KEYCUE/CUE distinction** (full state vs. changes), no `/CONFIG`
  module order, no `/AUTOFOLLOW` / follow times ("stopping a cue is only possible by starting another");
- the **`cue_manager` model with its GUI is not imported** (needs `j.namespace_selector`, `j.datetime`);
- cues store `j.*` addresses: after a conversion the demo's modules have other names (0.6 renamed e.g.
  `filter~/filtertype` → `type`), and the 0.5 `view/*` addresses do not exist;
- what a cue recalls depends on the shared selection of `j.namespace`, not on the module list of `/CONFIG`.

So the demo could be rebuilt around `j.cue` (convert the cue file: KEYCUE → CUE, rename addresses, drop
`/CONFIG`/`view`), but that is a rewrite, not a complete replacement: the old cueManager GUI and its
functions would be missing.

## The routes

**A. Convert the suite to JamomaMax3 (`j.*`)**, as first planned. Against the requirements: the old GUI
objects are replaced by `j.ui` (redrawn; no preset slider, other colours and menus) and there is no
`jcom.meter~`; the demo's Jamoma modules would be JamomaMax3's 0.6 models (other parameter names) or
converted 0.5.7 patchers; the `sur.*` modules need multichannel objects JamomaMax3 lacks; cueManager is not
replaceable completely (above). Meeting requirements 1 and 2 would mean porting `jcom.ui`, `jcom.meter~`,
`jcom.textslider`, `jcom.cuemanager` anyway and connecting them to JamomaMax3's namespace instead of a hub:
two frameworks mixed.

**B. Port Jamoma 0.5.7 itself to 64-bit Max 9 (Windows x64, macOS arm64 + x86_64)**: the externals listed
above, built against the 0.5.7 Core and Modular library. The suite's patchers, the demos, their Jamoma modules
and the cue file stay **unchanged** (only `freeverb~` and `randdist` added). Work and risks:
- about 30,000 lines of own code to bring to the current Max SDK and 64 bit, plus boost/libxml2/libiconv
  (today: vcpkg or the systems' own);
- 32-bit assumptions: `long` is 32 bit on 64-bit Windows (atoms are `t_atom_long`), pointers in `long`;
- old API: Carbon includes, Max 4.5/5 calls; on Apple Silicon calls through `object_method` must match the
  method's real signature (104 such calls in Modular);
- build system: Xcode projects / Visual Studio 2008 / Ruby scripts → CMake + GitHub Actions, as for randdist;
- the multichannel `≈` objects need AudioGraph; instead, their few uses in the `sur.*` modules could be
  replaced by Max's own `mc.*` objects (changes Jamoma's modules, not the suite's patchers).

**C. Hybrid** (old GUI objects on JamomaMax3): not recommended; see the end of route A.

## Recommendation under the requirements

Route **B**, in stages, each tested in Max by the user before the next:
1. Framework core + the data objects (`hub`, `parameter`/`message`, `return`, `oscroute`, `in`, `init`,
   `send`/`receive`, `remote`) on Windows and macOS; test: a suite module loads and reacts.
2. GUI: `jcom.ui`, `jcom.meter~`, `jcom.textslider`; audio: `in~`, `out~`; test: the suite's modules look
   and work as in 2014.
3. Demo: `jcom.cuemanager`, `route`, `pass`, `stats`, `jcom.limiter~`, the `sur.*` modules (`≈` objects or
   `mc.*`), `freeverb~`; test: both demo patchers with the cue list.

JamomaMax3 is not needed for this route (it stays the user's own project); the `jcom.*` → `j.*` conversion
script would not be written.

## Tools

- `scripts/jcom_inventory.py` → `notes/jcom-inventory.md`: all `jcom.*` boxes of the suite with attributes.
- `scripts/jamoma_closure.py`: what the suite needs from a 0.5.7 tree (patchers followed, classes, sources).
- `scripts/legacy-inventory/patch_tools.py` in the TapTools-Max repo: `objects`, `wiring FILE --name NAME`.
