"""What the simulated game has to know of people whose face comes from a list. Importing this is enough.

Such a person is nobody until the game loads them. In that moment it makes face, clothes and pocket, and whatever a
script has put in there before is gone. Seen in Skyrim on 27 December 2026 (land-payday): seven coins before, none
after. The same holds for whoever takes the place of a dead one.
"""

import functools

from integration.fake_game import Move
from integration.fake_people import Actor, ActorBase
from integration.rehearse import World


ActorBase.rolled = Actor.known = False  # Whether a list gives the face, and whether the game has loaded them once
_describe, _live, _reset = World._describe, Actor.live, Actor.Reset


def describe(self, record, base):
    _describe(self, record, base)
    template = record.number(b"TPLT") or 0
    base.rolled = template >> 24 == record.id >> 24 > 0  # All other templates of ours are stock people


def live(self, game):
    if not self.known and self.base and self.base.rolled and not self.disabled and game.near(self):
        self.known = True
        for item, count in list(self.items.items()):  # No script hears of it
            del self.items[item]
            game.journal.append(Move(self, item, count, None))
        for item, count in self.base.carries:
            game.move(item, count, None, self)
    _live(self, game)


@functools.wraps(_reset)  # The game knows an engine function by what is written on it
def reset(self, game, *more):
    self.known = False
    _reset(self, game, *more)


World._describe, Actor.live, Actor.Reset = describe, live, reset
