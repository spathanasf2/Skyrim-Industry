"""How long a live test says nothing, measured in the simulated game.

session.py closes Skyrim if no line comes for 120 seconds. A test that waits for ever, or for a whole week of evenings
without a word, ends there and shows nothing of what follows. On 27 December 2026 two sessions ended like that.

The simulated clock of the land needs three seconds for an evening. Skyrim needed 36 to 44 with everybody finding their
places afterwards. So each evening that goes by counts as so many here."""

import contextlib
from unittest.mock import patch

from integration import rehearse


MOST, EVENING = 110, 40  # Seconds


def finish(game, seconds=100_000):
    """Like rehearse.finish(). Returns every line of each log, then the longest silence and the line before it."""
    logs, longest = {}, (0, "")
    while True:
        said, since, last = 0, None, ""
        while not game.over:
            if game.clocks["real"] > seconds:
                raise ValueError(f"still running after {seconds} seconds")
            if not game.turn():
                game.pass_time()
            lines = [line for _, rows in game.closed_logs for line in rows] + [
                line for rows in game.logs.values() for line in rows]
            now = game.clocks["real"], (game.clocks["game"] * 10 - 192) // 240  # Evenings fall at twelve past seven
            if len(lines) != said:
                said, since, last = len(lines), now, lines[-1]
            elif since:
                longest = max(longest, (float(now[0] - since[0] + EVENING * (now[1] - since[1])), last))
        for title, rows in game.closed_logs:
            logs.setdefault(title, []).extend(rows)
        if not game.dead:
            return logs, longest
        game = game.revive()


@contextlib.contextmanager
def measured():
    """While this holds, rehearse.finish() writes into the list that it gives: (seconds, the line before them)."""
    found = []

    def listening(game, seconds=100_000):
        logs, longest = finish(game, seconds)
        found.append(longest)
        return logs

    with patch.object(rehearse, "finish", listening):
        yield found
