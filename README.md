<p align="center">
  <img src="assets/bedrockLogo.png" width="260"
       alt="BEDROCK: Biologically Effective Dose Research &amp; Open Computation Kit">
</p>

<h1 align="center">BEDROCK</h1>

<p align="center">
  <b>B</b>iologically <b>E</b>ffective <b>D</b>ose
  <b>R</b>esearch &amp; <b>O</b>pen <b>C</b>omputation <b>K</b>it
</p>

<p align="center">
  Step-by-step use, with pictures of the window: <a href="docs/howToUse.md">docs/howToUse.md</a>
  (Türkçe: <a href="docs/howToUse_tr.md">docs/howToUse_tr.md</a>)
</p>

> [!WARNING]
> **BEDROCK is not a medical device and is not for clinical use.** It has no
> regulatory clearance from any authority, and must not be used to diagnose or
> treat, or to make any decision about the care of an individual patient. It is
> a research instrument. Hospital staff are welcome to use it for scientific
> work, separately from clinical service.
> **Read [`DISCLAIMER.md`](DISCLAIMER.md) before using it.**

Three calculators for the biologically effective dose (BED) of radiosurgery
treatments, where the delivery is slow enough that sublethal damage repair
during and between exposures cannot be ignored. Each implements a published
equation, each runs on its own, and all three share one vocabulary, one set of
constants and one way of reading spreadsheets. They run on Windows, macOS and
Linux, from a window or from the command line, and give the same results on all
three.

