#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BEDROCK - Biologically Effective Dose Research & Open Computation Kit
Module: Voxel BED (multi-shot / protracted delivery at a single voxel)

Calculates the biologically effective dose accumulated at one voxel that is
irradiated by a sequence of shots (fractions), each delivered over a finite
beam-on time and separated by an interval during which incomplete repair takes
place.  A bi-exponential repair model with a fast and a slow component is used.

    BED = D_total + (1 / (alpha/beta)) * phiWeighted * sum(doseFraction^2)

    phiWeighted = (phi21(muFast) + c * phi21(muSlow)) / (1 + c)

phi21 is equation (21) of Millar & Canney (1993).  Its interaction term raises
phi, and it is damped over the time from the end of the earlier shot to the
start of the later one, accumulated over every shot and gap in between.  The
transcription is verified against their equation (28) to 16 significant figures
and against the limits they state.  See TERMINOLOGY.md.

Method as described in:
  Millar WT, Canney PA. Derivation and Application of Equations Describing the
  Effects of Fractionated Protracted Irradiation, Based on Multiple and
  Incomplete Repair Processes. Part I. Derivation of Equations.
  International Journal of Radiation Biology. 1993;64(3):275-91.
  doi:10.1080/09553009314551431

Standalone usage:
    python bedrockVoxel.py                          # uses the defaults below
    python bedrockVoxel.py --input ./input --output results.xlsx
    python bedrockVoxel.py --alphaBetaRatio 3.0 --defaultInterval 600

Input:  one file per voxel/case (a folder of them, or a single file), as .xlsx,
        .xls, .csv or .tsv - the format makes no difference to how it is read.  Each
        holds one row per shot, in delivery order.  An interval written on one
        shot carries down to the shots below it until another is written, so a
        gap that never changes need only be given once; without any, the
        default interval is used.  The columns are located by
        their header names, so column order and any leading index column or
        title rows do not matter.  Recognised names are listed in
        COLUMN_ALIASES below; a trailing unit token in the header
        (e.g. "interval_sec", "timeFraction_min") overrides the default unit.

Output: one row per input file. The BED column carries the unit it was
        obtained at, as in 'BED_Gy2p47' (p for the decimal point, so that the
        name is a valid SPSS variable name); beside it is the single-fraction
        equivalent dose, 'SFED_Gy_ab2p47', in Gy.

Three references are due when this module is reused for future studies: the
paper in which its method was used, the paper its equation comes from, and the
software.  All three are in the CITATION block below, and are printed when a
run finishes.
A fourth is due when the default constants are used: their source, Pop et al.
(2000), which a run on those constants prints as the fourth entry.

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
   Sozer A, Sahin MC, Sozer B, Sozer E, Bayik P, Tokgoz N, Emmez H, Kaymaz M,
   Yaman ME. Radioneuromodulation of nucleus accumbens for addiction: the first
   animal study. World Neurosurgery. 2024;191:e779-e791.
   doi:10.1016/j.wneu.2024.09.043

2. The method it implements, equation 21 of:
   Millar WT, Canney PA. Derivation and application of equations describing the
   effects of fractionated protracted irradiation, based on multiple and
   incomplete repair processes. Part I. Derivation of equations.
   Int J Radiat Biol. 1993;64(3):275-91. doi:10.1080/09553009314551431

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

    # Gap for shots above the first one that states an interval, and for every
    # shot of a file that states none (a stated interval carries down)
    'defaultInterval': 3.5,        # seconds

    # Units assumed for time columns that carry no explicit unit token
    'timeFractionUnit': 'minutes',
    'intervalUnit': 'seconds',

    # I/O
    'input': './input',
    'output': './bedrockVoxelResults.xlsx',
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
    # doseFraction: physical dose delivered by one shot (Gy)
    'dosefraction': 'doseFraction',
    'dose': 'doseFraction',
    'shotdose': 'doseFraction',
    'fractiondose': 'doseFraction',
    'dosepershot': 'doseFraction',
    'd': 'doseFraction',

    # timeFraction: beam-on time of one shot
    'timefraction': 'timeFraction',
    'deltat': 'timeFraction',
    'shotduration': 'timeFraction',
    'shottime': 'timeFraction',
    'fractiontime': 'timeFraction',
    'beamontime': 'timeFraction',
    'irradiationtime': 'timeFraction',
    'exposuretime': 'timeFraction',

    # interval: gap that separates this shot from the neighbouring one
    'interval': 'interval',
    'gap': 'interval',
    'intershotinterval': 'interval',
    'timebetweenshots': 'interval',
    'restinterval': 'interval',
}

