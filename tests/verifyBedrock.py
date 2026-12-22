#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BEDROCK - Biologically Effective Dose Research & Open Computation Kit
Verification checks

Run this to satisfy yourself that the kit computes what it claims to:

    python tests/verifyBedrock.py

It needs nothing but the repository itself. The checks fall into five kinds.

  Analytic     - the equations are checked against other equations in the same
                 papers, and against the limits those papers state. These need
                 no data at all and are the strongest evidence here: they would
                 catch a sign error, a mis-transcribed term, or a units slip.

  Behavioural  - the same numbers must come out however the input is dressed:
                 renamed columns, shuffled order, title rows, .csv instead of
                 .xlsx, units declared in the header. And a setting must travel
                 the documented path from config file to command line.

  Structural   - the parts the modules share, copied into each so that each
                 runs alone, are still the same in all three.

  Published    - values computed by others with the same equations: each check
                 says which inputs come from the paper and which are the reading
                 chosen where the paper leaves a choice.

  Regression   - fixed values computed from the synthetic files in examples/.
                 These do not prove correctness; they catch a later change that
                 moves a number without anyone meaning to.

The comparisons with the calculators of our own studies (README, Verification)
need the treatment data of those studies, which is not in this repository, so
they cannot be re-run here. See examples/README.md.

Copyright (C) 2026 Alperen Sözer. AGPL-3.0-or-later; see LICENSE.
"""

import ast
import inspect
import itertools
import locale
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from fractions import Fraction

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = os.path.join(ROOT, 'core')
EXAMPLES = os.path.join(ROOT, 'examples')

sys.path.insert(0, CORE)
import bedrockApproximatedBed as approximated      # noqa: E402
import bedrockSingleShot as singleShot             # noqa: E402
import bedrockVoxel as voxel                       # noqa: E402

# ---------------------------------------------------------------------------
# A very small harness, so that running this needs no test framework
# ---------------------------------------------------------------------------

CHECKS = []


def check(group, description):
    def register(function):
        CHECKS.append((group, description, function))
        return function
    return register


def near(actual, expected, tolerance, what):
    if not np.all(np.abs(np.asarray(actual) - np.asarray(expected)) <= tolerance):
        raise AssertionError(f'{what}: got {actual}, expected {expected} '
                             f'(tolerance {tolerance})')


def bedOf(frame):
    """The last BED column of a results table (an SFED column may follow it)."""
    return frame[[name for name in frame.columns if str(name).startswith('BED_')][-1]]


def settingsFor(module, **overrides):
    """The module's built-in defaults, so a check never depends on the config file."""
    settings = dict(module.DEFAULTS)
    settings.update(overrides)
    return settings

# ---------------------------------------------------------------------------
# Analytic - against the source papers
# ---------------------------------------------------------------------------


@check('analytic', 'voxel phi21 reproduces Millar & Canney equation (28)')
def voxelAgainstEquation28():
    """Equation (28) is the two-fraction case, written out separately in the paper.

    Deriving it independently from the general equation (21) and landing on the
    same number is what pins down the sign of the interaction term and the time
    it is damped over.
    """
    mu = voxel.repairCoefficient(0.19)
    duration, startToStart = 0.5, 0.75          # hours

    muDt = mu * duration
    expected = ((2 / muDt) * (1 - (1 / muDt) * (1 - np.exp(-muDt)))
                - (1 / muDt ** 2) * (np.exp(-muDt) - 1) * (np.exp(muDt) - 1)
                * np.exp(-mu * startToStart))

    shots = pd.DataFrame({
        'doseFraction': [50.0, 50.0],
        'timeFraction': [duration, duration],
        'interval': [startToStart - duration, 0.0],
    })
    near(voxel.phi21(shots, mu), expected, 1e-15, 'phi21 against equation (28)')


@check('analytic', 'voxel BED falls as the interval between shots lengthens')
def voxelMonotonicInInterval():
    """More time between shots means more repair, so less biological effect.

    A sign error in the interaction term inverts this, which is why it is worth
    checking even though no paper states it as an equation.
    """
    settings = settingsFor(voxel)
    values = []
    for gap in [0.0, 0.1, 0.5, 1.0, 6.0, 24.0]:
        shots = pd.DataFrame({
            'doseFraction': [84.9, 15.3],
            'timeFraction': [59.6 / 60, 63.2 / 60],
            'interval': [gap, gap],
        })
        values.append(voxel.calculateBed(shots, settings))
    if not all(earlier > later for earlier, later in zip(values, values[1:])):
        raise AssertionError(f'BED should fall as the gap grows, got {values}')


@check('analytic', 'voxel phi21 tends to 1 for short shots far apart')
def voxelPhiLimit():
    """The paper states phi -> 1.0 for brief fractions with long gaps."""
    mu = voxel.repairCoefficient(0.19)
    shots = pd.DataFrame({
        'doseFraction': [10.0, 10.0, 10.0],
        'timeFraction': [1e-5, 1e-5, 1e-5],
        'interval': [1e4, 1e4, 1e4],
    })
    near(voxel.phi21(shots, mu), 1.0, 1e-4, 'phi21 limit')


@check('analytic', 'single-shot phi tends to 1 as the exposure becomes instant')
def singleShotPhiLimit():
    mu = singleShot.repairCoefficient(0.19)
    near(singleShot.phi(mu, 0.0), 1.0, 0.0, 'phi at zero beam-on time')
    near(singleShot.phi(mu, 1e-9), 1.0, 1e-6, 'phi at a very short beam-on time')


@check('analytic', 'single-shot BED collapses to the instantaneous form')
def singleShotInstantaneous():
    """With no time to repair, BED must reduce to D + D^2/(alpha/beta)."""
    settings = settingsFor(singleShot)
    dose, k = 80.0, settings['alphaBetaRatio']
    near(singleShot.calculateBed(0.0, dose, settings),
         dose + dose ** 2 / k, 1e-9, 'instantaneous single-shot BED')


@check('analytic', 'single-shot BED falls as the exposure is drawn out')
def singleShotMonotonic():
    settings = settingsFor(singleShot)
    values = [singleShot.calculateBed(t, 80.0, settings)
              for t in [0.0, 0.25, 0.5, 1.0, 2.0, 8.0]]
    if not all(earlier > later for earlier, later in zip(values, values[1:])):
        raise AssertionError(f'BED should fall as beam-on time grows, got {values}')


@check('analytic', 'approximated BED meets the limit Jones & Hopewell state')
def approximatedLimit():
    """Their appendix: as T and t both approach zero, A9 becomes nd(1 + nd/k).

    That is equation A2, the same as a single large fraction of dose nd.
    """
    settings = settingsFor(approximated)
    totalDose, shotCount, k = 12.0, 8, settings['alphaBetaRatio']
    tiny = 1e-9
    near(approximated.calculateBed(totalDose, tiny, tiny, shotCount, settings),
         totalDose * (1 + totalDose / k), 1e-6, 'A9 at vanishing time')
    # The value they give for 13 Gy delivered instantaneously, 81.42 Gy2.47.
    near(approximated.calculateBed(13.0, tiny, tiny, 13, settings), 81.42, 0.005, '13 Gy at vanishing time')


@check('analytic', 'approximated BED of one iso-centre is the single-shot BED')
def approximatedOneShot():
    """With n = 1, t = T and the interaction term of A9 vanishes: what is left is equation (27)."""
    for dose, minutes in [(13.0, 20.0), (80.0, 60.0), (15.0, 120.0), (12.0, 0.2)]:
        near(approximated.calculateBed(dose, minutes / 60, minutes / 60, 1, settingsFor(approximated)),
             singleShot.calculateBed(minutes / 60, dose, settingsFor(singleShot)), 1e-9,
             f'{dose} Gy in {minutes} min')


@check('analytic', 'A9 with effective n and times is A9 itself for identical shots, and its times lie within the shots\'')
def approximatedEffectiveLimits():
    """nEff = n and tau = beam-on / n when every shot is alike; otherwise nEff lies between 1 and n, and each
    effective time between the shortest and the longest shot, the slow one no shorter than the fast one."""
    settings = settingsFor(approximated)
    for shots, dose, beamOn, total in [(11, 13.5, 15.8, 16.8), (1, 13.0, 13.4, 13.4), (5, 20.0, 51.0, 75.0)]:
        plain = approximated.calculateBed(dose, beamOn / 60, total / 60, shots, settings)
        bed, nEff, tauFast, tauSlow = approximated.calculateBedEffective(
            dose, total / 60, [2.0] * shots, [beamOn / 60 / shots] * shots, settings)
        near(bed, plain, 1e-12 * plain, f'{shots} identical shots')
        near([nEff, tauFast * 60 * shots, tauSlow * 60 * shots], [shots, beamOn, beamOn], 1e-12 * shots * beamOn,
             f'{shots} identical shots: nEff and the effective times')
    contribution, minutes = [3.0, 1.0, 0.5, 2.0, 0.2], [2.0, 6.0, 1.0, 4.0, 9.0]
    bed, nEff, tauFast, tauSlow = approximated.calculateBedEffective(
        12.0, (sum(minutes) + 4 * 0.1) / 60, contribution, [m / 60 for m in minutes], settings)
    if not (1 < nEff < 5 and 1 / 60 < tauFast <= tauSlow < 9 / 60):
        raise AssertionError(f'nEff {nEff}, tau {60 * tauFast} and {60 * tauSlow} min')


