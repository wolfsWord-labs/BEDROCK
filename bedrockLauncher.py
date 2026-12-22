#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
BEDROCK - Biologically Effective Dose Research & Open Computation Kit
Graphical launcher

A window over the three calculators, for people who would rather not type a
command.  It does not calculate anything itself: it runs the same module you
would run from a terminal, with the same arguments, and shows you its output as
it arrives.  So a result obtained here and a result obtained from the command
line come from exactly the same code.

    python bedrockLauncher.py

The window is drawn on Tk's 'clam' theme, so it looks the same on Windows,
macOS and Linux.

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
"""

import os
import queue
import shlex
import subprocess
import sys
import threading
import traceback

# Windows renders Tk blurry on a high-DPI screen unless this is set, and it has
# to be set before any window exists.
if sys.platform == 'win32':
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.join(HERE, 'core')

# ---------------------------------------------------------------------------
# What the launcher offers
# ---------------------------------------------------------------------------

REPAIR_CONSTANTS = [
    'alphaBetaRatio', 'partitionCoefficient', 'fastRepairHalfLife', 'slowRepairHalfLife',
]

MODULES = [
    {
        'key': 'singleShot',
        'label': 'Single-shot BED',
        'script': 'bedrockSingleShot.py',
        'blurb': 'One continuous exposure, no interruption. One row per case.',
        'acceptsFolder': False,
        'acceptsShots': False,
        'constants': REPAIR_CONSTANTS,
    },
    {
        'key': 'voxel',
        'label': 'Voxel BED',
        'script': 'bedrockVoxel.py',
        'blurb': 'A sequence of shots at one voxel. One file per case, one row per shot.',
        'acceptsFolder': True,
        'acceptsShots': False,
        'constants': REPAIR_CONSTANTS + ['defaultInterval'],
    },
    {
        'key': 'approximated',
        'label': 'Approximated BED',
        'script': 'bedrockApproximatedBed.py',
        'blurb': 'A whole plan, approximating its n iso-centres as identical. One row per plan.',
        'acceptsFolder': False,
        'acceptsShots': True,
        'constants': REPAIR_CONSTANTS + ['defaultInterval'],
    },
]

CONSTANT_LABELS = {
    'alphaBetaRatio': 'alpha/beta',
    'partitionCoefficient': 'c',
    'fastRepairHalfLife': 'Fast T½ (h)',
    'slowRepairHalfLife': 'Slow T½ (h)',
    'defaultInterval': 'Default gap (s)',
}

# Enough for the closing 'Done...' line and a blank; the longest citation block,
# 25 lines, is scrolled into view by showCitation.
LOG_LINES = 20

# Below this the box stops being worth having, so the window is allowed to be
# taller than the screen instead of shrinking it further.
MINIMUM_LOG_LINES = 8

# The output box will not be set in type smaller than this, however short the
# screen; an unreadable citation is no better than a hidden one.
MINIMUM_FONT_SIZE = 9

SPREADSHEET_TYPES = [
    ('Spreadsheets and CSV', '*.xlsx *.xlsm *.xls *.csv *.tsv *.txt'),
    ('All files', '*.*'),
]

SUBSCRIPTS = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')

# The launcher's own preferences, kept apart from the calculators' config file.
SETTINGS_FILE = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'bedrock',
                             'launcher.json')
DEFAULT_SETTINGS = {'desktopEntry': None}            # None: not asked yet

# The Python the starters (BEDROCK.bat, BEDROCK.command, BEDROCK.sh) open the window with, when one has been chosen:
# its path on one line, which they read before looking for a virtual environment beside the kit.
PYTHON_FILE = os.path.join(os.path.dirname(SETTINGS_FILE), 'python')



def firstFamily(names, root):
    available = set(tkfont.families(root))
    return next((name for name in names if name in available), None)


def wordmark(parent, root):
    """BEDROCK in the logo's face, light and widely spaced; thin spaces stand in for the letter spacing Tk cannot
    set. Where that face is not installed (Linux, Windows without Office), the same wordmark drawn in advance,
    at twice the size on high-density screens."""
    family = firstFamily(['Copperplate Gothic Light', 'Copperplate'], root)
    if not family:
        name = 'bedrockWordmark2x.png' if float(root.tk.call('tk', 'scaling')) >= 2.4 else 'bedrockWordmark.png'
        try:
            image = tk.PhotoImage(master=root, file=os.path.join(HERE, 'assets', name))
            label = ttk.Label(parent, image=image)
            label.image = image                         # kept, or Tk drops the image
            return label
        except tk.TclError:
            family = tkfont.nametofont('TkDefaultFont').actual('family')
    return ttk.Label(parent, text=' '.join('BEDROCK'), font=(family, 20), foreground='#3C4C57')


def wrapToWidth(label, margin=24):
    """Let a long label take as many lines as the width of its window leaves it, now and whenever the window is
    resized; a fixed wraplength would run past the edge with a wider font, or on a narrower screen."""
    window = label.winfo_toplevel()

    def fit(event=None):
        if event is not None and event.widget not in (window, label):
            return
        if window.winfo_width() > 1:
            left = label.winfo_rootx() - window.winfo_rootx()
            label.configure(wraplength=max(160, window.winfo_width() - left - margin))
    window.bind('<Configure>', fit, add='+')
    # Once more when the label is first placed: before that its left edge reads as the window's own.
    label.bind('<Map>', fit, add='+')
    label.after_idle(fit)
    return label


def unitText(ratio):
    """The unit of a BED at this alpha/beta ratio, the ratio subscripted: Gy₂.₄₇."""
    try:
        return 'Gy' + f'{float(ratio):g}'.translate(SUBSCRIPTS)
    except ValueError:
        return 'Gy'


def applyStyle(root):
    """Colours for every ttk widget on the clam theme.

    Clam draws its own frames and fields, so the window looks the same on every
    platform rather than half native, half not.
    """
    mono = firstFamily(['JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'DejaVu Sans Mono'], root)
    if mono:
        tkfont.nametofont('TkFixedFont').configure(family=mono)
    base = tkfont.nametofont('TkDefaultFont')
    size = base.cget('size')                    # points, or pixels when negative
    smaller = size + 1 if size < 0 else size - 1
    root.bedrockFonts = {                       # kept: a named font goes with its object
        'micro': tkfont.Font(root, family=base.actual('family'), size=smaller, weight='bold'),
        'blurb': tkfont.Font(root, family=base.actual('family'), size=smaller),
    }
    root.configure(background='#FFFFFF')
    for key, value in (('*Text.selectBackground', '#BFE8F8'), ('*Text.selectForeground', '#1B2A34'),
                       ('*TCombobox*Listbox.selectBackground', '#BFE8F8')):
        root.option_add(key, value)

    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background='#FFFFFF', foreground='#1B2A34', bordercolor='#C3CCD2',
                    lightcolor='#FFFFFF', darkcolor='#FFFFFF', troughcolor='#EDF1F3',
                    focuscolor='#1CADE4', selectbackground='#BFE8F8', selectforeground='#1B2A34',
                    fieldbackground='#FFFFFF', insertcolor='#1B2A34', arrowcolor='#555555')
    style.map('.', foreground=[('disabled', '#9AA6AD')])

    flat = lambda states: {k: states for k in ('background', 'lightcolor', 'darkcolor')}   # noqa: E731
    style.configure('TButton', padding=(10, 3), anchor='center')
    style.map('TButton', bordercolor=[('disabled', '#DFE3E5'), ('active', '#1CADE4'), ('focus', '#1CADE4')],
              **flat([('disabled', '#EDF1F3'), ('pressed', '#E7EDF1'), ('active', '#F4F7F9')]))
    style.configure('Primary.TButton', foreground='#FFFFFF', background='#335B74', bordercolor='#335B74',
                    lightcolor='#335B74', darkcolor='#335B74')
    style.map('Primary.TButton', foreground=[('disabled', '#9AA6AD')],
              bordercolor=[('disabled', '#DFE3E5'), ('focus', '#1CADE4')],
              **flat([('disabled', '#EDF1F3'), ('pressed', '#30566D'), ('active', '#3D6B87')]))

    style.configure('TEntry', padding=(4, 2))
    style.map('TEntry', bordercolor=[('focus', '#1CADE4')], lightcolor=[('focus', '#BFE8F8')],
              fieldbackground=[('disabled', '#EDF1F3')])
    # A constant edited away from its config value.
    style.configure('Changed.TEntry', bordercolor='#1CADE4', fieldbackground='#F2FAFE', lightcolor='#F2FAFE')
    style.configure('Constant.TEntry', padding=(4, 2))

    style.configure('TRadiobutton', indicatorbackground='#FFFFFF', indicatorforeground='#335B74',
                    upperbordercolor='#9AA6AD', lowerbordercolor='#9AA6AD', indicatormargin=(0, 0, 6, 0))
    style.map('TRadiobutton', background=[('active', '#FFFFFF')],
              upperbordercolor=[('selected', '#335B74'), ('active', '#1CADE4')],
              lowerbordercolor=[('selected', '#335B74'), ('active', '#1CADE4')])

    style.configure('TLabelframe', bordercolor='#DFE3E5', lightcolor='#FFFFFF', darkcolor='#FFFFFF')
    style.configure('TLabelframe.Label', foreground='#777777', font=root.bedrockFonts['micro'])

    for orient in ('Vertical', 'Horizontal'):
        style.configure(f'{orient}.TScrollbar', background='#DFE3E5', troughcolor='#FBFBFB',
                        bordercolor='#FBFBFB', lightcolor='#DFE3E5', darkcolor='#DFE3E5',
                        arrowcolor='#777777', gripcount=0)
        style.map(f'{orient}.TScrollbar', background=[('active', '#C3CCD2')])

    style.configure('Secondary.TLabel', foreground='#555555')
    style.configure('Muted.TLabel', foreground='#777777')
    style.configure('Blurb.TLabel', foreground='#555555', font=root.bedrockFonts['blurb'])

# ---------------------------------------------------------------------------
# Reading the kit's own defaults, so the window shows what a run would really use
# ---------------------------------------------------------------------------


def effectiveSettings(scriptName):
    """The constants a module would run with right now: its defaults, then the config.

    Imported from the module itself rather than repeated here, so the window can
    never drift from what the calculators actually do.
    """
    if CORE_DIR not in sys.path:
        sys.path.insert(0, CORE_DIR)
    moduleName = os.path.splitext(scriptName)[0]
    module = __import__(moduleName)
    settings = dict(module.DEFAULTS)
    configValues, _ = module.loadConfig(module.DEFAULT_CONFIG_PATH, set(module.DEFAULTS))
    settings.update(configValues)
    return settings, module.DEFAULT_CONFIG_PATH


def version():
    """The kit's version, read from a calculator so there is one source for it."""
    try:
        if CORE_DIR not in sys.path:
            sys.path.insert(0, CORE_DIR)
        return __import__('bedrockVoxel').__version__
    except Exception:                                   # noqa: BLE001  (a missing package: the window still opens)
        return ''