REQUIRED_COLUMNS = ['doseFraction', 'timeFraction']

# Headers of a file with one row per plan, as bedrockApproximatedBed.py reads
# it: the number of iso-centres and the overall time.  A voxel file has no use
# for them, so a file that has one was most likely put in the wrong folder.
PLAN_HEADERS = {'numberofshots', 'numberofisocentres', 'numberofisocenters', 'shotcount', 'nshots',
                'totaltime', 'overalltime', 'overalltreatmenttime', 'totaltreatmenttime', 'sessiontime'}

# Headers that name a case or a plan.  One value throughout is harmless; a
# different one on different rows means the rows are cases or plans, as in a
# single-shot table, not the shots of one voxel.
CASE_HEADERS = {'caseid', 'case', 'patientid', 'patid', 'planid', 'planname', 'recordid'}

# Divisors that convert a value expressed in the given unit into hours
UNIT_DIVISORS = {
    's': 3600.0, 'sec': 3600.0, 'secs': 3600.0, 'second': 3600.0, 'seconds': 3600.0,
    'min': 60.0, 'mins': 60.0, 'minute': 60.0, 'minutes': 60.0,
    'h': 1.0, 'hr': 1.0, 'hrs': 1.0, 'hour': 1.0, 'hours': 1.0,
}

# ---------------------------------------------------------------------------
# File access - spreadsheets and delimited text go through the same path
# ---------------------------------------------------------------------------

TABLE_EXTENSIONS = ('.xlsx', '.xlsm', '.xls', '.csv', '.tsv', '.txt')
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


def splitUnitToken(name):
    """Split a trailing unit token off a header.

    'interval_sec' -> ('interval', 3600.0); 'interval' -> ('interval', None).
    """
    tokens = [token for token in re.split(r'[^A-Za-z0-9]+', str(name).strip()) if token]
    if len(tokens) > 1 and tokens[-1].lower() == 'gy':           # 'Dose (Gy)': the unit of a dose, nothing to convert
        return ''.join(tokens[:-1]), None
    if len(tokens) > 1 and tokens[-1].lower() in UNIT_DIVISORS:
        return ''.join(tokens[:-1]), UNIT_DIVISORS[tokens[-1].lower()]
    return ''.join(tokens), None


def isBedColumn(name):
    """True for a column a calculator wrote, rather than one it should read: a header whose first
    word is BED or SFED, as any of the three modules writes it ('BED_Gy2p47', 'SFED_Dose_Gy_ab3')."""
    return re.split(r'[^A-Za-z0-9]+', str(name).strip())[0].lower() in ('bed', 'sfed')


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
            print(f"  Note: '{headerCells[resolved[variableName][0]]}' and '{cell}' both give {variableName}; "
                  f"the first is used.")
    return resolved


def toHours(values, unitDivisor, defaultUnit):
    """Convert a column of times to hours, honouring an explicit unit token."""
    divisor = unitDivisor if unitDivisor is not None else UNIT_DIVISORS[defaultUnit]
    return toNumeric(values) / divisor