> **Status: version 1.0.0, the first public release.** The equations are
> implemented and checked against their source papers and against the results
> they are meant to reproduce (see [Verification](#verification)). Archived on
> Zenodo: [doi:10.5281/zenodo.25533112](https://doi.org/10.5281/zenodo.25533112).

## The three modules

| Module | Use it when | Equation | Source |
|---|---|---|---|
| `bedrockSingleShot.py` | One continuous exposure, no interruption | (27) | Millar & Canney 1993 |
| `bedrockVoxel.py` | A sequence of shots at one voxel, doses and durations free to differ | (21) | Millar & Canney 1993 |
| `bedrockApproximatedBed.py` | A whole plan, approximating its *n* iso-centres as identical | A9 | Jones & Hopewell 2019 |

`bedrockVoxel.py` is the detailed one: it takes each shot's own dose, beam-on
time and the gaps between them. `bedrockApproximatedBed.py` needs only the
plan-level totals, and buys that convenience by assuming every iso-centre
carries the same dose for the same duration. Even then it approximates
equation (21): it counts the interaction between shots as if the dose were
spread over the whole overall time, and so comes out above `bedrockVoxel.py` for
the same identical shots, by more as the gaps grow. Over the fifteen plans of
`examples/approximatedExample.xlsx`, each split into identical shots, it is
0.7 to 3.4 % above (median 1.5 %) with gaps of 3.5 s, as on Perfexion and Icon,
4.7 to 8.1 % (median 5.8 %) with gaps of 6 min, as on a Series B, and 7.7 to
13.3 % (median 9.3 %) with gaps of 20 min. Over 23 real plans, Jones &
Hopewell (2019) found it about 3 % above the minimum and 4 % below the average
of the voxel BEDs on the 13 Gy isodose computed by Millar et al. (2015).

Given the plan's shots as well, `bedrockApproximatedBed.py` also computes A9
with an effective number of iso-centres and an effective time for each, from
nothing but what the plan states: each shot's dose contribution to the
reference point, d<sub>i</sub>, and its beam-on time, t<sub>i</sub>. The shots
weigh in by the square of their dose, as they do in the quadratic term:
n<sub>eff</sub> = (Σd<sub>i</sub>)² / Σd<sub>i</sub>², and each repair
component takes the time τ for which φ(μτ) = Σ w<sub>i</sub> φ(μt<sub>i</sub>),
with w<sub>i</sub> = d<sub>i</sub>² / Σd<sub>j</sub>². For identical shots these
are n and the beam-on time over n, which is A9 itself. This is a newly
developed method of BEDROCK, still under development and not yet published; it
is not part of Jones & Hopewell (2019), and the plain A9 stays beside it in the
output.

## Citing

If BEDROCK contributed to your work, please cite, for the module you actually
used rather than for the kit as a whole: the paper in which its method was used,
the paper the equation comes from, and the software; and, when the run used the default
constants, the paper they come from. Each module prints this list, numbered,
when it finishes, so it is in front of you at the moment you produce a result.

### The study in which the method was used

**`bedrockSingleShot.py`**
Sozer A, Cahill J, Waterworth A, Bhattacharyya D. Beyond the physical dose:
implications of biologically effective dose variations in the stereotactic
radiosurgical treatment of trigeminal neuralgia. *J Neurosurg.*
2026;144:1134–1144. [doi:10.3171/2025.8.JNS251168](https://doi.org/10.3171/2025.8.JNS251168)

**`bedrockVoxel.py`**
Sozer A, Sahin MC, Sozer B, Sozer E, Bayik P, Tokgoz N, Emmez H, Kaymaz M,
Yaman ME. Radioneuromodulation of nucleus accumbens for addiction: the first
animal study. *World Neurosurg.* 2024;191:e779–e791.
[doi:10.1016/j.wneu.2024.09.043](https://doi.org/10.1016/j.wneu.2024.09.043)

**`bedrockApproximatedBed.py`**
Sozer A, Balaban Z, Kavakli H, Kuzucu P, Dagli O, Borcek AO, Emmez H, Kurt G,
Karaaslan B. Biologically effective dose and source age: assessing the complete
service cycle of a Gamma Knife device in vestibular schwannoma treatment.
*Neurosurg Rev.* 2026;49:730. [doi:10.1007/s10143-026-04663-6](https://doi.org/10.1007/s10143-026-04663-6)

### The method

| Module | Equation | Cite |
|---|---|---|
| `bedrockSingleShot.py` | (27) | Millar & Canney 1993 |
| `bedrockVoxel.py` | (21) | Millar & Canney 1993 |
| `bedrockApproximatedBed.py` | A9 | Jones & Hopewell 2019 |

- Millar WT, Canney PA. Derivation and application of equations describing the
  effects of fractionated protracted irradiation, based on multiple and
  incomplete repair processes. Part I. Derivation of equations.
  *Int J Radiat Biol.* 1993;64(3):275–91.
  [doi:10.1080/09553009314551431](https://doi.org/10.1080/09553009314551431)
- Jones B, Hopewell JW. Modelling the influence of treatment time on the
  biological effectiveness of single radiosurgery treatments: derivation of
  "protective" dose modification factors. *Br J Radiol.* 2019;92(1093):20180111.
  [doi:10.1259/bjr.20180111](https://doi.org/10.1259/bjr.20180111)

### The constants

Cite this when your results were obtained with the default constants
(α/β = 2.47, c = 0.98, repair half-lives 0.19 h and 2.16 h), which are its
Table 2; with constants of your own, cite their source instead.

Pop LA, Millar WT, van der Plas M, van der Kogel AJ. Radiation tolerance of rat
spinal cord to pulsed dose rate (PDR-) brachytherapy: the impact of differences
in temporal dose distribution. *Radiother Oncol.* 2000;55(3):301–15.
[doi:10.1016/S0167-8140(00)00205-X](https://doi.org/10.1016/S0167-8140(00)00205-X)

### The software

Sozer A. BEDROCK: Biologically Effective Dose Research & Open Computation Kit,
version 1.0.0 (software, AGPL-3.0-or-later). Zenodo; 2026.
[doi:10.5281/zenodo.25533112](https://doi.org/10.5281/zenodo.25533112). The machine-readable form is in
[`CITATION.cff`](CITATION.cff), which GitHub turns into a *Cite this repository*
button.

## Installation

Python 3.11 or newer. The simplest set-up is a virtual environment inside the
BEDROCK folder, named `.venv`, because the starters then find it by themselves
(see [Running](#running)). In a terminal, in the BEDROCK folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, in a Command Prompt: `py -m venv .venv`, then
`.venv\Scripts\activate`, then `pip install -r requirements.txt`.

Without a terminal: run `venvCreator.bat` (Windows, double-click),
`venvCreator.command` (macOS, double-click) or `sh venvCreator.sh` (Linux). It
makes one virtual environment, `.venv`, in the folder that holds the BEDROCK
folder, installs the packages (internet needed), and the starters find it
there. With BEDMAP beside BEDROCK in that folder, it installs the packages of
both, run from either. It checks for Python 3.11 or newer with tkinter, and
says what to install when either is missing. The BEDROCK folder may keep the name
`BEDROCK-main` that GitHub's download gives it.

Or, without a virtual environment, `pip install -r requirements.txt` into the
Python you use.

That is pandas, numpy and openpyxl for reading and writing spreadsheets, xlrd
for the older `.xls` format, plus PyYAML for the shared config file. The
calculators read that file whenever it is present, so they need PyYAML; without
it, pass `--config ''` to run on the built-in constants.

## Running

**With a window.** Pick a calculator, pick your file, press Run. The launcher
does no arithmetic of its own: it runs the same module a terminal would, with
the same arguments, and shows you its output as it arrives, so a result
obtained through the window and one obtained from the command line come from
exactly the same code. How you open it depends on your system, and on where
the packages above were installed.

The starters (`BEDROCK.bat`, `BEDROCK.command`, `BEDROCK.sh`) open the window
with the first Python of these they find:

1. the Python of a virtual environment that is active in the terminal they were
   started from;
2. the one saved in About, *Python for the starters*;
3. one in a virtual environment named `.venv` or `venv`, inside the BEDROCK
   folder or in the folder that contains it:

   ```
   Programs/
   ├── .venv/        ← found
   └── BEDROCK/
       └── .venv/    ← found
   ```

4. the Python on the PATH.

On macOS and Linux, a `PYTHON` environment variable naming a Python comes before
all four.

Step by step for Windows, macOS and Linux, including a virtual environment kept
elsewhere and the first start on Linux: [`docs/howToUse.md`](docs/howToUse.md),
section 1.

On Linux the first start asks whether to list BEDROCK among your
applications, so that it opens from there and from the dock. The entry is the
file `~/.local/share/applications/bedrock.desktop`, written by the launcher at
every start while the setting *Linux: list BEDROCK among the applications* (in
About) is on; turn the setting off to remove it, or on to add it later.

**From a terminal.**

```bash
python core/bedrockSingleShot.py --input cases.xlsx
python core/bedrockVoxel.py --input ./voxelFolder --output results.xlsx
python core/bedrockApproximatedBed.py --input plans.xlsx
python core/bedrockApproximatedBed.py --input plans.xlsx --shots ./shotLists
```

Each module prints the constants in force, the columns it detected and where it
wrote the results. `--help` lists every option.

Given `--input`, a module can be run from any folder, and no file has to sit in
a particular place relative to another. Without it, a module looks in the folder
it is run from, for `input.xlsx` (the voxel module: a folder named `input`).

## Constants

All three read one file, `core/bedrockConfig.yaml`. A constant changed there is
changed for the whole kit and stays changed. Three sources are layered:

```
built-in defaults   <   bedrockConfig.yaml   <   command line
```

so a one-off run can still depart from the shared value:

```bash
python core/bedrockVoxel.py --input ./input --alphaBetaRatio 3.0
```

Defaults: α/β = 2.47, c = 0.98, fast repair half-life 0.19 h, slow repair
half-life 2.16 h. They are the biphasic fit of Pop et al. (2000, Table 2) to rat
spinal cord. A run on these four values cites that paper as their source, and
prints it with the other references; a run on constants of your own does not,
and those are cited from wherever you took them.

The default gap between shots, used by `bedrockVoxel.py` where a file gives
none and by `bedrockApproximatedBed.py` to rebuild a missing overall time, is
3.5 s. On the Perfexion the couch repositioning (< 3 s) and the collimator setup
(< 3 s) take place at the same time (Petti), and the time between iso-centres
on Perfexion and Icon is 0.04 to 0.1 min, 2.4 to 6 s (Tuleasca et al. 2022). A
gap written in the input always takes precedence.

α/β is not just a knob: it sets the **unit of the answer**. A BED is not in Gy
but in Gy<sub>α/β</sub>, and the two are not interchangeable. So the ratio in
force is printed on every run and carried in the result's column name:
`BED_Gy2p47`, becoming `BED_Gy3` if you pass `--alphaBetaRatio 3`. The `p` stands
for the decimal point, so that every column name BEDROCK writes is a valid SPSS
variable name as it stands.

Beside every BED, each module writes the **single-fraction equivalent dose**
(SFED): the physical dose that, given at once, would have that BED,
SFED = (α/β)/2 · (√(1 + 4 BED/(α/β)) − 1). It is the linear-quadratic form of
the SFED of Park et al. (2008), who replace the linear-quadratic model with a
universal survival curve above a transition dose; BEDROCK does not. Jones &
Hopewell (2019) call the same quantity the equivalent instantaneous dose. An
SFED is in Gy, but it belongs to the α/β it was obtained at, which its column
name carries after `ab`: `SFED_Gy_ab2p47`.

Two BED values are comparable only when they were obtained with the same
constants: the same α/β, which the unit shows, and the same c and repair
half-lives, which it does not. A value in Gy<sub>2.47</sub> obtained with
c = 0.95 is not comparable with one obtained with c = 0.98. Every run prints
all four, and they belong beside the result wherever it is reported.

A name in the config that no module recognises is reported and ignored, so a
misspelling cannot quietly leave a constant at its default.

## Input

`.xlsx` (and `.xlsm`), `.xls`, `.csv`, `.tsv` and `.txt` all work, and are read the same way. For
delimited text the separator is detected rather than assumed, so the `;` that spreadsheet
software exports in many locales works, and `12,34` is read as a decimal comma.
A CSV saved in the computer's own code page, as spreadsheet software on Windows
does, reads as well as one saved in UTF-8. Of a workbook with several sheets,
the first is read. Results are written as a spreadsheet, whose second sheet,
*About*, notes that they are for research use only, or as CSV or tab-separated
text when the output name ends in `.csv` or `.tsv`, with a point as the decimal
separator.

**Columns are found by name, not by position.** Column order does not matter,
title rows above the table do not matter, and a leading index column does not
matter: each module scans the first rows for the one that looks like a header.
`Beam On Time`, `beam_on_time` and `BeamOnTime` are the same name.

A header may carry its own unit and override the default:
`beamOnTime_sec`, `interval_min`, `timeFraction_h`.

**The layout that always works.** The modules recognise many names, but these
are the ones to use when you prepare a file:

| Module | One row per | Columns |
|---|---|---|
| `bedrockSingleShot.py` | case | `CaseID`, `BeamOnTime` (min), `Dose` (Gy); more doses as `Dose_2`, `Dose_3`, … |
| `bedrockVoxel.py` | shot, in delivery order; one file per voxel | `doseFraction` (Gy), `timeFraction` (min), `interval` (s) |
| `bedrockApproximatedBed.py` | plan | `PlanID`, `GKPDose` (Gy), `BeamonTime` (min), `NumberofShots`, and `TotalTime` (min) if known |
| `bedrockApproximatedBed.py`, shot lists (optional) | shot; one file per plan, named by its `PlanID` | `doseContribution` (Gy, to the reference point), `timeFraction` (min) |

In a voxel file, a gap written on one shot carries down to the shots below it
until another is written: a gap that is the same throughout need only be given
on the first shot. Shots above the first written gap, and every shot of a file
with no gap at all, take the default gap (3.5 s, changed in
`core/bedrockConfig.yaml` or in the window).

Keep anything else out of the way of the detection: no header beginning with
`BED` (that word marks a result), no other header beginning with `dose` in a
single-shot file (each is evaluated as a dose), and no total or summary rows in
a voxel file. A voxel file with a column of a whole plan, such as the number of
iso-centres or the overall time, is still computed shot by shot, with a warning
that it may be a plan file in the wrong folder. The modules catch the common
slips and say so, but a file laid out as above leaves nothing to chance.

A row that cannot be computed is said, not left blank in silence: a voxel
shot with a dose but no beam-on time, a dose that is not a number, a beam-on
time with no dose, a total row, or a negative value stops that file with the row
named, and a row of the other two modules is left blank with a warning. A
constant the equations are not defined for, such as a half-life of zero, is
refused by name.

Before calculating anything, each module prints what it matched:

```
Detected variables : recordId <- 'PlanID', totalDose <- 'GKPDose', beamOnTime <- 'BeamonTime', totalTime <- 'TotalTime', shotCount <- 'NumberofShots'
```

so a mis-detection is visible rather than silent. The names each module accepts
are listed in its `COLUMN_ALIASES` table; add to it rather than renaming
columns in your data.

Full vocabulary, units and detection rules: [`core/TERMINOLOGY.md`](core/TERMINOLOGY.md).

## Verification

Against sources independent of this code:

| Module | Checked against | Agreement |
|---|---|---|
| `bedrockSingleShot.py` | Six BED values published by Tuleasca et al. (2020) | 0.052 % |
| `bedrockSingleShot.py` | BED values of Sozer et al. (2026, *Beyond the physical dose*), confirmed independently by Prof. J. W. Hopewell with the original calculator of Dr. William T. Millar (see the Acknowledgements of that paper) | confirmed |
| `bedrockVoxel.py` | Equation (28) of Millar & Canney (1993), the two-shot case written out by the authors | 16 significant figures |
| `bedrockVoxel.py` | The double integral over the dose-rate that equation (21) solves, computed numerically for five unequal shots, one of half a second | 10⁻⁷ |
| `bedrockVoxel.py` | BED published by Hopewell et al. (2013), Table 4: three voxels of a three-iso-centre plan | depends on the unstated order of delivery; every order tabulated below |
| `bedrockApproximatedBed.py` | A9 BED of ten Gamma Knife plans published by Cotrutz et al. (2024), Table 2 | 0.065 % for nine; the tenth explained below |
| `bedrockApproximatedBed.py` | Five A9 values of the two worked examples of Jones & Hopewell (2019), Supplementary Material 1 | 0.6 to 1.1 % below them; tabulated below |

Against the calculators of our own studies:

| Module | Checked against | Agreement |
|---|---|---|
| `bedrockSingleShot.py` | Reference output of the calculator used for Sozer et al. (2026, *Beyond the physical dose*) | exact |
| `bedrockVoxel.py` | Reference output of the calculator used for Sozer et al. (2024), 36 voxels (18 animals, both sides) | −0.08 to +0.11 % |
| `bedrockApproximatedBed.py` | Reference output of the calculator used for Sozer et al. (2026, *Biologically effective dose and source age*), 371 plans | 3×10⁻¹² Gy<sub>2.47</sub> |

Tuleasca et al. (2020) computed BED with the same equation and constants. Its
text gives six values with their dose and time together: 2665.5 Gy<sub>2.47</sub>
for 90 Gy in 26.95 min, 1539.4 for 75 Gy in 61.87 min, and 90.4, 85.0, 74.1 and
62.7 for 15 Gy in 20, 30, 60 and 120 min. `bedrockSingleShot.py` gives all six to
within 0.052 % (the largest difference is 0.8 Gy<sub>2.47</sub>, on 1539.4); they
are in [`examples/tuleasca2020.xlsx`](examples/tuleasca2020.xlsx).

Hopewell et al. (2013) computed their values with the authors' own
implementation of equation (21).

Its Table 4 gives, for three voxels on the 14 Gy isodose of a plan of three
iso-centres, the dose each iso-centre delivered and the resulting BED (85.3,
80.8 and 77.6 Gy<sub>2.47</sub>); Figure 1 gives the beam-on times (5.2, 2.9
and 5.2 min), and the text a 6 min gap between iso-centres and the same four
constants as BEDROCK's defaults. The paper does not state the order of
delivery, so every order is given below: BEDROCK's BED in Gy<sub>2.47</sub>,
then its difference from the published value in Gy and in per cent. An order
and its reverse give the same BED.

| Order of the iso-centres | Voxel 1 (85.3) | Voxel 2 (80.8) | Voxel 3 (77.6) |
|---|---|---|---|
| 1-2-3, 3-2-1 | 83.52 (−1.78, −2.09 %) | 77.16 (−3.64, −4.50 %) | 75.21 (−2.39, −3.07 %) |
| 1-3-2, 2-3-1 | 85.15 (−0.15, −0.18 %) | 80.80 (0.00, 0.00 %) | 77.09 (−0.51, −0.66 %) |
| 2-1-3, 3-1-2 | 85.40 (+0.10, +0.11 %) | 81.06 (+0.26, +0.32 %) | 77.59 (−0.01, −0.01 %) |

Iso-centres 1 and 3 both used the 14 mm collimator, and a Series B Gamma
Knife's collimator helmets were changed by hand, which would favour the last
two rows. Rounding alone accounts for the last row: Table 4's doses to 0.01 Gy
and Figure 1's times to 0.1 min move its three values by up to ±0.2 Gy, which
covers all three published values to within 0.01 Gy. The middle row stays
0.3 Gy short at voxel 3 unless the 6 min gap is itself approximate. The inputs are in
[`examples/hopewell2013/`](examples/hopewell2013/), in the order Table 4 lists
the iso-centres (1, 3, 2).

Cotrutz et al. (2024) computed A9 with their own spreadsheet for ten
schwannoma plans, as a comparison for their voxel-by-voxel model.

Their Table 2 gives, for each plan, the number of iso-centres, the treatment
time, the dose covering 98 % of the target, and the A9 BED at that dose; the
text gives 0.05 min between shots. They weigh the fast and slow components
equally, which is `--partitionCoefficient 1` here, with the other three
constants at BEDROCK's defaults. Read with the listed time as the beam-on time
and the gaps added to it, nine of the ten agree to within 0.065 %
(0.01 to 0.03 Gy<sub>2.47</sub>, BEDROCK slightly below). Plan 5 (2 iso-centres, 24.77 min, 12.05 Gy,
published 57.28) gives 61.53, 7.4 % above, and no number of iso-centres brings
it to the published value; its time would have to be about 41.8 min. The
values are in [`examples/cotrutz2024.xlsx`](examples/cotrutz2024.xlsx).

Jones & Hopewell (2019) work two examples through equation A9 in their
Supplementary Material 1:

| Case | Dose (Gy) | Beam-on (min) | Overall (min) | Iso-centres | Published | BEDROCK | Difference |
|---|---|---|---|---|---|---|---|
| Example 1, proposed plan | 13 | 13.4 | 25.4 | 3 | 71.38 | 70.97 | −0.41 (−0.58 %) |
| Example 1, reference over 1 h | 13 | 48 | 60 | 3 | 62.7 | 62.11 | −0.59 (−0.93 %) |
| Example 1, first correction | 12.09 | 12.48 | 24.48 | 3 | 63.02 | 62.50 | −0.52 (−0.82 %) |
| Example 1, second correction | 12.06 | 12.45 | 24.45 | 3 | 62.68 | 62.23 | −0.45 (−0.72 %) |
| Example 2 | 20 | 51 | 75 | 5 | 129.44 | 128.00 | −1.44 (−1.11 %) |

BED in Gy<sub>2.47</sub>. The examples give the beam-off time between
iso-centres (6 min); where they give only the overall time, the beam-on time is
the overall time less those gaps, and the corrections are given per iso-centre
(4.03 Gy in 4.16 min, then 4.02 Gy in 4.15 min). BEDROCK's A9 is the equation
as printed in their appendix, with the four default constants, and comes out
0.6 to 1.1 % below every one of the five. The cause of the difference cannot
be determined from the paper. Cotrutz et al. (2024), above, computing the same
equation with their own implementation, agree with BEDROCK to within 0.065 %. The values are in
[`examples/jonesHopewell2019.xlsx`](examples/jonesHopewell2019.xlsx). The same
paper gives 81.42 Gy<sub>2.47</sub> for 13 Gy delivered instantaneously, which
A9 reproduces in that limit, and with one iso-centre A9 is equation (27) of
`bedrockSingleShot.py` exactly.

The papers named in this section are listed under [References](#references).

Most of that can be re-run here, on any machine, with no data of ours:

```bash
python tests/verifyBedrock.py
```

Those checks cover the first table, except the values of Sozer et al. (2026,
*Beyond the physical dose*),
and the limits the papers state; they also confirm that the answer does not
change when the input is dressed differently, and pin the example values so a
later change cannot move a number unnoticed. The comparisons with the calculators
of our own studies, in the second table, need the treatment data of those
studies, which is not in this repository, so they cannot be re-run here.

## Software

BEDROCK is written in Python and uses these packages. The versions are the ones
the checks (`tests/verifyBedrock.py`) last passed with on Windows; they also
pass on macOS and Linux. `requirements.txt` gives the oldest versions allowed.

| Package | Used for | Tested with | Its own suggested citation |
|---|---|---|---|
| Python | everything; 3.11 or newer | 3.14.6 | |
| NumPy | the arithmetic | 2.4.6 | Harris CR, Millman KJ, van der Walt SJ, et al. Array programming with NumPy. *Nature.* 2020;585:357–362. [doi:10.1038/s41586-020-2649-2](https://doi.org/10.1038/s41586-020-2649-2) |
| pandas | reading and writing the tables | 2.3.3 | McKinney W. Data structures for statistical computing in Python. *Proc 9th Python in Science Conf.* 2010:56–61. [doi:10.25080/Majora-92bf1922-00a](https://doi.org/10.25080/Majora-92bf1922-00a) |
| openpyxl | `.xlsx` files, through pandas | 3.1.5 | |
| xlrd | old `.xls` files only, through pandas | not exercised by the checks | |
| PyYAML | reading `core/bedrockConfig.yaml`; optional | 6.0.3 | |
| Tk (tkinter) | the window; comes with Python | 8.6.15 | |

The checks also pass with Python 3.13, pandas 3.0.5 and NumPy 2.5.3 on Linux.

## Disclaimer

BEDROCK is **not a medical device** and is **not for clinical use**. It has no
regulatory clearance, and must not be used to diagnose or treat, or to support
any decision about the care of an individual patient. Responsibility for any use
of it, and for anything done on the basis of its output, rests entirely with the
user.

The full terms are in [`DISCLAIMER.md`](DISCLAIMER.md). Please read them.

## Acknowledgements

We thank **Prof. J. W. Hopewell**, who independently confirmed the BED values of
Sozer et al. (2026), *Beyond the physical dose*, for that study, using the
original calculator developed by **Dr. William T. Millar**, whose equations
these calculators rest on.

Generative AI assisted in preparing, editing and publishing this code. The whole
of the code structure and its outputs were reviewed and checked by hand.

The methods were first used, in earlier prototypes, in the studies cited above.
This code was written anew in 2026, and its results were checked against the
reference output of the calculators used for those studies (see
[Verification](#verification)). The treatment data of those studies is not in
this repository, to preserve patient confidentiality; the test data in
[`examples/`](examples/) was generated by a generative AI model, apart from [`examples/hopewell2013/`](examples/hopewell2013/),
[`examples/tuleasca2020.xlsx`](examples/tuleasca2020.xlsx),
[`examples/jonesHopewell2019.xlsx`](examples/jonesHopewell2019.xlsx) and
[`examples/cotrutz2024.xlsx`](examples/cotrutz2024.xlsx), which are taken from
the papers named in [Verification](#verification).

## Authorship and ownership

BEDROCK is the personal work of its author, Alperen Sözer. It was developed
outside the author's official duties and without the use of any employer's
resources. The copyright belongs to the author. wolfsWord™_labs, under which it
is published, is the author's own mark.

Leksell Gamma Knife, Perfexion and Icon are trademarks of Elekta; BEDROCK is not
affiliated with or endorsed by Elekta.

## Licence

© 2026 Alperen Sözer.

BEDROCK is released under the **GNU Affero General Public License v3.0 or
later**; see [`LICENSE`](LICENSE). You may use, study, modify and redistribute it
freely; if you distribute a derivative work, it must carry the same licence and
its source. The same holds when a modified version, or a program BEDROCK is built
into, is offered to others as a network service: its users must be able to get
its source.

That means BEDROCK cannot be shipped inside a closed-source product, and neither
a modified version nor a program BEDROCK is built into can be offered as a
closed-source service. If that is what you need, a separate commercial licence
is available; see [`COMMERCIAL.md`](COMMERCIAL.md). Contributions: [`CONTRIBUTING.md`](CONTRIBUTING.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/wolfswordLockupDark.png">
    <img src="assets/wolfswordLockup.png" width="352" alt="wolfsWord™_labs: every word measured">
  </picture>
</p>

## References

Every source the code and this page rest on, by what it is used for. The
*Citing* section above says which of them to cite for a result.

**The equations**

- Millar WT, Canney PA. Derivation and application of equations describing the
  effects of fractionated protracted irradiation, based on multiple and
  incomplete repair processes. Part I. Derivation of equations.
  *Int J Radiat Biol.* 1993;64(3):275–91.
  [doi:10.1080/09553009314551431](https://doi.org/10.1080/09553009314551431)
  (equations 21, 27 and 28)
- Jones B, Hopewell JW. Modelling the influence of treatment time on the
  biological effectiveness of single radiosurgery treatments: derivation of
  "protective" dose modification factors. *Br J Radiol.* 2019;92(1093):20180111.
  [doi:10.1259/bjr.20180111](https://doi.org/10.1259/bjr.20180111)
  (equation A9, its appendix, and the worked examples of its Supplementary
  Material 1)
- Park C, Papiez L, Zhang S, Story M, Timmerman RD. Universal survival curve and
  single fraction equivalent dose: useful tools in understanding potency of
  ablative radiotherapy. *Int J Radiat Oncol Biol Phys.* 2008;70(3):847–52.
  [doi:10.1016/j.ijrobp.2007.10.059](https://doi.org/10.1016/j.ijrobp.2007.10.059)
  (the single-fraction equivalent dose)

**The constants**

- Pop LA, Millar WT, van der Plas M, van der Kogel AJ. Radiation tolerance of rat
  spinal cord to pulsed dose rate (PDR-) brachytherapy: the impact of
  differences in temporal dose distribution. *Radiother Oncol.*
  2000;55(3):301–15.
  [doi:10.1016/S0167-8140(00)00205-X](https://doi.org/10.1016/S0167-8140(00)00205-X)
  (Table 2: α/β, c and the two repair half-lives)
- The partition 1/(1+c) and c/(1+c) (with c = 0.98, 0.505 fast and 0.495 slow) is
  stated by Hopewell et al. (2013) and by Jones & Hopewell (2019, appendix A),
  after Millar et al. (2015).
- Petti PL. Gamma Knife radiosurgery. AAPM Annual Meeting, continuing education
  lecture; slide "GK Perfexion: Selected Technical Specifications".
  <https://amos3.aapm.org/abstracts/pdf/68-19901-237350-85912.pdf>
  (the default gap between shots)
- Tuleasca C, Knisely J, Levivier M. Reply to the letter to the editor regarding
  "Biologically effective dose for vestibular schwannomas: the truth and nothing
  but the truth". *Neurosurg Rev.* 2022;45:2497–8.
  [doi:10.1007/s10143-022-01804-5](https://doi.org/10.1007/s10143-022-01804-5)
  (the default gap between shots)

**Published values the checks reproduce**

- Hopewell JW, Millar WT, Lindquist C, Nordström H, Lidberg P, Gårding J.
  Application of the concept of biologically effective dose (BED) to patients
  with Vestibular Schwannomas treated by radiosurgery. *J Radiosurg SBRT.*
  2013;2(4):257–271. PMID [29296371](https://pubmed.ncbi.nlm.nih.gov/29296371/),
  [PMC5658836](https://pmc.ncbi.nlm.nih.gov/articles/PMC5658836/)
- Tuleasca C, Paddick I, Hopewell JW, et al. Establishment of a therapeutic
  ratio for Gamma Knife radiosurgery of trigeminal neuralgia: the critical
  importance of biologically effective dose versus physical dose.
  *World Neurosurg.* 2020;134:e204–e213.
  [doi:10.1016/j.wneu.2019.10.021](https://doi.org/10.1016/j.wneu.2019.10.021)
- Cotrutz C, Levivier M, Tuleasca C. Comparison of two biologically effective
  dose calculation models applied to single fraction stereotactic radiosurgery.
  *Phys Med.* 2024;126:104820.
  [doi:10.1016/j.ejmp.2024.104820](https://doi.org/10.1016/j.ejmp.2024.104820)
- Jones & Hopewell (2019), above: its Supplementary Material 1.

**Background**

- Millar WT, Hopewell JW, Paddick I, Lindquist C, Nordström H, Lidberg P,
  Gårding J. The role of the concept of biologically effective dose (BED) in
  treatment planning in radiosurgery. *Phys Med.* 2015;31(6):627–33.
  [doi:10.1016/j.ejmp.2015.04.008](https://doi.org/10.1016/j.ejmp.2015.04.008)
  (the voxel BEDs Jones & Hopewell compare A9 with)

**The studies in which the methods were used** are under *Citing*: Sozer et al.
(2026, *Beyond the physical dose*), Sozer et al. (2024) and Sozer et al. (2026,
*Biologically effective dose and source age*).