def citationText(scriptName, settings):
    """The closing citation a module prints, for these constants.

    Asked of the module rather than recognised in the output by its wording or
    position, so that editing a citation, or what a run prints, cannot quietly
    copy the wrong text.  The constants count: on the default ones a run also
    cites their source.
    """
    if CORE_DIR not in sys.path:
        sys.path.insert(0, CORE_DIR)
    try:
        return __import__(os.path.splitext(scriptName)[0]).citation(settings)
    except Exception:                                   # noqa: BLE001  (as above)
        return ''


def citationLineCount(scriptName, settings):
    """How many lines the closing citation takes, so the window can scroll back to all of it."""
    return len(citationText(scriptName, settings).splitlines())


def formatValue(value):
    """Show a number the way a person would write it, not the way Python does."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)

# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------


class LauncherWindow:

    def __init__(self, root):
        self.root = root
        self.process = None
        self.outputQueue = queue.Queue()
        self.outputPath = None
        self.constantEntries = {}
        self.loadedConstants = {}
        self.runConstants = {}
        self.runModule = None
        self.configUsable = True
        self.closed = False

        root.title('BEDROCK')

        # Windows takes its taskbar icon from the .ico, which holds every size from
        # 16 to 256 px, set as the default of every window: set on this window
        # alone, it leaves Tk's own icon on the taskbar.  macOS shows an
        # application in the Dock as a rounded tile, so it gets the mark on one
        # (512 px); Linux takes the bare marks, 256 and 64 px.  Set before the
        # window is first drawn.
        iconPath = os.path.join(HERE, 'assets', 'bedrock.ico')
        try:
            if sys.platform == 'win32' and os.path.isfile(iconPath):
                root.iconbitmap(default=iconPath)
            else:
                names = ['bedrockDock.png'] if sys.platform == 'darwin' else ['bedrockMark.png', 'bedrockMark64.png']
                self.iconImages = [tk.PhotoImage(file=os.path.join(HERE, 'assets', name))
                                   for name in names if os.path.isfile(os.path.join(HERE, 'assets', name))]
                if self.iconImages:
                    root.iconphoto(True, *self.iconImages)
        except tk.TclError:
            pass

        outer = ttk.Frame(root, padding=14)
        outer.pack(fill='both', expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(4, weight=1)

        self.buildHeader(outer)
        self.buildModuleChooser(outer)
        self.buildPaths(outer)
        self.buildConstants(outer)
        self.buildLog(outer)
        self.buildActions(outer)

        self.selectModule()
        if self.closed:
            return

        self.fitToScreen()
        root.protocol('WM_DELETE_WINDOW', self.close)

    def close(self):
        """Close the window, ending a run that is still going rather than leaving it behind."""
        if self.process is not None:
            if not messagebox.askyesno('BEDROCK', 'A calculation is still running. Stop it and close?'):
                return
            self.process.terminate()
        self.root.destroy()

    def fitToScreen(self):
        """Size the window to the layout, and the output box to whatever is left.

        Everything except the output box has a fixed appetite, and on a short
        screen it can eat the lot.  So rather than assume a box height and let
        the grid squeeze it to nothing -- which is what hides the citation --
        the room left over is measured and the box is given exactly that many
        lines, in type no smaller than MINIMUM_FONT_SIZE.  showCitation then
        makes sure the lines it does show are the ones worth showing.
        """
        root = self.root
        root.update_idletasks()

        # Chrome does not depend on the output font, so it is measured once.  The
        # desktop keeps some of the screen: on Windows the taskbar and the title
        # bar, about 90 px; on Linux (GNOME) the top bar, the title bar and the
        # dock, and on macOS the menu bar and the Dock, more.
        chrome = root.winfo_reqheight() - self.log.winfo_reqheight()
        available = root.winfo_screenheight() - (90 if sys.platform == 'win32' else 150)

        lines = 0
        for size in range(self.logFont.cget('size'), MINIMUM_FONT_SIZE - 1, -1):
            self.logFont.configure(size=size)
            root.update_idletasks()
            lines = int((available - chrome) // self.logFont.metrics('linespace'))
            if lines >= LOG_LINES:
                break

        self.log.configure(height=max(MINIMUM_LOG_LINES, min(LOG_LINES, lines)))
        root.update_idletasks()
        # Never taller than the room there is: what does not fit comes out of the
        # output box, the one row that stretches, so the buttons stay in view.
        height = min(root.winfo_reqheight(), available)
        width = min(max(840, root.winfo_reqwidth()), root.winfo_screenwidth() - 40)
        root.geometry(f'{width}x{height}')
        root.minsize(720, min(560, height))

    # -- sections ----------------------------------------------------------

    def buildHeader(self, parent):
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, sticky='ew', pady=(0, 12))

        # Tk reads PNG directly, so the mark is shipped pre-sized rather than
        # scaled here: that keeps it sharp and adds no imaging dependency.
        # A missing file is not worth failing over; the wordmark carries it.
        side = ttk.Frame(header)
        side.pack(side='right', anchor='n', pady=(4, 0))
        ttk.Button(side, text='About', command=lambda: showAbout(self.root)).pack(side='right')
        # The unit of the answer, which follows the alpha/beta ratio in force.
        self.unitTag = tk.Label(side, text='Gy', font='TkFixedFont', background='#F2FAFE',
                                foreground='#2683C6', padx=8, pady=2, highlightthickness=1,
                                highlightbackground='#BFE8F8')
        self.unitTag.pack(side='right', padx=(0, 10))

        self.markImage = None
        markPath = os.path.join(HERE, 'assets', 'bedrockMark64.png')
        if os.path.isfile(markPath):
            try:
                self.markImage = tk.PhotoImage(file=markPath)
                ttk.Label(header, image=self.markImage).pack(side='left', padx=(0, 12))
            except tk.TclError:
                self.markImage = None

        words = ttk.Frame(header)
        words.pack(side='left', anchor='w')
        title = ttk.Frame(words)
        title.pack(anchor='w')
        wordmark(title, self.root).pack(side='left')
        ttk.Label(title, text=version(), font='TkFixedFont',
                  style='Muted.TLabel').pack(side='left', anchor='s', padx=(10, 0), pady=(0, 4))
        ttk.Label(words, text='Biologically Effective Dose Research & Open Computation Kit',
                  style='Secondary.TLabel').pack(anchor='w', pady=(2, 0))

    def buildModuleChooser(self, parent):
        box = ttk.LabelFrame(parent, text='CALCULATOR', padding=10)
        box.grid(row=1, column=0, sticky='ew', pady=(0, 10))

        self.moduleKey = tk.StringVar(value=MODULES[0]['key'])
        self.moduleButtons = []
        for column, module in enumerate(MODULES):
            box.columnconfigure(column, weight=1, uniform='modules')
            option = ttk.Frame(box)
            option.grid(row=0, column=column, sticky='nw', padx=(0, 18))
            button = ttk.Radiobutton(option, text=module['label'], value=module['key'],
                                     variable=self.moduleKey, command=self.selectModule)
            button.pack(anchor='w')
            self.moduleButtons.append(button)
            ttk.Label(option, text=module['blurb'], style='Blurb.TLabel', wraplength=230,
                      justify='left').pack(anchor='w', padx=(22, 0), pady=(2, 0))

    def buildPaths(self, parent):
        box = ttk.LabelFrame(parent, text='FILES', padding=10)
        box.grid(row=2, column=0, sticky='ew', pady=(0, 10))
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text='Input').grid(row=0, column=0, sticky='w', padx=(0, 8))
        self.inputVar = tk.StringVar()
        self.inputVar.trace_add('write', lambda *_: self.suggestOutput())
        ttk.Entry(box, textvariable=self.inputVar, font='TkFixedFont').grid(row=0, column=1, sticky='ew')

        buttons = ttk.Frame(box)
        buttons.grid(row=0, column=2, sticky='w', padx=(8, 0))
        ttk.Button(buttons, text='File…', width=8,
                   command=self.browseInputFile).pack(side='left')
        self.folderButton = ttk.Button(buttons, text='Folder…', width=9,
                                       command=self.browseInputFolder)
        self.folderButton.pack(side='left', padx=(4, 0))

        # The approximated calculator's optional folder of shot lists, one file
        # per plan: with it, A9 is also given with effective n and times.
        ttk.Label(box, text='Shot lists').grid(row=1, column=0, sticky='w',
                                               padx=(0, 8), pady=(8, 0))
        self.shotsVar = tk.StringVar()
        self.shotsEntry = ttk.Entry(box, textvariable=self.shotsVar, font='TkFixedFont')
        self.shotsEntry.grid(row=1, column=1, sticky='ew', pady=(8, 0))
        self.shotsButton = ttk.Button(box, text='Folder…', width=9, command=self.browseShots)
        self.shotsButton.grid(row=1, column=2, sticky='w', padx=(8, 0), pady=(8, 0))

        ttk.Label(box, text='Output').grid(row=2, column=0, sticky='w',
                                           padx=(0, 8), pady=(8, 0))
        self.outputVar = tk.StringVar()
        ttk.Entry(box, textvariable=self.outputVar, font='TkFixedFont').grid(row=2, column=1, sticky='ew',
                                                                             pady=(8, 0))
        ttk.Button(box, text='Save as…', width=10,
                   command=self.browseOutput).grid(row=2, column=2, sticky='w',
                                                   padx=(8, 0), pady=(8, 0))

    def buildConstants(self, parent):
        self.constantsBox = ttk.LabelFrame(parent, text='CONSTANTS', padding=10)
        self.constantsBox.grid(row=3, column=0, sticky='ew', pady=(0, 10))

        self.constantsGrid = ttk.Frame(self.constantsBox)
        self.constantsGrid.pack(fill='x')

        self.configNote = ttk.Label(self.constantsBox, text='', style='Muted.TLabel',
                                    wraplength=680)
        self.configNote.pack(anchor='w', pady=(8, 0))
        wrapToWidth(self.configNote)

    def buildLog(self, parent):
        box = ttk.LabelFrame(parent, text='OUTPUT', padding=6)
        box.grid(row=4, column=0, sticky='nsew', pady=(0, 10))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)

        # A named font, so it can be shrunk later if the screen is short.
        self.logFont = tkfont.Font(font='TkFixedFont')
        # Left editable in Tk's eyes but blocked at the keyboard: a disabled Text
        # cannot be selected from or copied out of, and copying the citation is
        # most of what this box is for.
        self.log = tk.Text(box, height=LOG_LINES, wrap='word', font=self.logFont,
                           background='#FBFBFB', foreground='#1B2A34',
                           relief='flat', borderwidth=0, highlightthickness=1,
                           highlightbackground='#DFE3E5', highlightcolor='#DFE3E5',
                           insertbackground='#1B2A34', padx=8, pady=6)
        self.log.bind('<Key>', self.onLogKey)
        for modifier in ('Control', 'Command') if sys.platform == 'darwin' else ('Control',):
            self.log.bind(f'<{modifier}-a>', self.selectAllLog)
            self.log.bind(f'<{modifier}-A>', self.selectAllLog)
        self.log.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(box, orient='vertical', command=self.log.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.log.configure(yscrollcommand=scroll.set)

    def buildActions(self, parent):
        box = ttk.Frame(parent)
        box.grid(row=5, column=0, sticky='ew')
        box.columnconfigure(1, weight=1)

        self.runButton = ttk.Button(box, text='Run', width=12, command=self.run, style='Primary.TButton')
        self.runButton.grid(row=0, column=0, sticky='w')

        # A small dot in the tone of the state, then the sentence.
        line = ttk.Frame(box)
        line.grid(row=0, column=1, sticky='w', padx=12)
        self.statusDot = tk.Canvas(line, width=9, height=9, highlightthickness=0, background='#FFFFFF')
        self.statusDot.create_oval(1, 1, 8, 8, outline='', fill='#9AA6AD', tags='dot')
        self.statusDot.pack(side='left', padx=(0, 6))
        self.status = ttk.Label(line, text='Ready.')
        self.status.pack(side='left')

        self.copyCitationButton = ttk.Button(box, text='Copy citation',
                                             command=self.copyCitation, state='disabled')
        self.copyCitationButton.grid(row=0, column=2, sticky='e', padx=(0, 6))

        ttk.Button(box, text='Copy output',
                   command=self.copyLog).grid(row=0, column=3, sticky='e', padx=(0, 6))

        self.openButton = ttk.Button(box, text='Open folder',
                                     command=self.openResultsFolder, state='disabled')
        self.openButton.grid(row=0, column=4, sticky='e')

        notice = ttk.Label(parent,
                           text='Not a medical device, not for clinical use - see DISCLAIMER.md. '
                                'AGPL-3.0-or-later; see LICENSE and COMMERCIAL.md.',
                           style='Muted.TLabel', wraplength=1200)
        notice.grid(row=6, column=0, sticky='w', pady=(10, 0))
        wrapToWidth(notice)

    # -- behaviour ---------------------------------------------------------

    def setStatus(self, text, tone='idle'):
        self.status.configure(text=text)
        self.statusDot.itemconfigure('dot', fill={'idle': '#9AA6AD', 'running': '#1CADE4', 'done': '#3E8853', 'error': '#B4443A'}[tone])

    def currentModule(self):
        key = self.moduleKey.get()
        return next(module for module in MODULES if module['key'] == key)

    def selectModule(self):
        """Re-draw the parts of the window that depend on which calculator is chosen."""
        module = self.currentModule()

        # A finished run's output must not be left sitting under a different
        # calculator's name: its citation would be the wrong one to copy.
        # The input belongs to the calculator it was chosen for: each expects a
        # different shape of file, so carrying it across only produces a
        # confusing failure two clicks later.
        if self.process is not None:
            return
        self.folderButton.configure(state='normal' if module['acceptsFolder'] else 'disabled')
        for widget in (self.shotsEntry, self.shotsButton):
            widget.configure(state='normal' if module['acceptsShots'] else 'disabled')
        if self.log.get('1.0', 'end').strip() or self.inputVar.get().strip() or self.shotsVar.get().strip():
            self.clearLog()
            self.inputVar.set('')
            self.shotsVar.set('')
            self.outputVar.set('')
            self.outputPath = None
            self.openButton.configure(state='disabled')
            self.copyCitationButton.configure(state='disabled')
            self.setStatus('Ready.')

        self.configUsable = True
        try:
            settings, configPath = effectiveSettings(module['script'])
        except ImportError as error:
            messagebox.showerror(
                'BEDROCK',
                'The calculators need pandas, numpy and openpyxl.\n\n'
                'Install them with:\n    pip install -r requirements.txt\n\n'
                f'({error})'
            )
            self.closed = True
            self.root.destroy()
            return
        except (SystemExit, Exception) as error:              # noqa: BLE001  (a config file that cannot be read)
            messagebox.showwarning(
                'BEDROCK',
                f'The config file could not be used, so the module\'s own values are shown.\n\n{error}'
            )
            moduleName = os.path.splitext(module['script'])[0]
            settings, configPath = dict(__import__(moduleName).DEFAULTS), ''
            # The run must then leave the file out too, or the module stops on it.
            self.configUsable = False

        self.loadedConstants = {name: settings[name] for name in module['constants']}

        for child in self.constantsGrid.winfo_children():
            child.destroy()
        self.constantEntries = {}
        for column, name in enumerate(module['constants']):
            cell = ttk.Frame(self.constantsGrid)
            cell.grid(row=0, column=column, padx=(0, 14), sticky='w')
            ttk.Label(cell, text=CONSTANT_LABELS[name], style='Secondary.TLabel').pack(anchor='w')
            variable = tk.StringVar(value=formatValue(settings[name]))
            entry = ttk.Entry(cell, textvariable=variable, width=10, font='TkFixedFont', style='Constant.TEntry')
            entry.pack()
            variable.trace_add('write', lambda *_, n=name, e=entry: self.constantChanged(n, e))
            self.constantEntries[name] = variable

        source = configPath if configPath and os.path.isfile(configPath) else None
        self.configNote.configure(
            text=f'From {os.path.basename(source)}; a change here applies to this run only.'
            if source else 'No config file; these are the module\'s own values.'
        )
        self.constantChanged('alphaBetaRatio', None)
        self.suggestOutput()

    def constantChanged(self, name, entry):
        """Mark a constant edited away from its loaded value, and keep the unit tag in step."""
        text = self.constantEntries[name].get().strip() if name in self.constantEntries else ''
        if entry is not None:
            try:
                changed = float(text) != float(self.loadedConstants[name])
            except ValueError:
                changed = bool(text)
            entry.configure(style='Changed.TEntry' if changed else 'Constant.TEntry')
        if name == 'alphaBetaRatio':
            self.unitTag.configure(text=unitText(text or self.loadedConstants.get(name, '')))

    def browseInputFile(self):
        path = filedialog.askopenfilename(title='Input file', filetypes=SPREADSHEET_TYPES)
        if path:
            self.inputVar.set(path)

    def browseInputFolder(self):
        path = filedialog.askdirectory(title='Folder of input files')
        if path:
            self.inputVar.set(path)

    def browseShots(self):
        path = filedialog.askdirectory(title='Folder of shot lists, one file per plan')
        if path:
            self.shotsVar.set(path)

    def browseOutput(self):
        path = filedialog.asksaveasfilename(
            title='Save results as', defaultextension='.xlsx',
            filetypes=[('Excel workbook', '*.xlsx'), ('CSV', '*.csv'), ('Tab-separated', '*.tsv')])
        if path:
            self.outputVar.set(path)

    def suggestOutput(self):
        """Offer an output path beside the input, without overwriting a chosen one."""
        inputPath = self.inputVar.get().strip()
        if not inputPath:
            return
        if os.path.isdir(inputPath):
            # Beside the folder, not inside it: results left among the inputs get
            # picked up by the next scan.
            trimmed = inputPath.rstrip('/\\')
            suggestion = os.path.join(os.path.dirname(trimmed),
                                      f'{os.path.basename(trimmed)}_results.xlsx')
        else:
            stem, _ = os.path.splitext(inputPath)
            suggestion = f'{stem}_with_BED.xlsx'
        current = self.outputVar.get().strip()
        if not current or current.endswith(('_with_BED.xlsx', '_results.xlsx')):
            self.outputVar.set(suggestion)

    def buildCommand(self):
        """The exact command line this run corresponds to."""
        module = self.currentModule()
        command = [sys.executable, '-u', os.path.join(CORE_DIR, module['script']),
                   '--input', self.inputVar.get().strip(),
                   '--output', self.outputVar.get().strip()]
        if not self.configUsable:
            command += ['--config', '']
        if module['acceptsShots'] and self.shotsVar.get().strip():
            command += ['--shots', self.shotsVar.get().strip()]
        for name, variable in self.constantEntries.items():
            text = variable.get().strip()
            if not text:
                continue
            try:
                value = float(text)
            except ValueError:
                raise ValueError(f'{CONSTANT_LABELS[name]} is not a number: {text!r}')
            if value != float(self.loadedConstants[name]):
                command += [f'--{name}', str(value)]
        return command

    def run(self):
        if self.process is not None:
            return
        inputPath = self.inputVar.get().strip()
        if not inputPath:
            messagebox.showwarning('BEDROCK', 'Choose an input file or folder first.')
            return
        if not os.path.exists(inputPath):
            messagebox.showwarning('BEDROCK', f'There is nothing at:\n{inputPath}')
            return
        if not self.outputVar.get().strip():
            messagebox.showwarning('BEDROCK', 'Choose where the results should go.')
            return
        shots = self.shotsVar.get().strip()
        if self.currentModule()['acceptsShots'] and shots and not os.path.isdir(shots):
            messagebox.showwarning('BEDROCK', f'There is no folder at:\n{shots}')
            return

        try:
            command = self.buildCommand()
        except ValueError as error:
            messagebox.showwarning('BEDROCK', str(error))
            return

        self.outputPath = self.outputVar.get().strip()
        # The calculator stays fixed until the run ends: its citation is the one
        # read back afterwards.
        self.runModule = self.currentModule()
        for button in self.moduleButtons:
            button.state(['disabled'])
        self.runConstants = dict(self.loadedConstants)
        for name, variable in self.constantEntries.items():
            if variable.get().strip():
                self.runConstants[name] = float(variable.get())
        self.outputQueue = queue.Queue()
        self.clearLog()
        # As it would be typed: a path with spaces is quoted, so the line can be copied and run.
        shown = subprocess.list2cmdline(command) if sys.platform == 'win32' else shlex.join(command)
        self.appendLog('$ ' + shown + '\n\n')
        self.runButton.configure(state='disabled')
        self.openButton.configure(state='disabled')
        self.copyCitationButton.configure(state='disabled')
        self.setStatus('Running…', 'running')

        # The module is asked to write UTF-8 and read as such, so a file name in any
        # script reaches the window; through a pipe Python would otherwise use the
        # computer's code page, which lacks most of them.  On Windows the module
        # opens no console window of its own.
        self.process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding='utf-8', errors='replace', bufsize=1, cwd=HERE,
            env=dict(os.environ, PYTHONIOENCODING='utf-8'),
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        threading.Thread(target=self.pumpOutput, daemon=True).start()
        self.root.after(80, self.drainOutput)

    def pumpOutput(self):
        """Read the subprocess's output on a worker thread, into the queue.

        Nothing here touches Tk.  Tkinter is not thread-safe, so widgets are
        only ever written from the main thread, in drainOutput below.
        """
        for line in self.process.stdout:
            self.outputQueue.put(('line', line))
        self.outputQueue.put(('done', self.process.wait()))

    def drainOutput(self):
        """Move whatever the worker has produced into the window. Main thread only."""
        returnCode = None
        try:
            while True:
                kind, payload = self.outputQueue.get_nowait()
                if kind == 'line':
                    self.appendLog(payload)
                else:
                    returnCode = payload
        except queue.Empty:
            pass

        if returnCode is None:
            self.root.after(80, self.drainOutput)
        else:
            self.finish(returnCode)

    def finish(self, returnCode):
        self.process = None
        self.runButton.configure(state='normal')
        for button in self.moduleButtons:
            button.state(['!disabled'])
        if returnCode == 0:
            self.setStatus('Done.', 'done')
            self.openButton.configure(state='normal')
            self.copyCitationButton.configure(state='normal')
            self.showCitation()
        else:
            self.setStatus(f'Stopped with an error (exit {returnCode}).', 'error')

    def showCitation(self):
        """Scroll back so the whole closing citation is in view, not just its tail.

        A module ends by listing what to cite.  Left scrolled to the very end,
        the first entry runs off the top -- and that is the one a reader
        most needs.  So the view is pulled back by the length of the block, which
        the module itself reports.
        """
        lines = citationLineCount(self.runModule['script'], self.runConstants)
        if not lines:
            return

        visible = int(self.log.winfo_height() // self.logFont.metrics('linespace'))

        # With room to spare, the 'Done...' line above the citation is worth
        # showing too. Without it, the box goes entirely to the citation: of the
        # two, that is the part a reader has to be able to copy.
        back = lines + 2 if visible >= lines + 2 else lines

        self.log.see('end')
        self.log.see(f'end-{back}lines')

    def clearLog(self):
        self.log.delete('1.0', 'end')

    def appendLog(self, text):
        self.log.insert('end', text)
        self.log.see('end')

    def onLogKey(self, event):
        """Keep the box read-only, without taking selection or copying away."""
        # Control everywhere, and Command on macOS (Tk reports it as Mod1).
        shortcut = 0x4 | (0x8 if sys.platform == 'darwin' else 0)
        if event.state & shortcut and event.keysym.lower() in ('c', 'a', 'insert'):
            return None
        if event.keysym in ('Left', 'Right', 'Up', 'Down', 'Home', 'End',
                            'Prior', 'Next', 'Shift_L', 'Shift_R',
                            'Control_L', 'Control_R'):
            return None
        return 'break'

    def selectAllLog(self, event=None):
        self.log.tag_add('sel', '1.0', 'end-1c')
        return 'break'

    def copyToClipboard(self, text, what):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.setStatus(f'{what} copied to the clipboard.', 'done')

    def copyCitation(self):
        """Put just the closing citation on the clipboard, ready to paste."""
        text = citationText(self.runModule['script'], self.runConstants)
        if text:
            self.copyToClipboard(text, 'Citation')

    def copyLog(self):
        self.copyToClipboard(self.log.get('1.0', 'end-1c'), 'Output')

    def openResultsFolder(self):
        if not self.outputPath:
            return
        folder = os.path.dirname(os.path.abspath(self.outputPath))
        try:
            openPath(folder)
        except Exception as error:
            messagebox.showinfo('BEDROCK', f'The results are in:\n{folder}\n\n({error})')


def openPath(path):
    """Open a file or folder with whatever the system opens it with."""
    if sys.platform == 'win32':
        os.startfile(path)
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', path])
    else:
        subprocess.Popen(['xdg-open', path])

# ---------------------------------------------------------------------------
# About - who made it, under which terms, what to cite
# ---------------------------------------------------------------------------

AUTHOR = 'Alperen Sözer'
ORCID = 'https://orcid.org/0000-0001-6475-7094'


def citationField(name, topLevel=False):
    """A value as CITATION.cff gives it, so that it is written down in one place; '' without it.

    topLevel: only the entry's own key, not one of the same name in its authors or references.
    """
    try:
        with open(os.path.join(HERE, 'CITATION.cff'), encoding='utf-8') as handle:
            for line in handle:
                if topLevel and line[:1].isspace():
                    continue
                key, _, value = line.strip().lstrip('- ').partition(':')
                if key == name:
                    return value.strip().strip('"')
    except OSError:
        pass
    return ''


CONTACT = citationField('email')
# While the repository or the DOI is missing from CITATION.cff the window says so, and without the repository
# the update check is off.
REPOSITORY_URL = citationField('repository-code', topLevel=True)     # GitHub page of BEDROCK
DOI = citationField('doi', topLevel=True)                            # the Zenodo DOI of the software
FLAG_PNG = os.path.join(HERE, 'assets', 'flagTR.png')      # from assets/flagTR.svg (Wikimedia Commons, public domain)
WOLFSWORD_PNG = os.path.join(HERE, 'assets', 'wolfswordAbout.png')   # wolfsWord_labs, the author's own mark
WOLFSWORD_PNG_2X = os.path.join(HERE, 'assets', 'wolfswordAbout2x.png')

ABOUT_LINE = ('Three calculators for the biologically effective dose of radiosurgery delivered slowly '
              'enough that sublethal damage repair cannot be ignored.')
HOW_TO_CITE = ('Each calculator prints what to cite for its run: the study in which its method was used, the source of its '
               'equation and the software, and Pop et al. (2000) when the default constants were used. The '
               'software itself:')
SOFTWARE_REFERENCE = ('Sozer A. BEDROCK: Biologically Effective Dose Research & Open Computation Kit, version 1.0.0 '
                      '(software, AGPL-3.0-or-later). Zenodo'
                      + (f'; {citationField("date-released", topLevel=True)[:4]}. doi:{DOI}' if DOI
                         else '. (DOI assigned at the first archived release; see CITATION.cff.)'))
REFERENCES = [
    ('Equations', [
        'Millar WT, Canney PA. Derivation and application of equations describing the effects of fractionated '
        'protracted irradiation, based on multiple and incomplete repair processes. Part I. Derivation of '
        'equations. Int J Radiat Biol 1993;64(3):275-291. doi:10.1080/09553009314551431',
        'Jones B, Hopewell JW. Modelling the influence of treatment time on the biological effectiveness of single '
        'radiosurgery treatments: derivation of "protective" dose modification factors. Br J Radiol '
        '2019;92(1093):20180111. doi:10.1259/bjr.20180111']),
    ('Default constants', [
        'Pop LA, Millar WT, van der Plas M, van der Kogel AJ. Radiation tolerance of rat spinal cord to pulsed dose '
        'rate (PDR-) brachytherapy: the impact of differences in temporal dose distribution. Radiother Oncol '
        '2000;55(3):301-315. doi:10.1016/S0167-8140(00)00205-X']),
    ('Single-fraction equivalent dose', [
        'Park C, Papiez L, Zhang S, Story M, Timmerman RD. Universal survival curve and single fraction equivalent '
        'dose: useful tools in understanding potency of ablative radiotherapy. Int J Radiat Oncol Biol Phys '
        '2008;70(3):847-852. doi:10.1016/j.ijrobp.2007.10.059']),
    ('Method used in', [
        'Sozer A, Cahill J, Waterworth A, Bhattacharyya D. Beyond the physical dose: implications of biologically '
        'effective dose variations in the stereotactic radiosurgical treatment of trigeminal neuralgia. '
        'J Neurosurg 2026;144:1134-1144. doi:10.3171/2025.8.JNS251168',
        'Sozer A, Sahin MC, Sozer B, Sozer E, Bayik P, Tokgoz N, Emmez H, Kaymaz M, Yaman ME. Radioneuromodulation '
        'of nucleus accumbens for addiction: the first animal study. World Neurosurg 2024;191:e779-e791. '
        'doi:10.1016/j.wneu.2024.09.043',
        'Sozer A, Balaban Z, Kavakli H, Kuzucu P, Dagli O, Borcek AO, Emmez H, Kurt G, Karaaslan B. Biologically effective dose and source age: '
        'assessing the complete service cycle of a Gamma Knife device in vestibular schwannoma treatment. '
        'Neurosurg Rev 2026;49:730. doi:10.1007/s10143-026-04663-6']),
]


def link(parent, text, url):
    """A label that opens `url` when clicked; plain grey text when there is no address yet."""
    import webbrowser
    if not url:
        return ttk.Label(parent, text=text, style='Muted.TLabel')
    label = ttk.Label(parent, text=text, foreground='#2683C6', cursor='hand2')
    label.bind('<Button-1>', lambda event: webbrowser.open(url))
    return label


def repositoryPath(url):
    """'owner/name' of a GitHub repository address, or None."""
    import re
    found = re.match(r'https?://github\.com/([^/\s]+)/([^/\s#?]+)', (url or '').strip())
    return f"{found.group(1)}/{re.sub(r'[.]git$', '', found.group(2))}" if found else None


def versionKey(text):
    """'v0.10.2' -> (0, 10, 2, 0, 1): numbers compared as numbers, a pre-release before its release."""
    import re
    text = str(text or '')
    main = re.match(r'\D*([\d.]+)', text)
    numbers = [int(n) for n in re.findall(r'\d+', main.group(1) if main else '')[:4]]
    pre = bool(re.search(r'(a|b|rc|alpha|beta|dev|pre)\d*\s*$', text[main.end():] if main else text, re.I))
    return tuple(numbers + [0] * (4 - len(numbers))) + (0 if pre else 1,)


def checkUpdates(window):
    """Ask GitHub for the latest release, in the background, and say whether it is newer than this one.

    One request to the GitHub releases API, made only when asked; nothing about
    the user or the data is sent.
    """
    import json
    import urllib.request
    import webbrowser
    path = repositoryPath(REPOSITORY_URL)
    answer = {}

    def ask():
        try:
            request = urllib.request.Request(f'https://api.github.com/repos/{path}/releases/latest',
                                             headers={'Accept': 'application/vnd.github+json',
                                                      'User-Agent': 'BEDROCK'})
            with urllib.request.urlopen(request, timeout=10) as reply:
                data = json.loads(reply.read().decode('utf-8'))
            answer['tag'] = data.get('tag_name') or data.get('name') or ''
            answer['url'] = data.get('html_url') or f'https://github.com/{path}/releases'
        except Exception as error:                      # noqa: BLE001  (offline, no release yet, a proxy...)
            answer['error'] = str(error)

    def done():
        if not window.winfo_exists():
            return
        current = version()
        if 'error' in answer:
            if messagebox.askyesno('BEDROCK', f'Could not reach GitHub ({answer["error"]}).\n\n'
                                              'Open the releases page instead?', parent=window):
                webbrowser.open(f'https://github.com/{path}/releases')
        elif versionKey(answer['tag']) > versionKey(current):
            if messagebox.askyesno('BEDROCK', f'This is {current}; {answer["tag"]} is available.\n\n'
                                              'Open its page?', parent=window):
                webbrowser.open(answer['url'])
        else:
            messagebox.showinfo('BEDROCK', f'This is {current}, the latest release ({answer["tag"]}).',
                                parent=window)

    worker = threading.Thread(target=ask, daemon=True)
    worker.start()

    def wait():
        if worker.is_alive():
            window.after(200, wait)
        else:
            done()
    wait()


def loadSettings():
    """The launcher's preferences; the defaults wherever the file is missing or unreadable."""
    import json
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, encoding='utf-8') as handle:
            stored = json.load(handle)
        settings.update({name: stored[name] for name in DEFAULT_SETTINGS if name in stored})
    except (OSError, ValueError, TypeError):
        pass
    return settings