def readShots(filePath, settings, verbose=True):
    """Read one voxel file and return its shots as a tidy frame, times in hours."""
    raw = readSourceTable(filePath)

    headerRow = findHeaderRow(raw)
    if headerRow is None:
        raise ValueError(
            f"{os.path.basename(filePath)}: no recognisable header row found. "
            f"Expected at least one of {sorted(set(COLUMN_ALIASES.values()))}."
        )

    headerCells = list(raw.iloc[headerRow])
    resolved = resolveColumns(headerCells)

    # A results file can satisfy the aliases by accident -- an approximated-BED
    # output carries both doseFraction and BeamonTime -- and would then yield a
    # number that means nothing.  Its BED column is what gives it away.
    results = [cell for cell in headerCells if not pd.isna(cell) and isBedColumn(cell)]
    if results:
        raise ValueError(
            f'{os.path.basename(filePath)}: this looks like a results file, not '
            f'an input; it already has a BED column ({results[0]}).'
        )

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

    # Its rows are still computed as shots; the reader decides.
    planColumns = [str(cell) for cell in headerCells
                   if not pd.isna(cell) and normalizeName(splitUnitToken(cell)[0]) in PLAN_HEADERS]
    if planColumns:
        print(f"  Warning: {os.path.basename(filePath)} has plan-level columns ({', '.join(planColumns)}), "
              f"but a voxel file holds one row per shot, in delivery order. Its rows are computed as "
              f"shots; check that this file belongs in the voxel folder.")
    for position, cell in enumerate(headerCells):
        if pd.isna(cell) or normalizeName(cell) not in CASE_HEADERS:
            continue
        named = raw.iloc[headerRow + 1:, position].dropna().astype(str).str.strip()
        if named[named != ''].nunique() > 1:
            print(f"  Warning: {os.path.basename(filePath)}: its {cell} column names more than one case or plan, "
                  f"but a voxel file holds the shots of one voxel. Its rows are computed as shots of one voxel; "
                  f"check that this file belongs in the voxel folder.")

    if verbose:
        detected = ', '.join(
            f"{name} <- '{headerCells[position]}'" for name, (position, _) in resolved.items()
        )
        print(f"  detected columns: {detected}")
    if 'interval' not in resolved:
        print(f"  Note: no interval column; every gap is the default, {settings['defaultInterval']:g} s.")
    used = {position for position, _ in resolved.values()}
    unread = [str(cell) for position, cell in enumerate(headerCells)
              if position not in used and not pd.isna(cell)
              and any(word in normalizeName(cell) for word in ('interval', 'gap', 'pause', 'delay', 'time', 'duration'))]
    if unread:
        print(f"  Warning: {', '.join(map(repr, unread))} not read: the name or its unit is not one BEDROCK knows "
              f"(COLUMN_ALIASES in this module lists the names, TERMINOLOGY.md the units).")

    body = raw.iloc[headerRow + 1:].reset_index(drop=True)

    dosePosition, _ = resolved['doseFraction']
    timePosition, timeUnitDivisor = resolved['timeFraction']

    def writtenIn(cells):
        return cells.notna() & (cells.astype(str).str.strip() != '')

    rawDose = body.iloc[:, dosePosition]
    rawTime = body.iloc[:, timePosition]
    shots = pd.DataFrame({
        'doseFraction': toNumeric(rawDose),
        'timeFraction': toHours(rawTime, timeUnitDivisor, settings['timeFractionUnit']),
    })
    intervalStated = pd.Series(False, index=shots.index)
    intervalUnreadable = pd.Series(False, index=shots.index)

    defaultIntervalHours = settings['defaultInterval'] / UNIT_DIVISORS['seconds']
    if 'interval' in resolved:
        intervalPosition, intervalUnitDivisor = resolved['interval']
        rawInterval = body.iloc[:, intervalPosition]
        interval = toHours(rawInterval, intervalUnitDivisor, settings['intervalUnit'])
        intervalStated = interval.notna()
        intervalUnreadable = writtenIn(rawInterval) & interval.isna()
        # An interval given for one shot carries on until a new one is stated;
        # anything still missing falls back to the default.
        shots['interval'] = interval.ffill().fillna(defaultIntervalHours)
    else:
        shots['interval'] = defaultIntervalHours

    # A dose that is not a number ('12.5 Gy'), or a row with a beam-on time or a
    # gap but no dose, is a shot the file meant to give: dropping it would change
    # the plan without a word, so the file is refused and the rows named.  Rows
    # with none of the three, such as notes or blank lines, are passed over.
    # A beam-on time or a gap that is written but is not a number ('20 min') is
    # refused the same way: a gap would otherwise take the one above it, or the
    # default, and change the BED without a word.
    # A row labelled as a total or a sum would add its dose a second time.
    written = writtenIn(rawDose)
    unreadable = written & shots['doseFraction'].isna()
    timeUnreadable = writtenIn(rawTime) & shots['timeFraction'].isna()
    doseless = ~written & (shots['timeFraction'].notna() | intervalStated)
    summary = body.apply(lambda row: any(normalizeName(cell) in ('total', 'totals', 'sum', 'toplam')
                                         for cell in row if isinstance(cell, str)), axis=1)
    if (unreadable | timeUnreadable | intervalUnreadable | doseless | summary).any():
        rows = lambda mask: ', '.join(str(headerRow + 2 + i) for i in shots.index[mask])
        problems = []
        if unreadable.any():
            problems.append(f"a dose that is not a number in row {rows(unreadable)}")
        if timeUnreadable.any():
            problems.append(f"a beam-on time that is not a number in row {rows(timeUnreadable)}")
        if intervalUnreadable.any():
            problems.append(f"a gap that is not a number in row {rows(intervalUnreadable)}")
        if doseless.any():
            problems.append(f"a beam-on time or gap but no dose in row {rows(doseless)}")
        if summary.any():
            problems.append(f"a total or sum in row {rows(summary)}; keep one row per shot")
        raise ValueError(f"{os.path.basename(filePath)}: {' and '.join(problems)}.")

    shots = shots.dropna(subset=['doseFraction']).reset_index(drop=True)
    if shots.empty:
        raise ValueError(f"{os.path.basename(filePath)}: no shots with a dose value.")

    # A shot with a dose but no beam-on time would turn the whole voxel into NaN,
    # and a negative value into a number that means nothing; either is reported.
    bad = shots['timeFraction'].isna() | (shots[['doseFraction', 'timeFraction', 'interval']] < 0).any(axis=1) \
        | ~np.isfinite(shots[['doseFraction', 'timeFraction', 'interval']]).all(axis=1)
    if bad.any():
        numbers = ', '.join(str(n) for n in shots.index[bad] + 1)
        raise ValueError(
            f"{os.path.basename(filePath)}: shot {numbers} (counting the rows that have a "
            f"dose) has a missing or negative beam-on time, or a negative dose or interval."
        )

    return shots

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


