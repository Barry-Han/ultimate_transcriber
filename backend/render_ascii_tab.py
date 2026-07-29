"""Quick standalone ASCII tab renderer — a preview of what Task 11's TabASCII
component will eventually do in the frontend, usable now against saved result JSON.

Usage: python render_ascii_tab.py path/to/result.json
"""
import json
import sys

STRING_LABELS = {1: "e", 2: "B", 3: "G", 4: "D", 5: "A", 6: "E"}
SUBDIVISIONS_PER_BEAT = 4
BEATS_PER_BAR = 4
SLOTS_PER_BAR = SUBDIVISIONS_PER_BEAT * BEATS_PER_BAR


def technique_token(note: dict) -> str:
    fret = str(note["fret"])
    technique = note["technique"]
    if technique == "bend":
        amount = note.get("bend_amount")
        return f"{fret}b{int(amount)}" if amount is not None else f"{fret}b"
    if technique == "slide":
        return f"{fret}/"
    if technique == "hammer-on":
        return f"{fret}h"
    if technique == "pull-off":
        return f"{fret}p"
    if technique == "vibrato":
        return f"{fret}~"
    return fret


def render_bar(bar: dict) -> str:
    slots = {string: ["-"] * SLOTS_PER_BAR for string in range(1, 7)}

    for beat in bar["beats"]:
        slot = round(beat["position"] * SUBDIVISIONS_PER_BEAT)
        if slot >= SLOTS_PER_BAR:
            continue
        for note in beat["notes"]:
            slots[note["string"]][slot] = technique_token(note)

    col_widths = [
        max(len(slots[string][col]) for string in range(1, 7)) for col in range(SLOTS_PER_BAR)
    ]

    lines = []
    for string in range(1, 7):
        cells = []
        for col in range(SLOTS_PER_BAR):
            cell = slots[string][col]
            pad = "-" * (col_widths[col] - len(cell))
            cells.append(cell + pad if cell != "-" else "-" * col_widths[col])
        lines.append(f"{STRING_LABELS[string]}|" + "-".join(cells) + "-|")
    return "\n".join(lines)


def render_tab(tab: dict) -> str:
    header = f"bpm: {tab['bpm']:.1f}   tuning: {' '.join(tab['tuning'])}\n"
    bar_texts = [render_bar(bar) for bar in tab["bars"]]
    return header + "\n\n".join(bar_texts)


if __name__ == "__main__":
    path = sys.argv[1]
    with open(path) as f:
        tab = json.load(f)
    print(render_tab(tab))
