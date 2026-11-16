# ruff: noqa: E501
"""Design 05's register: the chat and a friendlier window, changing no logic (phase D3).

On 27 October 2026 the owner asked for the chat extension designed, with more of a graphical
interface and a friendlier one, without changing the logic. This register holds the parts of that
design that are about the window rather than about components: the principles, the style
tokens and their contrast, the navigation, every screen with the model functions it calls, the
chat's routing rules and query templates, the wireframes -- and the contract that holds the
build to "without changing the logic": the fingerprints of every logic module no planned build
touches, recorded here, so a test fails if one changes.

Requirements, components, decisions and flaws stay in the design register (b2b7_design.py),
where the review traces them; this is what they point at.

Writes reports/b2b7/design/ui.json and the wireframes in reports/figures/b2b7/design/.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_ui.py"
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from shironeko.data.ledger_schema import (  # noqa: E402
    derivable_names,
    optional_names,
    required_names,
)
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.runs import record as log_run  # noqa: E402

OUT = REPORTS / "b2b7" / "design" / "ui.json"
FIG = FIGURES / "b2b7" / "design"

PRINCIPLES = [
    (
        "Change no logic",
        "Every screen calls a function the window's model already has, or a new part's tested interface; the cycle, the model, the store and the assistant's answer step behave exactly as before.",
    ),
    (
        "Show, then explain",
        "A result arrives as a few cards a team lead reads in seconds; the full run report is one click away, not the first thing on the screen.",
    ),
    (
        "One task per screen",
        "Running a cycle, asking a question and looking back are separate places, each reached in one click from home.",
    ),
    (
        "Plain words",
        "Every label says what a thing is for; every error says what happened and what to do next; every empty screen says how to fill it.",
    ),
    (
        "Colour never alone",
        "Every colour that carries meaning has a word or a symbol beside it, and every text colour passes contrast on its background.",
    ),
    (
        "Nothing leaves unless asked",
        "The privacy line is always on screen; asking Claude is a visible switch, and what it would send is said beside it.",
    ),
]

# The house palette, given roles. Text pairs are checked against WCAG's 4.5:1 for body text.
TOKENS = {
    "colours": {
        "primary": "#1F3864",
        "attention": "#7A3B00",
        "accent": "#B26A00",
        "ink": "#1A1A1A",
        "muted": "#595959",
        "surface": "#FFFFFF",
        "panel": "#F4F6FA",
        "line": "#D9D9D9",
        "selected": "#E3EAF6",
    },
    "text_on": [
        ("ink", "surface"),
        ("ink", "panel"),
        ("muted", "surface"),
        ("muted", "panel"),
        ("primary", "surface"),
        ("primary", "selected"),
        ("attention", "surface"),
        ("surface", "primary"),
    ],
    "spacing": {
        "small": "one gap (8 px at 100 % scaling)",
        "medium": "two gaps",
        "large": "three gaps",
    },
    "type": {
        "body": "the system font",
        "label": "the system font, bold",
        "title": "the system font, 1.25 times",
        "figure": "the system font, 1.6 times, bold -- the number on a card",
    },
}


def _luminance(hex_colour: str) -> float:
    rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg: str, bg: str) -> float:
    a, b = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


NAVIGATION = [
    ("Home", "house", "Ctrl+1", "S-1"),
    ("Run a cycle", "play", "Ctrl+2", "S-2"),
    ("Chat", "speech", "Ctrl+3", "S-5"),
    ("Past cycles", "clock", "Ctrl+4", "S-6"),
    ("Project", "chart", "Ctrl+5", "S-7"),
]

# Every screen, what it is for, what is on it, and which of the window's model functions it calls.
# 'new' marks a model function the build adds; each wraps logic that exists and decides nothing.
SCREENS = [
    {
        "id": "S-1",
        "name": "Home",
        "for": "the first thing a team lead sees: what to do next, and how the last cycle went",
        "who": "team lead",
        "elements": [
            "a line saying where the store is, and the privacy line",
            "four task cards -- Run this cycle, Ask a question, Past cycles, Project -- each an icon, a title and one line",
            "the last cycle as a card: its date, its decision, how many invoices are on its list, and a button to open it",
            "an empty state for a new team: 'No cycles yet. Run your first one -- it takes four steps.'",
        ],
        "calls": ["store_summary", "project_status"],
        "replaces": "nothing: the window had no home",
    },
    {
        "id": "S-2",
        "name": "Run a cycle, guided",
        "for": "a first cycle without editing a file, and every cycle after in one click",
        "who": "team lead",
        "elements": [
            "step 1, Choose your invoices: a file, a folder, or rows pasted from a spreadsheet -- in any type the window reads (phase D4) -- and the first rows as they will be read, with the sheet, the header row and the date order found, so the team sees it is the right data",
            "step 2, Match your columns: a table of the export's columns, each with a dropdown of what it means, pre-filled with the adapter's suggestions; the four required ones marked; saved as the mapping the command reads",
            "step 3, Where to keep the record: the store folder, and whether a store is already there",
            "step 4, Check and run: the choices in plain words, the options under 'More options', and one Run button",
            "for every cycle after the first: the same screen opens at step 4 with last time's choices filled in",
        ],
        "calls": [
            "file_types (new)",
            "export_preview (new)",
            "paste_preview (new)",
            "suggested_mapping (new)",
            "save_mapping (new)",
            "store_summary",
            "run",
        ],
        "replaces": "the Run a cycle tab's form",
    },
    {
        "id": "S-3",
        "name": "Running",
        "for": "a cycle that takes minutes the first time, without the window looking stuck",
        "who": "team lead",
        "elements": [
            "the cycle's stages as a checklist -- read, guard, decide, score, write, seal -- marked done together when the run returns, because the cycle reports once, at its end",
            "a moving bar and 'the first cycle trains a model and can take a few minutes'",
            "closing the window asks first: a cycle stopped part-way leaves the store as it was",
        ],
        "calls": ["run"],
        "replaces": "the progress bar beside the Run button",
    },
    {
        "id": "S-4",
        "name": "This cycle's result",
        "for": "the result at a glance, then the list, then the detail",
        "who": "team lead and collectors",
        "elements": [
            "a status chip: List written, Refused, Cannot train yet, or Already run -- in words, with a symbol",
            "cards, each a field of the cycle's run report: invoices on the list, what the cycle decided and why, scored as of, the edge over sorting by size, the trial (on or off, and how many held), the largest invoices",
            "what the list cannot answer, as a band across the screen, never folded away",
            "the list as a table: rank, invoice, payer, amount, due, likelihood (a bar with its percentage), segment (a chip with its name), action; sortable by any column, a search box, and filter chips by segment",
            "a detail panel for the selected invoice: its action, its reasons as a list, and -- with a trial on -- whether it is held",
            "buttons: Open in Excel, Open the folder, Read the full report",
            "step 63: the follow-ups, a third view beside the glance and the list -- the invoices to remind before they fall due and the statutory sums the overdue ones carry, as the cycle wrote them, with what they add up to, what each rests on, and Open the follow-ups",
        ],
        "calls": ["run", "cell", "summary_cards (new)", "followup_line (new)", "open_path"],
        "replaces": "the run report as the first thing on screen",
    },
    {
        "id": "S-5",
        "name": "Chat",
        "for": "questions in plain words -- about the project, about an invoice, about the ledger as a whole, about the list -- answered by the part that can answer them",
        "who": "anyone",
        "elements": [
            "the conversation as message bubbles, the newest at the bottom",
            "under every answer, a badge saying which part answered -- the record, the ledger's rows, a query, the work list, the navigator -- and whether Claude did",
            "its sources as chips that open the file; for a query, a 'Show the query' line that unfolds what was run",
            "suggestion chips under the box for a team that does not know what to ask",
            "the Ask Claude switch, off by default, with what it would send said beside it",
            "a New conversation button",
        ],
        "calls": ["chat (new)", "claude_available", "open_path"],
        "replaces": "the Ask the record tab",
    },
    {
        "id": "S-6",
        "name": "Past cycles",
        "for": "what each earlier cycle said, and where its files are",
        "who": "team lead and administrator",
        "elements": [
            "every sealed cycle as a row of a timeline: date, decision, invoices on the list, sealed at (local time)",
            "the store's size and retention on one line",
            "selecting a cycle shows its cards, as on This cycle's result, and Open the folder",
        ],
        "calls": ["store_summary", "open_path"],
        "replaces": "the Store tab",
    },
    {
        "id": "S-7",
        "name": "Project",
        "for": "where the project stands, and every document",
        "who": "the owner and anyone reviewing it",
        "elements": [
            "each stage as a bar with its status in words",
            "the steps still open, as sentences",
            "the documents as a grid of cards by folder, each opening the document",
        ],
        "calls": ["project_status", "documents", "open_path"],
        "replaces": "the Project tab",
    },
]
EVERYWHERE = [
    "a sidebar with the five places, each an icon and a word, and its keyboard shortcut",
    "a Find box at the top (the navigator, C-13), Ctrl+F",
    "the privacy line at the bottom: nothing leaves this machine unless you ask Claude",
    "a short message in the corner when slow work finishes, so a team lead can work elsewhere meanwhile",
]

# The model functions the build adds. Each wraps logic that exists; none decides anything new.
NEW_MODEL_FUNCTIONS = {
    "export_preview": "the export's first rows, read by export_head -- export_columns' own reading, split out in step 46 so the preview and the template read an export the same way",
    "suggested_mapping": "shironeko.data.ledger_adapter.suggest_mapping, with each canonical field's meaning and whether it is required",
    "save_mapping": "the mapping the team chose, written by write_mapping_template with the team's choices in place of its suggestions, and read by load_ledger",
    "summary_cards": "the cycle's run report, as labelled values: fields of the report, never a figure computed from the list",
    "chat": "one turn of a conversation, routed to the part that answers it (C-14)",
    "file_types": "every type the window reads, and for each one it cannot, what to export instead (C-16)",
    "paste_preview": "rows pasted from a spreadsheet, read as the readers read a tab-separated file (C-16)",
    "followup_line": "what a cycle's follow-ups add up to, in a line: the sealed record's own figures, as the cycle summed them (step 63, FL-72)",
}
# What each new model function calls, by its importable name; a name in a file the build adds is
# checked once that file exists.
WRAPS = {
    "export_preview": ["shironeko.cycle.export_columns"],
    "suggested_mapping": [
        "shironeko.data.ledger_adapter.suggest_mapping",
        "shironeko.data.ledger_schema.required_names",
    ],
    "save_mapping": [
        "shironeko.data.ledger_adapter.write_mapping_template",
        "shironeko.data.ledger_adapter.load_ledger",
    ],
    "summary_cards": ["shironeko.delivery.RunReport"],
    "chat": ["shironeko.assistant.chat.Conversation"],
    "file_types": ["shironeko.data.readers.FILE_TYPES"],
    "paste_preview": ["shironeko.data.readers.read_pasted"],
    "followup_line": ["shironeko.followups.summary"],
}

# --------------------------------------------------------------------------- the chat
#
# The router's rules, in the order they are tried. Offline is the default; with Claude, the same
# rule decides which tool, and Claude writes the query or the reply from the tool's result --
# except for a team's own ledger, whose rows and results never leave the machine (D-19).

ROUTES = [
    {
        "order": 1,
        "when": "the guardrails screen the message -- a key, a password, pasted rows",
        "tool": "guardrails",
        "short": "a key, a password or pasted rows",
        "offline": "answered on this machine; nothing about it is sent",
        "with_claude": "the same: a screened message is never sent",
    },
    {
        "order": 2,
        "when": "it asks to go somewhere or do something in the window -- 'take me to', 'open', 'show me the list'",
        "tool": "C-13 navigator",
        "short": "go somewhere, or do something, in the window",
        "offline": "the navigator's route; anything that writes waits for the click",
        "with_claude": "the navigator's Claude path: one tool from the catalogue",
    },
    {
        "order": 3,
        "when": "it names an invoice and asks one of its facts",
        "tool": "C-15 row by id",
        "short": "one invoice's fact",
        "offline": "the invoice's own row, read by its exact id from the query tool's read-only database -- no index of the ledger to build, and an id like 0042 never read as 42",
        "with_claude": "the same row, read here; the reply is composed on this machine, because the row is the team's",
    },
    {
        "order": 4,
        "when": "it asks a count, a total, a median, an average, a share, a 'most' or a 'top' over invoices, payers or amounts",
        "tool": "C-15 query tool",
        "short": "a count, total, median, share or top",
        "offline": "a query template, if one fits; if none fits, a decline that says so -- never a figure read from one row",
        "with_claude": "Claude writes a read-only query from the schema alone; it runs here, and the answer is composed here from its result",
    },
    {
        "order": 5,
        "when": "it asks which invoices to chase, or which are likely to be late",
        "tool": "work list",
        "short": "which invoices to chase",
        "offline": "the last sealed cycle's list, from the store, with its reasons -- and held invoices marked, with a trial on",
        "with_claude": "the same list, read here",
    },
    {
        "order": 6,
        "when": "anything else -- what the project found, why it decided something, how to use the tool",
        "tool": "C-12 record assistant",
        "short": "anything else: the project, how to use it",
        "offline": "its own answer from the record, or 'the record does not say'",
        "with_claude": "Claude answers from the retrieved passages of the published record, as today",
    },
]
COMPUTATION_WORDS = [
    "how many",
    "count",
    "total",
    "sum",
    "median",
    "average",
    "mean",
    "share",
    "percent",
    "proportion",
    "most",
    "least",
    "top",
    "highest",
    "lowest",
    "rank",
]
QUERY_TEMPLATES = [
    ("count", "how many invoices, overall or for one payer, agency, period or segment"),
    ("total", "the total amount, overall or for one of those"),
    ("median or mean", "of days to pay or of amount, overall or for one of those"),
    (
        "share late",
        "the share the ledger's own late flag marks late -- as the adapter and the guards set it, over the invoices it labels -- overall or for one of those (FL-36)",
    ),
    (
        "top",
        "the payers, agencies or periods with the most invoices, the most paid late, or the largest amounts -- five by default",
    ),
]


def schema() -> dict:
    return {
        "table": "invoices -- the canonical ledger the last cycle read, loaded read-only",
        "required": sorted(required_names()),
        "derivable": sorted(derivable_names()),
        "optional": sorted(optional_names()),
        "sent_to_claude": "these names and their meanings, and the question -- never a row, and never a query's result",
    }


# A query's bounds (FL-28): what comes back, and how long it may run, before it is stopped.
BOUNDS = {"max_rows": 200, "max_seconds": 2.0}


# --------------------------------------------------------------------------- phase D4: inputs
#
# The owner, 27 October 2026, later: "check for more GUI input and perform an extensive design
# check and create the application AI inbuilt with input for invoice data in various file types".
# Every type below is read by a package the project already installs; a type that needs one it does
# not is declined with what to export instead (D-21), and a document of an invoice is not a ledger
# (D-22).

FILE_TYPES = [
    ("CSV", ".csv", "pandas, with the delimiter and the encoding found (FL-41)", "read"),
    ("Tab-separated or plain text", ".tsv .tab .txt .dat", "pandas, the delimiter found", "read"),
    (
        "Excel workbook",
        ".xlsx .xlsm",
        "openpyxl, the ledger's sheet and header row found (FL-42)",
        "read",
    ),
    ("Parquet", ".parquet .pq", "pyarrow", "read"),
    ("Feather or Arrow", ".feather .arrow", "pyarrow", "read"),
    ("JSON", ".json", "a list of records, or an object holding one", "read"),
    ("JSON Lines", ".jsonl .ndjson", "one record a line", "read"),
    ("XML", ".xml", "lxml: repeated records, or UBL 2.1 invoices (FL-44)", "read"),
    (
        "UBL e-invoices",
        "a folder or a ZIP of .xml",
        "lxml: one invoice a file, open until paid",
        "read",
    ),
    (
        "SQLite database",
        ".db .sqlite .sqlite3",
        "sqlite3, opened read-only: the table chosen",
        "read",
    ),
    ("ZIP or GZip", ".zip .gz", "in memory, never extracted to disk (FL-53)", "read"),
    ("A folder", "-", "every supported file in it, one ledger", "read"),
    ("Rows pasted from a spreadsheet", "-", "tab-separated, as a spreadsheet copies them", "read"),
    (
        "Excel 97-2003",
        ".xls",
        "needs xlrd, not installed",
        "declined: save it as .xlsx or .csv (FL-38)",
    ),
    ("OpenDocument", ".ods", "needs odfpy, not installed", "declined: save it as .xlsx or .csv"),
    (
        "PDF or a picture of an invoice",
        ".pdf .png .jpg .tif",
        "an invoice document is not a ledger: no payment date, one invoice a page",
        "declined: export the ledger from the accounts system (D-22)",
    ),
]

# Every input a journey needs, what the window of phase D3 offers for it, and what phase D4 adds.
INPUTS = [
    (
        "the invoice data",
        "every cycle",
        "a file picker for five types",
        "every type above, a folder, pasted rows",
    ),
    (
        "which sheet",
        "an Excel workbook with a summary sheet first",
        "none: the first sheet is read",
        "the ledger's sheet found, and changeable",
    ),
    (
        "which row is the header",
        "a report with title lines above its table",
        "none: the first row is read",
        "the header row found, and changeable",
    ),
    (
        "the date order",
        "an export from the UK, Europe or Australia",
        "none: dates are read month-first",
        "day or month first, found from the dates or asked",
    ),
    (
        "lines or invoices",
        "an export with one row per invoice line",
        "none: only the first line of each invoice is kept",
        "group lines into invoices, asked",
    ),
    (
        "money written as text",
        "amounts with a currency mark or a decimal comma",
        "none: they are read as missing",
        "read as the number they show, and counted",
    ),
    ("the column match", "a first cycle", "the guided table (D3)", "unchanged"),
    (
        "default terms",
        "a ledger with neither due dates nor terms",
        "a box",
        "asked in the guided flow only when needed",
    ),
    ("the store folder", "a first cycle", "a box and a picker", "unchanged"),
    ("score as of, the trial's size", "every cycle, a trial", "boxes", "under More options"),
    ("a contact with a payer", "a trial", "none (planned in D2)", "built in step 39"),
    (
        "a question",
        "asking",
        "the chat box (D3)",
        "unchanged; rows pasted into it are offered as invoices (FL-52)",
    ),
    ("going somewhere", "finding your way", "the Find box (D2)", "built in step 39"),
    ("recent invoice files", "every cycle after", "none", "the last five on the home screen"),
    ("opening the application", "every day", "a command line", "a launcher, double-clicked (C-17)"),
]

LAUNCHER = {
    "file": "Shironeko.cmd",
    "where": "the workspace folder, beside the README",
    "starts": "Dependencies\\.venv\\Scripts\\pythonw.exe -m shironeko.gui, from the launcher's own folder, every path quoted (FL-46)",
    "console": "none: pythonw runs without one",
    "log": "%LOCALAPPDATA%\\Shironeko\\shironeko.log -- every start, and every failure with what to do (FL-45)",
    "packaged_exe": "not built: a packaged executable needs a package the project does not install, runs to hundreds of megabytes, and is often stopped by antivirus software (D-24)",
}

# The chat's training material (C-18), split before anything is measured. Development ledgers and
# phrasings are what the chat may be tuned on; sealed ones are read once, at the end, and decide
# what is adopted. The sealed ledgers are ones the chat has never seen, so the sealed set also asks
# whether it understands a ledger whose column names are new to it.
TRAINING = {
    "development_ledgers": [
        "oklahoma fixture",
        "los angeles",
        "fulton county",
        "baton rouge",
        "connecticut",
        "generated",
    ],
    "sealed_ledgers": ["act australia", "urbana", "ibm demonstration"],
    "kinds": [
        "one invoice's fact",
        "a count, total, median, mean or extreme, over the ledger or one payer",
        "a share: late by the ledger's flag, or paid past a number of days",
        "which payer or payee has the most, or the top few",
        "which invoices to chase",
        "going somewhere in the window",
        "a question for the record",
        "a question no part can answer, whose one right reply is a decline",
    ],
    "answers": "computed by pandas from the ledger as the adapter loads it, never by the chat's own code",
    "stored": "generated from a seed when measured; never written to a register or a document, which the record assistant indexes",
    "gate": "what development tuning chooses is adopted only if the sealed set says it is no worse on every measure",
}


# --------------------------------------------------------------------------- phase D4: motion
#
# The owner, 30 October 2026: "start the works on Window and Launcher, use more animated approach
# in designing it". Motion is designed here like every other part of the window: what moves, why,
# for how long, and what is shown instead when the system asks for reduced motion. Two rules hold
# it to the rest of the design. No figure moves -- every number on screen is the model's from its
# first frame (FL-35), so cards rise and rings fill while their figures stand still. And nothing
# waits for an animation: a click acts at once, ending any animation in its way (FL-54).

MOTION = {
    "frame_ms": 16,
    "fast_ms": 120,
    "base_ms": 180,
    "slow_ms": 260,
    "fill_ms": 420,
    "stagger_ms": 60,
    "easing": "ease-out cubic: quick to start, gentle to land",
    "reduced": "the system's own setting (Windows: 'Show animations in Windows' off), or the window's Motion switch: every animation replaced by its end state at once",
}

# (what moves, where, why it moves, how long, what is shown with reduced motion)
ANIMATIONS = [
    (
        "the screen changes",
        "every place",
        "a new place slides in a short way from the side its sidebar entry is on, and fades up: you see where you went",
        "base",
        "the place appears",
    ),
    (
        "the sidebar's marker",
        "sidebar",
        "a bar slides to the chosen place, so the eye follows the choice",
        "fast",
        "the bar is drawn at the place",
    ),
    (
        "hover",
        "cards, buttons, sidebar",
        "the colour eases toward the hover colour, so what can be clicked answers before it is clicked",
        "fast",
        "the colour changes at once",
    ),
    (
        "a result arrives",
        "This cycle's result",
        "the cards rise in one after another, each with the run report's own figure from its first frame",
        "slow, staggered",
        "the cards are drawn in place",
    ),
    (
        "a share",
        "result cards, home",
        "a ring fills to the share, with the share printed beside it the whole time",
        "fill",
        "the ring is drawn full to its share",
    ),
    (
        "a cycle runs",
        "Running",
        "a shimmer runs along the bar and a dot pulses beside the stage list, so a long first cycle never looks stuck; the stages tick together when the run returns, because the cycle reports once",
        "loop",
        "a still bar, and the words 'running'",
    ),
    (
        "the chat is thinking",
        "Chat",
        "three dots rise and fall in the reply's place until the answer arrives; the answer's bubble rises in",
        "loop, then base",
        "the word 'thinking', then the answer",
    ),
    (
        "work finishes",
        "every place",
        "a short message slides in at the bottom right, stays four seconds, and slides away; it also says what finished in words",
        "base",
        "the message appears and disappears",
    ),
    (
        "the launcher opens",
        "splash",
        "a small window with the name and a moving bar while the first screen is built",
        "loop",
        "the name and 'opening'",
    ),
]


def figure_motion() -> str:
    """A storyboard: a cycle's result arriving, frame by frame -- the cards rise and the ring fills;
    the figures stand still from the first frame."""
    frames = (0, 90, 180, 300)
    fig, axes = plt.subplots(1, len(frames), figsize=(14, 3.6))
    for ax, t in zip(axes, frames, strict=True):
        ax.set_xlim(0, 40)
        ax.set_ylim(0, 30)
        ax.axis("off")
        ax.add_patch(
            FancyBboxPatch(
                (0.5, 0.5), 39, 29, boxstyle="round,pad=0,rounding_size=1", fc=PANEL, ec=LINE, lw=1
            )
        )
        ax.text(2, 27, f"{t} ms", fontsize=9, color=MUTED, va="center")
        for i, (label, value) in enumerate(
            (("On the list", "1,842"), ("Late share", "23.7%"), ("Scored as of", "31 Jan 2025"))
        ):
            start = i * MOTION["stagger_ms"]
            k = min(max((t - start) / MOTION["slow_ms"], 0.0), 1.0)
            ease = 1 - (1 - k) ** 3
            y = 13 - 4 * (1 - ease)
            alpha = 0.15 + 0.85 * ease
            x = 1.2 + i * 12.7
            ax.add_patch(
                FancyBboxPatch(
                    (x, y),
                    12.2,
                    9,
                    boxstyle="round,pad=0,rounding_size=0.8",
                    fc="white",
                    ec=NAVY,
                    lw=1.1,
                    alpha=alpha,
                )
            )
            ax.text(x + 0.7, y + 7.0, label, fontsize=5.6, color=MUTED, alpha=alpha)
            ax.text(x + 0.7, y + 3.0, value, fontsize=7.8, color=INK, weight="bold", alpha=alpha)
            if i == 1:
                fill = min(max((t - start) / MOTION["fill_ms"], 0.0), 1.0)
                fill = 1 - (1 - fill) ** 3
                from matplotlib.patches import Wedge

                ax.add_patch(
                    Wedge(
                        (x + 10.4, y + 6.6),
                        1.3,
                        90 - 360 * 0.237 * fill,
                        90,
                        width=0.4,
                        fc=AMBER,
                        ec="none",
                        alpha=alpha,
                    )
                )
        ax.text(
            20,
            3.2,
            "the figures stand still; the cards and the ring move",
            fontsize=6.6,
            color=MUTED,
            ha="center",
            style="italic",
        )
    fig.suptitle(
        "A cycle's result arriving: cards rise in turn, a ring fills -- every figure the run report's own from the first frame",
        fontsize=10,
        color=NAVY,
        x=0.01,
        ha="left",
    )
    return _save(fig, "ui_motion.png")


def _held_ledgers() -> list[dict]:
    """Every real invoice ledger the project holds, from the manifests beside the raw data."""
    from shironeko.paths import RAW_DATA

    out = []
    for folder in ("municipal", "open_ledgers"):
        f = RAW_DATA / "b2b7" / folder / "MANIFEST.json"
        if f.exists():
            doc = json.loads(f.read_text(encoding="utf-8"))
            out += [
                {
                    "key": k,
                    "name": v["name"],
                    "invoices": v["rows"],
                    "licence": v["licence"],
                    "fetched": v["fetched"],
                }
                for k, v in doc.get("datasets", {}).items()
            ]
    return out


# --------------------------------------------------------------------------- the contract
#
# 'Without changing the logic', made checkable. The logic modules no planned build touches are
# fingerprinted here, as they stood when phase D3 was designed -- typed, not computed, so a change
# to one fails tests/scripts/test_ui.py until it is made deliberately: the fingerprint updated here
# and the reason recorded beside it. The files the builds of D2 and D3 are planned to change are
# listed apart, with the step that changes them.

FINGERPRINTED = "2026-10-27"
FROZEN = {
    "src/shironeko/models/late_payment.py": "7df1d676011022ba9e14bbb6b7135d42a9670728bde488217a88c706b008b7c2",
    "src/shironeko/models/worklist.py": "c266cd23beae0ddcb81bc8cf1eed286b66602cbee356c0b5ae03a4602b71640a",
    "src/shironeko/features/ledger.py": "2b2d58d688a9dd06724d637d53f86f58b137996a3c86a87c913d7728a63d61d9",
    "src/shironeko/data/ledger_schema.py": "c01fcc475c5b91b91194787fb7dd22147b78e670a8e51a14b9628641279f1292",
    "src/shironeko/data/ledger_adapter.py": "05a2facad8c3a77dec448749967a2e3aedbf5687b430df772b897eaba2afed47",
    "src/shironeko/data/guards.py": "a3c51f24150d3ffd1f83802dfb12b50bd096ab3e147944ed28e3c30ec207a255",
    "src/shironeko/schedule.py": "82a2944264c537ab90e1f76f97d23f5425ff63f814742eda9d4221335d8ca818",
    "src/shironeko/monitoring.py": "2b2ff0d59cd8210f9b75c56bb5aea5c654880e2dc7716f3fc806cc725cc1d028",
    "src/shironeko/measure.py": "65288cac321795969dc6db3bd13b27e63b08c75303a34fd0f46fe8a18bb8c76c",
    "src/shironeko/delivery.py": "a2bf2a3ecfcd23c34f103f86692f96ad9adf4f5ccb965bfccb802e84e7e0fbbb",
    "src/shironeko/assistant/answer.py": "28dd58d5825921d1998193b48d62b10e994a5c82ab354d05e91d6478222461f0",
    "src/shironeko/assistant/retrieval.py": "3dfadccaf14bcead6a3c449acbbc4afa2f75cc65b716c2156968028bc2597362",
    "src/shironeko/assistant/index.py": "6010ca5fc0e6cb51a5f645c7dd9ef9df1eb61f02a07e022c610fffa2d837db9a",
    "src/shironeko/assistant/rag.py": "52da2ef1b406a42c7b97312dfceb854ce320dcf59c97dd9e5ff93b1766782b86",
    "src/shironeko/assistant/guardrails.py": "d41982cbb7b5f021952fef0b4f1beb631b18432cf3dfa0dbd40bf0a196b903ba",
    "src/shironeko/data/loaders.py": "71931785c5cab4fa58386954778ac153f9552bb9b7862e58285871955716ed28",
    "src/shironeko/data/schemas.py": "c1957519e7ae379b4e832b86f6d16f3f7f2657461ba29cd72d71a1e19a021ead",
    "src/shironeko/economics.py": "bca29afde54db1dbff656447109a593317a5dfa4004177cddf3b29d2b5ae1b4f",
    "src/shironeko/features/history.py": "752ba4690590713b13a2a91b9d507a80d6ae6d11badcb758daad483201476183",
    "src/shironeko/synth/ledger.py": "7d3cdd7f894f52d4ef0d5c31cf0211d0d61aba699c31a31afd5b8f850bffdab6",
    "src/shironeko/tuning.py": "ca0d233aa24840b94f5db91c3b83bacce71a414f989099c229a74aa659ba5f2b",
}
PLANNED_TO_CHANGE = {
    "src/shironeko/cycle.py": "step 39: a cycle takes the store's lock (FL-19); step 46: export_columns reads through export_head, so the window's preview reads an export exactly as the template does; step 50: an export of any supported type reaches the adapter through shironeko.data.readers (FL-38 to FL-43); step 60: the edge over sorting by size measured at every depth as well as at a fifth, every figure at the fifth unchanged (R-52, FL-68); step 63: the follow-ups written beside the list, listed with it, assumed aloud in the run report and summed in the sealed record (FL-72)",
    "src/shironeko/cycles.py": "step 39: the store's lock (FL-19)",
    "src/shironeko/assistant/train.py": "step 39: the gate decides once a round (FL-27), movement reported (FL-17)",
    "src/shironeko/assistant/evaluation.py": "step 39: the gold's copies listed (FL-17)",
    "src/shironeko/assistant/corpus.py": "step 39: the README indexed (FL-25); step 66: the one assistant's intent model, weights rather than findings, left out of the index",
    "src/shironeko/assistant/navigation.py": "step 39: the catalogue's examples (FL-23); the two sets and the definition of a correct route stay as written, the sealed set held by its digest",
    "src/shironeko/gui/model.py": "steps 39, 46 and 50: new functions; existing ones keep calling the same logic, run() passing the readers' choices through and the list keeping the trial's arm; step 57: what the charts draw, read and handed on -- the list's rows, every sealed cycle's report, the public evidence's registers, a reply's table, the retired steps' count (C-19); step 60: the theme chosen, kept and read (R-51); step 63: the follow-ups beside a cycle's list read as they were written, with the sums its sealed record keeps (FL-72); step 66: its conversations are the one assistant's (C-20), made at once and its index warmed off the window's thread; the Find box stays on the navigator (FL-80)",
    "src/shironeko/gui/app.py": "steps 39, 46 and 50: the views -- five places, the guided cycle, the chat, the motion; step 57: every place draws its figures through gui/charts.py, each chart on a card with its table a click away (C-19); step 60: every colour a role of the theme in force, the switch, and V-14 on the result and a past cycle (R-51, R-52); step 63: the follow-ups, a third view of a cycle's result (FL-72); step 66: a chat with no invoices loaded names the store, and the assistant is warmed when the chat is first shown (FL-80)",
}
# The rest of the package holds no logic: package markers, command lines that call the logic, and
# the project's own plumbing. Every module is in exactly one of these four groups.
NOT_LOGIC = {
    "src/shironeko/__init__.py": "package marker",
    "src/shironeko/assistant/__init__.py": "package marker",
    "src/shironeko/data/__init__.py": "package marker",
    "src/shironeko/features/__init__.py": "package marker",
    "src/shironeko/gui/__init__.py": "package marker",
    "src/shironeko/models/__init__.py": "package marker",
    "src/shironeko/synth/__init__.py": "package marker",
    "src/shironeko/assistant/__main__.py": "the record assistant's command line",
    "src/shironeko/gui/__main__.py": "opens the window",
    "src/shironeko/docstyle.py": "the documents' house style",
    "src/shironeko/paths.py": "where the project's files live",
    "src/shironeko/runs.py": "the run log",
    "src/shironeko/progress.py": "the project's own status, measured -- it changes with every step by design",
}
NEW_FILES = {
    "src/shironeko/assistant/navigate.py": "step 39: the navigator (C-13)",
    "src/shironeko/assistant/chat.py": "step 46: the chat's router and conversation (C-14)",
    "src/shironeko/assistant/query.py": "step 46: the read-only query tool (C-15); step 66: a value the question does not hold is passed over before a pattern is built for it -- the same answer, held by an equivalence test, in a fraction of the time; step 68: a ledger's names of one length are searched in the same order in every run (FL-84)",
    "src/shironeko/assistant/chat_sets.py": "step 48: the chat's definition of a correct reply and its development and sealed questions, written before the chat (C-18)",
    "src/shironeko/data/readers.py": "step 50: every supported file type read into a frame for the adapter (C-16)",
    "src/shironeko/gui/motion.py": "step 50: the window's motion -- shapes and colours over time, never a figure (R-45)",
    "src/shironeko/gui/launch.py": "step 50: the launcher's start, its log and its check (C-17)",
    "src/shironeko/gui/actions.py": "steps 39 and 50: the navigator's catalogue bound to the window's widgets (C-11, FL-48)",
    "src/shironeko/data/long_series.py": "step 54: the Oklahoma long series, a year at a time by the frozen loader's own rules -- loaders.py untouched, and a test holds the two equal over the held years",
    "src/shironeko/gui/charts.py": "step 57: the window's charts (C-19) -- a view, importing only Tk, the window's motion and the house style; every chart drawn from the figures it is given; step 60: a palette for each theme, and V-14, the edge at every depth; step 61: every chart's read-out on hover, its mark's own row of the chart's table (FL-71)",
    "src/shironeko/gui/theme.py": "step 60: the window's colours by role in each theme, and the theme a choice means on this machine (R-51) -- a view, importing neither Tk nor the logic",
    "src/shironeko/assistant/one.py": "step 66: the one assistant -- one entry point over the parts as its skills, the intent model choosing within the safety rules, and the predictor's two skills (C-20)",
    "src/shironeko/assistant/intent.py": "step 66: the one intent model, fitted on development cases alone and kept as data (C-20, FL-73)",
    "src/shironeko/assistant/text.py": "step 66: the one text layer the intent model and the index read through (C-20)",
    "src/shironeko/assistant/one_sets.py": "step 65: the one assistant's definition of a correct reply and its fresh sealed set, written before any of its code (C-20, D-35)",
    "src/shironeko/followups.py": "step 63: the follow-ups a cycle writes beside its list -- the invoices to remind before they fall due, and the statutory sums the overdue ones carry -- worked from the list and the ledger as the cycle read it (FL-72)",
}


def fingerprint(path: str) -> str:
    """A file's fingerprint, its line endings normalised so a checkout on any system agrees."""
    text = (PROJECT_ROOT / path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text).hexdigest()