def meanDecaySeries(muT):
    """(1 - exp(-x)) / x for a small x = mu * time, by its series.

    1 - x/2 + x^2/6 - x^3/24 + x^4/120; the first term left out, x^5/720, is
    below 1e-17 where this is used.  meanDecaySeries(0) is 1.
    """
    return 1 - muT / 2 + muT ** 2 / 6 - muT ** 3 / 24 + muT ** 4 / 120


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


def startTimes(timeFraction, interval):
    """Initiation time of each shot, taking interval[i] as the pause after shot i."""
    times = [0.0]
    for i in range(len(timeFraction) - 1):
        times.append(times[-1] + timeFraction[i] + interval[i])
    return np.array(times)


def phi21(shots, mu):
    """Dose-protraction factor for one repair component, equation (21).

    The first term is the loss of effect within each shot.  The second term is
    the interaction between a shot and every shot that preceded it: it raises
    phi, and is damped by the repair that took place over the time from the end
    of the earlier shot to the start of the later one.

    A shot shorter than SERIES_BELOW / mu (about a second for the fast component)
    takes the series forms of the same terms; a shot of zero duration is then the
    instantaneous limit rather than a division by zero.
    """
    doseFraction = shots['doseFraction'].to_numpy(dtype=float)
    timeFraction = shots['timeFraction'].to_numpy(dtype=float)
    interval = shots['interval'].to_numpy(dtype=float)
    times = startTimes(timeFraction, interval)

    short = mu * timeFraction < SERIES_BELOW

    numerator = 0.0
    for j in range(len(doseFraction)):
        if short[j]:
            withinShot = (doseFraction[j] ** 2) * (mu / 2) * phiSeries(mu * timeFraction[j])
        else:
            withinShot = (doseFraction[j] ** 2) * (
                (timeFraction[j] - (1 / mu) * (1 - np.exp(-mu * timeFraction[j])))
                / (timeFraction[j] ** 2)
            )

        betweenShots = 0.0
        for i in range(j):
            elapsed = times[j] - times[i] - timeFraction[i]
            if short[i] or short[j]:
                betweenShots += (
                    doseFraction[i] * doseFraction[j] * np.exp(-mu * elapsed) * mu
                    * meanDecay(mu * timeFraction[i]) * meanDecay(mu * timeFraction[j])
                )
            else:
                betweenShots += (
                    doseFraction[i] * doseFraction[j] * np.exp(-mu * elapsed)
                    * (1 - np.exp(-mu * timeFraction[i]))
                    * (1 - np.exp(-mu * timeFraction[j]))
                    / (mu * timeFraction[i] * timeFraction[j])
                )

        numerator += withinShot + betweenShots

    denominator = float((doseFraction ** 2).sum())
    if denominator == 0:
        return 0.0
    return (2 / mu) * numerator / denominator


