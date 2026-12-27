"""What the simulated game has to know of people whose face comes from a list. Importing this is enough.

Such a person is nobody until the game loads them. In that moment it makes face, clothes and pocket, and whatever a
script has put in there before is gone. Seen in Skyrim on 27 December 2026 (land-payday): seven coins before, none
after. The same holds for whoever takes the place of a dead one.

The session "weeks" of that day showed two things more:

- Seven guests with coin from a script were at the Mare for half a minute. The game had never loaded them, and when the
  player came in they stood in the closed room, each at the place of the plugin. All others with coin had been loaded
  before and stayed. Without coin five of 68 fell back like that in three sessions, all of them for the first time too.
  Out of doors nobody did. Which function of the game does it is not known. Here those with coin fall back who are in a
  room at the moment in which it is loaded. Whoever walks in later does not.
- Eight guests sat at the Bee, and the clock jumped to the next evening. Four of them had no reason to be there any
  more. They were asked again and again for a minute and kept the package of the evening before, until the player came
  in. Without a jump they had heard at once (session "guests"). Here they are deaf until the next full hour or until the
  player is near.
"""

import functools
import math

from integration.fake_game import Move
from integration.fake_people import Actor, ActorBase
from integration.rehearse import World


JUMP = 1.5  # Hours that go by at once. Without a jump everybody lives at least once an hour
ActorBase.rolled = Actor.known = False  # Whether a list gives the face, and whether the game has loaded them once
Actor.deaf = False  # Goes on with a package after a jump and hears no EvaluatePackage
Actor.unloaded = None  # The room in which somebody was when it was last not loaded
_describe, _live, _reset = World._describe, Actor.live, Actor.Reset


def describe(self, record, base):
    _describe(self, record, base)
    template = record.number(b"TPLT") or 0
    base.rolled = template >> 24 == record.id >> 24 > 0  # All other templates of ours are stock people


def live(self, game):
    if not (self.base and self.base.rolled) or self.disabled:
        return _live(self, game)
    near, now, since, before = game.near(self), game.clocks["game"], self.lived, self.current
    if near and not self.known:
        self.known = True
        given = {item for item, count in self.items.items() if count > dict(self.base.carries).get(item, 0)}
        for item, count in list(self.items.items()):  # No script hears of it
            del self.items[item]
            game.journal.append(Move(self, item, count, None))
        for item, count in self.base.carries:
            game.move(item, count, None, self)
        waited = self.cell is self.unloaded and self.cell is not self.home[0]
        if given and waited and self.cell.world is None and not self.dead:
            game.tell(self, "OnLoad")
            self.arrive(game, *self.home)
            near = False
    if near or self.hour != math.floor(now):
        self.deaf = False
    elif self.deaf:
        self.told = False
    _live(self, game)
    if since is not None and now - since > JUMP and not near and self.current is before and before and (
            not before.trip and self.cell is not self.home[0]):
        self.deaf = True
    self.unloaded = None if game.near(self) else self.cell


@functools.wraps(_reset)  # The game knows an engine function by what is written on it
def reset(self, game, *more):
    self.known = self.deaf = False
    _reset(self, game, *more)


World._describe, Actor.live, Actor.Reset = describe, live, reset