@check('analytic', 'approximated BED lies above the voxel BED of the same identical shots')
def approximatedAboveVoxel():
    """A9 counts the interaction between shots at the mean over the whole overall time, which overstates it.

    For n identical shots both modules take the same input, and the voxel module
    gives equation (21) exactly; A9 comes out above it in every case tried here.
    That is an observation over these cases, not a theorem.
    """
    for count, dose, beamOn, gap in [(3, 14.0, 15.0, 6.0), (10, 13.0, 40.0, 6.0), (5, 13.0, 30.0, 0.1),
                                     (5, 13.0, 30.0, 20.0)]:
        shots = pd.DataFrame({'doseFraction': [dose / count] * count,
                              'timeFraction': [beamOn / count / 60] * count,
                              'interval': [gap / 60] * (count - 1) + [0.0]})
        exact = voxel.calculateBed(shots, settingsFor(voxel))
        a9 = approximated.calculateBed(dose, beamOn / 60, (beamOn + (count - 1) * gap) / 60, count,
                                       settingsFor(approximated))
        if not a9 > exact:
            raise AssertionError(f'{count} shots, gap {gap} min: A9 {a9} not above {exact}')


@check('analytic', 'SFED is the dose that, given at once, has the BED')
def sfedInvertsInstantBed():
    """SFED inverts D (1 + D / (alpha/beta)); Jones & Hopewell (2019) give three such equivalent doses."""
    for module in (voxel, singleShot, approximated):
        for ratio in (2.47, 3.0, 10.0):
            doses = np.array([0.0, 0.5, 12.0, 90.0])
            near(module.sfed(doses * (1 + doses / ratio), ratio), doses, 1e-10, f'{module.__name__} at {ratio}')
    # Supplementary Material 1: 71.38 -> 12.10, 62.7 -> 11.27 and 129.44 -> 16.69 Gy, at alpha/beta 2.47.
    near(approximated.sfed([71.38, 62.7, 129.44], 2.47), [12.10, 11.27, 16.69], 0.005, 'their equivalent doses')
    with tempfile.TemporaryDirectory() as workspace:
        output = os.path.join(workspace, 'out.xlsx')
        runModule('bedrockApproximatedBed.py', ['--input', os.path.join(EXAMPLES, 'approximatedExample.xlsx'),
                                                '--output', output, '--config', ''])
        frame = pd.read_excel(output)
        if list(frame.columns[-2:]) != ['BED_Gy2p47', 'SFED_Gy_ab2p47']:
            raise AssertionError(f'last columns {list(frame.columns[-2:])}')
        near(frame['SFED_Gy_ab2p47'], approximated.sfed(frame['BED_Gy2p47'], 2.47), 1e-9, 'SFED beside BED')


@check('analytic', 'approximated BED falls as overall treatment time grows')
def approximatedMonotonic():
    settings = settingsFor(approximated)
    values = [approximated.calculateBed(12.0, 0.5, total, 8, settings)
              for total in [0.5, 1.0, 2.0, 6.0, 24.0]]
    if not all(earlier > later for earlier, later in zip(values, values[1:])):
        raise AssertionError(f'BED should fall as T grows, got {values}')


def exactPhi(x, terms=60):
    """2/x (1 - (1 - exp(-x))/x) in exact rational arithmetic, by its series."""
    x, total, factorial = Fraction(x), Fraction(0), Fraction(2)
    for k in range(terms):
        total += (-x) ** k / factorial
        factorial *= k + 3
    return 2 * total


@check('analytic', 'phi is exact to 3e-10 for any exposure, however short')
def phiAgainstExactArithmetic():
    """Below mu * t = 1e-3 the closed form loses digits; the series used there must not."""
    for module in (singleShot, approximated):
        phi = lambda x: module.phi(1.0, x)                                    # noqa: E731
        for x in np.logspace(-12, 0.5, 120):
            exact = exactPhi(float(x))
            error = abs(Fraction(phi(float(x))) - exact) / exact
            if error > 3e-10:
                raise AssertionError(f'{module.__name__}: phi({x:.3g}) off by {float(error):.1e}')
        near(phi(0.0), 1.0, 0.0, f'{module.__name__} phi at zero')


def exactMeanDecay(x, terms=60):
    """(1 - exp(-x))/x in exact rational arithmetic, by its series."""
    x, total, factorial = Fraction(x), Fraction(0), Fraction(1)
    for k in range(terms):
        factorial *= k + 1
        total += (-x) ** k / factorial
    return total


@check('analytic', 'the mean decay of the voxel cross term is exact to 1e-10, however short the shot')
def meanDecayAgainstExactArithmetic():
    """Below mu * t = 1e-3 the voxel module takes the series of (1 - exp(-x))/x; it must not lose digits."""
    for x in np.logspace(-12, -3, 60):
        exact = exactMeanDecay(float(x))
        error = abs(Fraction(voxel.meanDecaySeries(float(x))) - exact) / exact
        if error > 1e-10:
            raise AssertionError(f'meanDecaySeries({x:.3g}) off by {float(error):.1e}')
    near(voxel.meanDecay(0.5), (1 - np.exp(-0.5)) / 0.5, 1e-15, 'meanDecay above the series')


@check('analytic', 'voxel phi21 for one shot is the single-shot phi, at any duration')
def voxelOneShotIsSingleShot():
    """Equation (21) with one fraction reduces to equation (27); this ties the two modules together."""
    mu = voxel.repairCoefficient(0.19)
    for minutes in [0.0, 1e-6, 1e-3, 0.016, 0.1, 1.0, 10.0, 90.0]:
        hours = minutes / 60
        shots = pd.DataFrame({'doseFraction': [17.0], 'timeFraction': [hours], 'interval': [0.0]})
        near(voxel.phi21(shots, mu), singleShot.phi(mu, hours), 1e-12, f'one shot of {minutes} min')


@check('analytic', 'a voxel shot of zero duration gives the instantaneous BED')
def voxelInstantShot():
    settings = settingsFor(voxel)
    shots = pd.DataFrame({'doseFraction': [10.0], 'timeFraction': [0.0], 'interval': [0.0]})
    near(voxel.calculateBed(shots, settings), 10.0 + 100.0 / settings['alphaBetaRatio'], 1e-12,
         'instantaneous voxel BED')


@check('analytic', 'repair coefficients follow from the half-lives')
def repairCoefficients():
    for module in (voxel, singleShot, approximated):
        near(module.repairCoefficient(0.19), np.log(2) / 0.19, 1e-12,
             f'{module.__name__} muFast')
        near(module.repairCoefficient(2.16), np.log(2) / 2.16, 1e-12,
             f'{module.__name__} muSlow')


@check('analytic', 'the BED unit carries the alpha/beta ratio in force')
def bedUnitFollowsRatio():
    for module in (voxel, singleShot, approximated):
        assert module.bedUnit(2.47) == 'Gy2.47', module.__name__
        assert module.bedUnit(3.0) == 'Gy3', module.__name__
        assert module.bedUnit(10) == 'Gy10', module.__name__


@check('analytic', 'BED and SFED column names are valid SPSS variable names')
def bedColumnsForSpss():
    pattern = re
    names = [voxel.bedColumn(2.47), voxel.bedColumn(3), singleShot.bedColumn(2.47, 'Dose prescribed (Gy)'),
             voxel.sfedColumn(2.47), singleShot.sfedColumn(3, 'Dose_1'),
             singleShot.bedColumn(2.47, 'D' * 80), singleShot.sfedColumn(2.47, 'D' * 80)]
    if names[:5] != ['BED_Gy2p47', 'BED_Gy3', 'BED_Dose_prescribed_Gy_Gy2p47', 'SFED_Gy_ab2p47', 'SFED_Dose_1_Gy_ab3']:
        raise AssertionError(names)
    if not names[-2].endswith('_Gy2p47') or not names[-1].endswith('_Gy_ab2p47'):
        raise AssertionError(f'a long name lost its unit: {names[-2:]}')
    for name in names:
        if not pattern.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', name):
            raise AssertionError(f'{name!r} is not a valid SPSS variable name')


