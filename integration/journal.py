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
    from branch import OPENING, PAID, Branch
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from branch import OPENING, PAID, Branch


FIGURES = ("shift_cash", "shift_claim", "delivered", "paid", "notice", "short", "strike_first", "strike_short",
           "strike_lost", "rescue", "ordered", "made", "sold", "inn")
MISSING = {"vault": "missing", "mine": "missing_takings", "forge_iron": "missing_goods", "forge_sword": "missing_goods",
           "mine_iron": "missing_pit"}
LOSSES = tuple(dict.fromkeys(MISSING.values()))
BOOKS = FIGURES + tuple(OPENING) + LOSSES
BOXES = tuple(MISSING)
# The holding that each count changes. Brokk's pocket holds wages only, the other three share the crew's purse
COUNTS = {**{box: box for box in BOXES}, "pack": "pack", "meals": "meals", "till": "town", "pocket0": "pouch",
          **dict.fromkeys(("pocket1", "pocket2", "pocket3"), "crew")}
SALES = ("sell_iron", "deliver_swords")
PURCHASES = ("buy_sword", "buy_on_account")
ACCOUNTS = ("deposit", "withdraw", "customer_withdraws", "hand_over")
STAMP = re.compile(r"^\[[^\]]*\]\s*")


def rows(text):
    """Split a log into lower-case fields. Skyrim may change letter case and adds a time."""
    lines = (STAMP.sub("", line).strip().lower() for line in text.splitlines())
    return [line.split(",") for line in lines if "," in line]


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
    """What the script learns when it counts people and their pockets. Returns False for a word that it never writes."""
    if what == "people":  # From now on this town has people. The counts that follow give them their pickaxes
        branch.people, branch.trader, branch.tools = True, False, [0] * len(branch.tools)
    elif re.fullmatch("picks[1-3]", what):
        branch.tools[int(what[-1])] += amount
    elif what == "gift":
        branch.gift = True
    elif what == "dies":
        branch.kill(amount - 1)
    elif what == "porter_dies":
        branch.kill_porter()
    elif what == "shelf":
        branch.shelf += amount
    elif what == "trader":
        branch.trader = amount > 0
    elif what == "heard":
        branch.heard = amount
    elif what == "window_swords":  # Sold in an ordinary shop window. The coin follows on the next line
        branch.forge_sword -= amount
        branch.sword_in -= amount
    elif what == "window_coin":
        branch.forge += amount
        branch.coin_in += amount
    else:
        return False
    return True


def _repeat(log):
    """Make every change of the log in the model. Returns the branches and their differences, both by name."""
    branches, clocks, missing, problems, pages = {}, {}, Counter(), {}, Counter()
    for row in log:
        if row[0] == "battery":
            continue
        try:
            name, hour, what, values = row[0], int(row[1]), row[2], [int(v) for v in row[3:]]
        except (IndexError, ValueError):
            problems.setdefault(row[0], []).append(f"unreadable line: {','.join(row)}")
            continue
        found = problems.setdefault(name, [])
        branch, clock = branches.setdefault(name, Branch(people=False)), clocks.setdefault(name, -1)
        if hour < clock:
            found.append(f"hour {hour}: the journal went back from hour {clock}")
            continue
        for day in range(clock // 24 + 1, hour // 24 + 1):
            branch.advance_to(24 * day)
            for loss in LOSSES:  # The books forget at midnight what somebody has put in unasked
                missing[name, loss] = max(0, missing[name, loss])
            if branch.due_day == day + 1 and branch.notice == PAID and branch.sword_at == 100:
                missing[name, "missing_takings"] = missing[name, "missing_pit"] = 0  # And small thefts with a payday
        clocks[name] = hour
        branch.advance_to(max(0, hour))  # -1 is the evening before the branch opens
        if what == "books":
            if hour != 24 * pages[name] + 20:
                found.append(f"hour {hour}: these books should be from hour {24 * pages[name] + 20}")
            pages[name] = hour // 24 + 1
            if len(values) != len(BOOKS):
                found.append(f"hour {hour}: {len(values)} figures, expected {len(BOOKS)}")
                continue
            expected = {**branch._row, **{loss: missing[name, loss] for loss in LOSSES}}
            for key, value in zip(BOOKS, values):
                model = int(expected[key] if key in expected and key not in OPENING else getattr(branch, key))
                if value != model:
                    found.append(f"hour {hour}: {key} is {value} in the game, {model} in the model")
            continue
        amount = values[0] if len(values) == 1 else None
        if amount is None or not amount:
            found.append(f"hour {hour}: unreadable change: {','.join(row)}")
        elif what in COUNTS:
            branch.outside(COUNTS[what], amount)
            if what in MISSING:
                missing[name, MISSING[what]] -= amount
        elif what in (*SALES, *PURCHASES, *ACCOUNTS, "entrust"):
            if amount < 0:
                found.append(f"hour {hour}: {what} of {amount}")
                continue
            done = getattr(branch, what)() if what in (*PURCHASES, "entrust") else getattr(branch, what)(amount)
            done = done[0] if isinstance(done, tuple) else done
            if done != amount:
                found.append(f"hour {hour}: {what} was {amount} in the game, {done} in the model")
        elif not _notice(branch, what, amount):
            found.append(f"hour {hour}: unknown change {what}")
    for name, branch in branches.items():
        try:
            branch.check()
        except ValueError as error:
            if "below zero" not in str(error):
                problems[name].append(str(error))
    return branches, problems


def replay(log):
    """Return {branch name: [differences]}. An empty list means every figure matched."""
    return _repeat(log)[1]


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
            gained -= sum(branch.granted for branch in _repeat(log)[0].values())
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
        for label, key in (("crew paid", "paid"), ("swords made", "made"), ("overdue", "backlog")):
            print(f"  {label:12}" + "".join(f"{day[key]:4}" for day in table.get(name, [])))
    raise SystemExit(bool(battery) or any(problems.values()))


if __name__ == "__main__":
    main()