# --------------------------------------------------------------------------- wireframes

NAVY, AMBER, ATTN, INK, MUTED, PANEL, LINE, SEL = (
    TOKENS["colours"][k]
    for k in ("primary", "accent", "attention", "ink", "muted", "panel", "line", "selected")
)


def _frame(title: str, active: str):
    fig, ax = plt.subplots(figsize=(11.5, 7.0))
    ax.set_xlim(0, 115)
    ax.set_ylim(0, 70)
    ax.axis("off")
    ax.add_patch(
        FancyBboxPatch(
            (0.5, 0.5),
            114,
            69,
            boxstyle="round,pad=0,rounding_size=1.2",
            fc="white",
            ec="#9A9A9A",
            lw=1.2,
        )
    )
    ax.add_patch(FancyBboxPatch((0.5, 64), 114, 5.5, boxstyle="square,pad=0", fc=NAVY, ec=NAVY))
    ax.text(
        3,
        66.7,
        "Shironeko -- the collections work list",
        color="white",
        fontsize=10,
        va="center",
        weight="bold",
    )
    ax.add_patch(
        FancyBboxPatch(
            (60, 65.2), 40, 3, boxstyle="round,pad=0,rounding_size=0.8", fc="white", ec="white"
        )
    )
    ax.text(
        61.5,
        66.7,
        "Find -- 'run this month's export'   Ctrl+F",
        color=MUTED,
        fontsize=7.5,
        va="center",
    )
    ax.add_patch(FancyBboxPatch((0.5, 0.5), 17, 63.5, boxstyle="square,pad=0", fc=PANEL, ec=LINE))
    icons = {"Home": "⌂", "Run a cycle": "▶", "Chat": "✉", "Past cycles": "◷", "Project": "▤"}
    for i, (name, _icon, key, _s) in enumerate(NAVIGATION):
        y = 58 - i * 6
        if name == active:
            ax.add_patch(
                FancyBboxPatch(
                    (1.5, y - 2.2),
                    15,
                    4.4,
                    boxstyle="round,pad=0,rounding_size=0.8",
                    fc=SEL,
                    ec=SEL,
                )
            )
        ax.text(3, y, icons[name], fontsize=11, color=NAVY, va="center")
        ax.text(
            6.3,
            y + 0.5,
            name,
            fontsize=8.5,
            color=INK,
            va="center",
            weight="bold" if name == active else "normal",
        )
        ax.text(6.3, y - 1.3, key, fontsize=6.5, color=MUTED, va="center")
    ax.add_patch(FancyBboxPatch((17.5, 0.5), 97, 3.2, boxstyle="square,pad=0", fc=PANEL, ec=LINE))
    ax.text(
        19.5,
        2.1,
        "Nothing leaves this machine unless you ask Claude.",
        fontsize=7.5,
        color=MUTED,
        va="center",
    )
    ax.text(20, 60.5, title, fontsize=14, color=NAVY, weight="bold", va="center")
    return fig, ax