@check('analytic', 'voxel BED of five unequal shots matches the double integral over the dose-rate')
def voxelAgainstDoubleIntegral():
    """Equation (21) for shots that differ in dose, duration and gap, against the integral it solves.

    With biphasic repair the quadratic term is 2 * double integral of R(t) R(s) K(t - s) over s < t, the kernel
    K(u) = (exp(-muFast u) + c exp(-muSlow u)) / (1 + c). Summed here on a half-second grid, by the midpoint rule,
    without any of the module's own algebra; the grid alone limits the agreement, to inside 1e-7. The
    half-second shot is short enough for the module to take its series branch.
    """
    settings = settingsFor(voxel)
    muFast = voxel.repairCoefficient(settings['fastRepairHalfLife'])
    muSlow = voxel.repairCoefficient(settings['slowRepairHalfLife'])
    c = settings['partitionCoefficient']
    doses = [8.0, 3.0, 5.0, 0.2, 1.5]                  # Gy
    minutes = [6.0, 2.5, 4.0, 0.5 / 60, 1.0]           # beam-on
    gaps = [5.0, 0.5, 12.0, 2.0, 0.0]                  # minutes after each shot
    shots = pd.DataFrame({'doseFraction': doses, 'timeFraction': np.array(minutes) / 60,
                          'interval': np.array(gaps) / 60})
    expected = voxel.calculateBed(shots, settings)

    step = 0.5 / 3600                                  # hours
    times, rates, start = [], [], 0.0
    for dose, duration, gap in zip(doses, minutes, gaps):
        count = int(round(duration * 120))
        times.append(start + (np.arange(count) + 0.5) * step)
        rates.append(np.full(count, dose / (count * step)))
        start += (duration + gap) / 60
    t, r = np.concatenate(times), np.concatenate(rates)
    lag = t[:, None] - t[None, :]
    kernel = (np.exp(-muFast * lag) + c * np.exp(-muSlow * lag)) / (1 + c)
    weight = np.tril(np.ones_like(lag), -1) + 0.5 * np.eye(len(t))      # s < t, and half of each cell on itself
    quadratic = 2 * np.sum(weight * kernel * np.outer(r, r)) * step ** 2
    integral = sum(doses) + quadratic / settings['alphaBetaRatio']
    near(expected / integral, 1.0, 1e-7, 'voxel BED over the double integral')

# ---------------------------------------------------------------------------
# Behavioural - the input may be dressed differently, the answer may not change
# ---------------------------------------------------------------------------


def runModule(script, arguments):
    """Run a calculator the way a user would, and fail loudly if it does not finish."""
    command = [sys.executable, os.path.join(CORE, script)] + arguments
    finished = subprocess.run(command, capture_output=True, text=True)
    if finished.returncode != 0:
        raise AssertionError(f'{script} exited {finished.returncode}:\n{finished.stdout}')
    return finished.stdout


@check('behavioural', 'columns are found by name, not by position or spelling')
def columnDetectionSurvivesRenaming():
    """Same numbers, dressed three ways: renamed, reordered, and under title rows."""
    with tempfile.TemporaryDirectory() as workspace:
        plain = os.path.join(workspace, 'plain')
        dressed = os.path.join(workspace, 'dressed')
        os.makedirs(plain), os.makedirs(dressed)

        pd.DataFrame({'doseFraction': [84.9, 15.3],
                      'timeFraction': [59.6, 63.2],
                      'Interval': [6, None]}).to_excel(
            os.path.join(plain, 'case.xlsx'), index=False)

        # Different names, different order, a title row on top, and the times
        # declared in the header rather than left to the default.
        rows = [['A synthetic case', None, None, None],
                ['prescription', '100%', None, None],
                ['gap_s', 'shot', 'Shot Duration_h', 'shot dose'],
                [6, 1, 59.6 / 60, 84.9],
                [None, 2, 63.2 / 60, 15.3]]
        pd.DataFrame(rows).to_excel(os.path.join(dressed, 'case.xlsx'),
                                    index=False, header=False)

        results = []
        for folder in (plain, dressed):
            output = os.path.join(workspace, os.path.basename(folder) + '.xlsx')
            runModule('bedrockVoxel.py', ['--input', folder, '--output', output,
                                          '--config', ''])
            results.append(pd.read_excel(output).iloc[0, -1])
        near(results[0], results[1], 1e-9, 'renamed and reordered columns')


@check('behavioural', 'a results file in a voxel folder is refused, whichever module wrote it')
def voxelRefusesResults():
    with tempfile.TemporaryDirectory() as workspace:
        cases = os.path.join(workspace, 'cases.xlsx')
        pd.DataFrame({'CaseID': ['a', 'b', 'c'], 'BeamOnTime': [66.5, 78.3, 52.8],
                      'Dose': [80, 80, 85]}).to_excel(cases, index=False)
        folder = os.path.join(workspace, 'voxels')
        os.makedirs(folder)
        runModule('bedrockSingleShot.py', ['--input', cases, '--output', os.path.join(folder, 'ss.xlsx'),
                                           '--config', ''])
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockVoxel.py'), '--input', folder,
                                   '--output', os.path.join(workspace, 'out.xlsx'), '--config', ''],
                                  capture_output=True, text=True)
        if 'results file' not in finished.stdout or os.path.exists(os.path.join(workspace, 'out.xlsx')):
            raise AssertionError(f'a single-shot result was read as a voxel:\n{finished.stdout}')


@check('behavioural', 'a voxel shot is never dropped without a word')
def voxelNamesDroppedShots():
    """A dose, beam-on time or gap that is not a number, or a beam-on time with no dose, refuses the file and
    names the row; a gap that is not a number would otherwise take the one above it."""
    with tempfile.TemporaryDirectory() as workspace:
        for name, columns in [('text', {'doseFraction': [10, '12.5 Gy', 5], 'timeFraction': [5, 5, 5]}),
                              ('doseless', {'doseFraction': [10, None, 5], 'timeFraction': [5, 600, 5]}),
                              ('time', {'doseFraction': [10, 10, 5], 'timeFraction': [5, '5 min', 5]}),
                              ('gap', {'doseFraction': [10, 10, 5], 'timeFraction': [5, 5, 5],
                                       'interval': [6, '20 min', 6]})]:
            folder = os.path.join(workspace, name)
            os.makedirs(folder)
            pd.DataFrame(columns).to_excel(os.path.join(folder, 'v.xlsx'), index=False)
            finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockVoxel.py'), '--input', folder,
                                       '--output', os.path.join(workspace, name + '.xlsx'), '--config', ''],
                                      capture_output=True, text=True)
            if 'row 3' not in finished.stdout or os.path.exists(os.path.join(workspace, name + '.xlsx')):
                raise AssertionError(f'{name}: the second shot was not reported:\n{finished.stdout}')


@check('behavioural', 'dose rates and BED results are told apart from headers that only look like them')
def headerLookAlikes():
    for name, expected in [('Dose', True), ('Dose_1', True), ('Dose_calibrated', True), ('DoseModerate', True),
                           ('DoseRate', False), ('dose_rate', False), ('dose_unit', False)]:
        if singleShot.isDoseColumn(name) != expected:
            raise AssertionError(f'isDoseColumn({name!r}) should be {expected}')
    for name, expected in [('BED', True), ('BED_Gy2p47', True), ('BED_Dose_1_Gy3', True), ('BED (Gy2.47)', True),
                           ('SFED_Gy_ab2p47', True), ('SFED_Dose_1_Gy_ab3', True), ('BedNumber', False), ('Bedside', False), ('bedrockNote', False)]:
        if voxel.isBedColumn(name) != expected:
            raise AssertionError(f'isBedColumn({name!r}) should be {expected}')


