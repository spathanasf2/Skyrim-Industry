"""Repeat a journal from the game in branch.py and report every difference.

SIBranch writes one line for each change that came from outside its schedule and one
line of books at 20:00 each day. The model makes the same changes after the same hour.
Equal books show that the game kept the rules, whatever the timing of its scripts was.

SIBattery plays several branches at once and adds what it saw for itself: what it moved,
what the boxes hold and what is left in the player's purse. outside() compares that with
the books. Later in the same log the player has died and the game goes on from its last save.
"""

import argparse
from collections import Counter
from pathlib import Path
import re

if __package__:
    from branch import OPENING, Branch
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from branch import OPENING, Branch


FIGURES = ("shift_cash", "shift_claim", "delivered", "paid", "notice", "short", "strike_first", "strike_short",
           "strike_lost", "rescue", "ordered", "made", "sold", "inn")
# What the script keeps for its texts alone: how much of each box was found missing
MISSING = {"vault": "missing", "mine": "missing_takings", "forge_iron": "missing_goods", "forge_sword": "missing_goods",
           "mine_iron": "missing_pit"}
LOSSES = tuple(dict.fromkeys(MISSING.values()))
BOOKS = FIGURES + tuple(OPENING) + LOSSES
BOXES = tuple(MISSING)
# The holding that each count changes. Brokk's pocket holds only wages, the other three share the crew's purse
COUNTS = {**{box: box for box in BOXES}, "pack": "pack", "meals": "meals", "till": "town", "pocket0": "pouch",
          **dict.fromkeys(("pocket1", "pocket2", "pocket3"), "crew")}
# Business that the reference repeats with the same words. For the second kind it works out the amount by itself
AMOUNTS = ("deposit", "withdraw", "customer_withdraws", "hand_over", "sell_iron", "deliver_swords")
CALLS = ("buy_sword", "buy_on_account", "entrust", "first_visit")
STAMP = re.compile(r"^\[[^\]]*\]\s*")


def rows(text):
    """Split a log into lower-case fields. Skyrim may change letter case and adds a time."""
    lines = (STAMP.sub("", line).strip().lower() for line in text.splitlines())
    return [line.split(",") for line in lines if "," in line]


def report(claims):
    """Print what a judge claims, each as (what was checked, whether it held, detail). None in place of an answer is a
    remark, or asks somebody to look. Returns the number of claims that failed."""
    failed = 0
    for title, held, detail in claims:
        failed += held is not None and not held
        print(f"{'-' if held is None else 'holds' if held else 'FAILS':6}{title}" + (f"  [{detail}]" if detail else ""))
    return failed


def told(log, who):
    """What a session's own script has written, {first word: [the words after it, line by line]}, in lower case."""
    found = {}
    for row in rows(log):
        if row[0] == who and len(row) > 1:
            found.setdefault(row[1], []).append(row[2:])
    return found


def figures(log, who):
    """The same, if all those words are numbers."""
    return {name: [[float(value) for value in row] for row in lines] for name, lines in told(log, who).items()}


def lives(log):
    """Split a log where the game goes on from its save. The second part is None if it never does."""
    after = [i for i, row in enumerate(log) if row[:2] == ["battery", "after"]]
    return (log[:after[1]], log[after[1]:]) if len(after) > 1 else (log, None)


def join(first, second):
    """Follow the first life to the save, then the life that was loaded from it."""
    marks = [i for i, row in enumerate(first) if row[:2] == ["battery", "save"]]
    if len(marks) != 1:
        raise ValueError("the first log needs exactly one save mark")
    return first[:marks[0] + 1] + second


def _notice(branch, what, amount):
    """What the script learns when it counts people and their pockets, and what a shop's window has sold. Returns
    False for a word that it never writes."""
    if what == "people":  # From now on this town has people. The counts that follow give them their pickaxes
        branch.people, branch.trader, branch.tools = True, False, [0] * len(branch.tools)
    elif re.fullmatch("picks[1-3]", what):
        branch.tools[int(what[-1])] += amount
    elif what == "gift":
        branch.gift = True
    elif what == "dies" and 1 <= amount <= len(branch.dead):
        branch.kill(amount - 1)
    elif what == "porter_dies":
        branch.kill_porter()
    elif what == "shelf":
        branch.shelf += amount
    elif what == "trader":
        branch.trader = amount > 0
    elif what == "window_swords":  # The coin follows on the next line
        branch.forge_sword -= amount
        branch.sword_in -= amount
    elif what == "window_coin":
        branch.forge += amount
        branch.coin_in += amount
    else:
        return False
    return True


