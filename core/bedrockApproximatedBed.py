#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BEDROCK - Biologically Effective Dose Research & Open Computation Kit
Module: Approximated BED (whole-plan estimate over n iso-centres)

Approximates a single biologically effective dose for a radiosurgery plan
that is delivered as n iso-centres (sub fractions) of equal dose and equal
duration, spread over an overall treatment time T.  Repair happens both during
each iso-centre and in the beam-off time between them, and is modelled with a
fast and a slow component partitioned by x = 1 / (1 + c).

    doseFraction  = totalDose / shotCount              d
    timeFraction  = beamOnTime / shotCount             t     [A13]
    totalTime     = beamOnTime + (n - 1) * interval    T     [A12], when absent

    phi(mu, time) = (2 / (mu * time)) * (1 - (1 - exp(-mu * time)) / (mu * time))

    BED = x       * totalDose * (1 + ((totalDose - d) / k) * phi(muFast, T)
                                   + (d / k) * phi(muFast, t))
        + (1 - x) * totalDose * (1 + ((totalDose - d) / k) * phi(muSlow, T)
                                   + (d / k) * phi(muSlow, t))

with k the alpha/beta ratio.  This is equation A9 of:
  Jones B, Hopewell JW. Modelling the influence of treatment time on the
  biological effectiveness of single radiosurgery treatments: derivation of
  "protective" dose modification factors.
  British Journal of Radiology. 2019;92(1093):20180111.

The partition x = 1/(1+c), 1-x = c/(1+c) with c = 0.98 is the one proposed by
Millar et al, as stated in that appendix.

Because the estimate assumes every iso-centre carries the same dose and the same
duration, it is an approximation over the plan, not a per-voxel figure.  Use
bedrockVoxel.py when the dose weighting of individual iso-centres matters.

Given the plan's own shots as well (--shots), A9 is also computed with an
effective number of iso-centres and an effective time for each, from what the
plan states and nothing more: each shot's dose contribution to the reference
point d_i, and its beam-on time t_i.  This is a newly developed method of
BEDROCK, still under development and not yet published; it is not part of
Jones & Hopewell (2019).

    nEff = (sum d_i)^2 / sum d_i^2
    phi(mu, tau) = sum_i w_i phi(mu, t_i),   w_i = d_i^2 / sum_j d_j^2

A9 then takes totalDose / nEff in place of d, and, for each repair component,
its own tau in place of t.  For n identical shots nEff = n and tau = t, which is
A9 itself.  The plain A9 stays beside it.

Standalone usage:
    python bedrockApproximatedBed.py --input GKP.xlsx
    python bedrockApproximatedBed.py --input GKP.xlsx --output GKP_with_BED.xlsx
    python bedrockApproximatedBed.py --input GKP.xlsx --alphaBetaRatio 3.0
    python bedrockApproximatedBed.py --input GKP.xlsx --shots ./shotLists

Input:  a single file, one row per plan, as .xlsx, .xls, .csv or .tsv - the format
        makes no difference to how it is read.  The columns are located by their
        header names, so column order and any title rows above the header do not
        matter.  Recognised names are listed in COLUMN_ALIASES below; a trailing
        unit token in the header (e.g. "beamOnTime_sec") overrides the default
        unit.  totalTime may be absent or blank, in which case it is
        reconstructed from beamOnTime, shotCount and the default interval.

Shots:  optional, a folder with one file per plan, named by the plan's
        identifier (PlanID.xlsx for the plan whose PlanID is PlanID), one row per
        shot: doseContribution (Gy, to the reference point) and timeFraction
        (minutes unless the header says otherwise).  A plan without a file keeps
        the plain A9 only.

Output: the input table plus the quantities that were derived and the BED,
        which carries the unit it was obtained at, as in 'BED_Gy2p47' (p for the
        decimal point, so that the name is a valid SPSS variable name), and the
        single-fraction equivalent dose, 'SFED_Gy_ab2p47', in Gy.  With shot
        lists, also nEff, the two effective times in hours, and the BED and SFED
        they give, 'BED_nEff_Gy2p47' and 'SFED_nEff_Gy_ab2p47'.

Three references are due when this module is reused for future studies: the
paper in which its method was used, the paper its equation comes from, and the
software.  All three are in the CITATION block below, and are printed when a
run finishes.  Another is due when the default constants are used: their source,
Pop et al. (2000), which a run on those constants prints as the next entry.

Copyright (C) 2026 Alperen Sözer

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU Affero General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version.  It is distributed WITHOUT ANY WARRANTY; without even the implied
warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
Affero General Public License for more details, at <https://www.gnu.org/licenses/>.

Incorporating this software into a closed-source product, or offering a modified
version of it as a network service without its source, is not permitted under
that licence.  A separate commercial licence is available for that; see
COMMERCIAL.md.

Generative AI assisted in preparing, editing and publishing this code.  The whole
of the code structure and its outputs were reviewed and checked by hand.

The ethical and medical responsibility for the use of this code lies solely with
the user.  BEDROCK is not for clinical use: its results must not be used in any
decision about the care of a patient.
"""

import argparse
import csv
import locale
import os
import re
import sys
import zipfile

import numpy as np
import pandas as pd

# The version a result was produced with, so it can be stated in a paper.
# Kept in step with CITATION.cff.
__version__ = '1.0.0'

# ---------------------------------------------------------------------------
# Citation - printed when a run finishes
# ---------------------------------------------------------------------------

CITATION = """Please cite all three:

1. The method this module implements was used in:
   Sozer A, Balaban Z, Kavakli H, Kuzucu P, Dagli O, Borcek AO, Emmez H, Kurt G,
   Karaaslan B. Biologically effective dose and source age: assessing the
   complete service cycle of a Gamma Knife device in vestibular schwannoma
   treatment. Neurosurg Rev. 2026;49:730. doi:10.1007/s10143-026-04663-6

2. The method it implements, equation A9 of:
   Jones B, Hopewell JW. Modelling the influence of treatment time on the
   biological effectiveness of single radiosurgery treatments: derivation of
   "protective" dose modification factors. Br J Radiol. 2019;92(1093):20180111.
   doi:10.1259/bjr.20180111