@check('behavioural', 'a voxel file with plan-level columns, or rows of different cases, is computed with a warning')
def voxelWarnsOfPlanColumns():
    with tempfile.TemporaryDirectory() as workspace:
        folder = os.path.join(workspace, 'voxels')
        os.makedirs(folder)
        pd.DataFrame({'PatientID': ['P1', 'P2'], 'Dose': [13.0, 14.0], 'BeamOnTime': [15.8, 12.9],
                      'TotalTime_min': [16.8, 14.5], 'NumberofShots': [11, 17]}).to_excel(
            os.path.join(folder, 'plans.xlsx'), index=False)
        output = os.path.join(workspace, 'out.xlsx')
        printed = runModule('bedrockVoxel.py', ['--input', folder, '--output', output, '--config', ''])
        if 'plan-level columns (TotalTime_min, NumberofShots)' not in printed or not os.path.exists(output):
            raise AssertionError(f'no warning, or no result:\n{printed}')
        os.remove(os.path.join(folder, 'plans.xlsx'))
        pd.DataFrame({'CaseID': ['a', 'b', 'c'], 'BeamOnTime': [40.0, 57.0, 66.5], 'Dose (Gy)': [80.0, 85.0, 80.0]}
                     ).to_excel(os.path.join(folder, 'cases.xlsx'), index=False)
        printed = runModule('bedrockVoxel.py', ['--input', folder, '--output', output, '--config', ''])
        if 'its CaseID column names more than one case or plan' not in printed:
            raise AssertionError(f'a single-shot table was not warned of:\n{printed}')
        for example in ('voxelExample', 'hopewell2013'):
            printed = runModule('bedrockVoxel.py', ['--input', os.path.join(EXAMPLES, example),
                                                    '--output', output, '--config', ''])
            if 'Warning' in printed:
                raise AssertionError(f'a warning for an ordinary voxel file:\n{printed}')


@check('behavioural', 'shot lists are matched to plans by name; a plan without one, or with a bad one, keeps the plain A9')
def approximatedShotLists():
    with tempfile.TemporaryDirectory() as workspace:
        shots = os.path.join(workspace, 'shots')
        shutil.copytree(os.path.join(EXAMPLES, 'approximatedShots'), shots)
        pd.DataFrame({'doseContribution': [1.0, 2.0, 3.0], 'timeFraction': [1.0, 1.0, 2.0]}).to_excel(
            os.path.join(shots, 'NOT-A-PLAN.xlsx'), index=False)
        pd.DataFrame({'shot': ['1', '2', 'Total'], 'doseContribution': [1.0, 2.0, 3.0],
                      'timeFraction': [5.0, 5.0, 10.0]}).to_excel(os.path.join(shots, 'EXAMPLE-04.xlsx'), index=False)
        output = os.path.join(workspace, 'out.xlsx')
        printed = runModule('bedrockApproximatedBed.py', ['--input', os.path.join(EXAMPLES, 'approximatedExample.xlsx'),
                                                          '--shots', shots, '--output', output, '--config', ''])
        frame = pd.read_excel(output)
        filled = frame['BED_nEff_Gy2p47'].notna().to_numpy()
        if list(filled[:5]) != [True, True, True, False, False] or filled[5:].any():
            raise AssertionError(f'plans given an effective A9: {list(filled)}')
        for expected in ('EXAMPLE-04.xlsx: row 4', 'NOT-A-PLAN.xlsx', 'EXAMPLE-05'):
            if expected not in printed:
                raise AssertionError(f'{expected!r} not reported:\n{printed}')
        if list(frame.columns[-7:]) != ['BED_Gy2p47', 'SFED_Gy_ab2p47', 'nEff', 'tauEffFastHours', 'tauEffSlowHours',
                                        'BED_nEff_Gy2p47', 'SFED_nEff_Gy_ab2p47']:
            raise AssertionError(f'columns: {list(frame.columns)}')


@check('behavioural', 'a total row in a voxel file is refused, not counted as a shot')
def voxelRefusesTotals():
    with tempfile.TemporaryDirectory() as workspace:
        folder = os.path.join(workspace, 'voxels')
        os.makedirs(folder)
        pd.DataFrame({'shot': ['1', '2', 'Total'], 'doseFraction': [10.0, 5.0, 15.0],
                      'timeFraction': [5.0, 3.0, 8.0]}).to_excel(os.path.join(folder, 'v.xlsx'), index=False)
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockVoxel.py'), '--input', folder,
                                   '--output', os.path.join(workspace, 'out.xlsx'), '--config', ''],
                                  capture_output=True, text=True)
        if 'row 4' not in finished.stdout or os.path.exists(os.path.join(workspace, 'out.xlsx')):
            raise AssertionError(f'the total row was not reported:\n{finished.stdout}')


@check('behavioural', 'a repeated column is carried once; a repeated column that is read, or two dose columns '
                      'that would give one BED column, are refused')
def repeatedHeaders():
    import openpyxl

    def sheet(path, header, row):
        book = openpyxl.Workbook()
        book.active.append(header)
        book.active.append(row)
        book.save(path)

    with tempfile.TemporaryDirectory() as workspace:
        source, output = os.path.join(workspace, 'cases.xlsx'), os.path.join(workspace, 'out.xlsx')
        sheet(source, ['CaseID', 'BeamOnTime', 'Dose', 'Notes', 'Notes'], ['a', 40, 20, 'x', 'y'])
        runModule('bedrockSingleShot.py', ['--input', source, '--output', output, '--config', ''])
        header = [cell.value for cell in openpyxl.load_workbook(output).active[1]]
        if header != ['CaseID', 'BeamOnTime', 'Dose', 'Notes', 'Notes', 'BED_Dose_Gy2p47', 'SFED_Dose_Gy_ab2p47']:
            raise AssertionError(f'columns written: {header}')
        source = os.path.join(workspace, 'plans.xlsx')
        sheet(source, ['PlanID', 'GKPDose', 'BeamonTime', 'TotalTime', 'NumberofShots', 'NumberofShots'],
              ['a', 13, 15, 16, 10, 11])
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockApproximatedBed.py'), '--input',
                                   source, '--output', output + 'x', '--config', ''], capture_output=True, text=True)
        if finished.returncode == 0 or "named 'NumberofShots'" not in finished.stdout:
            raise AssertionError(f'a repeated NumberofShots was not refused:\n{finished.stdout}')
        source = os.path.join(workspace, 'clash.xlsx')
        sheet(source, ['CaseID', 'BeamOnTime', 'Dose 1', 'Dose_1'], ['a', 30, 13, 20])
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockSingleShot.py'), '--input',
                                   source, '--output', output + 'y', '--config', ''], capture_output=True, text=True)
        if finished.returncode == 0 or "'Dose 1' and 'Dose_1' would give BED columns" not in finished.stdout:
            raise AssertionError(f'two dose columns with one BED column were not refused:\n{finished.stdout}')


@check('behavioural', 'a single-shot re-run replaces its BED, keeps the column order and skips dose rates')
def singleShotRerun():
    with tempfile.TemporaryDirectory() as workspace:
        first, second = os.path.join(workspace, 'first.xlsx'), os.path.join(workspace, 'second.xlsx')
        source = os.path.join(workspace, 'cases.xlsx')
        pd.DataFrame({'Dose': [80.0, 85.0], 'CaseID': ['a', 'b'], 'DoseRate': [2.0, 1.5],
                      'BeamOnTime': [40.0, 57.0]}).to_excel(source, index=False)
        runModule('bedrockSingleShot.py', ['--input', source, '--output', first, '--config', ''])
        runModule('bedrockSingleShot.py', ['--input', first, '--output', second, '--config', '',
                                           '--alphaBetaRatio', '3'])
        columns = list(pd.read_excel(second).columns)
        if columns != ['Dose', 'CaseID', 'DoseRate', 'BeamOnTime', 'BED_Dose_Gy3', 'SFED_Dose_Gy_ab3']:
            raise AssertionError(f'columns after a re-run: {columns}')


@check('behavioural', 'a fractional number of iso-centres is not computed')
def approximatedWholeShots():
    with tempfile.TemporaryDirectory() as workspace:
        source, output = os.path.join(workspace, 'plans.xlsx'), os.path.join(workspace, 'out.xlsx')
        pd.DataFrame({'PlanID': ['whole', 'fraction'], 'GKPDose': [14.0, 14.0], 'BeamonTime': [20.0, 20.0],
                      'NumberofShots': [3, 2.5]}).to_excel(source, index=False)
        runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', '',
                                                '--beamOnTimeUnit', 'min'])
        values = bedOf(pd.read_excel(output)).tolist()
        if not (values[0] > 0 and pd.isna(values[1])):
            raise AssertionError(f'BED for 3 and 2.5 iso-centres: {values}')