def _card(ax, x, y, w, h, title, value=None, sub=None, fc="white", ec=LINE):
    ax.add_patch(
        FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=fc, ec=ec, lw=1.1)
    )
    ax.text(x + 1.5, y + h - 2.2, title, fontsize=8, color=MUTED, va="center")
    if value is not None:
        ax.text(
            x + 1.5, y + h / 2 - 0.6, value, fontsize=15, color=NAVY, weight="bold", va="center"
        )
    if sub:
        ax.text(x + 1.5, y + 1.8, sub, fontsize=7, color=MUTED, va="center")


def _button(ax, x, y, w, label, primary=False):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            3.6,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc=NAVY if primary else "white",
            ec=NAVY,
            lw=1.1,
        )
    )
    ax.text(
        x + w / 2,
        y + 1.8,
        label,
        fontsize=8,
        color="white" if primary else NAVY,
        ha="center",
        va="center",
        weight="bold",
    )


def _save(fig, name: str) -> str:
    path = FIG / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")


def wire_home() -> str:
    fig, ax = _frame("Good morning. What would you like to do?", "Home")
    tasks = [
        ("▶", "Run this cycle", "export, check, run --\nfour steps"),
        ("✉", "Ask a question", "about the list, the\nledger or the project"),
        ("◷", "Past cycles", "what each cycle said,\nand its files"),
        ("▤", "Project", "where the project stands,\nevery document"),
    ]
    for i, (icon, title, line) in enumerate(tasks):
        x = 20 + i * 23.5
        ax.add_patch(
            FancyBboxPatch(
                (x, 40),
                21.5,
                15,
                boxstyle="round,pad=0,rounding_size=1.2",
                fc="white",
                ec=LINE,
                lw=1.2,
            )
        )
        ax.text(x + 2, 51.5, icon, fontsize=16, color=NAVY, va="center")
        ax.text(x + 2, 46.5, title, fontsize=10, color=INK, weight="bold", va="center")
        ax.text(x + 2, 43, line, fontsize=7, color=MUTED, va="center", linespacing=1.3)
    _card(ax, 20, 18, 93, 18, "Your last cycle -- 31 December 2024", None)
    for i, (label, value) in enumerate(
        (("On the list", "321"), ("Decided", "score"), ("Scored as of", "31 Dec"), ("Trial", "off"))
    ):
        ax.text(23 + i * 22, 28.5, value, fontsize=15, color=NAVY, weight="bold", va="center")
        ax.text(23 + i * 22, 24.5, label, fontsize=8, color=MUTED, va="center")
    _button(ax, 94, 20, 17, "Open this cycle", primary=True)
    ax.text(
        20,
        10,
        "A new team sees instead: 'No cycles yet. Run your first one -- it takes four steps.'",
        fontsize=8,
        color=MUTED,
        style="italic",
    )
    return _save(fig, "ui_home.png")


