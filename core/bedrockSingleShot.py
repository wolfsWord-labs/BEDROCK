#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BEDROCK - Biologically Effective Dose Research & Open Computation Kit
Module: Single-shot BED (one continuous, protracted exposure)

Calculates the biologically effective dose of a single uninterrupted exposure
delivered over a finite beam-on time, during which repair is already taking
place.  A bi-exponential repair model with a fast and a slow component is used.

    BED = dose + (dose^2 / (alpha/beta)) * phiWeighted

    phiWeighted = (phi(muFast) + c * phi(muSlow)) / (1 + c)
    phi(mu)     = (2 / (mu * T)) * (1 - (1 - exp(-mu * T)) / (mu * T))

with T the beam-on time in hours.  As T approaches zero phi approaches 1 and the
expression collapses to the classic instantaneous BED.  For mu * T below 1e-3
(at the default constants an exposure under about a second for the fast
component, about eleven seconds for the slow one) phi is taken from its series,
where the closed form would lose digits.

Method as described by the 27th equation in:
  Millar WT, Canney PA. Derivation and Application of Equations Describing the
  Effects of Fractionated Protracted Irradiation, Based on Multiple and
  Incomplete Repair Processes. Part I. Derivation of Equations.
  International Journal of Radiation Biology. 1993;64(3):275-91.
  doi:10.1080/09553009314551431

Standalone usage:
    python bedrockSingleShot.py --input cases.xlsx
    python bedrockSingleShot.py --input cases.xlsx --output cases_with_BED.xlsx
    python bedrockSingleShot.py --input cases.xlsx --alphaBetaRatio 3.0

Input:  a single file, one row per case, as .xlsx, .xls, .csv or .tsv - the format
        makes no difference to how it is read.  The columns are located by their
        header names, so column order and any title rows above the header do not
        matter.  Recognised names are listed in COLUMN_ALIASES below; a trailing
        unit token in the header (e.g. "beamOnTime_sec") overrides the default
        unit.  Every column whose header starts with "dose" (but not a dose
        rate or a unit column) is treated as a physical dose to be evaluated,
        and gets its own BED column in the output.  All remaining columns are
        carried over unchanged and in their order; BED columns of an earlier run
        are replaced.

Output: the input table plus, per dose column, a BED column carrying the
        unit it was obtained at, as in 'BED_Dose_1_Gy2p47' (p for the decimal
        point, so that the name is a valid SPSS variable name), and beside it
        the single-fraction equivalent dose, 'SFED_Dose_1_Gy_ab2p47', in Gy.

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
   Sozer A, Cahill J, Waterworth A, Bhattacharyya D. Beyond the physical dose:
   implications of biologically effective dose variations in the stereotactic
   radiosurgical treatment of trigeminal neuralgia. J Neurosurg.
   2026;144:1134-1144. doi:10.3171/2025.8.JNS251168

2. The method it implements, equation 27 of:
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

    # Unit assumed for beamOnTime when its header carries no unit token
    'beamOnTimeUnit': 'minutes',

    # I/O
    'input': './input.xlsx',
    'output': None,                # defaults to <input>_with_BED.xlsx
    'carry': 'all',                # 'all', or a comma separated list of columns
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
    # recordId: whatever identifies the case in this row
    'patientid': 'recordId',
    'recordid': 'recordId',
    'caseid': 'recordId',
    'case': 'recordId',
    'id': 'recordId',
    'name': 'recordId',
    'label': 'recordId',
    'subject': 'recordId',
    'patid': 'recordId',
    'planid': 'recordId',
    'planname': 'recordId',

    # beamOnTime: duration of the single continuous exposure
    'beamontime': 'beamOnTime',
    'beamon': 'beamOnTime',
    'irradiationtime': 'beamOnTime',
    'exposuretime': 'beamOnTime',
    'treatmenttime': 'beamOnTime',
    'deliverytime': 'beamOnTime',
    'shotduration': 'beamOnTime',
}

REQUIRED_COLUMNS = ['beamOnTime']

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