@check('behavioural', 'a unit token in the header overrides the default unit')
def unitTokenInHeader():
    with tempfile.TemporaryDirectory() as workspace:
        minutes = os.path.join(workspace, 'minutes.xlsx')
        seconds = os.path.join(workspace, 'seconds.xlsx')
        pd.DataFrame({'CaseID': ['a'], 'BeamOnTime': [60.0],
                      'Dose_1': [80.0]}).to_excel(minutes, index=False)
        pd.DataFrame({'CaseID': ['a'], 'BeamOnTime_sec': [3600.0],
                      'Dose_1': [80.0]}).to_excel(seconds, index=False)

        values = []
        for source in (minutes, seconds):
            output = source.replace('.xlsx', '_out.xlsx')
            runModule('bedrockSingleShot.py', ['--input', source, '--output', output,
                                               '--config', ''])
            values.append(pd.read_excel(output).iloc[0, -1])
        near(values[0], values[1], 1e-9, '60 minutes against 3600 seconds')


@check('behavioural', 'csv and xlsx are read identically, including a decimal comma')
def csvMatchesSpreadsheet():
    with tempfile.TemporaryDirectory() as workspace:
        frame = pd.read_excel(os.path.join(EXAMPLES, 'approximatedExample.xlsx'))
        spreadsheet = os.path.join(workspace, 'plans.xlsx')
        european = os.path.join(workspace, 'plans.csv')
        frame.to_excel(spreadsheet, index=False)
        frame.to_csv(european, index=False, sep=';', decimal=',')

        values = []
        for source in (spreadsheet, european):
            output = os.path.join(workspace, os.path.basename(source) + '.out.xlsx')
            runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output,
                                                    '--config', ''])
            values.append(bedOf(pd.read_excel(output)).to_numpy())
        near(values[0], values[1], 1e-9, 'csv against xlsx')


@check('behavioural', 'the command line overrides the config file, which overrides defaults')
def settingsPrecedence():
    with tempfile.TemporaryDirectory() as workspace:
        source = os.path.join(EXAMPLES, 'singleShotExample.xlsx')
        configPath = os.path.join(workspace, 'bedrockConfig.yaml')
        with open(configPath, 'w', encoding='utf-8') as handle:
            handle.write('constants:\n  alphaBetaRatio: 3.0\n')

        expectations = [
            (['--config', ''], 'Gy2p47'),                          # built-in default
            (['--config', configPath], 'Gy3'),                     # config wins over it
            (['--config', configPath, '--alphaBetaRatio', '10'], 'Gy10'),  # flag wins
        ]
        for arguments, unit in expectations:
            output = os.path.join(workspace, f'out{unit}.xlsx')
            runModule('bedrockSingleShot.py',
                      ['--input', source, '--output', output] + arguments)
            columns = list(pd.read_excel(output).columns)
            if not any(unit in str(column) for column in columns):
                raise AssertionError(f'expected {unit} in the result columns, got {columns}')


@check('behavioural', 'a misspelt setting is reported rather than silently ignored')
def misspeltSettingReported():
    with tempfile.TemporaryDirectory() as workspace:
        configPath = os.path.join(workspace, 'bedrockConfig.yaml')
        with open(configPath, 'w', encoding='utf-8') as handle:
            handle.write('constants:\n  alphaBetaRatioo: 5.0\n')
        output = os.path.join(workspace, 'out.xlsx')
        printed = runModule('bedrockSingleShot.py',
                            ['--input', os.path.join(EXAMPLES, 'singleShotExample.xlsx'),
                             '--output', output, '--config', configPath])
        if 'alphaBetaRatioo' not in printed:
            raise AssertionError('the misspelt setting was not reported')
        if 'Gy2p47' not in ' '.join(str(c) for c in pd.read_excel(output).columns):
            raise AssertionError('the misspelling should have left alpha/beta at 2.47')


@check('behavioural', 'a folder scan skips files it cannot read and says so')
def folderScanSkipsStrangers():
    with tempfile.TemporaryDirectory() as workspace:
        folder = os.path.join(workspace, 'cases')
        os.makedirs(folder)
        pd.DataFrame({'doseFraction': [50.0, 50.0], 'timeFraction': [30.0, 30.0],
                      'Interval': [6, None]}).to_excel(
            os.path.join(folder, 'case.xlsx'), index=False)
        pd.DataFrame({'name': ['x'], 'Left': [1.0]}).to_excel(
            os.path.join(folder, 'someResults.xlsx'), index=False)

        output = os.path.join(workspace, 'out.xlsx')
        printed = runModule('bedrockVoxel.py', ['--input', folder, '--output', output,
                                                '--config', ''])
        if 'skipped' not in printed or '1 of 2 files skipped (someResults.xlsx)' not in printed:
            raise AssertionError(f'the unreadable file should have been reported as skipped:\n{printed}')
        if len(pd.read_excel(output)) != 1:
            raise AssertionError('exactly the one readable case should have been processed')

@check('behavioural', 'a voxel shot with a dose but no beam-on time is reported, not computed')
def voxelMissingTimeReported():
    with tempfile.TemporaryDirectory() as workspace:
        source = os.path.join(workspace, 'case.xlsx')
        pd.DataFrame({'doseFraction': [10.0, 10.0], 'timeFraction': [30.0, None]}).to_excel(source, index=False)
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockVoxel.py'), '--input', source,
                                   '--output', os.path.join(workspace, 'out.xlsx'), '--config', ''],
                                  capture_output=True, text=True)
        if finished.returncode == 0 or 'shot 2' not in finished.stdout:
            raise AssertionError(f'expected a refusal naming shot 2, got:\n{finished.stdout}')


@check('behavioural', 'a constant the equations are not defined for is refused by name')
def impossibleConstantRefused():
    with tempfile.TemporaryDirectory() as workspace:
        for flag, value in (('--fastRepairHalfLife', '0'), ('--alphaBetaRatio', '-2')):
            finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockSingleShot.py'), '--input',
                                       os.path.join(EXAMPLES, 'singleShotExample.xlsx'), '--output',
                                       os.path.join(workspace, 'out.xlsx'), '--config', '', flag, value],
                                      capture_output=True, text=True)
            if finished.returncode == 0 or flag[2:] not in finished.stdout:
                raise AssertionError(f'{flag} {value} should have been refused:\n{finished.stdout}')


@check('behavioural', "a CSV saved in the computer's own code page reads like its UTF-8 twin")
def codePageCsv():
    """A file that is not UTF-8 is read in the computer's code page, or as Latin-1 where that is UTF-8 too.

    The file is written in the encoding the module will fall back to here, so the
    names are checked as well as the numbers on every system: Turkish letters on
    a Turkish Windows, Western European ones where the fallback cannot hold those.
    """
    fallback = locale.getpreferredencoding(False)
    fallback = 'latin-1' if fallback.lower().replace('-', '') == 'utf8' else fallback
    text = 'HastaNo;BeamOnTime;Dose_ışın\nŞ-01;60;80\nĞ-02;45,5;75\n'
    try:
        text.encode(fallback)
    except UnicodeEncodeError:
        text = 'PatientNo;BeamOnTime;Dose_é\nÉ-01;60;80\nÜ-02;45,5;75\n'
    with tempfile.TemporaryDirectory() as workspace:
        results = []
        for name, encoding in (('utf8.csv', 'utf-8'), ('codePage.csv', fallback)):
            source = os.path.join(workspace, name)
            with open(source, 'wb') as handle:
                handle.write(text.encode(encoding))
            output = os.path.join(workspace, name + '.xlsx')
            runModule('bedrockSingleShot.py', ['--input', source, '--output', output, '--config', ''])
            results.append(pd.read_excel(output))
        near(bedOf(results[0]).to_numpy(dtype=float), bedOf(results[1]).to_numpy(dtype=float), 0.0,
             f'{fallback} CSV against UTF-8')
        sameNames = list(results[0].columns) == list(results[1].columns)
        if not sameNames or list(results[0].iloc[:, 0]) != list(results[1].iloc[:, 0]):
            raise AssertionError(f'{fallback} CSV read as {list(results[1].columns)}, {list(results[1].iloc[:, 0])}')


@check('behavioural', 'a voxel gap carries down to the shots below it; with none, the default is used')
def voxelGapCarriesDown():
    settings = settingsFor(voxel)
    doses, minutes = [4.0, 4.0, 4.0], [5.0, 5.0, 5.0]
    expected = {}
    byDefault = settings['defaultInterval'] / 60               # minutes
    for name, gaps in [('tenMinutes', [10.0, 10.0, 0.0]), ('default', [byDefault, byDefault, 0.0])]:
        expected[name] = voxel.calculateBed(pd.DataFrame({'doseFraction': doses, 'timeFraction': np.array(minutes) / 60,
                                                          'interval': np.array(gaps) / 60}), settings)
    with tempfile.TemporaryDirectory() as workspace:
        for name, gaps in [('tenMinutes', [600, None, None]), ('default', [None, None, None])]:
            source = os.path.join(workspace, name + '.xlsx')
            pd.DataFrame({'doseFraction': doses, 'timeFraction': minutes, 'interval': gaps}).to_excel(source, index=False)
            output = os.path.join(workspace, name + '_out.xlsx')
            runModule('bedrockVoxel.py', ['--input', source, '--output', output, '--config', ''])
            near(bedOf(pd.read_excel(output)).to_numpy(dtype=float), expected[name], 1e-9, name)