def wire_guide() -> str:
    fig, ax = _frame("Run a cycle -- step 2 of 4: match your columns", "Run a cycle")
    for i, step in enumerate(("1 Export", "2 Columns", "3 Store", "4 Check and run")):
        x = 20 + i * 23.5
        done, here = i < 1, i == 1
        ax.add_patch(
            FancyBboxPatch(
                (x, 54),
                21.5,
                3.6,
                boxstyle="round,pad=0,rounding_size=1.6",
                fc=NAVY if here else (SEL if done else "white"),
                ec=NAVY,
                lw=1,
            )
        )
        ax.text(
            x + 10.75,
            55.8,
            ("✓ " if done else "") + step,
            fontsize=8,
            ha="center",
            va="center",
            color="white" if here else NAVY,
            weight="bold",
        )
    ax.text(
        20,
        50,
        "Each column of your export, and what it means. We guessed where we could -- check every row.",
        fontsize=8.5,
        color=INK,
    )
    head = ("Your column", "First values", "What it means", "")
    xs = (20, 42, 70, 100)
    ax.add_patch(FancyBboxPatch((20, 44), 93, 3.4, boxstyle="square,pad=0", fc=PANEL, ec=LINE))
    for x, h in zip(xs, head, strict=True):
        ax.text(x + 1, 45.7, h, fontsize=8, weight="bold", color=INK, va="center")
    rows = [
        ("Document No", "1800451, 1800452", "invoice id (required)", "✓ guessed"),
        ("Account No", "C0053, C0058", "payer id (required)", "✓ guessed"),
        ("Invoice Date", "2024-11-02, ...", "invoice date (required)", "✓ guessed"),
        ("Gross Amount", "44.38, 923.31", "amount (required)", "✓ guessed"),
        ("Net Due Date", "2024-12-02, ...", "due date", "✓ guessed"),
        ("Clearing Date", "2024-12-20, ...", "payment date", "✓ guessed"),
        ("Region", "North, South", "-- ignore --", "no guess"),
    ]
    for r, row in enumerate(rows):
        y = 40.5 - r * 4.4
        for x, v in zip(xs, row, strict=True):
            if x == 70:
                ax.add_patch(
                    FancyBboxPatch(
                        (x, y - 1.6),
                        27,
                        3.2,
                        boxstyle="round,pad=0,rounding_size=0.6",
                        fc="white",
                        ec=NAVY if "required" in v else LINE,
                        lw=1,
                    )
                )
                ax.text(x + 1, y, v + "  ▾", fontsize=7.5, color=INK, va="center")
            else:
                ax.text(
                    x + 1,
                    y,
                    v,
                    fontsize=7.5,
                    color=MUTED if x == 100 or x == 42 else INK,
                    va="center",
                )
    ax.text(
        20,
        11,
        "Required: invoice id, payer id, invoice date, amount -- all matched.",
        fontsize=8,
        color=NAVY,
        weight="bold",
    )
    _button(ax, 74, 5.5, 17, "Back")
    _button(ax, 94, 5.5, 17, "Save and continue", primary=True)
    return _save(fig, "ui_guide.png")