class _Model:
    """One branch of a log, repeated in the model. found has the differences."""

    def __init__(self, town=None):
        """town is a branch that was under way before the log begins. What had happened to it on that day, and what
        was missing from its boxes, nobody knows here. So these figures are not compared until the model has them."""
        self.branch, self.found = town or Branch(people=False), []
        self.hour = town.hour if town and town.hour else -1  # That is the evening before the first midnight
        self.page = (self.hour + 4) // 24  # The day whose books come next, at 20:00
        self.missing = None if town else Counter()

    def advance(self, hour):
        """The script forgets at midnight what somebody has put in unasked. It also forgets a theft that does no harm:
        from pit and crate once a sword has its usual price, from the cash box once a payday has gone well."""
        for at in range(self.hour + 1, hour + 1):
            town = self.branch
            town.advance_to(at)
            if self.missing is None:
                continue
            if at % 24 == 0:
                self.missing = Counter({loss: max(0, self.missing[loss]) for loss in LOSSES})
            elif at % 24 == 7 and town.sword_at == 100 and not town.out:
                self.missing["missing_goods"] = self.missing["missing_pit"] = 0
            elif (at % 24, town.paid_day, town.rescue, town.sword_at) == (8, at // 24 + 1, 0, 100):
                self.missing["missing_takings"] = 0
        self.hour = hour
        self.branch.advance_to(max(0, hour))

    def compare(self, hour, values):
        """One evening's books."""
        if hour != 24 * self.page + 20:
            self.found.append(f"hour {hour}: these books should be from hour {24 * self.page + 20}")
        self.page = hour // 24 + 1
        if len(values) != len(BOOKS):
            self.found.append(f"hour {hour}: {len(values)} figures, expected {len(BOOKS)}")
            return
        known = {key: getattr(self.branch, key) for key in BOOKS if hasattr(self.branch, key)}
        known.update((key, self.branch._row[key]) for key in FIGURES if key in self.branch._row)
        if self.missing is not None:
            known.update((loss, self.missing[loss]) for loss in LOSSES)
        for key, value in zip(BOOKS, values):
            if key in known and value != known[key]:
                self.found.append(f"hour {hour}: {key} is {value} in the game, {int(known[key])} in the model")

    def change(self, hour, what, amount):
        """Something that came from outside the schedule."""
        branch = self.branch
        if what in COUNTS:
            branch.outside(COUNTS[what], amount)
            if what in MISSING and self.missing is not None:
                self.missing[MISSING[what]] -= amount
        elif what in (*AMOUNTS, *CALLS):
            if amount < 0:
                self.found.append(f"hour {hour}: {what} of {amount}")
                return
            done = getattr(branch, what)(*([amount] if what in AMOUNTS else []))
            done = done[0] if isinstance(done, tuple) else done
            if done != amount:
                self.found.append(f"hour {hour}: {what} was {amount} in the game, {done} in the model")
        elif not _notice(branch, what, amount):
            self.found.append(f"hour {hour}: unknown change {what}")


def repeat(log, towns=None):
    """Make every change of the log in the model. Returns the branches and their differences, both by name.

    towns has the branches that were under way before the log begins, by name. branch.adopt() makes one out of a town
    of the first release. All others open in this log.
    """
    models, unreadable = {name: _Model(town) for name, town in dict(towns or {}).items()}, {}
    for row in log:  # Until the script has looked for people, a town is one of figures
        if row[0] in models and row[2:3] == ["people"]:
            models[row[0]].branch.people = models[row[0]].branch.trader = False
    for row in log:
        if row[0] == "battery":
            continue
        try:
            name, hour, what, values = row[0], int(row[1]), row[2], [int(v) for v in row[3:]]
        except (IndexError, ValueError):
            unreadable.setdefault(row[0], []).append(f"unreadable line: {','.join(row)}")
            continue
        model = models.setdefault(name, _Model())
        if hour < model.hour:
            model.found.append(f"hour {hour}: the journal went back from hour {model.hour}")
            continue
        model.advance(hour)
        if what == "books":
            model.compare(hour, values)
        elif len(values) != 1 or not values[0]:
            model.found.append(f"hour {hour}: unreadable change: {','.join(row)}")
        else:
            model.change(hour, what, values[0])
    for model in models.values():
        try:
            model.branch.check()
        except ValueError as error:
            if "below zero" not in str(error):  # A count of real things can find less than the books say
                model.found.append(str(error))
    problems = {name: unreadable.get(name, []) + (models[name].found if name in models else [])
                for name in dict.fromkeys((*models, *unreadable))}
    return {name: model.branch for name, model in models.items()}, problems


def replay(log):
    """Return {branch name: [differences]}. An empty list means every figure matched."""
    return repeat(log)[1]


def outside(log):
    """Compare what SIBattery saw for itself with the books. Returns the differences."""
    moved, books, marks, boxes, found = Counter(), {}, {}, set(), []
    pages, late = Counter(), {}
    for row in log:
        if row[0] != "battery":
            if row[2] == "books":
                books[row[0]] = dict(zip(BOOKS, map(int, row[3:])))
                pages[row[0]] += 1
            else:
                moved[row[0], row[2]] -= int(row[3])
        elif row[1] == "did":
            moved[row[2], row[3]] += int(row[4])
            if not int(row[4]):
                found.append(f"{row[2]}: {row[3]} had no effect, so it was not tested")
        elif row[1] == "boxes":
            name, ready, *counts, desk = row[2], *map(int, row[3:])
            boxes.add(name)
            if not ready:
                found.append(f"{name}: the books were still in use when the boxes were counted")
            for item, held, booked in zip(BOXES, counts[::2], counts[1::2]):
                if held != booked:
                    found.append(f"{name}: {item} holds {held}, the books say {booked}")
            if desk:
                found.append(f"{name}: {desk} coins were left on the desk")
        elif row[1] == "late":
            late.setdefault(row[2], []).append(row[3])
        else:
            marks[row[1]] = [float(value) for value in row[2:]]
    for name, hours in late.items():
        found.append(f"{name}: did not keep up with the clock {len(hours)} times, first at hour {hours[0]}")
    if not {"begin", "crowd", "save", "after", "done"} <= set(marks):
        return found + [f"the battery stopped after: {', '.join(marks) or 'nothing'}"]
    for (name, what), gap in moved.items():
        if gap:
            found.append(f"{name}: {what} differs by {gap} between the player and the journal")
    for name in books.keys() ^ boxes:
        found.append(f"{name}: no " + ("books" if name in boxes else "count of the boxes"))
    for name, count in pages.items():
        if count < max(pages.values()):
            found.append(f"{name}: books of {count} days, others have {max(pages.values())}")
    # Nobody but the player crossed the town's boundary
    for i, key in enumerate(("coin_in", "iron_in", "sword_in")):
        lost, gained = marks["begin"][i] - marks["done"][i], sum(page.get(key, 0) for page in books.values())
        if key == "coin_in":  # What the Jarl's steward sent came from nobody's purse
            gained -= sum(branch.granted for branch in repeat(log)[0].values())
        if lost != gained:
            found.append(f"the player is {lost:g} short, but {key} adds up to {gained}")
    before, after, paid_in, taken_out, refused = marks["crowd"]
    if after != before - paid_in + taken_out:
        found.append(f"the crowd's purse went from {before:g} to {after:g} with {paid_in:g} in and {taken_out:g} out")
    if "unfinished" in marks:
        found.append(f"the crowd was still busy after {marks['unfinished'][0]:.0f} seconds. "
                     "That alone explains differences in its branch")
    if not paid_in or not taken_out:  # A busy branch may turn somebody away. All of them would be too many
        found.append(f"the crowd paid in {paid_in:g}, took out {taken_out:g} and was refused {refused:g} times")
    if marks["save"] != marks["after"]:
        found.append(f"the save held {marks['save']}, loading it gave {marks['after']}")
    return found


def days(log):
    """Return {branch name: [one dictionary per logged day]}."""
    result = {}
    for row in log:
        if len(row) == 3 + len(BOOKS) and row[2] == "books":
            result.setdefault(row[0], []).append(
                dict(zip(BOOKS, map(int, row[3:])), day=int(row[1]) // 24 + 1))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    first, second = lives(rows(parser.parse_args().log.read_text(encoding="utf-8", errors="replace")))
    log = join(first, second) if second else first
    problems, table = replay(log), days(log)
    if not problems:
        raise SystemExit("no journal found")
    battery = outside(log) if any(row[0] == "battery" for row in log) else []
    for line in battery:
        print("battery: " + line)
    for name, found in problems.items():
        print(f"{name}: {len(table.get(name, []))} days, " + (f"{len(found)} differences" if found else "all equal"))
        for line in found[:8]:
            print("  " + line)
        for label, key in (("crew paid", "paid"), ("swords made", "made"), ("overdue", "backlog"),
                           ("sword %", "sword_at")):
            print(f"  {label:12}" + "".join(f"{day[key]:4}" for day in table.get(name, [])))
    raise SystemExit(bool(battery) or any(problems.values()))


if __name__ == "__main__":
    main()
