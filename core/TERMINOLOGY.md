# BEDROCK shared terminology

Biologically Effective Dose Research & Open Computation Kit

Every module uses the names below for the same quantity. A module only defines
the subset it needs, but where a name appears it always means this and only this.
The headers of an input file are a different matter: each module reads its own
kind of file, so a header can stand for a different quantity in each. `Dose` is
the dose of one shot in a voxel file and the dose of the whole plan in a plan
file; each module's `COLUMN_ALIASES` says what it takes a header for.

## Radiobiological constants

| Name | Symbol | Unit | Meaning |
|---|---|---|---|
| `alphaBetaRatio` | α/β | none | Ratio of the linear to the quadratic term of the LQ model |
| `partitionCoefficient` | c | none | Weight of the slow repair component relative to the fast one: the fast component carries 1/(1+c), the slow one c/(1+c) (Hopewell et al. 2013; Jones & Hopewell 2019, appendix A); with c = 0.98, 0.505 and 0.495 |
| `fastRepairHalfLife` | T½,fast | hours | Half-life of the fast sublethal-damage repair component |
| `slowRepairHalfLife` | T½,slow | hours | Half-life of the slow sublethal-damage repair component |
| `muFast` | μfast | 1/hour | `ln(2) / fastRepairHalfLife` |
| `muSlow` | μslow | 1/hour | `ln(2) / slowRepairHalfLife` |

Defaults in every module: α/β = 2.47, c = 0.98, T½,fast = 0.19 h,
T½,slow = 2.16 h, the biphasic fit of Pop et al. (2000, Table 2) to rat spinal
cord. A run on all four prints that paper with the references to cite; a run on
other constants does not. The default gap between shots (`defaultInterval`, in
the voxel and approximated modules) is 3.5 s: the couch and the collimators of a
Perfexion move at the same time (Petti), and Perfexion and Icon take 2.4 to 6 s
between iso-centres (Tuleasca et al. 2022); README, *Constants*. See *Where the constants live* below for how to change
them.

## Per-record variables