@check('behavioural', 'a voxel interval in hours, by its header token, and alpha/beta 3 through a voxel file')
def voxelHoursAndRatio():
    doses, minutes = [4.0, 6.0, 5.0], [5.0, 3.0, 4.0]
    settings = settingsFor(voxel, alphaBetaRatio=3.0)
    expected = voxel.calculateBed(pd.DataFrame({'doseFraction': doses, 'timeFraction': np.array(minutes) / 60,
                                                'interval': [0.5, 0.25, 0.0]}), settings)
    with tempfile.TemporaryDirectory() as workspace:
        folder = os.path.join(workspace, 'voxels')
        os.makedirs(folder)
        pd.DataFrame({'doseFraction': doses, 'timeFraction': minutes, 'interval_h': [0.5, 0.25, None]}).to_excel(
            os.path.join(folder, 'v.xlsx'), index=False)
        output = os.path.join(workspace, 'out.xlsx')
        runModule('bedrockVoxel.py', ['--input', folder, '--output', output, '--config', '', '--alphaBetaRatio', '3'])
        frame = pd.read_excel(output)
        near(frame['BED_Gy3'].to_numpy(dtype=float), [expected], 1e-9, 'BED at alpha/beta 3, gaps in hours')
        near(frame['SFED_Gy_ab3'].to_numpy(dtype=float), voxel.sfed([expected], 3.0), 1e-9, 'its SFED')


@check('behavioural', 'a setting written twice in the config file is reported; a plan of zero total time is computed')
def configRepeatAndInstantPlan():
    with tempfile.TemporaryDirectory() as workspace:
        config = os.path.join(workspace, 'twice.yaml')
        open(config, 'w', encoding='utf-8').write('radiobiology:\n  alphaBetaRatio: 3\nother:\n  alphaBetaRatio: 4\n')
        source, output = os.path.join(workspace, 'plans.xlsx'), os.path.join(workspace, 'out.xlsx')
        pd.DataFrame({'PlanID': ['a'], 'GKPDose': [13.0], 'BeamonTime': [0.0], 'TotalTime': [0.0],
                      'NumberofShots': [1]}).to_excel(source, index=False)
        printed = runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', config])
        if 'sets alphaBetaRatio more than once' not in printed:
            raise AssertionError(f'the repeated setting was not reported:\n{printed}')
        runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', ''])
        near(bedOf(pd.read_excel(output)).to_numpy(dtype=float), [13.0 * (1 + 13.0 / 2.47)], 1e-9,
             'an instantaneous plan is the LQ dose')


@check('behavioural', 'an unread gap column, a value like 1,200, a unit in a dose cell or header are all said')
def inputsThatAreSaid():
    with tempfile.TemporaryDirectory() as workspace:
        folder = os.path.join(workspace, 'voxels')
        os.makedirs(folder)
        pd.DataFrame({'doseFraction': [4.0, 6.0], 'timeFraction': [5.0, 3.0], 'interval_ms': [360000, None]}).to_excel(
            os.path.join(folder, 'v.xlsx'), index=False)
        printed = runModule('bedrockVoxel.py', ['--input', folder, '--output', os.path.join(workspace, 'v_out.xlsx'),
                                                '--config', ''])
        for expected in ('no interval column; every gap is the default, 3.5 s', "'interval_ms' not read"):
            if expected not in printed:
                raise AssertionError(f'{expected!r} not said:\n{printed}')
        source = os.path.join(workspace, 'cases.csv')
        open(source, 'w', encoding='utf-8').write('CaseID;BeamOnTime_sec;Dose\na;1,200;20\nb;600;80 Gy\nc;1.500;15\n')
        output = os.path.join(workspace, 'cases_out.xlsx')
        printed = runModule('bedrockSingleShot.py', ['--input', source, '--output', output, '--config', ''])
        for expected in ("2 value(s), such as '1,200'", '1 value(s) of Dose are not numbers'):
            if expected not in printed:
                raise AssertionError(f'{expected!r} not said:\n{printed}')
        frame = pd.read_excel(output)
        if not frame['BED_Dose_Gy2p47'].isna().tolist() == [False, True, False]:
            raise AssertionError(f"rows computed: {frame['BED_Dose_Gy2p47'].tolist()}")
        source = os.path.join(workspace, 'cgy.xlsx')
        pd.DataFrame({'CaseID': ['a'], 'BeamOnTime': [20.0], 'Dose (cGy)': [8000.0]}).to_excel(source, index=False)
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockSingleShot.py'), '--input', source,
                                   '--output', output, '--config', ''], capture_output=True, text=True)
        if finished.returncode == 0 or 'is not in Gy' not in finished.stdout:
            raise AssertionError(f'a cGy column was not refused:\n{finished.stdout}')


@check('behavioural', 'two headers for one quantity, an unreadable totalTime, settings of the wrong kind')
def columnsAndSettingsThatAreSaid():
    with tempfile.TemporaryDirectory() as workspace:
        source, output = os.path.join(workspace, 'plans.xlsx'), os.path.join(workspace, 'plans_out.xlsx')
        pd.DataFrame({'PlanID': ['a', 'b'], 'Dose': [13.0, 13.0], 'GKPDose': [12.0, 12.0], 'BeamonTime': [15.8, 15.8],
                      'TotalTime': ['16.8 min', None], 'NumberofShots': [11, 11]}).to_excel(source, index=False)
        printed = runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', ''])
        for expected in ("'Dose' and 'GKPDose' both give totalDose; the first is used",
                         '1 totalTime value(s) are not numbers', '1 row(s) have no totalTime'):
            if expected not in printed:
                raise AssertionError(f'{expected!r} not said:\n{printed}')
        if pd.read_excel(output)['BED_Gy2p47'].isna().tolist() != [True, False]:
            raise AssertionError('the row with an unreadable totalTime was computed')
        config = os.path.join(workspace, 'carry.yaml')
        open(config, 'w', encoding='utf-8').write('results:\n  carry: [PlanID, Dose]\n')
        runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', config])
        if list(pd.read_excel(output).columns[:2]) != ['PlanID', 'Dose']:
            raise AssertionError(f'carry as a list: {list(pd.read_excel(output).columns)}')
        open(config, 'w', encoding='utf-8').write('radiobiology:\n  partitionCoefficient: true\n')
        finished = subprocess.run([sys.executable, os.path.join(CORE, 'bedrockApproximatedBed.py'), '--input', source,
                                   '--output', output, '--config', config], capture_output=True, text=True)
        if finished.returncode == 0 or 'partitionCoefficient should be a number' not in finished.stdout:
            raise AssertionError(f'true was taken for a number:\n{finished.stdout}')
    for module in (singleShot, approximated):
        if module.defaultOutputPath(os.path.join('a', 'cases.xls')) != os.path.join('a', 'cases_with_BED.xlsx'):
            raise AssertionError(f'{module.__name__}: an .xls input gets an output Excel cannot write')


@check('behavioural', 'a .tsv output is separated by tabs')
def tsvOutput():
    with tempfile.TemporaryDirectory() as workspace:
        output = os.path.join(workspace, 'out.tsv')
        runModule('bedrockSingleShot.py', ['--input', os.path.join(EXAMPLES, 'singleShotExample.xlsx'),
                                           '--output', output, '--config', ''])
        with open(output, encoding='utf-8') as handle:
            header = handle.readline()
        if '\t' not in header or ',' in header:
            raise AssertionError(f'expected a tab-separated header, got {header!r}')


def withoutDocstring(source):
    """The code of a function as a syntax tree, its docstring left out: examples in a docstring may differ."""
    function = ast.parse(textwrap.dedent(source)).body[0]
    body = function.body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], 'value', None), ast.Constant):
        function.body = body[1:]
    return ast.dump(function)