def wire_results() -> str:
    fig, ax = _frame("This cycle -- 31 December 2024", "Run a cycle")
    ax.add_patch(
        FancyBboxPatch(
            (66, 58.6), 22, 3.6, boxstyle="round,pad=0,rounding_size=1.6", fc=SEL, ec=NAVY, lw=1
        )
    )
    ax.text(
        77,
        60.4,
        "✓ List written",
        fontsize=8.5,
        color=NAVY,
        ha="center",
        va="center",
        weight="bold",
    )
    cards = [
        ("On the list", "321", "invoices, ranked"),
        ("Decided", "score", "model and calibrator current"),
        ("Scored as of", "31 Dec 2024", "the latest date in the export"),
        ("Edge over size", "+22 pts", "late invoices found, out of time"),
    ]
    for i, (t, v, s) in enumerate(cards):
        _card(ax, 20 + i * 23.5, 44, 21.5, 12, t, v, s)
    ax.add_patch(
        FancyBboxPatch(
            (20, 37.5),
            93,
            5,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc="#FFF4E5",
            ec=AMBER,
            lw=1.1,
        )
    )
    ax.text(
        21.5,
        40,
        "⚠ What this list cannot answer: whether contacting an invoice changes when it is paid.",
        fontsize=8.5,
        color=ATTN,
        va="center",
        weight="bold",
    )
    ax.text(20, 34.5, "Search invoice or payer", fontsize=7.5, color=MUTED)
    for i, chip in enumerate(("All", "chronic, erratic", "worsening", "occasional", "reliable")):
        ax.add_patch(
            FancyBboxPatch(
                (50 + i * 12.5, 33.2),
                11.5,
                2.8,
                boxstyle="round,pad=0,rounding_size=1.3",
                fc=SEL if i == 0 else "white",
                ec=NAVY,
                lw=0.8,
            )
        )
        ax.text(55.75 + i * 12.5, 34.6, chip, fontsize=6.5, color=NAVY, ha="center", va="center")
    xs, head = (
        (20, 26, 40, 52, 64, 76, 95),
        ("Rank", "Invoice", "Payer", "Amount", "Likelihood", "Segment", "Action"),
    )
    ax.add_patch(FancyBboxPatch((20, 28.6), 66, 3.2, boxstyle="square,pad=0", fc=PANEL, ec=LINE))
    for x, h in zip(xs[:6], head[:6], strict=True):
        ax.text(x + 0.8, 30.2, h, fontsize=7.5, weight="bold", color=INK, va="center")
    for r, (inv, pay, amt, p, seg) in enumerate(
        (
            ("INV0002138", "C0001", "34,602.79", 0.93, "new customer"),
            ("INV0002310", "C0094", "908.40", 0.93, "chronic, erratic"),
            ("INV0002318", "C0016", "21,571.02", 0.93, "worsening"),
            ("INV0002580", "C0114", "8,527.63", 0.93, "chronic, erratic"),
            ("INV0001220", "C0070", "210.00", 0.70, "chronic, erratic"),
        )
    ):
        y = 26.2 - r * 3.6
        if r == 2:
            ax.add_patch(
                FancyBboxPatch((20, y - 1.6), 66, 3.2, boxstyle="square,pad=0", fc=SEL, ec=SEL)
            )
        for x, v in zip(xs[:4], (str(r + 1), inv, pay, amt), strict=True):
            ax.text(x + 0.8, y, v, fontsize=7, color=INK, va="center")
        ax.add_patch(
            FancyBboxPatch((64.8, y - 0.8), 7 * p, 1.6, boxstyle="square,pad=0", fc=NAVY, ec=NAVY)
        )
        ax.text(72.5, y, f"{p:.0%}", fontsize=6.5, color=INK, va="center")
        ax.text(76.8, y, seg, fontsize=6.5, color=NAVY, va="center")
    _card(ax, 88, 8, 25, 23.8, "INV0002318 -- C0016")
    for i, line in enumerate(
        (
            "Action: call before due date,",
            "review exposure (worsening)",
            "",
            "Why:",
            "• invoice is disputed",
            "• 100% late in the last 90 days",
            "• settles 33 days beyond terms",
        )
    ):
        ax.text(89.5, 27 - i * 2.4, line, fontsize=6.8, color=INK if i < 3 else MUTED, va="center")
    _button(ax, 20, 5, 20, "Open in Excel", primary=True)
    _button(ax, 42, 5, 18, "Open the folder")
    _button(ax, 62, 5, 22, "Read the full report")
    return _save(fig, "ui_results.png")


