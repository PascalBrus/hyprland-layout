"""Search over the Settings app's list.

    found = hits(cat, query)   # group -> its entries with a hit, in order

A search matches labels, setting names, descriptions and the Bind targets'
Lua, ignoring case. Only the sections with a hit are in the result, so the
list opens those and hides the others. An empty query matches everything.
"""

from catalogue import Catalogue, Dispatcher


def hits(cat: Catalogue, query: str) -> dict:
    needle = query.strip().casefold()
    found = {}
    for entry in (*cat.settings, *cat.dispatchers):
        if needle in _text(entry):
            found.setdefault(entry.group, []).append(entry)
    return {group: found[group] for group in cat.groups if group in found}


def _text(entry) -> str:
    if isinstance(entry, Dispatcher):
        fields = [entry.label, entry.readme, entry.description, *(t.lua for t in entry.targets)]
    else:
        fields = [entry.label, entry.name, entry.description]
    return "\n".join(fields).casefold()
