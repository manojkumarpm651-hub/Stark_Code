# ruff: noqa: E501
"""The window: four tabs over shironeko.gui.model, and nothing else.

Slow work -- a first cycle trains a model, a first question reads the record -- runs on a worker
thread, and its result comes back through a queue the window reads ten times a second, because
Tk may only be touched from the thread that made it.

Every size comes from the font and the screen, never from a count of pixels: on a screen scaled
to 150 % a table's rows otherwise overlap and its columns cut their text short.

    python -m shironeko.gui
"""

from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
from collections.abc import Callable
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from tkinter.scrolledtext import ScrolledText
from typing import Any

from shironeko.docstyle import when
from shironeko.gui import model

TITLE = "Shironeko -- the collections work list"
PAD = 8
LOCAL = "Nothing leaves this machine unless you ask Claude."
GREY = "#595959"
WARN = "#7a3b00"


# ---------------------------------------------------------------------- small parts
def _table(
    parent: tk.Misc,
    app: App,
    columns: list[tuple[str, str]],
    chars: dict[str, int],
    height: int = 10,
) -> tuple[ttk.Frame, ttk.Treeview]:
    """A table with scroll bars; each column ``chars`` characters of the window's font wide."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c for c, _ in columns], show="headings", height=height)
    for c, heading in columns:
        tree.heading(c, text=heading, anchor="w")
        tree.column(
            c,
            width=chars.get(c, 12) * app.char,
            minwidth=4 * app.char,
            anchor="w",
            stretch=c == columns[-1][0],
        )
    down = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    across = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=down.set, xscrollcommand=across.set)
    tree.grid(row=0, column=0, sticky="nsew")
    down.grid(row=0, column=1, sticky="ns")
    across.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, tree


def _fill(tree: ttk.Treeview, rows: list[list[str]]) -> None:
    """Replace a table's rows. Its last column, which takes whatever room is left, is made at
    least as wide as its longest text, so the scroll bar beneath reaches what it would cut."""
    tree.delete(*tree.get_children())
    for r in rows:
        tree.insert("", "end", values=r)
    last = tree["columns"][-1]
    measure = tkfont.nametofont("TkDefaultFont").measure
    wide = max([measure(tree.heading(last, "text"))] + [measure(r[-1]) for r in rows])
    tree.column(last, minwidth=wide + 3 * PAD, width=wide + 3 * PAD)


def _count(n: int, noun: str) -> str:
    return f"{n:,} {noun}" + ("" if n == 1 else "s")


def _set_text(box: ScrolledText, text: str) -> None:
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.configure(state="disabled")


def _wrapping(label: ttk.Label) -> ttk.Label:
    """A label whose text wraps to the width it is given, whatever the window's size."""
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(e.width - 4, 100)))
    return label


def _number(text: str, kind: type, name: str, problems: list[str]) -> Any:
    """A blank box is the default; anything else must be a positive number."""
    text = text.strip()
    if not text:
        return None
    try:
        value = kind(text)
    except ValueError:
        problems.append(f"{name} must be a {'whole ' if kind is int else ''}number.")
        return None
    if value <= 0:
        problems.append(f"{name} must be more than nothing.")
    return value