def wire_chat() -> str:
    fig, ax = _frame("Chat", "Chat")

    def bubble(y, text, me, badge=None, h=4.4):
        w = min(6 + 0.68 * len(text), 72)
        x = 113 - w if me else 20
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=1.3",
                fc=NAVY if me else PANEL,
                ec=NAVY if me else LINE,
                lw=1,
            )
        )
        ax.text(x + 1.5, y + h / 2, text, fontsize=7.8, color="white" if me else INK, va="center")
        if badge:
            ax.add_patch(
                FancyBboxPatch(
                    (20, y - 3.4),
                    len(badge) * 0.75 + 2,
                    2.6,
                    boxstyle="round,pad=0,rounding_size=1.2",
                    fc="white",
                    ec=NAVY,
                    lw=0.8,
                )
            )
            ax.text(21, y - 2.1, badge, fontsize=6.5, color=NAVY, va="center")

    bubble(52, "Which invoices should we chase first?", True, h=3.8)
    bubble(
        45.5,
        "INV0002138, INV0002310 and INV0002318 head this cycle's list -- each 93 % likely to be late.",
        False,
        "work list -- last sealed cycle, 31 Dec 2024",
        h=3.8,
    )
    bubble(36.5, "How many invoices did C0016 have this year?", True, h=3.8)
    bubble(
        30,
        "C0016 had 14 invoices, 9 of them paid late.",
        False,
        "query -- run on this machine   ▸ Show the query",
        h=3.8,
    )
    bubble(21, "Why does the product rank on probability?", True, h=3.8)
    bubble(
        14.5,
        "Because the product is collector time, and probability finds more late invoices (D-2).",
        False,
        "the record -- Design 01  ·  Ranking study",
        h=3.8,
    )
    for i, chip in enumerate(
        (
            "Which invoices are held this cycle?",
            "Total overdue by payer",
            "How do I write a mapping?",
        )
    ):
        ax.add_patch(
            FancyBboxPatch(
                (20 + i * 31, 8.4),
                29.5,
                2.4,
                boxstyle="round,pad=0,rounding_size=1.1",
                fc="white",
                ec=LINE,
                lw=0.8,
            )
        )
        ax.text(21 + i * 31, 9.6, chip, fontsize=6.3, color=NAVY, va="center")
    # the box a question is typed into, with Send
    ax.add_patch(
        FancyBboxPatch(
            (20, 4.2), 76, 3.4, boxstyle="round,pad=0,rounding_size=0.8", fc="white", ec=NAVY, lw=1
        )
    )
    ax.text(
        21.5,
        5.9,
        "Ask about the list, the ledger or the project...",
        fontsize=7.5,
        color=MUTED,
        va="center",
    )
    _button(ax, 98, 4.1, 15, "Send", primary=True)
    ax.text(84, 60.6, "Ask Claude  ○ off", fontsize=8, color=NAVY, va="center", weight="bold")
    ax.text(
        64,
        58.0,
        "Claude would see the question and the schema -- never your rows",
        fontsize=6.3,
        color=MUTED,
        va="center",
    )
    return _save(fig, "ui_chat.png")


