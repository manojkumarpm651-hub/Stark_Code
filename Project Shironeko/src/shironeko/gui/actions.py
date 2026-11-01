"""The navigator's catalogue bound to the window's widgets (component C-11, FL-48).

The navigator chooses an action from its catalogue (shironeko.assistant.navigation); this table is
the window's side of that bargain. For every action it says which of the five places does it, which
step of the guided cycle it opens on, whether it belongs to a cycle's result, and the control it
reaches there -- a button highlighted for the user's own click, a field focused, a table selected.
Nothing here presses anything: a route moves, selects and fills (D-17).

A test holds the table whole: every action in the catalogue has a place the window has, and every
control named here exists on that place.
"""

from __future__ import annotations

# Where each family of actions lives: one of the window's five places.
PLACE = {"cycle": "run", "store": "past", "ask": "chat", "project": "project", "help": "chat"}

# The guided cycle's step an action opens on: 0 the invoices, 1 the columns, 2 the store, 3 run.
STEP = {
    "cycle.open": 0,
    "cycle.export": 0,
    "cycle.mapping": 1,
    "cycle.template": 1,
    "cycle.store": 2,
    "cycle.as_of": 3,
    "cycle.trial": 3,
    "cycle.terms": 3,
    "cycle.run": 3,
}

# The actions about a cycle's result: they open the result when there is one.
ON_RESULT = frozenset(
    {
        "cycle.list",
        "cycle.report",
        "cycle.invoice",
        "cycle.workbook",
        "cycle.outputs",
        "cycle.contact",
    }
)

# The control each action reaches, by its name on the place: a button is highlighted, anything
# else is given the focus. An action absent here moves to its place and does no more.
CONTROL = {
    "cycle.export": "pick_file_button",
    "cycle.mapping": "use_mapping_button",
    "cycle.template": "save_mapping_button",
    "cycle.store": "store_button",
    "cycle.as_of": "as_of_entry",
    "cycle.trial": "trial_entry",
    "cycle.terms": "terms_entry",
    "cycle.run": "run_button",
    "cycle.list": "list_view",
    "cycle.invoice": "list_view",
    "cycle.report": "report_button",
    "cycle.workbook": "open_list",
    "cycle.outputs": "open_folder",
    "cycle.contact": "contact_button",
    "store.look": "look",
    "store.cycle": "cycles",
    "store.folder": "folder_button",
    "ask.open": "entry",
    "ask.ask": "send",
    "help.how": "send",
    "project.document": "doc_grid",
}


def place_of(action: str | None) -> str | None:
    return PLACE.get(action.split(".")[0]) if action else None


__all__ = ["CONTROL", "ON_RESULT", "PLACE", "STEP", "place_of"]