@check('behavioural', 'the source of the default constants is cited only when they are in force')
def constantsCitedOnlyWhenUsed():
    """Pop et al. (2000) is the source of the four defaults; a run on other constants owes it nothing."""
    with tempfile.TemporaryDirectory() as workspace:
        source = os.path.join(EXAMPLES, 'singleShotExample.xlsx')
        output = os.path.join(workspace, 'out.xlsx')
        for arguments, cited in (([], True), (['--partitionCoefficient', '0.95'], False),
                                 (['--alphaBetaRatio', '3'], False)):
            printed = runModule('bedrockSingleShot.py', ['--input', source, '--output', output, '--config', '']
                                + arguments)
            if ('Pop LA' in printed) != cited:
                raise AssertionError(f'{arguments or "defaults"}: Pop et al. should {"" if cited else "not "}'
                                     f'be cited')
    # Numbered as the next entry, with the count in the first line to match.
    for module, first, entry in ((voxel, 'Please cite all four:', '\n4. The default constants'),
                                 (singleShot, 'Please cite all four:', '\n4. The default constants'),
                                 (approximated, 'Please cite all four:', '\n4. The default constants')):
        text = module.citation(settingsFor(module))
        if not (text.startswith(first) and entry in text):
            raise AssertionError(f'{module.__name__}: {text[:40]!r} ... without {entry!r}')
    for module in (voxel, singleShot, approximated):
        if 'Pop LA' not in module.citation(settingsFor(module)):
            raise AssertionError(f'{module.__name__}: defaults without their source')
    # Whatever the wording, the first line says in words how many entries follow.
    words = {2: 'both of these', 3: 'all three', 4: 'all four', 5: 'all five', 6: 'all six'}
    for module in (voxel, singleShot, approximated):
        for settings in (settingsFor(module), settingsFor(module, alphaBetaRatio=3.0)):
            text = module.citation(settings)
            entries = len(re.findall(r'^\d+\. ', text, flags=re.MULTILINE))
            if words[entries] not in text.splitlines()[0]:
                raise AssertionError(f'{module.__name__}: {entries} entries under {text.splitlines()[0]!r}')


@check('structural', 'the code the modules share is the same in each of them')
def sharedCodeIdentical():
    """Each module is standalone, so their common parts are copies; this keeps the copies equal."""
    shared = ['loadConfig', 'applyPrecedence', 'checkSettings', 'readSourceTable', 'textEncoding', 'toNumeric',
              'writeTable', 'normalizeName', 'isBedColumn', 'splitUnitToken', 'findHeaderRow', 'toHours',
              'repairCoefficient', 'bedUnit', 'bedColumn', 'sfed', 'sfedColumn', 'phiSeries', 'citation', 'report',
              'phi']
    for name in shared:
        # phi is in the two modules whose equation has it; the voxel one has phi21 instead.
        sources = {module.__name__: withoutDocstring(inspect.getsource(getattr(module, name)))
                   for module in (voxel, singleShot, approximated) if hasattr(module, name)}
        if len(set(sources.values())) != 1:
            raise AssertionError(f'{name} differs between {", ".join(sources)}')
    for name in ('KIT_SETTINGS', 'UNIT_DIVISORS', 'SERIES_BELOW', 'POSITIVE_SETTINGS', 'NON_NEGATIVE_SETTINGS',
                 'UNIT_SETTINGS', 'POP_2000_CONSTANTS', 'CONSTANTS_CITATION', 'OUTPUT_NOTE', '__version__'):
        values = [getattr(module, name) for module in (voxel, singleShot, approximated)]
        if any(value != values[0] for value in values):
            raise AssertionError(f'{name} differs between the modules')
    cited = [line.split(':', 1)[1].strip() for line in open(os.path.join(ROOT, 'CITATION.cff'), encoding='utf-8')
             if line.startswith('version:')]
    if cited != [voxel.__version__]:
        raise AssertionError(f'CITATION.cff gives version {cited}, the modules {voxel.__version__}')
    launcher = open(os.path.join(ROOT, 'bedrockLauncher.py'), encoding='utf-8').read()
    for name, source in [(module.__name__, module.CITATION) for module in (voxel, singleShot, approximated)] + \
            [('bedrockLauncher', launcher[launcher.index('SOFTWARE_REFERENCE'):][:300])]:
        if f'version {voxel.__version__}' not in ' '.join(source.split()):
            raise AssertionError(f'{name} cites a version other than {voxel.__version__}')
    # The software's DOI: the launcher reads it from CITATION.cff; the modules, which each run alone, and the
    # README write it out, and must give the same one (or, before it exists, all say that it is still to come).
    doi = [line.split(':', 1)[1].strip().strip('"') for line in open(os.path.join(ROOT, 'CITATION.cff'),
                                                                     encoding='utf-8') if line.startswith('doi:')]
    readme = open(os.path.join(ROOT, 'README.md'), encoding='utf-8').read()
    software = ' '.join(readme[readme.index('### The software'):][:400].split())
    for name, source in [(module.__name__, ' '.join(module.CITATION.split()))
                         for module in (voxel, singleShot, approximated)] + [('README.md', software)]:
        if doi and doi[0] not in source:
            raise AssertionError(f'{name} does not cite the DOI of CITATION.cff, {doi[0]}')
        if not doi and 'assigned at first' not in source:
            raise AssertionError(f'{name} cites a DOI that CITATION.cff does not give')


@check('structural', 'the modules, and the config file, give the same default constants, those of Pop et al. (2000)')
def defaultsAgree():
    """Each module keeps its own DEFAULTS; the constants they share, and the config file's values, must match."""
    modules = (voxel, singleShot, approximated)
    for module in modules:
        for name, value in voxel.POP_2000_CONSTANTS.items():
            if module.DEFAULTS[name] != value:
                raise AssertionError(f'{module.__name__} defaults {name} to {module.DEFAULTS[name]}, Pop 2000 {value}')
    shared = set.intersection(*(set(module.DEFAULTS) for module in modules)) - {'input', 'output'}
    for name in shared:
        if len({repr(module.DEFAULTS[name]) for module in modules}) != 1:
            raise AssertionError(f'the modules disagree on the default {name}')
    for module in modules:
        configured, _ = module.loadConfig(module.DEFAULT_CONFIG_PATH, set(module.DEFAULTS))
        differing = {name: value for name, value in configured.items() if value != module.DEFAULTS[name]}
        if differing:
            raise AssertionError(f'core/bedrockConfig.yaml differs from {module.__name__}.DEFAULTS: {differing}')


HOPEWELL_2013 = [85.3, 80.8, 77.6]       # Table 4, Gy2.47


def hopewell2013InOrder(order):
    """BEDROCK's BED of the three Table 4 voxels, with the iso-centres delivered in this order."""
    settings = settingsFor(voxel)
    tables = [pd.read_excel(os.path.join(EXAMPLES, 'hopewell2013', name))
              for name in sorted(os.listdir(os.path.join(EXAMPLES, 'hopewell2013')))]
    rows = [list(tables[0]['isoCentre']).index(centre) for centre in order]
    values = []
    for table in tables:
        shots = pd.DataFrame({'doseFraction': table['doseFraction'].to_numpy()[rows],
                              'timeFraction': table['timeFraction_min'].to_numpy()[rows] / 60,
                              'interval': [6 / 60, 6 / 60, 0.0]})
        values.append(voxel.calculateBed(shots, settings))
    return np.array(values)


@check('published', 'voxel BED of three voxels of Hopewell et al. (2013), Table 4, delivered 2-1-3')
def voxelHopewell2013():
    """A three-shot plan whose BED was published by the authors of the equation.

    From the paper: the doses (Table 4), the beam-on times (Figure 1), the 6 min
    gap between iso-centres and the constants (text). Chosen here: the order of
    delivery, which the paper does not state; 2-1-3 is the one that fits, and
    the README tabulates every order. With it all three voxels come within
    0.27 Gy of Table 4, which the rounding of the published doses and times
    covers (README).
    """
    worst = np.max(np.abs(hopewell2013InOrder((2, 1, 3)) - HOPEWELL_2013))
    if not worst <= 0.27:
        raise AssertionError(f'{worst:.2f} Gy from Table 4')


@check('published', 'single-shot BED reproduces six values of Tuleasca et al. (2020)')
def singleShotTuleasca2020():
    """BED values computed by others with the same equation and constants.

    examples/tuleasca2020.xlsx holds the six values whose dose and time the paper
    gives together (README, Verification), and the BED it reports for each. All
    inputs are the paper's; nothing is chosen here. The bound, 0.052 %, is the
    agreement found and reported in the README, not a criterion set beforehand:
    the check holds that agreement.
    """
    source = os.path.join(EXAMPLES, 'tuleasca2020.xlsx')
    with tempfile.TemporaryDirectory() as workspace:
        output = os.path.join(workspace, 'tuleasca2020.xlsx')
        runModule('bedrockSingleShot.py', ['--input', source, '--output', output, '--config', ''])
        values = bedOf(pd.read_excel(output)).to_numpy(dtype=float)
    published = pd.read_excel(source)['publishedBED'].to_numpy(dtype=float)
    worst = np.max(np.abs(values / published - 1))
    if not worst <= 0.00052:
        raise AssertionError(f'{values} against {published}: {100 * worst:.3f} %')