def figure_router() -> str:
    """The chat's router: one message, six rules tried in order, one part answering."""
    fig, ax = plt.subplots(figsize=(12, 5.2))
    ax.set_xlim(0, 120)
    ax.set_ylim(0, 52)
    ax.axis("off")
    ax.add_patch(
        FancyBboxPatch(
            (2, 21), 20, 10, boxstyle="round,pad=0,rounding_size=1.2", fc=SEL, ec=NAVY, lw=1.4
        )
    )
    ax.text(12, 27.5, "C-14 Chat", fontsize=10.5, color=NAVY, ha="center", weight="bold")
    ax.text(
        12,
        24,
        "one message,\nrules tried in order",
        fontsize=7.5,
        color=INK,
        ha="center",
        va="center",
    )
    for i, r in enumerate(ROUTES):
        y = 46 - i * 8
        ax.add_patch(
            FancyBboxPatch(
                (36, y - 3),
                32,
                6,
                boxstyle="round,pad=0,rounding_size=1",
                fc="white",
                ec=LINE,
                lw=1,
            )
        )
        ax.text(
            37.5,
            y,
            f"{r['order']}. {r['short']}",
            fontsize=6.6,
            color=INK,
            va="center",
        )
        ax.add_patch(
            FancyArrowPatch(
                (22, 26), (36, y), arrowstyle="-|>", mutation_scale=10, lw=0.9, color="#8A8A8A"
            )
        )
        is_new = r["tool"].startswith("C-15")
        ax.add_patch(
            FancyBboxPatch(
                (76, y - 3),
                26,
                6,
                boxstyle="round,pad=0,rounding_size=1",
                fc="#FCE9C8" if is_new else "white",
                ec=AMBER if is_new else NAVY,
                lw=1.1,
            )
        )
        ax.text(89, y, r["tool"], fontsize=8, color=NAVY, ha="center", va="center", weight="bold")
        ax.add_patch(
            FancyArrowPatch((68, y), (76, y), arrowstyle="-|>", mutation_scale=10, lw=1, color=NAVY)
        )
    ax.text(
        104,
        14,
        "rows and query\nresults stay here",
        fontsize=7.5,
        color=ATTN,
        ha="left",
        va="center",
        style="italic",
    )
    ax.set_title(
        "The chat's router: each message goes to the one part that can answer it",
        fontsize=11,
        color=NAVY,
        loc="left",
    )
    return _save(fig, "ui_router.png")