def meanDecay(muT):
    """(1 - exp(-x)) / x, by its series below SERIES_BELOW."""
    return meanDecaySeries(muT) if muT < SERIES_BELOW else (1 - np.exp(-muT)) / muT


def calculateBed(shots, settings):
    """BED accumulated at the voxel over the whole shot sequence, in Gy(alpha/beta)."""
    muFast = repairCoefficient(settings['fastRepairHalfLife'])
    muSlow = repairCoefficient(settings['slowRepairHalfLife'])
    partitionCoefficient = settings['partitionCoefficient']

    phiWeighted = (
        (phi21(shots, muFast) + partitionCoefficient * phi21(shots, muSlow))
        / (1 + partitionCoefficient)
    )

    totalDose = shots['doseFraction'].sum()
    sumSquaredDose = shots['doseFraction'].pow(2).sum()
    return totalDose + (1 / settings['alphaBetaRatio']) * phiWeighted * sumSquaredDose

# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def collectInputFiles(inputPath):
    """Return the input files to process, whether a folder or a file was given."""
    if os.path.isdir(inputPath):
        names = sorted(
            name for name in os.listdir(inputPath)
            if name.lower().endswith(TABLE_EXTENSIONS) and not name.startswith('~$')
        )
        return [os.path.join(inputPath, name) for name in names]
    if os.path.isfile(inputPath):
        return [inputPath]
    raise FileNotFoundError(f"Input path does not exist: {inputPath}")


def run(settings):
    """Process every input file and return the results as a frame."""
    inputFiles = collectInputFiles(settings['input'])
    if not inputFiles:
        raise FileNotFoundError(
            f"No {', '.join(TABLE_EXTENSIONS)} files found in {settings['input']}"
        )

    # A folder is likely to hold results files alongside the inputs, so one
    # unreadable file there is skipped rather than allowed to end the run.
    # A file named explicitly is meant to be read, so its error is raised.
    scanningFolder = os.path.isdir(settings['input'])

    results = []
    skipped = []
    for filePath in inputFiles:
        recordId = os.path.splitext(os.path.basename(filePath))[0]
        print(f"Processing {recordId}")
        try:
            shots = readShots(filePath, settings)
        except ValueError as error:
            if not scanningFolder:
                raise
            print(f"  skipped: {error}")
            skipped.append(os.path.basename(filePath))
            continue
        results.append({
            'recordId': recordId,
            'shotCount': len(shots),
            'totalDose': shots['doseFraction'].sum(),
            'totalBeamOnTimeHours': shots['timeFraction'].sum(),
            bedColumn(settings['alphaBetaRatio']): calculateBed(shots, settings),
        })
        results[-1][sfedColumn(settings['alphaBetaRatio'])] = float(
            sfed(results[-1][bedColumn(settings['alphaBetaRatio'])], settings['alphaBetaRatio']))

    if not results:
        raise ValueError(describeEmptyFolder(settings))
    if skipped:
        # Said once more at the end, where it cannot scroll out of sight: a case
        # missing from the results is easy not to notice.
        print(f"\nWarning: {len(skipped)} of {len(inputFiles)} files skipped ({', '.join(skipped)}); "
              f"their cases are not in the results.")
    return pd.DataFrame(results)