| Name | Unit | Meaning |
|---|---|---|
| `recordId` | text | Identifier of the case / patient / voxel the row or file belongs to |
| `dose` | Gy | Physical dose of a single continuous exposure |
| `totalDose` | Gy | Physical dose of a whole plan, summed over its shots |
| `beamOnTime` | hours *(internal)* | Beam-on time; of the one exposure, or summed over all shots |
| `totalTime` | hours *(internal)* | Overall treatment time T: beam-on time plus the gaps in between |
| `shotCount` | count | Number of shots / iso-centres / sub fractions, n |
| `doseFraction` | Gy | Physical dose delivered by one shot |
| `timeFraction` | hours *(internal)* | Beam-on time of one shot |
| `interval` | hours *(internal)* | Beam-off gap separating a shot from the next, during which repair proceeds |
| `doseContribution` | Gy | In a shot list, the dose one shot gives to the plan's reference point |
| `nEff` | count | Effective number of shots of a plan with shot lists, (Σd)²/Σd² |
| `BED` | Gy<sub>α/β</sub> | The result: biologically effective dose; see [Reading a BED](#reading-a-bed) |

`bedrockApproximatedBed.py` assumes every shot is identical, so it derives
`doseFraction = totalDose / shotCount` and `timeFraction = beamOnTime / shotCount`
rather than reading them. `bedrockVoxel.py` reads them per shot and lets them
differ. The names mean the same thing in both.

## Derived quantities

| Name | Meaning |
|---|---|
| `phi` / `phi21` | Dose-protraction factor of one repair component; 1 for an instantaneous exposure, falling towards 0 as delivery is stretched out |
| `phiWeighted` | `(phi(muFast) + c * phi(muSlow)) / (1 + c)`, the two components combined |

For a very short exposure, μ·t below 10⁻³ (under about a second for the fast
component, about eleven seconds for the slow one), the closed form of `phi` and
of the interaction term in `phi21` lose digits to cancellation. There their
series are used instead; a duration of zero then gives the instantaneous limit.
At and above 10⁻³, which at the default constants covers every exposure longer
than about eleven seconds, the closed forms are used as the papers write them.
Together they keep `phi` within about 10⁻¹⁰ of its exact value at any duration
with NumPy 2, and within 3×10⁻¹⁰ with older NumPy; the largest error is that of
the closed form just above 10⁻³.

## Where the constants live

All three calculators read one file, `bedrockConfig.yaml`, sitting next to them.
A constant changed there is changed for the whole kit, and stays changed: it
does not have to be retyped each run. Three sources are layered:

```
built-in DEFAULTS   <   bedrockConfig.yaml   <   command line
```

so a one-off run can still depart from the shared value:

```
python bedrockVoxel.py --input ./input --alphaBetaRatio 3.0
```

Every run prints the config file it used and the values that ended up in force,
so what a number came from is never a guess.

The file is a convenience, not a requirement. Each module carries the same
values in its own `DEFAULTS` block and runs on those if the file is missing,
renamed, or switched off with `--config ''`, which is what keeps the modules
standalone. It is read whenever it is there, so with the file in place PyYAML is
needed; without PyYAML, pass `--config ''`.

Input and output paths can be set in the file too, but they usually change
every run and belong on the command line.

A name in the file that no module recognises is reported and ignored, so a
misspelling cannot quietly leave a constant at its default. A name belonging to
one of the *other* modules is passed over in silence, since one file serves all
three.

## Reading a BED

A BED is **not** in Gy. Gy is the unit of a physical dose; a BED is a physical
dose rescaled through a particular α/β ratio, and is written in
**Gy<sub>α/β</sub>**, the ratio it was obtained at, subscripted:

| α/β used | Unit of the resulting BED |
|---|---|
| 2.47 | Gy<sub>2.47</sub> |
| 3 | Gy<sub>3</sub> |
| 10 | Gy<sub>10</sub> |

Two BED values are only comparable when they were obtained with the same
constants. The subscript shows one of them: 80 Gy<sub>2.47</sub> and 80 Gy<sub>3</sub>
are different quantities, and averaging or subtracting them is meaningless. The
other three it does not show: two values in Gy<sub>2.47</sub>, one obtained with
c = 0.95 and the other with c = 0.98, are just as different. So every run
prints all four constants, and they belong beside the result wherever it is
reported.

Because α/β is a setting here, the unit follows whatever is in force for the
run. So it is not left to a caption: it is printed in the header of every run,
and it is carried in the column name of every result, written without the
subscript where plain text is all that is available:

```
BED unit       : Gy2.47
```
```
recordId   shotCount   totalDose   totalBeamOnTimeHours   BED_Gy2p47   SFED_Gy_ab2p47
```

Change α/β and the column name changes with it, so two result files made at
different ratios cannot be silently pasted together. The `p` stands for the
decimal point: every column name BEDROCK writes is a valid SPSS variable name.

Note that the subscript is the **α/β ratio**, not β on its own.

Beside every BED stands the single-fraction equivalent dose, **SFED**: the
physical dose that, given at once, would have that BED,
`(α/β) / 2 · (√(1 + 4 BED / (α/β)) − 1)`, the linear-quadratic form of the SFED
of Park et al. (2008). It is in Gy, a physical dose, but it still belongs to the
α/β it was obtained at, which its column name carries after `ab`:
`SFED_Gy_ab2p47`, `SFED_Dose_1_Gy_ab3`.

## Units

Internally every time is in **hours**. At the input boundary the modules assume:

- `beamOnTime`, `timeFraction`, `totalTime` → **minutes**
- `interval` → **seconds**

A blank `interval` in a voxel file takes the gap written on the nearest shot
above it; shots above the first written gap, and every shot of a file with no
gap at all, take `defaultInterval`.

These are the conventions of the calculators used in the studies the modules
cite. Two ways to depart from them:

1. For good, in `bedrockConfig.yaml`, or for one run on the command line:
   `--beamOnTimeUnit seconds`, `--intervalUnit hours`, …
2. Per column, in the spreadsheet header, by appending a unit token:
   `beamOnTime_sec`, `timeFraction_h`, `interval_min`. Recognised tokens are
   `s / sec / secs / second / seconds`, `min / mins / minute / minutes`,
   `h / hr / hrs / hour / hours`. A token in the header always wins over the
   command-line default.

## Column detection

No module requires a fixed column order, a fixed sheet layout, or a specific
header row. Each one:

1. scans the first 12 rows for the row that contains the most recognisable
   headers, and treats that as the header row, so title rows, a prescription
   line, or a leading index column above the table are all harmless;
2. matches each header against its alias table after lower-casing it and
   dropping everything that is not a letter or a digit, so `Beam On Time`,
   `beam_on_time` and `BeamOnTime` are the same name;
3. prints what it detected before it calculates, so a mis-detection is visible
   rather than silent;
4. raises with the headers it did find when a required variable is missing.

Aliases live in the `COLUMN_ALIASES` dictionary at the top of each module. Add
to it rather than renaming columns in your data.

## Modules

| Module | Geometry of delivery | Input | Output |
|---|---|---|---|
| `bedrockSingleShot.py` | One continuous, protracted exposure | One file, one row per case | Input table + `BED_<dose column>_Gy2p47` and `SFED_<dose column>_Gy_ab2p47` per dose column (any header starting with `dose`, or `d1`, `d2`, ..., other than a dose rate or a unit) |
| `bedrockVoxel.py` | A sequence of shots at one voxel, doses and durations free to differ | One file per voxel/case, one row per shot in delivery order | One row per input file, with `BED_Gy2p47` and `SFED_Gy_ab2p47` |
| `bedrockApproximatedBed.py` | A whole plan of n iso-centres, approximated as identical | One file, one row per plan; optionally (`--shots`) a folder of shot lists, one file per plan named by its identifier, one row per shot (`doseContribution`, `timeFraction`) | Input table + derived quantities + `BED_Gy2p47` and `SFED_Gy_ab2p47`; with shot lists also `nEff`, `tauEffFastHours`, `tauEffSlowHours`, `BED_nEff_Gy2p47` and `SFED_nEff_Gy_ab2p47`, from a newly developed method still under development |

## Source equations

| Module | Equation | Paper |
|---|---|---|
| `bedrockSingleShot.py` | (27) | Millar & Canney 1993 |
| `bedrockVoxel.py` | (21), checked against (28) | Millar & Canney 1993 |
| `bedrockApproximatedBed.py` | A9, with A4, A12, A13 | Jones & Hopewell 2019 |

### How φ21 in `bedrockVoxel.py` was verified

Its interaction term raises φ, and is damped over the time from the end of
shot i to the start of shot j, accumulated over every shot and gap that lies in
between. Four independent checks stand behind
that reading of equation (21):

- it reproduces equation (28) of the same paper (the two-fraction case, which
  the authors write out separately) to 16 significant figures;
- it reproduces the limiting behaviour the paper states, and BED falls as the
  interval between shots is lengthened, which is the direction that more time
  for repair implies;
- it matches, to 10⁻⁷, the double integral over the dose-rate that equation
  (21) solves, computed numerically for five shots of unequal dose, duration and
  gap, one of them half a second long;
- the BED of three voxels of a three-shot plan published by Hopewell et al.
  (2013), computed by the authors of the equation, is compared with every order
  of delivery, since the paper does not state it (see the README, Verification).

## File formats

Every module accepts `.xlsx`, `.xls` and `.csv` (also `.xlsm`, `.tsv`, `.txt`), and reads
them through one code path; the format changes nothing about how columns are
detected. Of a workbook with several sheets, the first is read. `.xls` needs
the xlrd package, which is in `requirements.txt`. For
delimited text the separator is sniffed rather than assumed, so the `;` that
spreadsheet software exports in many locales works, and a bare `12,34` is read
as a decimal comma. A text file is read as UTF-8 when it is UTF-8, and otherwise
in the computer's own code page, which is what spreadsheet software on Windows
saves a plain CSV in. Output is a spreadsheet unless the `--output` path ends in
a text extension, in which case it is written as CSV, or tab-separated for
`.tsv`. An output file held open by a spreadsheet program is reported as such.

`bedrockVoxel.py` takes a folder as well as a single file. When scanning a
folder it skips any file whose headers it cannot recognise and says so, since
results files tend to sit next to inputs; a file named explicitly on the command
line raises instead. A voxel file with a plan-level column (`NumberofShots`,
`TotalTime` or a similar name for the number of iso-centres or the overall time) is computed
shot by shot as usual, with a warning that it may not belong in the folder.

## Citation

Each module names the paper to cite in its own docstring and prints it on
completion. Cite the paper for the module you actually used.