@check('published', 'of the readings of c = 0.98, only fast 1/(1+c) and slow c/(1+c) reproduces Tuleasca et al. (2020)')
def partitionReadings():
    """The rule that splits the repair between the two components is what the published values pick out.

    The stated rule gives the fast component 1/(1+c) = 0.505 and the slow one
    c/(1+c) = 0.495. Swapping the two misses the six values of Tuleasca et al.
    (2020) by 0.84 %, an equal split by 0.43 %, and reading 0.98 as the share of
    either component by about 40 %; the stated rule comes within 0.052 %. Each
    other reading is written as the c that gives it.
    """
    table = pd.read_excel(os.path.join(EXAMPLES, 'tuleasca2020.xlsx'))

    def worst(c):
        settings = settingsFor(singleShot, partitionCoefficient=c)
        values = np.array([singleShot.calculateBed(minutes / 60, dose, settings)
                           for minutes, dose in zip(table['BeamOnTime'], table['Dose'])])
        return np.max(np.abs(values / table['publishedBED'].to_numpy(dtype=float) - 1))

    if not worst(0.98) <= 0.00052:
        raise AssertionError(f'the stated rule: {100 * worst(0.98):.3f} %')
    for reading, c, beyond in [('swapped', 1 / 0.98, 0.005), ('equal', 1.0, 0.003),
                               ('0.98 the slow share', 0.98 / 0.02, 0.1), ('0.98 the fast share', 0.02 / 0.98, 0.1)]:
        if not worst(c) > beyond:
            raise AssertionError(f'{reading}: {100 * worst(c):.3f} %, which would not tell it from the stated rule')

@check('published', 'approximated BED of ten plans of Cotrutz et al. (2024), Table 2')
def approximatedCotrutz2024():
    """A9 computed by others, with their own implementation, for ten Gamma Knife plans.

    examples/cotrutz2024.xlsx holds them (README, Verification). From the paper:
    doses, iso-centres, times, the 0.05 min gaps and the equal weighting of the
    two repair components (c = 1 here). Chosen here: the listed time read as the
    beam-on time. Nine agree to 0.065 %; the fifth does not agree with any
    number of iso-centres (README). As above, the bound is the agreement found
    and reported, not a criterion set beforehand.
    """
    source = os.path.join(EXAMPLES, 'cotrutz2024.xlsx')
    with tempfile.TemporaryDirectory() as workspace:
        output = os.path.join(workspace, 'cotrutz2024.xlsx')
        runModule('bedrockApproximatedBed.py', ['--input', source, '--output', output, '--config', '',
                                                '--partitionCoefficient', '1'])
        values = bedOf(pd.read_excel(output)).to_numpy(dtype=float)
    published = pd.read_excel(source)['publishedBED'].to_numpy(dtype=float)
    others = np.arange(len(values)) != 4
    worst = np.max(np.abs(values[others] / published[others] - 1))
    if not worst <= 0.00065:
        raise AssertionError(f'{values} against {published}: {100 * worst:.3f} %')

# ---------------------------------------------------------------------------
# Regression - fixed values from the synthetic examples
# ---------------------------------------------------------------------------

EXPECTED = {
    'singleShot': [1713.0474671547, 1635.9797578716, 2050.8306522953],
    'voxel': [2472.4838941609, 2757.2896480775, 2089.8564185363],
    'approximated': [77.1060427431, 87.779589462, 50.2294414776],
}


@check('regression', 'the BEDROCK values the README quotes beside published ones are still the values given')
def readmeVerificationValues():
    """The README's Verification section prints BEDROCK's value beside each published one.

    These are BEDROCK's own results, not published values: held here so that
    what the README says stays true. Hopewell et al. (2013): every order of
    delivery (an order and its reverse give the same BED), and the files as
    listed (1-3-2). Jones & Hopewell (2019): the five worked examples. Cotrutz
    et al. (2024): plan 5, the one that does not agree.
    """
    readme = {(1, 2, 3): [83.52, 77.16, 75.21], (1, 3, 2): [85.15, 80.80, 77.09], (2, 1, 3): [85.40, 81.06, 77.59]}
    for order in itertools.permutations((1, 2, 3)):
        near(hopewell2013InOrder(order), readme[min(order, order[::-1])], 0.005, f'Hopewell 2013, order {order}')
    with tempfile.TemporaryDirectory() as workspace:
        output = os.path.join(workspace, 'hopewell2013.xlsx')
        runModule('bedrockVoxel.py', ['--input', os.path.join(EXAMPLES, 'hopewell2013'), '--output', output,
                                      '--config', ''])
        near(bedOf(pd.read_excel(output)).to_numpy(dtype=float), readme[(1, 3, 2)], 0.005,
             'Hopewell 2013, the files as listed')
        output = os.path.join(workspace, 'jonesHopewell2019.xlsx')
        runModule('bedrockApproximatedBed.py', ['--input', os.path.join(EXAMPLES, 'jonesHopewell2019.xlsx'),
                                                '--output', output, '--config', ''])
        values = bedOf(pd.read_excel(output)).to_numpy(dtype=float)
        near(values, [70.97, 62.11, 62.50, 62.23, 128.00], 0.005, 'Jones & Hopewell 2019')
        published = pd.read_excel(os.path.join(EXAMPLES, 'jonesHopewell2019.xlsx'))['publishedBED'].to_numpy(dtype=float)
        near(values / published - 1, -0.0085, 0.003, 'Jones & Hopewell 2019, the difference the README reports')
        output = os.path.join(workspace, 'cotrutz2024.xlsx')
        runModule('bedrockApproximatedBed.py', ['--input', os.path.join(EXAMPLES, 'cotrutz2024.xlsx'),
                                                '--output', output, '--config', '', '--partitionCoefficient', '1'])
        near(bedOf(pd.read_excel(output)).to_numpy(dtype=float)[4], 61.53, 0.005, 'Cotrutz 2024, plan 5')


@check('regression', 'the examples still give the values they gave before')
def examplesUnchanged():
    """Fixed values, so a later change that moves a number cannot pass unnoticed.

    These are not evidence of correctness; the analytic checks above are. If one
    of these fails after a deliberate change, read why, then update it here.
    """
    with tempfile.TemporaryDirectory() as workspace:
        runs = [
            ('bedrockSingleShot.py', os.path.join(EXAMPLES, 'singleShotExample.xlsx'),
             'singleShot'),
            ('bedrockVoxel.py', os.path.join(EXAMPLES, 'voxelExample'), 'voxel'),
            ('bedrockApproximatedBed.py', os.path.join(EXAMPLES, 'approximatedExample.xlsx'),
             'approximated'),
        ]
        for script, source, key in runs:
            output = os.path.join(workspace, key + '.xlsx')
            runModule(script, ['--input', source, '--output', output, '--config', ''])
            values = bedOf(pd.read_excel(output)).to_numpy(dtype=float)[:3]
            near(values, EXPECTED[key], 1e-6, f'{key} example values')
        output = os.path.join(workspace, 'shots.xlsx')
        runModule('bedrockApproximatedBed.py', ['--input', os.path.join(EXAMPLES, 'approximatedExample.xlsx'),
                                                '--shots', os.path.join(EXAMPLES, 'approximatedShots'),
                                                '--output', output, '--config', ''])
        values = pd.read_excel(output)['BED_nEff_Gy2p47'].to_numpy(dtype=float)[:3]
        near(values, [77.8335831903, 88.1367850954, 50.5426058618], 1e-6, 'approximated example with shot lists')

# ---------------------------------------------------------------------------


def main():
    print()
    print('BEDROCK verification')
    print(f'  repository : {ROOT}')
    print(f'  python     : {sys.version.split()[0]}')
    print()

    failures = []
    currentGroup = None
    for group, description, function in CHECKS:
        if group != currentGroup:
            currentGroup = group
            print(f'{group}:')
        try:
            function()
            print(f'  pass  {description}')
        except Exception as error:                       # noqa: BLE001
            failures.append((description, error))
            print(f'  FAIL  {description}')
            print(f'        {error}')

    print()
    print(f'{len(CHECKS) - len(failures)} of {len(CHECKS)} checks passed.')
    if failures:
        print()
        print('The comparisons with the calculators of our own studies need their')
        print('treatment data, which is not in this repository; see README,')
        print('Verification.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