def describeEmptyFolder(settings):
    """Say why nothing was read, and where the files probably are.

    Voxel input is a folder of per-case files, so it is easy to name the folder
    that contains that folder.  The scan does not recurse -- it should not go
    wandering through a directory tree on its own -- but when it finds nothing it
    is worth looking one level down before giving up on the user's behalf.
    """
    inputPath = settings['input']
    message = f'No readable voxel file found in {inputPath}'

    if not os.path.isdir(inputPath):
        return message

    for name in sorted(os.listdir(inputPath)):
        folder = os.path.join(inputPath, name)
        if not os.path.isdir(folder):
            continue
        readable = 0
        for filePath in collectInputFiles(folder):
            try:
                readShots(filePath, settings, verbose=False)
                readable += 1
            except (ValueError, OSError):
                pass
        if readable:
            message += (f'\n  {folder} holds {readable} that can be read'
                        f' - did you mean that folder?')

    return message


def parseArguments(argv=None):
    parser = argparse.ArgumentParser(
        description='BEDROCK voxel BED calculator (multi-shot, incomplete repair).',
        epilog='A value not given here falls back to the config file, and then '
               'to the built-in defaults. The values in force are printed on every run.'
    )
    parser.add_argument('--config', default=DEFAULT_CONFIG_PATH,
                        help='YAML file holding the shared constants. '
                             "Pass '' to ignore it and use the built-in defaults.")
    parser.add_argument('--input',
                        help='Spreadsheet or CSV file, or a folder of them, one per voxel/case.')
    parser.add_argument('--output',
                        help='File the results are written to (.xlsx, or .csv / .tsv).')
    parser.add_argument('--alphaBetaRatio', type=float,
                        help='alpha/beta ratio.')
    parser.add_argument('--partitionCoefficient', type=float,
                        help='c, weight of the slow repair component.')
    parser.add_argument('--fastRepairHalfLife', type=float,
                        help='Fast repair half-life in hours.')
    parser.add_argument('--slowRepairHalfLife', type=float,
                        help='Slow repair half-life in hours.')
    parser.add_argument('--defaultInterval', type=float,
                        help='Interval in seconds for the shots above the first stated interval, '
                             'or for all shots of a file that states none.')
    parser.add_argument('--timeFractionUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the timeFraction column when its header carries no unit.')
    parser.add_argument('--intervalUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the interval column when its header carries no unit.')

    parsed = vars(parser.parse_args(argv))
    configPath = parsed.pop('config')
    configValues, misspelt = loadConfig(configPath, set(DEFAULTS))

    return applyPrecedence(parsed, configValues, configPath, misspelt)


def main(argv=None):
    settings = parseArguments(argv)

    print()
    print(f'BEDROCK {__version__} - Biologically Effective Dose Research & Open Computation Kit')
    print('Module: Voxel BED (multi-shot, incomplete repair)')
    print()
    print(f"Input          : {settings['input']}")
    print(f"Output         : {settings['output']}")
    print(f"Config         : {settings['configPath'] or 'not found, using built-in defaults'}")
    if settings['configMisspelt']:
        print(f"Config         : ignored, no such setting in the kit: "
              f"{', '.join(settings['configMisspelt'])}")
    print(f"alpha/beta     : {settings['alphaBetaRatio']}")
    print(f"BED unit       : {bedUnit(settings['alphaBetaRatio'])}")
    print(f"c              : {settings['partitionCoefficient']}")
    print(f"Fast half-life : {settings['fastRepairHalfLife']} hours "
          f"(muFast = {repairCoefficient(settings['fastRepairHalfLife']):.6f} 1/hour)")
    print(f"Slow half-life : {settings['slowRepairHalfLife']} hours "
          f"(muSlow = {repairCoefficient(settings['slowRepairHalfLife']):.6f} 1/hour)")
    print(f"Default gap    : {settings['defaultInterval']} seconds")
    print()

    results = run(settings)
    ambiguousSeparatorWarning()
    writeTable(results, settings['output'])

    print()
    print(results.to_string(index=False))
    print()
    print(f"Done. Results saved to {settings['output']}")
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
