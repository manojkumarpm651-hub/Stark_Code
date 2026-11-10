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


# The actions that open each place: a route to one shows the place and does no more.
OPENS = {"cycle.open": "run", "store.open": "past", "ask.open": "chat", "project.open": "project"}

# Every button the window offers, by its words, and the catalogue action that does what it does
# (C-13: every button maps to one action, and every action to something the window has).
BUTTONS = {
    "Choose a file...": "cycle.export",
    "Choose a folder...": "cycle.export",
    "Paste rows": "cycle.export",
    "Use a mapping file...": "cycle.mapping",
    "Confirm this": "cycle.mapping",
    "Confirm every suggestion": "cycle.mapping",
    "Save the match as a file...": "cycle.template",
    "Choose the store...": "cycle.store",
    "Run the cycle": "cycle.run",
    "Another cycle": "cycle.open",
    "Open in Excel": "cycle.workbook",
    "Open the folder": "cycle.outputs",
    # step 63: the follow-ups are one of the cycle's outputs, written beside the list
    "Open the follow-ups": "cycle.outputs",
    "Read the full report": "cycle.report",
    "Log a contact...": "cycle.contact",
    "Send": "ask.ask",
    "New conversation": "ask.open",
    "Use the invoices on Run a cycle": "ask.open",
    "Look": "store.look",
    "Open the store folder": "store.folder",
    "Open its cycle": "store.cycle",
    "Measure again": "project.measure",
}
# The buttons that move within a place, one step of the guided cycle to the next: no catalogue
# action is a step, because a route opens the step it needs (STEP) rather than stepping to it.
WITHIN = {
    "Back": "a step back within Run a cycle",
    "Next": "a step on within Run a cycle",
}
# A suggestion under the chat's box is a question put to the chat: the catalogue's ask.
SUGGESTION = "ask.ask"


def place_of(action: str | None) -> str | None:
    return PLACE.get(action.split(".")[0]) if action else None


__all__ = [
    "BUTTONS",
    "CONTROL",
    "ON_RESULT",
    "OPENS",
    "PLACE",
    "STEP",
    "SUGGESTION",
    "WITHIN",
    "place_of",
]