3. The software itself:
   Sozer A. BEDROCK: Biologically Effective Dose Research & Open Computation Kit,
   version 1.0.0 (software, AGPL-3.0-or-later). Zenodo; 2026.
   doi:10.5281/zenodo.25533112"""

# The default constants are the biphasic fit of Pop et al. (2000, Table 2) to rat
# spinal cord.  A run on all four of them asks for that paper to be cited as
# their source; a run on constants of its own does not, and its constants are
# cited from wherever they were taken.
POP_2000_CONSTANTS = {'alphaBetaRatio': 2.47, 'partitionCoefficient': 0.98,
                      'fastRepairHalfLife': 0.19, 'slowRepairHalfLife': 2.16}

CONSTANTS_CITATION = """The default constants (alpha/beta 2.47, c 0.98, repair half-lives 0.19 h
   and 2.16 h), Table 2 of:
   Pop LA, Millar WT, van der Plas M, van der Kogel AJ. Radiation tolerance of rat
   spinal cord to pulsed dose rate (PDR-) brachytherapy: the impact of differences
   in temporal dose distribution. Radiother Oncol. 2000;55(3):301-15.
   doi:10.1016/S0167-8140(00)00205-X"""


def citation(settings):
    """What a run asks to be cited: CITATION, and when the constants are the ones
    of Pop et al. (2000), their source as one more numbered entry, with the count
    in the first line raised to match."""
    if not all(float(settings[name]) == value for name, value in POP_2000_CONSTANTS.items()):
        return CITATION
    count = len(re.findall(r'^\d+\. ', CITATION, flags=re.MULTILINE))
    counted = {2: 'both of these', 3: 'all three', 4: 'all four', 5: 'all five', 6: 'all six'}
    return f"{CITATION.replace(counted[count], counted[count + 1], 1)}\n\n{count + 1}. {CONSTANTS_CITATION}"

# ---------------------------------------------------------------------------
# Defaults - the config file and then the command line override these
# ---------------------------------------------------------------------------

DEFAULTS = {
    # Radiobiological constants
    'alphaBetaRatio': 2.47,        # alpha/beta ratio (a ratio, so no unit)
    'partitionCoefficient': 0.98,  # c, weight of the slow repair component (unitless)
    'fastRepairHalfLife': 0.19,    # half-life of the fast repair component (hours)
    'slowRepairHalfLife': 2.16,    # half-life of the slow repair component (hours)

    # Beam-off time between iso-centres, used to rebuild a missing totalTime
    'defaultInterval': 3.5,        # seconds

    # Units assumed for time columns that carry no explicit unit token
    'beamOnTimeUnit': 'minutes',
    'totalTimeUnit': 'minutes',
    'timeFractionUnit': 'minutes', # the shots' beam-on times, in the shot lists

    # I/O
    'input': './input.xlsx',
    'output': None,                # defaults to <input>_with_BED.xlsx
    'carry': 'all',                # 'all', or a comma separated list of columns
    'shots': None,                 # folder of shot lists, one file per plan; optional
}

# Every setting name the kit uses, in any module.  It is here so that a setting
# meant for a different module can be passed over in silence, while a misspelt
# one is still reported.
KIT_SETTINGS = {
    'alphaBetaRatio', 'partitionCoefficient', 'fastRepairHalfLife',
    'slowRepairHalfLife', 'defaultInterval', 'beamOnTimeUnit',
    'timeFractionUnit', 'intervalUnit', 'totalTimeUnit', 'carry', 'input', 'output', 'shots',
}

DEFAULT_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'bedrockConfig.yaml')


def loadConfig(configPath, settingNames):
    """Read the kit's shared constants from YAML, when that file is there.

    The file is optional.  Without it the module runs on DEFAULTS, which is what
    keeps it standalone.  Section headings in the file only group the settings
    for a reader, so they are flattened away here.

    Returns (values, misspelt): values holds the settings this module actually
    has, misspelt holds names that belong to no module at all.
    """
    if not configPath or not os.path.isfile(configPath):
        return {}, []

    try:
        import yaml
    except ImportError:
        raise ValueError(
            f"{configPath} is present but PyYAML is not installed. Either install "
            f"it with 'pip install PyYAML', or pass --config '' to run on the "
            f"built-in defaults."
        )

    try:
        with open(configPath, encoding='utf-8') as handle:
            document = yaml.safe_load(handle) or {}
    except yaml.YAMLError as problem:
        raise ValueError(f"{configPath} could not be read: {problem}")
    if not isinstance(document, dict):
        raise ValueError(f"{configPath} should hold settings as name: value pairs.")

    flattened = {}
    for name, value in document.items():
        for key, setting in (value.items() if isinstance(value, dict) else [(name, value)]):
            if key in flattened and flattened[key] != setting:
                print(f"Warning: {os.path.basename(configPath)} sets {key} more than once; "
                      f"the last, {setting!r}, is used.")
            flattened[key] = setting

    values = {name: value for name, value in flattened.items() if name in settingNames}
    misspelt = sorted(name for name in flattened if name not in KIT_SETTINGS)
    return values, misspelt


def applyPrecedence(parsed, configValues, configPath, misspelt):
    """Layer the sources: DEFAULTS, then the config file, then the command line."""
    settings = dict(DEFAULTS)
    settings.update(configValues)
    settings.update({name: value for name, value in parsed.items() if value is not None})
    settings['configPath'] = configPath if os.path.isfile(configPath or '') else None
    settings['configMisspelt'] = misspelt
    return checkSettings(settings)


# Constants that must be above zero, and those that may also be zero
POSITIVE_SETTINGS = ('alphaBetaRatio', 'fastRepairHalfLife', 'slowRepairHalfLife')
NON_NEGATIVE_SETTINGS = ('partitionCoefficient', 'defaultInterval')
UNIT_SETTINGS = ('beamOnTimeUnit', 'timeFractionUnit', 'intervalUnit', 'totalTimeUnit')


def checkSettings(settings):
    """Read the constants as numbers and stop on one the equations are not defined for.

    A value from the config file can arrive as text ("3" in quotes) and is read
    as a number here.  A zero or negative half-life or alpha/beta ratio would not
    fail: it would give a number that means nothing, so it is refused by name.
    """
    for name in POSITIVE_SETTINGS + NON_NEGATIVE_SETTINGS:
        if name not in settings:
            continue
        try:
            if isinstance(settings[name], bool):
                raise TypeError
            value = float(settings[name])
        except (TypeError, ValueError):
            raise ValueError(f'{name} should be a number, not {settings[name]!r}.')
        if not np.isfinite(value) or value < 0 or (value == 0 and name in POSITIVE_SETTINGS):
            limit = 'above zero' if name in POSITIVE_SETTINGS else 'zero or more'
            raise ValueError(f'{name} should be {limit}, not {settings[name]!r}.')
        settings[name] = value
    for name in UNIT_SETTINGS:
        if name in settings and str(settings[name]).strip().lower() not in UNIT_DIVISORS:
            raise ValueError(f'{name} should be seconds, minutes or hours, not {settings[name]!r}.')
        if name in settings:
            settings[name] = str(settings[name]).strip().lower()
    return settings


# ---------------------------------------------------------------------------
# Terminology - how input headers map onto BEDROCK variable names
# ---------------------------------------------------------------------------

COLUMN_ALIASES = {
    # recordId: whatever identifies the plan in this row
    'patid': 'recordId',
    'patientid': 'recordId',
    'recordid': 'recordId',
    'planid': 'recordId',
    'planname': 'recordId',
    'caseid': 'recordId',
    'case': 'recordId',
    'id': 'recordId',
    'name': 'recordId',
    'label': 'recordId',
    'subject': 'recordId',

    # totalDose: prescription dose of the whole plan, n * d
    'gkpdose': 'totalDose',
    'totaldose': 'totalDose',
    'prescriptiondose': 'totalDose',
    'prescribeddose': 'totalDose',
    'plandose': 'totalDose',
    'dose': 'totalDose',

    # beamOnTime: beam-on time summed over all iso-centres, n * t
    'beamontime': 'beamOnTime',
    'beamon': 'beamOnTime',
    'totalbeamontime': 'beamOnTime',
    'irradiationtime': 'beamOnTime',

    # totalTime: overall treatment time T, beam-on plus the gaps in between
    'totaltime': 'totalTime',
    'overalltime': 'totalTime',
    'overalltreatmenttime': 'totalTime',
    'totaltreatmenttime': 'totalTime',
    'sessiontime': 'totalTime',

    # shotCount: number of iso-centres / sub fractions, n
    'numberofshots': 'shotCount',
    'numberofisocentres': 'shotCount',
    'numberofisocenters': 'shotCount',
    'shotcount': 'shotCount',
    'nshots': 'shotCount',
    'shots': 'shotCount',
    'isocentres': 'shotCount',
    'isocenters': 'shotCount',
}

REQUIRED_COLUMNS = ['totalDose', 'beamOnTime', 'shotCount']

# Divisors that convert a value expressed in the given unit into hours
UNIT_DIVISORS = {
    's': 3600.0, 'sec': 3600.0, 'secs': 3600.0, 'second': 3600.0, 'seconds': 3600.0,
    'min': 60.0, 'mins': 60.0, 'minute': 60.0, 'minutes': 60.0,
    'h': 1.0, 'hr': 1.0, 'hrs': 1.0, 'hour': 1.0, 'hours': 1.0,
}

# ---------------------------------------------------------------------------
# File access - spreadsheets and delimited text go through the same path
# ---------------------------------------------------------------------------

TEXT_EXTENSIONS = ('.csv', '.tsv', '.txt')

# Written on a sheet of its own beside the results of a spreadsheet output.
OUTPUT_NOTE = [
    'Research use only. Not a medical device.',
    'BEDROCK is not for clinical use: its results must not be used in any decision about the care of a patient.',
    'See DISCLAIMER.md.',
]


def readSourceTable(filePath):
    """Read a spreadsheet or a delimited text file as a frame with no header.

    Both formats are handed to the same header detection afterwards, so they
    behave identically.  The delimiter of a text file is sniffed rather than
    assumed, because spreadsheet software exports ';' in many locales.
    """
    if os.path.isdir(filePath):
        raise ValueError(f"{os.path.basename(os.path.normpath(filePath))} is a folder; this calculator reads one file.")
    extension = os.path.splitext(filePath)[1].lower()
    if extension not in TEXT_EXTENSIONS:
        try:
            return pd.read_excel(filePath, sheet_name=0, header=None)
        except zipfile.BadZipFile:
            raise ValueError(
                f"{os.path.basename(filePath)}: cannot be read as a spreadsheet. It may be damaged, "
                f"or not yet completely saved; open it in a spreadsheet program and save it again."
            )
        except ImportError:
            raise ValueError(
                f"{os.path.basename(filePath)}: reading {extension} files needs a package "
                f"that is not installed. Run 'pip install -r requirements.txt', or save "
                f"the file as .xlsx or .csv."
            )

    encoding = textEncoding(filePath)
    with open(filePath, 'r', newline='', encoding=encoding) as handle:
        sample = handle.read(8192)
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=',;\t|').delimiter
    except csv.Error:
        delimiter = '\t' if extension == '.tsv' else ','
    return pd.read_csv(filePath, sep=delimiter, header=None, dtype=object,
                       encoding=encoding)


def textEncoding(filePath):
    """The encoding of a delimited text file: UTF-8 when it reads as UTF-8.

    Otherwise it is taken to be the computer's own code page, which is what
    spreadsheet software on Windows saves a plain 'CSV' in, so a Turkish or
    French header still reads.  Where that is UTF-8 too, Latin-1 is used, which
    reads any byte.
    """
    with open(filePath, 'rb') as handle:
        data = handle.read()
    try:
        data.decode('utf-8-sig')
        return 'utf-8-sig'
    except UnicodeDecodeError:
        fallback = locale.getpreferredencoding(False)
        return 'latin-1' if fallback.lower().replace('-', '') == 'utf8' else fallback


# Values with exactly three digits after a comma or a point ('1,200', '1.200') are
# read as decimals; a thousands separator would give the same text. Counted over
# the run, and reported once at its end by ambiguousSeparatorWarning.
AMBIGUOUS = {'count': 0, 'example': None}


def ambiguousSeparatorWarning():
    """Say once, with the number of values, that some could be read either way."""
    if AMBIGUOUS['count']:
        example = AMBIGUOUS['example']
        print(f"Warning: {AMBIGUOUS['count']} value(s), such as '{example}', have exactly three digits after a "
              f"comma or a point; they were read as decimals ('{example}' = "
              f"{float(example.replace(',', '.')):g}). If a thousand was meant, write it without a separator.")


def toNumeric(values):
    """Numbers from a column that may write its decimals with a dot or a comma.

    Digits, one comma and digits ('12,34', '1,234') are read as a decimal
    comma; anything else with a comma in it ('1,234.5') is not read as a number.
    So '1,234' is 1.234: the doses and times these files hold stay far below a
    thousand, and are not written with a thousands separator.
    """
    text = pd.Series(values).astype(str).str.strip()
    ambiguous = text[text.str.fullmatch(r'-?[1-9]\d{0,2}[.,]\d{3}', na=False)
                     & pd.Series(values).map(lambda value: isinstance(value, str))]
    if len(ambiguous):
        AMBIGUOUS['count'] += len(ambiguous)
        AMBIGUOUS['example'] = AMBIGUOUS['example'] or ambiguous.iloc[0]
    numbers = pd.to_numeric(values, errors='coerce')
    if numbers.isna().any():
        text = values.astype(str).str.strip()
        commaDecimal = text.where(text.str.fullmatch(r'-?\d+,\d+', na=False))
        numbers = numbers.fillna(pd.to_numeric(
            commaDecimal.str.replace(',', '.', regex=False), errors='coerce'
        ))
    return numbers


def writeTable(frame, filePath):
    """Write results as a spreadsheet, or as text when a text path was asked for."""
    os.makedirs(os.path.dirname(os.path.abspath(filePath)), exist_ok=True)
    extension = os.path.splitext(filePath)[1].lower()
    try:
        if extension in TEXT_EXTENSIONS:
            frame.to_csv(filePath, index=False, sep='\t' if extension == '.tsv' else ',')
        else:
            with pd.ExcelWriter(filePath) as writer:
                frame.to_excel(writer, index=False, sheet_name='Results')
                pd.DataFrame({f'BEDROCK {__version__}': OUTPUT_NOTE}).to_excel(writer, index=False,
                                                                             sheet_name='About')
    except PermissionError:
        raise ValueError(
            f'{filePath} cannot be written. If a spreadsheet program has it open, '
            f'close it there and run again, or choose another output name.'
        )

# ---------------------------------------------------------------------------
# Column detection
# ---------------------------------------------------------------------------


def normalizeName(name):
    """Reduce a header to lower-case letters and digits so it can be matched."""
    return re.sub(r'[^a-z0-9]', '', str(name).strip().lower())


def isBedColumn(name):
    """True for a BED or SFED column a calculator wrote, at whatever alpha/beta ratio.

    Recognised so that re-running on an earlier output replaces the old result
    instead of leaving two BED columns side by side.
    """
    return re.split(r'[^A-Za-z0-9]+', str(name).strip())[0].lower() in ('bed', 'sfed')


def splitUnitToken(name):
    """Split a trailing unit token off a header.

    'beamOnTime_sec' -> ('beamOnTime', 3600.0); 'beamOnTime' -> ('beamOnTime', None).
    """
    tokens = [token for token in re.split(r'[^A-Za-z0-9]+', str(name).strip()) if token]
    if len(tokens) > 1 and tokens[-1].lower() == 'gy':           # 'Dose (Gy)': the unit of a dose, nothing to convert
        return ''.join(tokens[:-1]), None
    if len(tokens) > 1 and tokens[-1].lower() in UNIT_DIVISORS:
        return ''.join(tokens[:-1]), UNIT_DIVISORS[tokens[-1].lower()]
    return ''.join(tokens), None


def isKnownHeaderCell(cell):
    """True when a cell looks like one of the headers this module understands."""
    if pd.isna(cell):
        return False
    baseName, _ = splitUnitToken(cell)
    return normalizeName(baseName) in COLUMN_ALIASES


def findHeaderRow(frame, maxScanRows=12):
    """Return the index of the row that carries the column headers."""
    bestRow, bestHits = None, 0
    for rowIndex in range(min(maxScanRows, len(frame))):
        hits = sum(1 for cell in frame.iloc[rowIndex] if isKnownHeaderCell(cell))
        if hits > bestHits:
            bestRow, bestHits = rowIndex, hits
    return bestRow


def resolveColumns(headerCells):
    """Map BEDROCK variable names onto positions in the header row.

    Returns {variableName: (position, unitDivisorOrNone)}.
    """
    resolved = {}
    for position, cell in enumerate(headerCells):
        baseName, unitDivisor = splitUnitToken(cell)
        variableName = COLUMN_ALIASES.get(normalizeName(baseName))
        if variableName and variableName not in resolved:
            resolved[variableName] = (position, unitDivisor)
        elif variableName and str(cell).strip() != str(headerCells[resolved[variableName][0]]).strip():
            print(f"Note: '{headerCells[resolved[variableName][0]]}' and '{cell}' both give {variableName}; "
                  f"the first is used.")
    return resolved


def toHours(values, unitDivisor, defaultUnit):
    """Convert a column of times to hours, honouring an explicit unit token."""
    divisor = unitDivisor if unitDivisor is not None else UNIT_DIVISORS[defaultUnit]
    return toNumeric(values) / divisor


def readPlans(filePath, verbose=True):
    """Read the input file and promote its detected header row."""
    raw = readSourceTable(filePath)

    headerRow = findHeaderRow(raw)
    if headerRow is None:
        raise ValueError(
            f"{os.path.basename(filePath)}: no recognisable header row found. "
            f"Expected {REQUIRED_COLUMNS}."
        )

    headerCells = list(raw.iloc[headerRow])
    resolved = resolveColumns(headerCells)

    missing = [name for name in REQUIRED_COLUMNS if name not in resolved]
    if missing:
        raise ValueError(
            f"{os.path.basename(filePath)}: could not locate {missing} among the "
            f"headers {[c for c in headerCells if not pd.isna(c)]}."
        )
    # Two columns of the same name could not be told apart: which one holds the values?
    repeated = sorted({str(headerCells[position]) for position, _ in resolved.values()
                       if headerCells.count(headerCells[position]) > 1})
    if repeated:
        raise ValueError(
            f"{os.path.basename(filePath)}: more than one column is named {', '.join(map(repr, repeated))}. "
            f"Keep one, or give the others names of their own."
        )

    table = raw.iloc[headerRow + 1:].reset_index(drop=True)
    table.columns = headerCells

    if verbose:
        detected = ', '.join(
            f"{name} <- '{headerCells[position]}'" for name, (position, _) in resolved.items()
        )
        print(f"Detected variables : {detected}")
        if 'totalTime' not in resolved:
            print("Detected variables : totalTime absent, it will be reconstructed "
                  "from beamOnTime, shotCount and the default interval.")

    return table, resolved

# ---------------------------------------------------------------------------
# Radiobiology
# ---------------------------------------------------------------------------


def repairCoefficient(halfLife):
    """Repair rate constant mu (1/hour) for a given repair half-life (hours)."""
    return np.log(2) / halfLife


# Below this value of mu * time the closed forms lose digits to cancellation
# (their relative error grows as 1e-16 / (mu * time)^2), so their series are used
# instead.  At and above it the closed forms are used; just above it they are
# exact to about 1e-10 with NumPy 2 and 3e-10 with older NumPy.
SERIES_BELOW = 1e-3


def phiSeries(muT):
    """phi = (2 / x) * (1 - (1 - exp(-x)) / x) for a small x = mu * time, by its series.

    1 - x/3 + x^2/12 - x^3/60 + x^4/360; the first term left out, x^5/2520, is
    below 1e-18 where this is used.  phiSeries(0) is 1, the instantaneous limit.
    """
    return 1 - muT / 3 + muT ** 2 / 12 - muT ** 3 / 60 + muT ** 4 / 360


def bedUnit(alphaBetaRatio):
    """The unit a BED is expressed in, which carries the alpha/beta ratio used.

    A BED is only comparable with another BED obtained with the same constants:
    the same alpha/beta ratio, and the same c and repair half-lives.  The ratio
    travels with the number rather than being left to a caption: at alpha/beta
    = 2.47 the unit is Gy2.47, written with the 2.47 subscripted wherever
    subscripts are available.  The other constants are printed with every run,
    and belong beside the result.  Plain Gy is the unit of a physical dose, and
    is not interchangeable with it.
    """
    return f'Gy{float(alphaBetaRatio):g}'


def bedColumn(alphaBetaRatio, source=None):
    """The name of a BED column, valid as it stands as an SPSS variable name: letters, digits and underscores,
    with the alpha/beta ratio in it and p for its decimal point.  'BED_Gy2p47', or for the dose column 'Dose_1'
    'BED_Dose_1_Gy2p47'.
    """
    unit = bedUnit(alphaBetaRatio).replace('.', 'p')
    if source is None:
        return f'BED_{unit}'
    # A long dose name is shortened, never the unit at the end.
    name = re.sub(r'[^A-Za-z0-9]+', '_', str(source)).strip('_')[:64 - len(f'BED__{unit}')].rstrip('_')
    return f'BED_{name}_{unit}'


def sfed(bed, alphaBetaRatio):
    """Single-fraction equivalent dose, in Gy: the physical dose that, given at
    once, has this BED, in the linear-quadratic form of the SFED of Park et al.
    (2008).  It inverts the instantaneous BED, D (1 + D / (alpha/beta)), so it
    belongs to the same alpha/beta ratio as the BED it came from.
    """
    alphaBetaRatio = float(alphaBetaRatio)
    return 0.5 * alphaBetaRatio * (np.sqrt(1.0 + 4.0 * np.asarray(bed, dtype=float) / alphaBetaRatio) - 1.0)


def sfedColumn(alphaBetaRatio, source=None):
    """The name of an SFED column, valid as an SPSS variable name.  An SFED is in Gy, but it depends on the
    alpha/beta ratio it was obtained at, which the name carries after 'ab': 'SFED_Gy_ab2p47', or for the dose
    column 'Dose_1' 'SFED_Dose_1_Gy_ab2p47'.
    """
    unit = 'Gy_ab' + f'{float(alphaBetaRatio):g}'.replace('.', 'p')
    if source is None:
        return f'SFED_{unit}'
    name = re.sub(r'[^A-Za-z0-9]+', '_', str(source)).strip('_')[:64 - len(f'SFED__{unit}')].rstrip('_')
    return f'SFED_{name}_{unit}'


def phi(mu, time):
    """Repair function f(mu * time) of equation A4. time is in hours.

    Returns 1 for an instantaneous exposure, which is the limit of the
    expression as time approaches zero, and tends to 0 as time grows.
    """
    muT = mu * time
    if muT < SERIES_BELOW:
        return phiSeries(muT)
    return (2 / muT) * (1 - (1 - np.exp(-muT)) / muT)


def repairComponent(totalDose, doseFraction, totalTime, timeFraction, mu, alphaBetaRatio):
    """One repair component of equation A9, before it is weighted by x or 1-x."""
    return totalDose * (
        1
        + ((totalDose - doseFraction) / alphaBetaRatio) * phi(mu, totalTime)
        + (doseFraction / alphaBetaRatio) * phi(mu, timeFraction)
    )


def calculateBed(totalDose, beamOnTime, totalTime, shotCount, settings):
    """Approximated BED of one plan, in Gy(alpha/beta). Times are in hours."""
    muFast = repairCoefficient(settings['fastRepairHalfLife'])
    muSlow = repairCoefficient(settings['slowRepairHalfLife'])
    alphaBetaRatio = settings['alphaBetaRatio']
    fastPartition = 1 / (1 + settings['partitionCoefficient'])

    doseFraction = totalDose / shotCount
    timeFraction = beamOnTime / shotCount

    fast = repairComponent(totalDose, doseFraction, totalTime, timeFraction,
                           muFast, alphaBetaRatio)
    slow = repairComponent(totalDose, doseFraction, totalTime, timeFraction,
                           muSlow, alphaBetaRatio)
    return fastPartition * fast + (1 - fastPartition) * slow


def effectiveTime(weights, timeFraction, mu, steps=60):
    """The time tau whose phi(mu, tau) is the weighted mean of the shots' own: sum_i w_i phi(mu, t_i).

    phi falls as time grows, so there is one such time, between the shortest
    and the longest shot; it is found by halving that interval.  Sixty halvings
    leave it known to a part in 10^18 of the interval.
    """
    target = sum(weight * phi(mu, time) for weight, time in zip(weights, timeFraction))
    low, high = min(timeFraction), max(timeFraction)
    for _ in range(steps):
        middle = (low + high) / 2
        if phi(mu, middle) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def calculateBedEffective(totalDose, totalTime, doseContribution, timeFraction, settings):
    """A9 of one plan with an effective number of iso-centres and effective times, from its shots.

    doseContribution holds each shot's dose to the reference point (only their
    ratios count) and timeFraction its beam-on time in hours.  The shots weigh
    in by the square of their dose, as they do in the quadratic term:
        nEff = (sum d_i)^2 / sum d_i^2,  w_i = d_i^2 / sum_j d_j^2,
    and each repair component takes the time tau with phi(mu, tau) =
    sum_i w_i phi(mu, t_i).  For n identical shots nEff = n and tau = t, and the
    result is calculateBed's.

    Returns (BED, nEff, tauFast, tauSlow), the times in hours.
    """
    contribution = np.asarray(doseContribution, dtype=float)
    squares = contribution ** 2
    nEff = contribution.sum() ** 2 / squares.sum()
    weights = squares / squares.sum()
    times = np.asarray(timeFraction, dtype=float)

    muFast = repairCoefficient(settings['fastRepairHalfLife'])
    muSlow = repairCoefficient(settings['slowRepairHalfLife'])
    tauFast = effectiveTime(weights, times, muFast)
    tauSlow = effectiveTime(weights, times, muSlow)
    alphaBetaRatio = settings['alphaBetaRatio']
    fastPartition = 1 / (1 + settings['partitionCoefficient'])

    doseFraction = totalDose / nEff
    fast = repairComponent(totalDose, doseFraction, totalTime, tauFast, muFast, alphaBetaRatio)
    slow = repairComponent(totalDose, doseFraction, totalTime, tauSlow, muSlow, alphaBetaRatio)
    return fastPartition * fast + (1 - fastPartition) * slow, nEff, tauFast, tauSlow

# ---------------------------------------------------------------------------
# Shot lists - the plan's own shots, for A9 with effective n and times
# ---------------------------------------------------------------------------

SHOT_ALIASES = {
    # doseContribution: the shot's dose to the plan's reference point (Gy)
    'dosecontribution': 'doseContribution',
    'dosecontributiontothereferencepoint': 'doseContribution',
    'contribution': 'doseContribution',
    'referencedose': 'doseContribution',
    'referencepointdose': 'doseContribution',
    'beamdose': 'doseContribution',
    'shotdose': 'doseContribution',
    'dose': 'doseContribution',

    # timeFraction: the shot's beam-on time
    'timefraction': 'timeFraction',
    'shottime': 'timeFraction',
    'shotduration': 'timeFraction',
    'beamontime': 'timeFraction',
    'irradiationtime': 'timeFraction',
    'time': 'timeFraction',
    'duration': 'timeFraction',
}

SHOT_EXTENSIONS = ('.xlsx', '.xlsm', '.xls', '.csv', '.tsv', '.txt')


def readShotList(filePath, settings):
    """One plan's shots: (doseContribution, timeFraction in hours), as arrays.

    A row that cannot be read is refused with its number, as a voxel file's is:
    leaving it out would change the plan without a word.  Rows with neither
    value, such as notes or blank lines, are passed over.
    """
    raw = readSourceTable(filePath)
    name = os.path.basename(filePath)
    hits = [sum(1 for cell in raw.iloc[row] if not pd.isna(cell)
                and normalizeName(splitUnitToken(cell)[0]) in SHOT_ALIASES)
            for row in range(min(12, len(raw)))]
    if not hits or max(hits) == 0:
        raise ValueError(f"{name}: no doseContribution and timeFraction header found.")
    headerRow = hits.index(max(hits))
    headerCells = list(raw.iloc[headerRow])

    resolved = {}
    for position, cell in enumerate(headerCells):
        if pd.isna(cell):
            continue
        baseName, unitDivisor = splitUnitToken(cell)
        variableName = SHOT_ALIASES.get(normalizeName(baseName))
        if variableName and variableName not in resolved:
            resolved[variableName] = (position, unitDivisor)
    missing = [variable for variable in ('doseContribution', 'timeFraction') if variable not in resolved]
    if missing:
        raise ValueError(f"{name}: could not locate {missing} among the headers "
                         f"{[cell for cell in headerCells if not pd.isna(cell)]}.")

    body = raw.iloc[headerRow + 1:].reset_index(drop=True)
    dosePosition, _ = resolved['doseContribution']
    timePosition, timeUnitDivisor = resolved['timeFraction']
    rawDose, rawTime = body.iloc[:, dosePosition], body.iloc[:, timePosition]
    dose = toNumeric(rawDose)
    time = toHours(rawTime, timeUnitDivisor, settings['timeFractionUnit'])

    written = lambda values: values.notna() & (values.astype(str).str.strip() != '')
    summary = body.apply(lambda row: any(normalizeName(cell) in ('total', 'totals', 'sum', 'toplam')
                                         for cell in row if isinstance(cell, str)), axis=1)
    problems = (written(rawDose) & dose.isna()) | (written(rawTime) & time.isna()) \
        | (written(rawDose) != written(rawTime)) | (dose < 0) | (time < 0) | summary
    if problems.any():
        rows = ', '.join(str(headerRow + 2 + i) for i in body.index[problems])
        raise ValueError(f"{name}: row {rows} is not a shot with a dose contribution and a beam-on time "
                         f"of zero or more (a total row is not a shot either).")

    shots = dose.notna()
    if not shots.any() or dose[shots].sum() <= 0:
        raise ValueError(f"{name}: no shot with a dose contribution above zero.")
    return dose[shots].to_numpy(dtype=float), time[shots].to_numpy(dtype=float)


def planKey(value):
    """A plan identifier as a file name would carry it: 12.0 from a spreadsheet as '12'."""
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip().lower()


def addEffective(results, table, resolved, totalDose, beamOnTime, totalTime, shotCount, usable, settings):
    """The columns of A9 with effective n and times, for each plan that has a shot list."""
    folder = settings['shots']
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"The shot list folder does not exist: {folder}")
    if 'recordId' not in resolved:
        raise ValueError("Shot lists are matched to plans by name, so the plan table needs an identifier "
                         "column, such as PlanID.")
    files = {}
    for entry in sorted(os.listdir(folder)):
        if entry.lower().endswith(SHOT_EXTENSIONS) and not entry.startswith('~$'):
            key = os.path.splitext(entry)[0].strip().lower()
            if key in files:
                raise ValueError(f"Two shot lists for one plan: {os.path.basename(files[key])} and {entry}.")
            files[key] = os.path.join(folder, entry)

    identifiers = table.iloc[:, resolved['recordId'][0]]
    columns = {name: [np.nan] * len(table) for name in ('nEff', 'tauEffFastHours', 'tauEffSlowHours', 'bed')}
    used, without = set(), []
    for i in range(len(table)):
        key = planKey(identifiers[i])
        if not usable[i] or key is None:
            continue
        if key not in files:
            without.append(str(identifiers[i]))
            continue
        used.add(key)
        try:
            dose, time = readShotList(files[key], settings)
        except ValueError as problem:
            print(f"  skipped: {problem}")
            continue
        if len(dose) != shotCount[i]:
            print(f"Note: {identifiers[i]}: {len(dose)} shots in its list, {shotCount[i]:g} in the plan table.")
        if abs(time.sum() - beamOnTime[i]) > 0.01 * beamOnTime[i]:
            print(f"Note: {identifiers[i]}: its shots add up to {60 * time.sum():.2f} min of beam-on time, "
                  f"the plan table gives {60 * beamOnTime[i]:.2f} min.")
        bed, nEff, tauFast, tauSlow = calculateBedEffective(totalDose[i], totalTime[i], dose, time, settings)
        for name, value in zip(('bed', 'nEff', 'tauEffFastHours', 'tauEffSlowHours'), (bed, nEff, tauFast, tauSlow)):
            columns[name][i] = value

    if without:
        print(f"Note: {len(without)} plan(s) have no shot list, and keep the plain A9 only: {', '.join(without)}.")
    unmatched = sorted(os.path.basename(path) for key, path in files.items() if key not in used)
    if unmatched:
        print(f"Note: no plan in the table is named like these shot lists: {', '.join(unmatched)}.")

    results['nEff'] = columns['nEff']
    results['tauEffFastHours'] = columns['tauEffFastHours']
    results['tauEffSlowHours'] = columns['tauEffSlowHours']
    results[bedColumn(settings['alphaBetaRatio'], 'nEff')] = columns['bed']
    results[sfedColumn(settings['alphaBetaRatio'], 'nEff')] = sfed(columns['bed'], settings['alphaBetaRatio'])

# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def run(settings):
    """Process the input file and return the results as a frame."""
    table, resolved = readPlans(settings['input'])

    def column(variableName, defaultUnit=None):
        position, unitDivisor = resolved[variableName]
        values = table.iloc[:, position]
        if defaultUnit is None:
            return toNumeric(values)
        return toHours(values, unitDivisor, settings[defaultUnit])

    totalDose = column('totalDose')
    beamOnTime = column('beamOnTime', 'beamOnTimeUnit')
    shotCount = column('shotCount')

    intervalHours = settings['defaultInterval'] / UNIT_DIVISORS['seconds']
    reconstructed = beamOnTime + (shotCount - 1) * intervalHours
    if 'totalTime' in resolved:
        stated = column('totalTime', 'totalTimeUnit')
        raw = table.iloc[:, resolved['totalTime'][0]]
        written = raw.notna() & (raw.astype(str).str.strip() != '')
        unreadable = written & stated.isna()
        if unreadable.any():
            print(f"Warning: {int(unreadable.sum())} totalTime value(s) are not numbers (a unit written in the "
                  f"cell, for instance); those rows are left blank.")
        rebuilt = int((~written & reconstructed.notna()).sum())
        if rebuilt:
            print(f"Note: {rebuilt} row(s) have no totalTime; it is rebuilt from beamOnTime, shotCount and "
                  f"the default interval.")
        totalTime = stated.where(written, reconstructed)
    else:
        totalTime = reconstructed

    earlier = [cell for cell in table.columns if not pd.isna(cell) and isBedColumn(cell)]
    if earlier:
        print(f"Note: {earlier} are earlier results; they are replaced, not carried over.")
    # Each name once: selecting a repeated name already brings every column of that name.
    if settings['carry'] == 'all':
        carried = list(dict.fromkeys(cell for cell in table.columns
                                     if not pd.isna(cell) and not isBedColumn(cell)))
    else:
        names = settings['carry'] if isinstance(settings['carry'], (list, tuple)) else str(settings['carry']).split(',')
        carried = list(dict.fromkeys(str(name).strip() for name in names if str(name).strip()))
        unknown = [name for name in carried if name not in list(table.columns)]
        if unknown:
            raise ValueError(f"Columns requested with --carry but not present: {unknown}")

    # A row is computed only when every quantity is there and makes sense: no
    # negative dose or time, at least one shot, and an overall time no shorter
    # than the beam-on time it contains.
    usable = (
        totalDose.notna() & beamOnTime.notna() & totalTime.notna()
        & shotCount.notna() & (shotCount > 0) & (shotCount == np.floor(shotCount)) & (totalTime >= 0)
        & (totalDose >= 0) & (beamOnTime >= 0) & (totalTime >= beamOnTime)
        & np.isfinite(totalDose) & np.isfinite(beamOnTime) & np.isfinite(totalTime)
    )
    if not usable.all():
        print(f"Warning: {int((~usable).sum())} row(s) lack a usable totalDose, "
              f"beamOnTime, totalTime or shotCount (missing, negative, a shotCount that "
              f"is not a whole number, or a totalTime shorter than the beam-on time) and "
              f"are left blank.")

    results = table.loc[:, carried].copy()
    results['totalTimeUsedHours'] = totalTime.where(usable)
    results['doseFraction'] = (totalDose / shotCount).where(usable)
    results['timeFractionHours'] = (beamOnTime / shotCount).where(usable)

    results[bedColumn(settings['alphaBetaRatio'])] = [
        calculateBed(totalDose[i], beamOnTime[i], totalTime[i], shotCount[i], settings)
        if usable[i] else np.nan
        for i in range(len(table))
    ]
    results[sfedColumn(settings['alphaBetaRatio'])] = sfed(results[bedColumn(settings['alphaBetaRatio'])],
                                                           settings['alphaBetaRatio'])
    if settings.get('shots'):
        print("Note: the nEff columns come from a newly developed method of BEDROCK, still under development "
              "and not yet published; it is not part of Jones & Hopewell (2019).")
        addEffective(results, table, resolved, totalDose, beamOnTime, totalTime, shotCount, usable, settings)

    return results


def defaultOutputPath(inputPath):
    """Sit the output next to the input, as <input>_with_BED.xlsx (or .csv/.tsv/.txt for a text input)."""
    stem, extension = os.path.splitext(inputPath)
    return f'{stem}_with_BED{extension if extension.lower() in (".csv", ".tsv", ".txt") else ".xlsx"}'


def parseArguments(argv=None):
    parser = argparse.ArgumentParser(
        description='BEDROCK approximated BED calculator (whole-plan estimate over n iso-centres).',
        epilog='A value not given here falls back to the config file, and then '
               'to the built-in defaults. The values in force are printed on every run.'
    )
    parser.add_argument('--config', default=DEFAULT_CONFIG_PATH,
                        help='YAML file holding the shared constants. '
                             "Pass '' to ignore it and use the built-in defaults.")
    parser.add_argument('--input',
                        help='Spreadsheet or CSV file with one row per plan.')
    parser.add_argument('--output',
                        help='File the results are written to (.xlsx, or .csv / .tsv). '
                             'Defaults to <input>_with_BED.xlsx.')
    parser.add_argument('--alphaBetaRatio', type=float,
                        help='alpha/beta ratio.')
    parser.add_argument('--partitionCoefficient', type=float,
                        help='c, weight of the slow repair component. '
                             'The fast partition is x = 1 / (1 + c).')
    parser.add_argument('--fastRepairHalfLife', type=float,
                        help='Fast repair half-life in hours.')
    parser.add_argument('--slowRepairHalfLife', type=float,
                        help='Slow repair half-life in hours.')
    parser.add_argument('--defaultInterval', type=float,
                        help='Beam-off time in seconds between iso-centres, used only '
                             'to rebuild a missing totalTime.')
    parser.add_argument('--beamOnTimeUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the beamOnTime column when its header carries no unit.')
    parser.add_argument('--totalTimeUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the totalTime column when its header carries no unit.')
    parser.add_argument('--carry',
                        help="Columns to carry into the output: 'all', or a comma "
                             "separated list. An existing BED column is never carried.")
    parser.add_argument('--shots',
                        help='Folder of shot lists, one file per plan named by its identifier, one row per '
                             'shot (doseContribution, timeFraction). Adds A9 with effective n and times.')
    parser.add_argument('--timeFractionUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the shot lists\' timeFraction column when its header carries no unit.')


    parsed = vars(parser.parse_args(argv))
    configPath = parsed.pop('config')
    configValues, misspelt = loadConfig(configPath, set(DEFAULTS))

    settings = applyPrecedence(parsed, configValues, configPath, misspelt)
    if not settings['output']:
        settings['output'] = defaultOutputPath(settings['input'])
    return settings


def main(argv=None):
    settings = parseArguments(argv)

    partitionCoefficient = settings['partitionCoefficient']

    print()
    print(f'BEDROCK {__version__} - Biologically Effective Dose Research & Open Computation Kit')
    print('Module: Approximated BED (whole-plan estimate, equation A9)')
    print()
    print(f"Input          : {settings['input']}")
    print(f"Output         : {settings['output']}")
    print(f"Config         : {settings['configPath'] or 'not found, using built-in defaults'}")
    if settings['configMisspelt']:
        print(f"Config         : ignored, no such setting in the kit: "
              f"{', '.join(settings['configMisspelt'])}")
    print(f"alpha/beta     : {settings['alphaBetaRatio']}")
    print(f"BED unit       : {bedUnit(settings['alphaBetaRatio'])}")
    print(f"c              : {partitionCoefficient} "
          f"(x = {1 / (1 + partitionCoefficient):.6f})")
    print(f"Fast half-life : {settings['fastRepairHalfLife']} hours "
          f"(muFast = {repairCoefficient(settings['fastRepairHalfLife']):.6f} 1/hour)")
    print(f"Slow half-life : {settings['slowRepairHalfLife']} hours "
          f"(muSlow = {repairCoefficient(settings['slowRepairHalfLife']):.6f} 1/hour)")
    print(f"Default gap    : {settings['defaultInterval']} seconds")
    if settings.get('shots'):
        print(f"Shot lists     : {settings['shots']}")
    print()

    results = run(settings)
    ambiguousSeparatorWarning()
    writeTable(results, settings['output'])

    print()
    print(f"Done. {len(results)} rows saved to {settings['output']}")
    print(citation(settings))
    return 0


def report(argv=None):
    """Run main, turning an input problem into a plain sentence.

    A traceback tells whoever wrote the file nothing it can act on, and this is
    read by people who did not write it.  Anything unexpected still raises.
    """
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, 'reconfigure'):
            # Through a pipe Python writes in the computer's code page, which may
            # lack a character of a file name; that character is escaped instead.
            stream.reconfigure(errors='backslashreplace')
    try:
        return main(argv)
    except (ValueError, OSError) as problem:
        print()
        print(f'Could not finish: {problem}')
        return 1


if __name__ == '__main__':
    sys.exit(report())
