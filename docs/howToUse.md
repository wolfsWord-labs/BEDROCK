# How to use BEDROCK

> **BEDROCK is not a medical device and is not for clinical use.** It must not be used in any decision about the care
> of a patient. Read [`DISCLAIMER.md`](../DISCLAIMER.md) before using it.

This guide takes you from the download to a table of BED values, step by step, with the window as it looks on
Windows (macOS and Linux look the same apart from the window frame). What BEDROCK computes, and how it was checked,
is in the [README](../README.md).

The pictures use the example files that come with BEDROCK (`examples/`); every number in them is synthetic.
Türkçesi: [howToUse_tr.md](howToUse_tr.md).

1. [Install](#1-install)
2. [Which calculator](#2-which-calculator)
3. [Prepare the input](#3-prepare-the-input)
4. [The window](#4-the-window)
5. [Single-shot BED](#5-single-shot-bed)
6. [Voxel BED](#6-voxel-bed)
7. [Approximated BED](#7-approximated-bed)
8. [What to cite](#8-what-to-cite)
9. [About, and the Python BEDROCK opens with](#9-about-and-the-python-bedrock-opens-with)
10. [The command line](#10-the-command-line)
11. [When something goes wrong](#11-when-something-goes-wrong)

## 1. Install

### 1.1 Python

Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/) (BEDROCK is tested with 3.14).
Keep the installer's defaults: they include Tk, which the window needs.

- **Windows:** the python.org installer, or Python from the Microsoft Store.
- **macOS:** the python.org installer. Homebrew's Python works too, after `brew install python-tk`.
- **Linux:** the distribution's Python 3.11 or newer, with its Tk and venv packages; on Debian and Ubuntu:
  `sudo apt install python3-tk python3-venv`.

### 1.2 BEDROCK, alone or beside BEDMAP

Download BEDROCK (on GitHub: *Code*, *Download ZIP*, then unpack; or `git clone`) and put its folder in a folder of
your choice. BEDROCK works on its own. If you also use [BEDMAP](https://github.com/wolfsWord-labs/BEDMAP), which computes
BED maps from Gamma Knife plans and checks every run against BEDROCK, put the two folders side by side:

```
Programs/
  BEDROCK-main/
  BEDMAP-main/        (only if you use BEDMAP)
```

The folder names may stay as GitHub gives them (`BEDROCK-main`, `BEDMAP-main`) or be shortened to `BEDROCK` and
`BEDMAP`.

### 1.3 The packages: venvCreator

BEDROCK needs a few Python packages (pandas, numpy, openpyxl, xlrd and PyYAML). `venvCreator` installs them once, in
a virtual environment `Programs/.venv` beside the BEDROCK folder; with BEDMAP beside it, it installs the packages
of both:

- **Windows:** double-click `venvCreator.bat` in `BEDROCK-main`.
- **macOS:** double-click `venvCreator.command`. If macOS refuses to open a file from the internet, right-click it,
  choose *Open*, and confirm once.
- **Linux:** in a terminal, `sh venvCreator.sh` inside `BEDROCK-main`.

A window shows the progress; it takes a minute or two (longer with BEDMAP) and needs the internet. It ends with
`Done: ...\Programs\.venv`. Run it again whenever you want to update the packages.

> **Already have a virtual environment, or a Python you prefer?** Skip `venvCreator`. Install the packages there
> (`pip install -r requirements.txt` in the BEDROCK folder) and either start BEDROCK from that environment, or choose
> its Python once in the window (About, *Python for the starters*, [section 9](#9-about-and-the-python-bedrock-opens-with)).

### 1.4 Open BEDROCK

- **Windows:** double-click `BEDROCK.bat`.
- **macOS:** double-click `BEDROCK.command` (the first time, right-click, *Open*, as above). The Terminal window that
  opens with it can be minimised.
- **Linux:** the first time from a terminal, `sh BEDROCK.sh` in `BEDROCK-main`. BEDROCK asks whether to list itself
  among your applications; answer *Yes*, and from then on open it from the applications list or the dock. A file
  manager does not reliably run `BEDROCK.sh` on a double-click.

The starters find `Programs/.venv` by themselves, and also a `.venv` or `venv` inside the BEDROCK folder. The first
start takes a few seconds.

## 2. Which calculator

BEDROCK holds three calculators. Each is a separate program; the window runs whichever you choose.

| calculator | use it for | one row per | equation |
|---|---|---|---|
| **Single-shot BED** | one continuous exposure, with no interruption | case | Millar & Canney 1993, eq. 27 |
| **Voxel BED** | the shots that reach one point, each with its own dose, duration and gap | shot (one file per point) | Millar & Canney 1993, eq. 21 |
| **Approximated BED** | a whole plan, from its totals only, taking its n iso-centres as identical | plan | Jones & Hopewell 2019, eq. A9 |

The voxel calculator is the detailed one. The approximated one needs only the plan's prescription dose, beam-on time
and number of iso-centres; for the same identical shots it comes out a few per cent above the voxel calculator, more
as the gaps between shots grow (README, *The three modules*).

## 3. Prepare the input

`.xlsx` (and `.xlsm`), `.xls`, `.csv`, `.tsv` and `.txt` all work. Columns are found by their names, so their order and any title rows above the
table do not matter. Of a workbook with several sheets, the first is read.

### 3.1 The layout that always works

| calculator | one row per | columns |
|---|---|---|
| Single-shot | case | `CaseID`, `BeamOnTime` (min), `Dose` (Gy); more doses as `Dose_2`, `Dose_3`, ... |
| Voxel | shot, in the order of delivery; one file per point | `doseFraction` (Gy), `timeFraction` (min), `interval` (s) |
| Approximated | plan | `PlanID`, `GKPDose` (Gy), `BeamonTime` (min), `NumberofShots`, and `TotalTime` (min) if known |

Many other names are understood too (`PatientID`, `Beam On Time`, `gap`, ...; the full lists are the
`COLUMN_ALIASES` table at the top of each calculator, the units in [`core/TERMINOLOGY.md`](../core/TERMINOLOGY.md)),
but these always work. Three things to keep out of the way:

- **No header beginning with `BED` or `SFED`.** Those words mark a result. The single-shot and approximated
  calculators replace such columns with new ones; the voxel calculator refuses a file that has one, as an earlier
  output.
- **In a single-shot file, no other header beginning with `dose`, or named `d1`, `d2`, ...** Each such column is
  evaluated as a dose. A dose rate (`DoseRate`) or a unit column is recognised and left alone.
- **In a voxel file, no total or summary rows.** One row per shot, nothing else.

### 3.2 Units

Times are in minutes and the gap between shots in seconds, unless the header says otherwise: `BeamOnTime_sec`,
`interval_min`, `timeFraction_h`. Doses are in Gy.

### 3.3 Examples

A single-shot file, `examples/singleShotExample.xlsx` (here the dose column is called `Dose_prescribed`, which also
works):

| CaseID | BeamOnTime | Dose_prescribed | Notes |
|---|---|---|---|
| EXAMPLE-01 | 66.5 | 80 | synthetic |
| EXAMPLE-02 | 78.3 | 80 | synthetic |
| EXAMPLE-03 | 52.8 | 85 | synthetic |

A voxel file, `examples/voxelExample/EXAMPLE-B.xlsx`: three shots, 30 s apart; the gap is left empty on the last
shot, where it separates nothing:

| shot | doseFraction | timeFraction | Interval |
|---|---|---|---|
| 1 | 40 | 22.4 | 30 |
| 2 | 35 | 19.8 | 30 |
| 3 | 25 | 14.1 | |

A gap written on one shot carries down to the shots below it until another is written, so a gap that never changes
need only be written on the first shot. Shots above the first written gap, and every shot of a file with no gap at
all, take the default gap set under CONSTANTS.

An approximated file, `examples/approximatedExample.xlsx`:

| PlanID | GKPDose | BeamonTime | TotalTime | NumberofShots |
|---|---|---|---|---|
| EXAMPLE-01 | 13.5 | 15.8 | 16.8 | 11 |
| EXAMPLE-02 | 14.4 | 12.9 | 14.5 | 17 |
| EXAMPLE-03 | 11.1 | 28.0 | 29.5 | 16 |

## 4. The window

![The window when it opens](images/start.png)

From top to bottom:

1. **The header.** The version, and on the right the unit the results will be in: Gy<sub>2.47</sub> at the default
   α/β of 2.47. It follows the α/β you set below. *About* opens [section 9](#9-about-and-the-python-bedrock-opens-with).
2. **CALCULATOR.** Choose one of the three ([section 2](#2-which-calculator)). Changing it clears the files and the
   output, since each calculator expects a different kind of file.
3. **FILES.**
   - *Input*: *File...* for one file; *Folder...* (voxel only) for a folder holding one file per point.
   - *Shot lists* (approximated only, optional): *Folder...* for a folder of the plans' shots
     ([section 7](#7-approximated-bed)).
   - *Output*: filled in for you, beside the input (`..._with_BED.xlsx`, or `..._results.xlsx` for a voxel folder).
     *Save as...* puts it elsewhere; an output name ending in `.csv` or `.tsv` writes text instead of a spreadsheet,
     with a point as the decimal separator. The column names BEDROCK adds are valid SPSS variable names (`BED_Gy2p47`:
     `p` for the decimal point), so the file opens in SPSS as it is. A spreadsheet output has a second sheet,
     *About*, noting that the results are for research use only.
4. **CONSTANTS.** α/β, the partition coefficient *c*, and the fast and slow repair half-times in hours; for the
   voxel and approximated calculators also the default gap between shots, in seconds, used where a file gives none
   (section 3). They come from `core/bedrockConfig.yaml`; **a change here applies to this run only**. To change them for good,
   edit that file (README, *Constants*).
5. **OUTPUT.** What the calculator prints: the exact command it ran, the constants in force, the columns it
   recognised, the results, and what to cite.
6. **The buttons.** *Run* starts the calculation; the dot beside it turns blue while it runs, green when it is done
   and red if it stopped. *Copy citation* and *Copy output* copy to the clipboard; *Open folder* opens the folder of
   the output file.

## 5. Single-shot BED

![A single-shot run](images/singleShot.png)

1. Choose *Single-shot BED*.
2. *File...*: your file of cases (here `examples/singleShotExample.xlsx`).
3. *Run*.

Check the *Detected variables* and *Detected doses* lines first: they say which column was taken for what. The
output is your table with two columns added for every dose column: the BED, `BED_<dose column>_Gy2p47`, and the
single-fraction equivalent dose, `SFED_<dose column>_Gy_ab2p47`, the physical dose in Gy that given at once would have
that BED (README, *Constants*):

| CaseID | BeamOnTime | Dose_prescribed | Notes | BED_Dose_prescribed_Gy2p47 | SFED_Dose_prescribed_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-01 | 66.5 | 80 | synthetic | 1713.05 | 63.82 |
| EXAMPLE-02 | 78.3 | 80 | synthetic | 1635.98 | 62.34 |
| EXAMPLE-03 | 52.8 | 85 | synthetic | 2050.83 | 69.95 |

Running it again on its own output replaces the BED and SFED columns rather than adding a second pair.

## 6. Voxel BED

![A voxel run](images/voxel.png)

1. Choose *Voxel BED*.
2. *Folder...*: the folder that holds one file per point (here `examples/voxelExample`), or *File...* for a single
   one.
3. *Run*.

For each file, the output shows which columns were taken for dose, beam-on time and gap. Scroll down for the
results, one row per file:

![The voxel results](images/voxelResults.png)

| recordId | shotCount | totalDose | totalBeamOnTimeHours | BED_Gy2p47 | SFED_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-A | 2 | 100.2 | 2.0467 | 2472.48 | 76.92 |
| EXAMPLE-B | 3 | 100.0 | 0.9383 | 2757.29 | 81.30 |
| EXAMPLE-C | 2 | 100.0 | 1.5167 | 2089.86 | 70.62 |

`recordId` is the file's name. A file that cannot be computed is named with the reason, and the others are computed
all the same; for example, a dose that is not a number, a beam-on time with no dose, or a total row stops that file
with the row number.

## 7. Approximated BED

![An approximated run](images/approximated.png)

1. Choose *Approximated BED*.
2. *File...*: your file of plans (here `examples/approximatedExample.xlsx`).
3. *Run*.

The output is your table with the quantities the equation used, the BED and the SFED:

| PlanID | GKPDose | BeamonTime | TotalTime | NumberofShots | totalTimeUsedHours | doseFraction | timeFractionHours | BED_Gy2p47 | SFED_Gy_ab2p47 |
|---|---|---|---|---|---|---|---|---|---|
| EXAMPLE-01 | 13.5 | 15.8 | 16.8 | 11 | 0.2800 | 1.2273 | 0.0239 | 77.11 | 12.62 |
| EXAMPLE-02 | 14.4 | 12.9 | 14.5 | 17 | 0.2417 | 0.8471 | 0.0126 | 87.78 | 13.54 |
| EXAMPLE-03 | 11.1 | 28.0 | 29.5 | 16 | 0.4917 | 0.6938 | 0.0292 | 50.23 | 9.97 |

Without a `TotalTime` column, the overall time is rebuilt from the beam-on time and the default gap between
iso-centres. A row with a missing or negative value, or a number of iso-centres that is not a whole number, is left
blank, with a warning above the results.

**With the plans' shots.** A9 takes the iso-centres as identical. If you also give each plan's shots, it is computed
a second time with an effective number of iso-centres and an effective time for each, from what the plan report states
(README, *The three modules*). This is a newly developed method of BEDROCK, still under development and not yet
published. Make a folder with one file per plan, named by its `PlanID`
(`EXAMPLE-01.xlsx`), one row per shot: `doseContribution`, the shot's dose to the reference point in Gy, and
`timeFraction`, its beam-on time in minutes. Choose that folder under *Shot lists* (here
`examples/approximatedShots`). Five columns are added beside the plain A9: `nEff`, the effective times of the fast and
the slow repair component in hours, and `BED_nEff_Gy2p47` with its SFED:

| PlanID | ... | BED_Gy2p47 | nEff | BED_nEff_Gy2p47 | SFED_nEff_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-01 | ... | 77.11 | 6.17 | 77.83 | 12.69 |
| EXAMPLE-02 | ... | 87.78 | 10.61 | 88.14 | 13.57 |
| EXAMPLE-03 | ... | 50.23 | 10.63 | 50.54 | 10.01 |

A plan without a file keeps the plain A9 only, and the run says which plans those are.

## 8. What to cite

At the end of every run the output lists, numbered, what to cite for it: the study in which the calculator's method was used, the
paper of its equation, the software, and, when the default constants were used, the paper they come from (Pop et al.
2000).
*Copy citation* copies exactly that block. A BED is comparable only with another BED obtained with the same four
constants; report them with your results (the output prints them at the top).

## 9. About, and the Python BEDROCK opens with

![About](images/about.png)

*About* shows the version, the licence and the references, and two settings:

- **Python for the starters.** Which Python `BEDROCK.bat`, `BEDROCK.command`, `BEDROCK.sh` and the Linux
  applications entry open the window with. Normally nothing needs choosing: they find `Programs/.venv` or a
  `.venv` inside the BEDROCK folder. If your packages live in a virtual environment elsewhere, open BEDROCK once from
  a terminal with that environment active (`source /path/to/venv/bin/activate`, then `sh BEDROCK.sh`; on Windows
  `C:\path\to\venv\Scripts\activate`, then `BEDROCK.bat`) and press **Use this one**. *Choose...* picks a Python file
  directly and warns when it lacks a package BEDROCK needs; *Clear* goes back to the automatic search.
- **Linux: list BEDROCK among the applications (dock icon).** Shown on Linux only. It is what the question at the
  first start set; tick or untick it to add or remove the applications entry.

## 10. The command line

The window only runs the calculators; they can be run without it, from a terminal in the BEDROCK folder, with the
environment's Python:

```bash
python core/bedrockSingleShot.py --input cases.xlsx
python core/bedrockVoxel.py --input ./voxelFolder --output results.xlsx
python core/bedrockApproximatedBed.py --input plans.xlsx --alphaBetaRatio 3
```

`--help` lists every option. Constants given on the command line apply to that run; units can be set too
(`--beamOnTimeUnit seconds`). The *OUTPUT* box of the window shows, on its first line, the command that a run in the
window corresponds to.

## 11. When something goes wrong

| what you see | what to do |
|---|---|
| The starter closes at once, or says no Python was found | Install Python ([1.1](#11-python)), run `venvCreator` ([1.3](#13-the-packages-venvcreator)), then try again. |
| *The calculators need pandas, numpy and openpyxl* | The packages are not in the Python the window opened with: run `venvCreator`, or choose your environment's Python ([section 9](#9-about-and-the-python-bedrock-opens-with)). |
| *this Python has no tkinter* | Windows and macOS: reinstall Python from python.org with the defaults. Linux: `sudo apt install python3-tk` (Fedora: `sudo dnf install python3-tkinter`). |
| *PyYAML is not installed* | Run `venvCreator`, or `pip install PyYAML`. |
| `venvCreator` stops with *The packages could not be installed* (on Windows often *WinError 10013*) | Your security program, or your network or system administrator, may not let programs started from a script (`.bat`) reach the internet. Then install the packages by hand from PowerShell or a Command Prompt in `Programs`: `py -3 -m venv .venv`, then `.venv\Scripts\python -m pip install -r BEDROCK-main\requirements.txt` (add `-r BEDMAP-main\requirements.txt` if BEDMAP is beside it). On macOS and Linux, in a terminal in `Programs`: `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r BEDROCK-main/requirements.txt`. |
| *could not locate [...] among the headers* | Rename the columns as in [3.1](#31-the-layout-that-always-works); the message lists the headers it saw. |
| *this looks like a results file* | The folder holds an output of an earlier run (a column beginning with `BED`); move it out of the input folder. |
| *a dose that is not a number in row ...*, *a total or sum in row ...* | Correct that row of the voxel file: numbers only in the dose column, one row per shot. |
| *has plan-level columns* | A file with one row per plan (number of iso-centres, overall time) is in the voxel folder, and its rows were computed as shots. If it is a plan file, move it out and run it with the approximated calculator. |
| *cannot be written* | The output file is open in a spreadsheet program; close it and press *Run* again. |
| A row of results is blank, with a *Warning* above | That row lacks a usable value (missing, negative, or a fractional number of iso-centres); the warning says which. |
| macOS: *cannot be opened because it is from an unidentified developer* | Right-click the file, *Open*, and confirm once. |
| Linux: double-clicking `BEDROCK.sh` opens it in a text editor | Open BEDROCK from the applications list, or from a terminal ([1.4](#14-open-bedrock)). |
| The window shows a different unit than Gy<sub>2.47</sub> | α/β is not 2.47 in *CONSTANTS* or in `core/bedrockConfig.yaml`. |