def isDoseColumn(name):
    """True for a header that names a physical dose to be evaluated: one starting with 'dose', or d1, d2, ...;
    not a dose-rate or a unit ('DoseRate', 'dose_unit')."""
    words = [word.lower() for word in re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+', str(name))]
    if {'rate', 'rates', 'unit', 'units'} & set(words):
        return False
    normalized = normalizeName(name)
    return normalized.startswith('dose') or re.fullmatch(r'd\d+', normalized) is not None


def isBedColumn(name):
    """True for a BED or SFED column a calculator wrote, at whatever alpha/beta ratio.

    Recognised so that re-running on an earlier output replaces the old result
    instead of leaving two BED columns side by side.
    """
    return re.split(r'[^A-Za-z0-9]+', str(name).strip())[0].lower() in ('bed', 'sfed')


def isKnownHeaderCell(cell):
    """True when a cell looks like one of the headers this module understands."""
    if pd.isna(cell):
        return False
    baseName, _ = splitUnitToken(cell)
    return normalizeName(baseName) in COLUMN_ALIASES or isDoseColumn(cell)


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
        if isDoseColumn(cell):
            continue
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


def readCases(filePath, verbose=True):
    """Read the input file and promote its detected header row.

    Returns (table, resolved, doseColumns) with table indexed by header label.
    """
    raw = readSourceTable(filePath)

    headerRow = findHeaderRow(raw)
    if headerRow is None:
        raise ValueError(
            f"{os.path.basename(filePath)}: no recognisable header row found. "
            f"Expected a beamOnTime column and at least one dose column."
        )

    headerCells = list(raw.iloc[headerRow])
    resolved = resolveColumns(headerCells)
    doseColumns = [cell for cell in headerCells if isDoseColumn(cell)]

    missing = [name for name in REQUIRED_COLUMNS if name not in resolved]
    if missing:
        raise ValueError(
            f"{os.path.basename(filePath)}: could not locate {missing} among the "
            f"headers {[c for c in headerCells if not pd.isna(c)]}."
        )
    otherUnit = [str(cell) for cell in doseColumns
                 if re.split(r'[^A-Za-z0-9]+', str(cell).strip().lower().rstrip(')'))[-1] in ('cgy', 'mgy')]
    if otherUnit:
        raise ValueError(
            f"{os.path.basename(filePath)}: {', '.join(map(repr, otherUnit))} is not in Gy. BEDROCK takes "
            f"doses in Gy; convert the column, or give it a header without the unit."
        )
    if not doseColumns:
        raise ValueError(
            f"{os.path.basename(filePath)}: no dose column found. A dose column is "
            f"any column whose header starts with 'dose', other than a dose rate or a unit."
        )
    # Two dose columns of the same name could not be told apart in the results.
    repeated = sorted({str(cell) for cell in doseColumns if doseColumns.count(cell) > 1})
    if repeated:
        raise ValueError(
            f"{os.path.basename(filePath)}: more than one column is named {', '.join(map(repr, repeated))}. "
            f"Give each dose column its own name, such as Dose_1 and Dose_2."
        )
    # Names that differ only in spaces or signs ('Dose 1', 'Dose_1') give the same
    # BED column, and the second result would overwrite the first.
    byResult = {}
    for cell in doseColumns:
        byResult.setdefault(bedColumn(1, cell), []).append(str(cell))
    clashing = [names for names in byResult.values() if len(names) > 1]
    if clashing:
        raise ValueError(
            f"{os.path.basename(filePath)}: the dose columns {' and '.join(map(repr, clashing[0]))} would give "
            f"BED columns of the same name. Rename one so that they differ in a letter or a digit."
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
        print(f"Detected doses     : {doseColumns}")

    return table, resolved, doseColumns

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
    """Dose-protraction factor for one repair component, for an exposure of this time in hours.

    Returns 1 for an instantaneous exposure, which is the limit of the expression
    as the time approaches zero, and tends to 0 as the exposure is drawn out.
    """
    muT = mu * time
    if muT < SERIES_BELOW:
        return phiSeries(muT)
    return (2 / muT) * (1 - (1 - np.exp(-muT)) / muT)


def calculateBed(beamOnTime, dose, settings):
    """BED of one continuous exposure, in Gy(alpha/beta). beamOnTime is in hours."""
    muFast = repairCoefficient(settings['fastRepairHalfLife'])
    muSlow = repairCoefficient(settings['slowRepairHalfLife'])
    partitionCoefficient = settings['partitionCoefficient']

    phiWeighted = (
        (phi(muFast, beamOnTime) + partitionCoefficient * phi(muSlow, beamOnTime))
        / (1 + partitionCoefficient)
    )
    return dose + (dose ** 2 / settings['alphaBetaRatio']) * phiWeighted

# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def run(settings):
    """Process the input file and return the results as a frame."""
    table, resolved, doseColumns = readCases(settings['input'])

    beamOnPosition, beamOnUnitDivisor = resolved['beamOnTime']
    beamOnTimeHours = toHours(table.iloc[:, beamOnPosition], beamOnUnitDivisor,
                              settings['beamOnTimeUnit'])

    earlier = [cell for cell in table.columns if not pd.isna(cell) and isBedColumn(cell)]
    if earlier:
        print(f"Note: {earlier} are earlier results; they are replaced, not carried over.")
    # Every column but earlier results, in the order the input has them.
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

    results = table.loc[:, carried].copy()
    unreadable = {}
    for doseColumn in doseColumns:
        raw = table.loc[:, doseColumn]
        results[doseColumn] = toNumeric(raw)
        written = raw.notna() & (raw.astype(str).str.strip() != '')
        unreadable[doseColumn] = int((written & results[doseColumn].isna()).sum())

    timeUsable = beamOnTimeHours.notna() & np.isfinite(beamOnTimeHours) & (beamOnTimeHours >= 0)
    for doseColumn in doseColumns:
        dose = results[doseColumn]
        if unreadable[doseColumn]:
            print(f"Warning: {unreadable[doseColumn]} value(s) of {doseColumn} are not numbers (a unit "
                  f"written in the cell, for instance) and are left blank.")
        usable = timeUsable & dose.notna() & np.isfinite(dose) & (dose >= 0)
        bed = [calculateBed(time, value, settings) if ok else np.nan
               for time, value, ok in zip(beamOnTimeHours, dose, usable)]
        results[bedColumn(settings['alphaBetaRatio'], doseColumn)] = bed
        results[sfedColumn(settings['alphaBetaRatio'], doseColumn)] = sfed(bed, settings['alphaBetaRatio'])
        blank = int((dose.notna() & ~usable).sum())
        if blank:
            print(f"Warning: {blank} value(s) of {doseColumn} have no usable beamOnTime, or a "
                  f"negative dose or time, and are left blank.")

    return results


def defaultOutputPath(inputPath):
    """Sit the output next to the input, as <input>_with_BED.xlsx (or .csv/.tsv/.txt for a text input)."""
    stem, extension = os.path.splitext(inputPath)
    return f'{stem}_with_BED{extension if extension.lower() in (".csv", ".tsv", ".txt") else ".xlsx"}'


def parseArguments(argv=None):
    parser = argparse.ArgumentParser(
        description='BEDROCK single-shot BED calculator (one continuous exposure).',
        epilog='A value not given here falls back to the config file, and then '
               'to the built-in defaults. The values in force are printed on every run.'
    )
    parser.add_argument('--config', default=DEFAULT_CONFIG_PATH,
                        help='YAML file holding the shared constants. '
                             "Pass '' to ignore it and use the built-in defaults.")
    parser.add_argument('--input',
                        help='Spreadsheet or CSV file with one row per case.')
    parser.add_argument('--output',
                        help='File the results are written to (.xlsx, or .csv / .tsv). '
                             'Defaults to <input>_with_BED.xlsx.')
    parser.add_argument('--alphaBetaRatio', type=float,
                        help='alpha/beta ratio.')
    parser.add_argument('--partitionCoefficient', type=float,
                        help='c, weight of the slow repair component.')
    parser.add_argument('--fastRepairHalfLife', type=float,
                        help='Fast repair half-life in hours.')
    parser.add_argument('--slowRepairHalfLife', type=float,
                        help='Slow repair half-life in hours.')
    parser.add_argument('--beamOnTimeUnit',
                        choices=list(UNIT_DIVISORS), metavar='{seconds,minutes,hours}',
                        help='Unit of the beamOnTime column when its header carries no unit.')
    parser.add_argument('--carry',
                        help="Non-dose columns to carry into the output: "
                             "'all', or a comma separated list.")


    parsed = vars(parser.parse_args(argv))
    configPath = parsed.pop('config')
    configValues, misspelt = loadConfig(configPath, set(DEFAULTS))

    settings = applyPrecedence(parsed, configValues, configPath, misspelt)
    if not settings['output']:
        settings['output'] = defaultOutputPath(settings['input'])
    return settings


def main(argv=None):
    settings = parseArguments(argv)

    print()
    print(f'BEDROCK {__version__} - Biologically Effective Dose Research & Open Computation Kit')
    print('Module: Single-shot BED (one continuous exposure)')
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