def saveSettings(settings):
    import json
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as handle:
            json.dump(settings, handle, indent=2)
    except OSError:
        pass


def chosenPython():
    try:
        with open(PYTHON_FILE, encoding='utf-8') as handle:
            return handle.readline().strip()
    except (OSError, ValueError):
        return ''


def choosePython(path):
    """Keep path as the starters' Python, or forget the choice when path is empty. Returns a problem, or ''."""
    try:
        if path:
            os.makedirs(os.path.dirname(PYTHON_FILE), exist_ok=True)
            with open(PYTHON_FILE, 'w', encoding='utf-8') as handle:
                handle.write(path + '\n')
        elif os.path.exists(PYTHON_FILE):
            os.remove(PYTHON_FILE)
    except OSError as error:
        return str(error)
    return ''


def missingPackages(python):
    """The packages BEDROCK needs that this Python lacks, asked of it; None when it does not run at all."""
    ask = ('import importlib.util as u; print(" ".join(n for n in ("tkinter", "numpy", "pandas", "openpyxl") '
           'if u.find_spec(n) is None))')
    try:
        finished = subprocess.run([python, '-c', ask], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return finished.stdout.split() if finished.returncode == 0 else None


def pythonRow(window):
    """Which Python the starters open the window with: one chosen here, or the first they find."""
    row = ttk.Frame(window)
    row.pack(fill='x', padx=20, pady=(6, 0))
    shown = tk.StringVar(window)

    def refresh():
        shown.set(chosenPython() or 'the first one they find (see README, Running)')

    def keep(path):
        if not path:
            return
        missing = missingPackages(path)
        if missing is None:
            messagebox.showerror('BEDROCK', f'{path} could not be run as Python.', parent=window)
            return
        if missing and not messagebox.askyesno(
                'BEDROCK', f'{path} lacks {", ".join(missing)}, which BEDROCK needs. Keep it anyway?', parent=window):
            return
        problem = choosePython(path)
        if problem:
            messagebox.showerror('BEDROCK', problem, parent=window)
        refresh()

    def browse():
        types = [('Python', 'python*.exe'), ('All files', '*.*')] if sys.platform == 'win32' else None
        keep(filedialog.askopenfilename(parent=window, title='The Python to open BEDROCK with',
                                        initialdir=os.path.expanduser('~'), **({'filetypes': types} if types else {})))

    def forget():
        problem = choosePython('')
        if problem:
            messagebox.showerror('BEDROCK', problem, parent=window)
        refresh()

    refresh()
    # The buttons are packed first: pack gives room in packing order, so a long
    # path is what gets cut short, not the buttons.
    ttk.Button(row, text='Clear', command=forget).pack(side='right')
    ttk.Button(row, text='Choose…', command=browse).pack(side='right', padx=(6, 6))
    ttk.Button(row, text='Use this one', command=lambda: keep(sys.executable)).pack(side='right')
    ttk.Label(row, text='Python for the starters:', style='Secondary.TLabel').pack(side='left', padx=(0, 8))
    ttk.Label(row, textvariable=shown).pack(side='left')
    note = ttk.Label(window, text='Used from the next start, by BEDROCK.bat, BEDROCK.command, BEDROCK.sh and the '
                                  'Linux applications entry.', style='Secondary.TLabel')
    note.pack(anchor='w', padx=20)
    wrapToWidth(note)


def systemName():
    """The operating system as people know it: 'macOS 15.1' rather than the kernel's 'Darwin 24.1.0', and the
    distribution on Linux ('Ubuntu 24.04') rather than the kernel's version."""
    import platform
    if sys.platform == 'darwin' and platform.mac_ver()[0]:
        return f'macOS {platform.mac_ver()[0]}'
    if sys.platform.startswith('linux'):
        try:
            release = platform.freedesktop_os_release()
            return release.get('PRETTY_NAME') or f"{release.get('NAME', 'Linux')} {release.get('VERSION_ID', '')}".strip()
        except (OSError, AttributeError):
            pass
    return f'{platform.system()} {platform.release()}'


def showAbout(root):
    """The About window: identity and contact, licence, this computer, how to cite, references."""
    import platform
    window = tk.Toplevel(root)
    window.title('About BEDROCK')
    window.configure(background='#FFFFFF')
    window.transient(root)
    window.resizable(True, True)

    top = ttk.Frame(window)
    top.pack(fill='x', padx=20, pady=(16, 4))
    left = ttk.Frame(top)
    left.pack(side='left', anchor='n')
    title = ttk.Frame(left)
    title.pack(anchor='w')
    window.mark = None
    markPath = os.path.join(HERE, 'assets', 'bedrockMark64.png')
    if os.path.isfile(markPath):
        window.mark = tk.PhotoImage(file=markPath)      # kept, or Tk drops the image
        ttk.Label(title, image=window.mark).pack(side='left', padx=(0, 12))
    words = ttk.Frame(title)
    words.pack(side='left')
    wordmark(words, root).pack(anchor='w')
    ttk.Label(words, text='Biologically Effective Dose Research & Open Computation Kit',
              style='Secondary.TLabel').pack(anchor='w')
    ttk.Label(left, text=ABOUT_LINE, style='Secondary.TLabel', wraplength=560,
              justify='left').pack(anchor='w', pady=(8, 0))
    made = ttk.Frame(top)
    made.pack(side='right', anchor='n', before=left)
    ttk.Label(made, text='Developed in Türkiye', font=root.bedrockFonts['micro']
              if hasattr(root, 'bedrockFonts') else None).pack(side='left', padx=(0, 10))
    if os.path.isfile(FLAG_PNG):
        window.flag = tk.PhotoImage(file=FLAG_PNG)
        ttk.Label(made, image=window.flag).pack(side='left')

    info = ttk.Frame(window)
    info.pack(fill='x', padx=20, pady=8)
    rows = [('Version', version(), None), ('Author', AUTHOR, None), ('Contact', CONTACT or '(see CITATION.cff)', 'mailto:' + CONTACT if CONTACT else None),
            ('ORCID', ORCID, ORCID),
            ('Licence', 'GNU Affero General Public License, version 3 or later; a commercial licence on request '
                        '(COMMERCIAL.md)', None),
            ('Source code', REPOSITORY_URL or '(to be added at release)', REPOSITORY_URL)]
    for row, (name, value, url) in enumerate(rows):
        ttk.Label(info, text=name + ':', style='Secondary.TLabel').grid(row=row, column=0, sticky='w',
                                                                        padx=(0, 12), pady=1)
        (link(info, value, url) if url is not None else ttk.Label(info, text=value)).grid(
            row=row, column=1, sticky='w', pady=1)
    # Beside the rows, under the flag: the author's own mark.
    info.columnconfigure(1, weight=1)
    brandPng = WOLFSWORD_PNG
    if float(window.tk.call('tk', 'scaling')) >= 2.4 and os.path.isfile(WOLFSWORD_PNG_2X):
        brandPng = WOLFSWORD_PNG_2X                     # twice the size on high-density screens, as the wordmark
    if os.path.isfile(brandPng):
        window.brandMark = tk.PhotoImage(file=brandPng)
        ttk.Label(info, image=window.brandMark).grid(row=0, column=2, rowspan=len(rows), sticky='ne',
                                                   padx=(0, max(0, (getattr(window, 'flag', window.brandMark).width()
                                                                   - window.brandMark.width()) // 2)))   # under the flag's middle
    ttk.Label(window, text='Not a medical device. For research only, not for clinical use.',
              foreground='#A88400').pack(anchor='w', padx=20, pady=(6, 2))
    try:
        import numpy
        import pandas
        packages = f'pandas {pandas.__version__}, NumPy {numpy.__version__}'
    except ImportError:
        packages = 'pandas or NumPy not installed'
    computer = ttk.Label(window, text=f'This computer: Python {platform.python_version()}, {packages}, '
                                      f'Tk {root.tk.call("info", "patchlevel")}; {systemName()}',
                         style='Secondary.TLabel', wraplength=820)
    computer.pack(anchor='w', padx=20)
    wrapToWidth(computer)
    pythonRow(window)
    if sys.platform.startswith('linux'):
        listed = tk.BooleanVar(window, value=bool(loadSettings()['desktopEntry']))

        def toggle():
            settings = loadSettings()
            settings['desktopEntry'] = listed.get()
            saveSettings(settings)
            desktopEntry(listed.get())
        ttk.Checkbutton(window, text='Linux: list BEDROCK among the applications (dock icon)', variable=listed,
                        command=toggle).pack(anchor='w', padx=20, pady=(6, 0))

    heading = root.bedrockFonts['micro'] if hasattr(root, 'bedrockFonts') else None
    ttk.Label(window, text='HOW TO CITE', font=heading, style='Muted.TLabel').pack(anchor='w', padx=20, pady=(12, 2))
    howToCite = ttk.Label(window, text=HOW_TO_CITE, wraplength=820, justify='left')
    howToCite.pack(anchor='w', padx=20)
    wrapToWidth(howToCite)
    software = ttk.Label(window, text=SOFTWARE_REFERENCE, wraplength=800, justify='left', style='Secondary.TLabel')
    software.pack(anchor='w', padx=32, pady=(2, 0))
    wrapToWidth(software, margin=36)           # packed 32 px in from both sides
    ttk.Label(window, text='REFERENCES', font=heading, style='Muted.TLabel').pack(anchor='w', padx=20, pady=(12, 2))
    frame = ttk.Frame(window)
    frame.pack(fill='both', expand=True, padx=20)
    box = tk.Text(frame, width=110, height=12, wrap='word', font='TkDefaultFont', relief='flat', borderwidth=0,
                  highlightthickness=1,
                  highlightbackground='#DFE3E5', background='#FBFBFB', padx=8, pady=6)
    bar = ttk.Scrollbar(frame, command=box.yview)
    box.configure(yscrollcommand=bar.set)
    for topic, references in REFERENCES:
        box.insert('end', topic + '\n', 'topic')
        for reference in references:
            box.insert('end', reference + '\n', 'reference')
    box.tag_configure('topic', font=heading, foreground='#777777', spacing1=6)
    box.tag_configure('reference', lmargin1=12, lmargin2=12, spacing1=2)
    box.configure(state='disabled')
    box.pack(side='left', fill='both', expand=True)
    bar.pack(side='left', fill='y')

    # Packed ahead of everything else, so that on a short screen the text above
    # gives way and the buttons stay in view.
    buttons = ttk.Frame(window)
    buttons.pack(side='bottom', fill='x', padx=20, pady=12, before=top)
    ttk.Button(buttons, text='Close', command=window.destroy).pack(side='right')
    for label, name in (('Licence', 'LICENSE'), ('Disclaimer', 'DISCLAIMER.md'), ('How to cite', 'CITATION.cff'),
                        ('Commercial licence', 'COMMERCIAL.md')):
        path = os.path.join(HERE, name)
        ttk.Button(buttons, text=label, command=lambda p=path: os.path.exists(p) and openPath(p)).pack(
            side='left', padx=(0, 6))
    updates = ttk.Button(buttons, text='Check for updates', command=lambda: checkUpdates(window))
    updates.pack(side='left', padx=(0, 6))
    if not repositoryPath(REPOSITORY_URL):
        updates.state(['disabled'])
    window.bind('<Escape>', lambda event: window.destroy())
    # Never taller than the room the desktop leaves (see fitToScreen).
    window.update_idletasks()
    available = window.winfo_screenheight() - (90 if sys.platform == 'win32' else 150)
    window.geometry(f'{min(window.winfo_reqwidth(), window.winfo_screenwidth() - 40)}x'
                    f'{min(window.winfo_reqheight(), available)}')
    return window


def showProblem(root, text):
    """Say what went wrong in a window, and keep it in a file beside the kit.

    Started without a console (pythonw, a double-click), an error would
    otherwise vanish without trace.
    """
    try:
        with open(os.path.join(HERE, 'bedrockLauncher.log'), 'a', encoding='utf-8') as handle:
            handle.write(text + '\n')
    except OSError:
        pass
    if sys.stderr:
        sys.stderr.write(text + '\n')
    try:
        messagebox.showerror('BEDROCK', text[-1500:], parent=root)
    except tk.TclError:
        pass


def desktopEntry(listed=True):
    """Linux docks take an application's icon from a desktop entry whose window class matches, not from the window,
    and show a generic one without it. So, while the setting is on, the launcher writes
    ~/.local/share/applications/bedrock.desktop, pointing at this folder, and rewrites it when the folder moves. With
    the setting off it removes that file, but only one the launcher wrote: a file someone else made is left alone."""
    # Exec quotes its argument and escapes \ " ` $ inside, then the file escapes every backslash once more.
    script = os.path.join(HERE, 'BEDROCK.sh')
    for character in '\\"`$':
        script = script.replace(character, '\\' + character)
    exec_ = ('"' + script.replace('%', '%%') + '"').replace('\\', '\\\\')
    entry = '\n'.join(['[Desktop Entry]', 'Type=Application', 'Name=BEDROCK',
                       'Comment=Biologically Effective Dose Research & Open Computation Kit',
                       'Exec=' + exec_, 'Icon=' + os.path.join(HERE, 'assets', 'bedrockMark.png').replace('\\', '\\\\'),
                       'Terminal=false', 'Categories=Science;MedicalSoftware;', 'StartupWMClass=Bedrock', ''])
    folder = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'applications')
    path = os.path.join(folder, 'bedrock.desktop')
    try:
        with open(path, encoding='utf-8') as handle:
            current = handle.read()
    except (OSError, ValueError):
        current = None
    if not listed:
        lines = (current or '').splitlines()
        if 'Name=BEDROCK' in lines and 'StartupWMClass=Bedrock' in lines:
            try:
                os.remove(path)
            except OSError:
                pass
        return
    if current == entry:
        return
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(entry)
    except OSError:
        pass                                            # a generic icon is not worth failing over


def askDesktopEntry(root):
    """Linux, first start: whether to list BEDROCK among the applications. The answer is kept, and About changes it."""
    listed = messagebox.askyesno(
        'BEDROCK', 'List BEDROCK among your applications, with its icon in the dock?\n\n'
                   'You can change this later in About.', parent=root)
    settings = loadSettings()
    settings['desktopEntry'] = listed
    saveSettings(settings)
    desktopEntry(listed)


def main():
    if sys.platform == 'win32':
        try:
            # Its own taskbar entry, with the BEDROCK icon rather than Python's.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('BEDROCK')
        except (AttributeError, OSError, NameError):
            pass
    elif sys.platform.startswith('linux') and loadSettings()['desktopEntry'] is not None:
        desktopEntry(loadSettings()['desktopEntry'])
    try:
        # The window class (WM_CLASS bedrock / Bedrock) is what a Linux dock
        # matches against the desktop entry.
        root = tk.Tk(className='bedrock')
    except tk.TclError as error:
        # Typically a terminal with no desktop behind it: an SSH session, or a
        # server. The calculators themselves do not need one.
        print('BEDROCK: there is no display to open a window on.')
        print(f'  ({error})')
        print()
        print('The calculators run without one. From this folder, try:')
        print('  python core/bedrockSingleShot.py --help')
        print('  python core/bedrockVoxel.py --help')
        print('  python core/bedrockApproximatedBed.py --help')
        return 1

    root.report_callback_exception = lambda *problem: showProblem(root, ''.join(traceback.format_exception(*problem)))
    try:
        applyStyle(root)
        window = LauncherWindow(root)
    except Exception:                                   # noqa: BLE001  (shown, not lost without a console)
        showProblem(root, traceback.format_exc())
        return 1
    if window.closed:
        return 1
    if sys.platform.startswith('linux') and loadSettings()['desktopEntry'] is None:
        root.after(300, lambda: askDesktopEntry(root))
    root.mainloop()
    return 0


if __name__ == '__main__':
    sys.exit(main())
