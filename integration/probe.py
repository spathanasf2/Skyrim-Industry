"""Judge what SIProbe learned from the running game.

Each check names an assumption that the branch depends on. FAILS means that the design
must change. Lines marked with a dash only record what the game does, for the simulator.
"""

import argparse
from pathlib import Path
import re

if __package__:
    from .journal import rows
else:
    from journal import rows


def answers(text):
    """Return {name: [numbers]}. A repeated name keeps every answer in order."""
    found = {}
    for row in rows(text):
        if row[0] == "probe" and len(row) > 1:
            found.setdefault(row[1], []).append([float(v) for v in row[2:] if v])
    return found


def lives(text):
    """Split the log where the player dies. What follows was written after the save had been loaded."""
    first, _, second = re.sub("(?i)probe,dying.*", "\0", text).partition("\0")
    return first, second


def close(value, expected, slack):
    return abs(value - expected) <= slack


def first(found):
    """Checks for the life that begins with a new game. Yields (assumption, held, detail)."""
    def one(name):
        return found[name][0]

    def check(title, name, test):
        if name not in found:
            return title, False, "no answer"
        value = one(name)
        return title, bool(test(*value)), " ".join(f"{v:g}" for v in value)

    yield check("A listed start-enabled quest starts and is initialised", "start", lambda n, on: n >= 1 and on)
    yield check("It is initialised exactly once with run-once set", "start", lambda n, on: n == 1)
    yield check("Game time passes in the background at 20 to 1", "pace", lambda real, game: close(game / real, 20, 2))
    yield check("The player reaches a room that only this plugin defines", "room",
                lambda there, far: there and far < 200)
    yield check("A persistent box is there and loaded", "placed_near",
                lambda base, loaded, off: base and loaded and not off)
    yield check("A box can be placed disabled", "placed_hidden", lambda base, loaded, off: base and off)
    yield check("A box in an unvisited room can be reached", "placed_far",
                lambda base, loaded, off: base and not loaded)
    yield check("An ordinary temporary reference is there", "placed_loose", lambda there: there)
    for name in ("near", "hidden", "far", "mixed"):
        yield check(f"Counts are right at once and stay right ({name})", f"box_{name}",
                    lambda *v: v == (500, 400, 100, 400, 100))
        yield check(f"Moving nothing changes nothing ({name})", f"none_{name}", lambda *v: v == (400, 400, 100))
        yield check(f"Asking for too much moves only what is there ({name})", f"excess_{name}",
                    lambda *v: v == (0, 500))
        yield check(f"Coin without a destination is gone ({name})", f"empty_{name}", lambda *v: v == (0, 0))
    for name in ("near", "far"):
        yield check(f"A hundred calls take under four seconds ({name})", f"speed_{name}",
                    lambda count, add, total, left: count < 4 and add < 4 and left == 100)
    yield check("Coin weighs nothing and an ingot weighs one", "weight",
                lambda bare, coin, iron: close(coin, 0, .01) and close(iron, 10, .01))
    yield check("The purse pays a box in the same room", "purse_near", lambda *v: v == (400, 600))
    yield check("The purse pays a box in an unvisited room", "purse_far", lambda *v: v == (0, 400))
    yield check("That box pays back into the purse", "purse_back", lambda *v: v == (400, 0))
    clock = found.get("clock", [])
    # Once past 24 the hour falls back to 0 within a frame, so every step after 24 counts from early morning
    expected = ((6, None), (8, 1.01), (23.9, 15.9), (24, .1), (24.5, 24.5), (32, 31.5),
                (47.9, None), (12, None), (20, 8))
    yield ("The clock can be set nine times", len(clock) == len(expected), f"{len(clock)}")
    for (target, step), row in zip(expected, clock):
        if step is not None:
            yield (f"Setting the hour to {target:g} moves time on by {step:g} hours",
                   close(row[2], step, .02), " ".join(f"{v:g}" for v in row))
    yield ("A timer due during a jump arrives once within a second", bool(clock[1:2]) and clock[1][3] == 1,
           " ".join(f"{row[3]:g}" for row in clock))
    yield check("Thirty-five single days pass as thirty-five", "away", lambda days, wakes: close(days, 35, .05))
    for name in ("away_boxes", "back_boxes"):
        yield check(f"Boxes keep their coin for thirty-five days ({name})", name,
                    lambda *v: v == (700, 701, 702, 703))
    yield check("A script can ask for a save and go on", "after_save",
                lambda resumed, saved, seconds: not resumed and saved == 5 and close(seconds, 8, 1))


def second(found):
    """Checks for the life that begins with the save."""
    yield "The player's death loads the save that was made last", bool(found) and "still_dead" not in found, ""
    loaded = found.get("loaded", [[]])[0]
    yield "The player alias hears that a save was loaded", len(loaded) == 6, " ".join(f"{v:g}" for v in loaded)
    yield "Script variables return to the save", loaded[:1] == [5], ""
    yield "Loading does not initialise the quest again", loaded[1:2] == [1], ""
    boxes = found.get("loaded_boxes", [[]])[0]
    yield "Boxes return to the save", boxes == [700, 701, 702, 703], " ".join(f"{v:g}" for v in boxes)
    after = found.get("after_save", [[0, 0, 0]])[0]
    yield ("A function that was waiting when saved carries on", after[1] == 5 and "not_resumed" not in found,
           " ".join(f"{v:g}" for v in after))
    yield "The run ends by itself", "done" in found, ""


NOTES = ("start_unlisted", "start_repeating", "time", "player", "divide_by_zero", "remainder_by_zero", "minus_seven",
         "past_the_end", "before_the_start", "overflow", "float_text", "early_timer", "loaded_unopened")


def report(checks, found):
    lines, failed = [], 0
    for title, held, detail in checks:
        failed += not held
        lines.append(f"{'holds' if held else 'FAILS':6}{title}" + (f"  [{detail}]" if detail else ""))
    lines += [f"-     {name}: " + "; ".join(" ".join(f"{v:g}" for v in row) for row in found[name])
              for name in NOTES if name in found]
    return lines, failed


def judge(text):
    """Both lives in one log. Returns the lines to print and the number of assumptions that failed."""
    lines, failures = [], 0
    for part, checks in zip(lives(text), (first, second)):
        found = answers(part)
        told, failed = report(checks(found), found)
        lines, failures = lines + told, failures + failed
    return lines, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    lines, failures = judge(parser.parse_args().log.read_text(encoding="utf-8", errors="replace"))
    print("\n".join(lines))
    print(f"{failures} assumptions failed" if failures else "every assumption held")
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