# ---------------------------------------------------------------------- the window
class App(tk.Tk):
    """The window. ``load`` fills the tabs as it opens; tests open it without."""

    def __init__(self, *, load: bool = True) -> None:
        super().__init__()
        self.title(TITLE)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = int(sw * 0.86), int(sh * 0.86)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")
        self.minsize(int(sw * 0.5), int(sh * 0.5))
        style = ttk.Style(self)
        for theme in ("vista", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        base = tkfont.nametofont("TkDefaultFont")
        self.char = max(base.measure("0"), 6)
        self.strong = base.copy()
        self.strong.configure(weight="bold")
        self.heading = base.copy()
        self.heading.configure(
            size=base.cget("size") + 3 if base.cget("size") > 0 else base.cget("size") - 4,
            weight="bold",
        )
        style.configure("Treeview", rowheight=base.metrics("linespace") + 8)
        style.configure("Treeview.Heading", font=self.strong)
        style.configure("TNotebook.Tab", padding=(2 * PAD, PAD // 2))
        self.store = tk.StringVar(value=str(model.DEFAULT_STORE))
        self._jobs: queue.Queue = queue.Queue()
        self._busy = 0
        self.notebook = ttk.Notebook(self)
        self.cycle_tab = CycleTab(self.notebook, self)
        self.store_tab = StoreTab(self.notebook, self)
        self.ask_tab = AskTab(self.notebook, self)
        self.project_tab = ProjectTab(self.notebook, self)
        for tab, name in (
            (self.cycle_tab, "Run a cycle"),
            (self.store_tab, "Store"),
            (self.ask_tab, "Ask the record"),
            (self.project_tab, "Project"),
        ):
            self.notebook.add(tab, text=name)
        self.notebook.pack(fill="both", expand=True, padx=PAD, pady=(PAD, 0))
        self.status = tk.StringVar(value=LOCAL)
        ttk.Label(self, textvariable=self.status, anchor="w", foreground=GREY).pack(
            fill="x", padx=PAD, pady=4
        )
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._poll)
        if load:
            self.project_tab.refresh()
            self.store_tab.refresh()
            self.ask_tab.check_claude()

    def work(
        self,
        fn: Callable[..., Any],
        done: Callable[[Any, Exception | None], None],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Run ``fn`` on a worker thread; call ``done(result, error)`` back on the window's."""
        self._busy += 1

        def run() -> None:
            try:
                self._jobs.put((done, fn(*args, **kwargs), None))
            except Exception as e:  # shown in the window, never lost on a thread
                self._jobs.put((done, None, e))

        threading.Thread(target=run, daemon=True).start()

    def _poll(self) -> None:
        while True:
            try:
                done, result, error = self._jobs.get_nowait()
            except queue.Empty:
                break
            self._busy -= 1
            done(result, error)
        self.after(100, self._poll)

    def _close(self) -> None:
        if self._busy and not messagebox.askyesno(
            TITLE,
            "Work is still running. A cycle stopped part-way leaves no record of itself. Close anyway?",
        ):
            return
        self.destroy()


# ---------------------------------------------------------------------- run a cycle
class CycleTab(ttk.Frame):
    """The team lead's every-cycle journey: export, run, open the list."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, padding=PAD)
        self.app = app
        self.export = tk.StringVar()
        self.mapping = tk.StringVar()
        self.as_of = tk.StringVar()
        self.trial = tk.StringVar()
        self.terms = tk.StringVar()
        self.result: model.CycleResult | None = None

        form = ttk.LabelFrame(self, text="The cycle", padding=PAD)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self._path_row(form, 0, "Ledger export", self.export, self._pick_export)
        self._path_row(form, 1, "Column mapping", self.mapping, self._pick_mapping)
        ttk.Button(form, text="Write a template...", command=self._template).grid(
            row=1, column=3, padx=(4, 0), pady=2
        )
        self._path_row(form, 2, "Store folder", app.store, self._pick_store)
        options = ttk.Frame(form)
        options.grid(row=3, column=0, columnspan=4, sticky="w", pady=(PAD, 2))
        for label, var, width in (
            ("Score as of", self.as_of, 12),
            ("Trial: top invoices", self.trial, 8),
            ("Default terms, days", self.terms, 8),
        ):
            ttk.Label(options, text=label).pack(side="left")
            ttk.Entry(options, textvariable=var, width=width).pack(side="left", padx=(4, 3 * PAD))
        _wrapping(
            ttk.Label(
                form,
                foreground=GREY,
                text="The export comes straight from your accounts-receivable system, and the mapping says which of "
                "its columns is which: write a template once, correct it, keep it. Every cycle is kept in the store, "
                "on this machine and outside the project. Blank options keep the defaults -- the latest date in the "
                "export, no trial, and terms only where a ledger has none.",
            )
        ).grid(row=4, column=0, columnspan=4, sticky="ew")

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(PAD, 0))
        self.run_button = ttk.Button(bar, text="Run the cycle", command=self._run)
        self.run_button.pack(side="left")
        # shown only while a cycle runs: an idle bar reads as a stalled one
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=12 * app.char)
        self.open_list = ttk.Button(
            bar, text="Open the list", state="disabled", command=self._open_list
        )
        self.open_list.pack(side="left", padx=(PAD, 0))
        self.open_folder = ttk.Button(
            bar, text="Open the folder", state="disabled", command=self._open_folder
        )
        self.open_folder.pack(side="left", padx=4)
        self.state = tk.StringVar()
        _wrapping(ttk.Label(self, textvariable=self.state)).pack(fill="x", pady=(4, 0))
        self.cannot = _wrapping(
            ttk.Label(self, text="", font=app.strong, foreground=WARN, justify="left")
        )
        self.cannot.pack(fill="x", pady=(4, 4))

        self.results = ttk.Notebook(self)
        self.results.pack(fill="both", expand=True)
        chars = {
            "rank": 6,
            "invoice_id": 12,
            "customer_id": 12,
            "amount": 12,
            "due_dt": 11,
            "p_late": 6,
            "expected_late_value": 12,
            "segment": 16,
            "action": 26,
            "reason": 40,
        }
        page = ttk.Frame(self.results)
        list_frame, self.list_view = _table(page, app, list(model.LIST_VIEW), chars, height=12)
        list_frame.pack(fill="both", expand=True)
        self.rows: list[list[str]] = []
        self.detail = tk.StringVar(
            value="Select an invoice to read its action and its reasons in full."
        )
        _wrapping(ttk.Label(page, textvariable=self.detail, justify="left")).pack(
            fill="x", pady=(4, 0)
        )
        self.list_view.bind("<<TreeviewSelect>>", self._picked)
        self.report = ScrolledText(self.results, wrap="word", font="TkFixedFont", state="disabled")
        self.results.add(page, text="The list")
        self.results.add(self.report, text="The run report")

    def _path_row(
        self, parent: ttk.Frame, row: int, label: str, var: tk.StringVar, pick: Callable[[], None]
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, PAD), pady=2)
        ttk.Entry(parent, textvariable=var).grid(row=row, column=1, sticky="ew", pady=2)
        ttk.Button(parent, text="Choose...", command=pick).grid(
            row=row, column=2, padx=(4, 0), pady=2
        )

    def _pick_export(self) -> None:
        f = filedialog.askopenfilename(
            title="The ledger export",
            filetypes=[
                ("Ledger exports", "*.csv *.tsv *.tab *.xlsx *.xls *.parquet *.pq"),
                ("All files", "*.*"),
            ],
        )
        if f:
            self.export.set(f)

    def _pick_mapping(self) -> None:
        f = filedialog.askopenfilename(
            title="The column mapping", filetypes=[("Mapping", "*.json")]
        )
        if f:
            self.mapping.set(f)

    def _pick_store(self) -> None:
        d = filedialog.askdirectory(title="The store folder", mustexist=False)
        if d:
            self.app.store.set(d)
            self.app.store_tab.refresh()

    def _picked(self, _event: Any) -> None:
        """The selected invoice's action and reasons, which the table's columns cut short. Read
        from the rows as written, not back from the table, which turns '0042' into 42."""
        picked = self.list_view.selection()
        if picked:
            row = dict(
                zip(
                    [c for c, _ in model.LIST_VIEW],
                    self.rows[self.list_view.index(picked[0])],
                    strict=True,
                )
            )
            self.detail.set(
                f"{row['invoice_id']} ({row['customer_id']}), {row['p_late']} likely to be paid late. "
                f"Action: {row['action']}  Why: {row['reason']}"
            )

    def _open_list(self) -> None:
        if self.result is not None and self.result.workbook is not None:
            model.open_path(self.result.workbook)

    def _open_folder(self) -> None:
        if self.result is not None:
            model.open_path(self.result.folder)

    def _template(self) -> None:
        export = self.export.get().strip()
        if not export or not Path(export).is_file():
            messagebox.showwarning(
                TITLE,
                "Choose the ledger export first: the template is written from its column names.",
            )
            return
        out = filedialog.asksaveasfilename(
            title="Save the mapping template",
            defaultextension=".json",
            initialfile="mapping.json",
            filetypes=[("Mapping", "*.json")],
        )
        if not out:
            return
        try:
            path = model.write_template(export, out)
        except Exception as e:
            messagebox.showerror(TITLE, f"No template was written:\n\n{e}")
            return
        self.mapping.set(str(path))
        if messagebox.askyesno(
            TITLE,
            f"Wrote {path}.\n\nEach of your columns has a suggested meaning, or none. Correct any it "
            "got wrong and save it; it is kept for every cycle after. Open it now?",
        ):
            model.open_path(path)

    def _run(self) -> None:
        export, mapping, store = (
            self.export.get().strip(),
            self.mapping.get().strip(),
            self.app.store.get().strip(),
        )
        problems: list[str] = []
        if not export or not Path(export).is_file():
            problems.append("Choose the ledger export to run the cycle on.")
        if mapping and not Path(mapping).is_file():
            problems.append(
                "The column mapping does not exist. Write a template, or leave it blank."
            )
        if not store:
            problems.append("Choose a store folder.")
        as_of = self.as_of.get().strip() or None
        if as_of:
            try:
                date.fromisoformat(as_of)
            except ValueError:
                problems.append("Score as of must be a date written YYYY-MM-DD.")
        trial = _number(self.trial.get(), int, "The trial's top invoices", problems)
        terms = _number(self.terms.get(), float, "Default terms", problems)
        if problems:
            messagebox.showwarning(TITLE, "\n".join(problems))
            return
        self.run_button.configure(state="disabled")
        self.progress.pack(side="left", padx=(PAD, 0), after=self.run_button)
        self.progress.start(12)
        self.state.set(
            "Running: read, guard, decide, score. A first cycle trains a model and can take minutes."
        )
        self.app.status.set("A cycle is running on this machine. Nothing leaves it.")
        self.app.work(
            model.run,
            self._ran,
            export,
            mapping or None,
            store,
            as_of=as_of,
            trial_top_k=trial,
            net_terms=terms,
        )

    def _ran(self, result: model.CycleResult | None, error: Exception | None) -> None:
        self.progress.stop()
        self.progress.pack_forget()
        self.run_button.configure(state="normal")
        self.app.status.set(LOCAL)
        if error is not None or result is None:
            self.state.set("The cycle did not run.")
            messagebox.showerror(TITLE, f"The cycle did not run:\n\n{error}")
            return
        self.result = result
        counted = f" -- {result.list_rows:,} invoices on the list" if result.list_rows else ""
        self.state.set(f"{result.status.capitalize()}: cycle {result.cycle_id}{counted}.")
        self.cannot.configure(text=f"What this list cannot answer: {result.cannot_answer}")
        _set_text(self.report, result.text)
        rows = (
            []
            if result.rows is None
            else [
                [model.cell(c, v) for c, v in zip(result.rows.columns, r, strict=True)]
                for r in result.rows.itertuples(index=False)
            ]
        )
        self.rows = rows
        _fill(self.list_view, rows)
        self.detail.set("Select an invoice to read its action and its reasons in full.")
        self.results.select(0 if rows else 1)
        self.open_list.configure(state="normal" if result.workbook else "disabled")
        self.open_folder.configure(state="normal")
        self.app.store_tab.refresh()


# ---------------------------------------------------------------------- the store
class StoreTab(ttk.Frame):
    """Where the cycles are kept: for the team lead, and for whoever looks after the machine."""

    COLUMNS = [
        ("cycle", "Cycle"),
        ("as_of", "As of"),
        ("export", "Export"),
        ("rows", "On the list"),
        ("decision", "Decision"),
        ("sealed_at", "Sealed, local time"),
    ]

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, padding=PAD)
        self.app = app
        top = ttk.Frame(self)
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="Store folder").grid(row=0, column=0, sticky="w", padx=(0, PAD))
        ttk.Entry(top, textvariable=app.store).grid(row=0, column=1, sticky="ew")
        ttk.Button(top, text="Look", command=self.refresh).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="Open the folder", command=self._open).grid(row=0, column=3)
        self.summary = tk.StringVar()
        _wrapping(ttk.Label(self, textvariable=self.summary, font=app.strong, justify="left")).pack(
            fill="x", pady=PAD
        )
        frame, self.cycles = _table(
            self,
            app,
            self.COLUMNS,
            {"cycle": 22, "as_of": 11, "export": 28, "rows": 10, "decision": 14, "sealed_at": 24},
            height=16,
        )
        frame.pack(fill="both", expand=True)

    def refresh(self) -> None:
        store = self.app.store.get().strip()
        if store:
            self.app.work(model.store_summary, self._shown, store)

    def _shown(self, summary: dict[str, Any] | None, error: Exception | None) -> None:
        if error is not None:
            self.summary.set(f"The store could not be read: {error}")
            _fill(self.cycles, [])
            return
        if summary is None:
            self.summary.set("No store in this folder yet. The first cycle run will make one here.")
            _fill(self.cycles, [])
            return
        self.summary.set(
            f"{summary['location']} -- {summary['size']}; {_count(summary['cycles'], 'cycle')} sealed, "
            f"{_count(summary['lists_held'], 'list')} held, each kept for {_count(summary['retention_days'], 'day')}."
        )
        _fill(self.cycles, [[str(c[k]) for k, _ in self.COLUMNS] for c in summary["sealed"]])

    def _open(self) -> None:
        p = Path(self.app.store.get().strip()).expanduser()
        if p.exists():
            model.open_path(p)
        else:
            messagebox.showinfo(
                TITLE, "There is no folder there yet. The first cycle run makes it."
            )


# ---------------------------------------------------------------------- ask the record
class AskTab(ttk.Frame):
    """A question to the project's record, answered from its own documents and registers."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, padding=PAD)
        self.app = app
        self.question = tk.StringVar()
        self.use_claude = tk.BooleanVar(value=False)
        self.sources: list[dict[str, str]] = []
        top = ttk.Frame(self)
        top.pack(fill="x")
        top.columnconfigure(0, weight=1)
        entry = ttk.Entry(top, textvariable=self.question)
        entry.grid(row=0, column=0, sticky="ew")
        entry.bind("<Return>", lambda _e: self._ask())
        self.ask_button = ttk.Button(top, text="Ask", command=self._ask)
        self.ask_button.grid(row=0, column=1, padx=(4, 0))
        self.claude = ttk.Checkbutton(
            top,
            variable=self.use_claude,
            state="disabled",
            text="Ask Claude -- sends the question and the passages retrieved for it to Anthropic, and nothing else",
        )
        self.claude.grid(row=1, column=0, sticky="w", pady=4)
        self.note = tk.StringVar(
            value="Answers come from the project's own documents and registers, found on this machine."
        )
        _wrapping(ttk.Label(self, textvariable=self.note, foreground=GREY)).pack(fill="x")
        panes = ttk.PanedWindow(self, orient="vertical")
        panes.pack(fill="both", expand=True, pady=(4, 0))
        self.answer = ScrolledText(
            panes, height=10, wrap="word", font="TkTextFont", state="disabled"
        )
        panes.add(self.answer, weight=3)
        sources = ttk.Frame(panes)
        ttk.Label(sources, text="Its sources -- double-click one to open it").pack(
            anchor="w", pady=(PAD, 2)
        )
        frame, self.source_view = _table(
            sources,
            app,
            [("title", "Passage"), ("source", "File")],
            {"title": 72, "source": 50},
            height=5,
        )
        frame.pack(fill="both", expand=True)
        panes.add(sources, weight=1)
        self.source_view.bind("<Double-1>", self._open_source)

    def check_claude(self) -> None:
        self.app.work(model.claude_available, self._claude_known)

    def _claude_known(self, available: bool | None, error: Exception | None) -> None:
        if available and error is None:
            self.claude.configure(state="normal")
        else:
            self.claude.configure(
                text="Ask Claude -- set ANTHROPIC_API_KEY in the environment to allow it"
            )

    def _ask(self) -> None:
        q = self.question.get().strip()
        if not q:
            return
        self.ask_button.configure(state="disabled")
        self.note.set(
            "Reading the record..." + (" and asking Claude" if self.use_claude.get() else "")
        )
        self.app.work(model.ask, self._answered, q, use_claude=bool(self.use_claude.get()))

    def _answered(self, out: dict[str, Any] | None, error: Exception | None) -> None:
        self.ask_button.configure(state="normal")
        if error is not None or out is None:
            self.note.set("The question could not be answered.")
            _set_text(self.answer, str(error))
            return
        how = (
            "Claude, from the passages retrieved"
            if out["mode"] == "claude"
            else "the assistant's own reading of the passages, on this machine"
        )
        self.note.set(f"Answered by {how}.")
        _set_text(self.answer, out["text"])
        self.sources = out["sources"]
        _fill(self.source_view, [[s["title"], s["source"]] for s in self.sources])

    def _open_source(self, _event: Any) -> None:
        picked = self.source_view.selection()
        if picked:
            model.open_path(self.sources[self.source_view.index(picked[0])]["path"])


# ---------------------------------------------------------------------- the project
class ProjectTab(ttk.Frame):
    """Where the project stands, as the repository measures it, and every document."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, padding=PAD)
        self.app = app
        self.docs: list[dict[str, str]] = []
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.headline = tk.StringVar(value="Measuring the project...")
        ttk.Label(top, textvariable=self.headline, font=app.heading).pack(side="left")
        ttk.Button(top, text="Measure again", command=self.refresh).pack(side="right")
        middle = ttk.Frame(self)
        middle.pack(fill="x", pady=PAD)
        stages, self.stages = _table(
            middle,
            app,
            [("stage", "Stage"), ("status", "Status")],
            {"stage": 26, "status": 20},
            height=7,
        )
        stages.pack(side="left", fill="y")
        steps = ttk.Frame(middle)
        steps.pack(side="left", fill="both", expand=True, padx=(PAD, 0))
        ttk.Label(steps, text="The steps still open, and what each waits on", font=app.strong).pack(
            anchor="w"
        )
        # prose, not a table: what a step waits on runs to a sentence or two, which a column cuts
        self.open_steps = ScrolledText(
            steps, height=6, wrap="word", font="TkTextFont", state="disabled"
        )
        self.open_steps.pack(fill="both", expand=True)
        ttk.Label(self, text="The documents -- double-click one to open it").pack(anchor="w")
        frame, self.documents = _table(
            self,
            app,
            [("kind", "Folder"), ("name", "Document"), ("title", "Title")],
            {"kind": 14, "name": 16, "title": 70},
            height=12,
        )
        frame.pack(fill="both", expand=True)
        self.documents.bind("<Double-1>", self._open_document)

    def refresh(self) -> None:
        self.app.work(lambda: (model.project_status(), model.documents()), self._shown)

    def _shown(
        self, out: tuple[dict[str, Any], list[dict[str, str]]] | None, error: Exception | None
    ) -> None:
        if error is not None or out is None:
            self.headline.set(f"The project could not be measured: {error}")
            return
        status, self.docs = out
        self.headline.set(
            f"{status['steps_done']} of {status['steps']} steps done -- measured from the repository on {when(status['measured'])}"
        )
        _fill(self.stages, [[s["stage"], s["status"]] for s in status["stages"]])
        _set_text(
            self.open_steps,
            "\n\n".join(f"Step {o['step']} ({o['phase']}): {o['why']}" for o in status["open"])
            or "None: every step is done.",
        )
        _fill(self.documents, [[d["kind"], d["name"], d["title"]] for d in self.docs])

    def _open_document(self, _event: Any) -> None:
        picked = self.documents.selection()
        if picked:
            model.open_path(self.docs[self.documents.index(picked[0])]["path"])


def main(argv: list[str] | None = None) -> int:
    """Open the window."""
    if sys.platform.startswith("win"):
        try:  # sharp text on a scaled screen; every size below follows the font, not pixels
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    App().mainloop()
    return 0


__all__ = ["App", "main"]