def main() -> None:
    t0 = time.time()
    model_src = (PROJECT_ROOT / "src" / "shironeko" / "gui" / "model.py").read_text(
        encoding="utf-8"
    )
    existing = sorted(
        {
            name
            for name in (
                "project_status",
                "documents",
                "open_path",
                "write_template",
                "run",
                "cell",
                "local_time",
                "store_summary",
                "claude_available",
                "ask",
            )
            if f"def {name}(" in model_src
        }
    )
    calls = sorted({c.split(" ")[0] for s in SCREENS for c in s["calls"]})
    unknown = [c for c in calls if c not in existing and c not in NEW_MODEL_FUNCTIONS]
    pairs = [
        {"text": f, "on": b, "ratio": contrast(TOKENS["colours"][f], TOKENS["colours"][b])}
        for f, b in TOKENS["text_on"]
    ]
    changed = sorted(p for p, h in FROZEN.items() if fingerprint(p) != h)
    package = {
        str(f.relative_to(PROJECT_ROOT)).replace("\\", "/")
        for f in (PROJECT_ROOT / "src" / "shironeko").rglob("*.py")
    }
    groups = (FROZEN, PLANNED_TO_CHANGE, NEW_FILES, NOT_LOGIC)
    unclassified = sorted(package - {p for g in groups for p in g})
    wires = {
        "home": wire_home(),
        "guide": wire_guide(),
        "results": wire_results(),
        "chat": wire_chat(),
        "router": figure_router(),
        "motion": figure_motion(),
    }
    doc = {
        "what": "Design 05's register: the chat and a friendlier window -- principles, style, navigation, screens, the chat's routing, and the contract that the build changes no logic",
        "why": "The owner, 27 October 2026: 'design the chat extension use more GUI interface and use more user friendly interface without changing the logic'.",
        "generated": str(date.today()),
        "principles": [{"name": n, "means": m} for n, m in PRINCIPLES],
        "tokens": {
            **TOKENS,
            "text_on": pairs,
            "every_text_pair_passes": all(p["ratio"] >= 4.5 for p in pairs),
        },
        "navigation": [{"place": n, "icon": i, "key": k, "screen": s} for n, i, k, s in NAVIGATION],
        "screens": SCREENS,
        "everywhere": EVERYWHERE,
        "model_functions": {
            "existing": existing,
            "new": NEW_MODEL_FUNCTIONS,
            "wraps": WRAPS,
            "every_call_resolves": not unknown,
            "unresolved": unknown,
        },
        "chat": {
            "routes": ROUTES,
            "computation_words": COMPUTATION_WORDS,
            "query_templates": [{"template": t, "answers": a} for t, a in QUERY_TEMPLATES],
            "bounds": BOUNDS,
            "schema": schema(),
            "evidence": "studies/chatbot.json: experiment.by_kind -- retrieval answers lookups and not computations",
        },
        "contract": {
            "rules": [
                "The views compute nothing: every figure a screen shows is a field the model returns.",
                "The model decides nothing the logic does not: each function calls a logic function and shapes its result for display.",
                "No logic module changes for this design: the build adds the chat and the query tool as new modules and changes the window and its model only.",
                "A logic module that must change for another reason is changed deliberately, with its fingerprint here updated and the reason recorded.",
            ],
            "fingerprinted": FINGERPRINTED,
            "frozen": FROZEN,
            "every_frozen_module_is_unchanged": not changed,
            "changed": changed,
            "planned_to_change": PLANNED_TO_CHANGE,
            "new_files": NEW_FILES,
            "not_logic": NOT_LOGIC,
            "every_module_is_classified": not unclassified,
            "unclassified": unclassified,
        },
        "inputs": {
            "file_types": [
                {"type": t, "extensions": e, "read_by": r, "status": st}
                for t, e, r, st in FILE_TYPES
            ],
            "types_read": sum(st == "read" for *_x, st in FILE_TYPES),
            "types_declined": sum(st != "read" for *_x, st in FILE_TYPES),
            "coverage": [
                {"input": i, "journey": j, "phase_d3": d3, "phase_d4": d4}
                for i, j, d3, d4 in INPUTS
            ],
            "gaps_d4_closes": sum(d4 != "unchanged" for *_x, d4 in INPUTS),
        },
        "launcher": LAUNCHER,
        "motion": {
            "why": "The owner, 30 October 2026: 'start the works on Window and Launcher, use more animated approach in designing it'.",
            "tokens": MOTION,
            "animations": [
                {"what": w, "where": wh, "why": y, "duration": d, "reduced_motion": r}
                for w, wh, y, d, r in ANIMATIONS
            ],
            "every_animation_has_a_still_form": all(r for *_x, r in ANIMATIONS),
            "longest_ms": max(v for k, v in MOTION.items() if k.endswith("_ms")),
            "no_figure_moves": "every number on screen is the model's from its first frame (FL-35); cards, rings, markers and dots move",
        },
        "training": {**TRAINING, "ledgers": _held_ledgers()},
        "wireframes": wires,
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    print(f"screens: {len(SCREENS)}; model calls resolve: {not unknown} {unknown or ''}")
    print(
        f"contrast: every text pair passes 4.5:1: {doc['tokens']['every_text_pair_passes']} (lowest {min(p['ratio'] for p in pairs)})"
    )
    print(
        f"frozen logic modules: {len(FROZEN)}, unchanged since {FINGERPRINTED}: {not changed} {changed or ''}; wireframes: {len(wires)}"
    )
    print(f"wrote {OUT} in {doc['runtime_s']}s")
    log_run("ui", {"screens": len(SCREENS), "frozen": len(FROZEN), "changed": len(changed)})


if __name__ == "__main__":
    main()
