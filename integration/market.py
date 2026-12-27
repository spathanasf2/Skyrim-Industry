"""Shops for the simulated game: what a merchant's barter window offers, what he asks, and what a deal moves.

    made = rehearse.world(files, scripts, skyrim)
    open_shops(made, skyrim)                          # From now on every merchant in this game trades
    game, smith = made.game, made.game.forms[0x0D15B0]
    game.player.arrive(game, smith.cell, smith.position)
    linger(game, 1)                                   # Real seconds
    smith.Activate(game, game.player)                 # He is spoken to, and his shelf is laid
    linger(game, 1)
    window = Window(game, smith)
    window.buy(window.find("Iron Sword"), 2)
    window.close()

Merchants, chests and goods come from Skyrim.esm. These rules were read in SkyrimSE.exe 1.7.104, and most of them have
been seen in the running game:

- The window works out one factor for buying and one for selling when it opens, out of the player's speech and perks.
- The first window after a start of the game and then one on every second day fill the chest again. All that was in it
  is gone.
- On offer is what lies in the chest, what the merchant carries himself and does not wear, and every loose thing in the
  room that belongs to his shop. Each shop trades in certain kinds. The stock perk Merchant opens all of them, but what
  has no name or is not playable is never shown.
- The coin goes into the chest. When the player sells, it comes out of the merchant's own bag first, then out of there.
- The list is read again after a deal, and whenever a script gives the player or this merchant something or takes it,
  even if nothing moves. It does not notice what a script does to the chest.
- A kind that a levelled list has brought leaves an empty entry behind. A count takes it for one piece, unless it counts
  by keyword. Taking from it clears it away. A better piece of this kind that the player sells turns plain in it.
- The game puts the best weapon on a merchant whenever he comes into sight.
"""

from collections import Counter, namedtuple
from fractions import Fraction
import functools
from pathlib import Path
import struct

from integration import esp, price_ext, robot
from integration.fake_forms import Item, Keyword, ObjectReference, Weapon, listed
from integration.fake_people import CARRIED, Actor
from integration.fake_talk import Ask, holds
from integration.rehearse import SIMPLE
from integration.shops import COPIES, NOT_PLAYABLE
from integration.vm import Call, Thread, native
from integration.wares import GOODS, PLAIN
from records import iter_records


TRADES = 0x4000  # Flag of a faction. Some have the fields of a shop without it and do not trade
IN_CELL = 1  # The sort of a shop's place that names a room
# Where a record says what a thing is worth: field and place. In all other kinds it is the first number in DATA
WORTH = {b"AMMO": (b"DATA", 12), b"BOOK": (b"DATA", 8), b"ALCH": (b"ENIT", 0), b"LIGH": (b"DATA", 40)}
ALL_LEVELS, EACH, USE_ALL = 1, 2, 4  # Flags of a levelled list
REFILL = 2  # Days
OPENS = Fraction(8, 100)  # Real seconds from ShowBarterMenu to the window
LONGEST = 3600  # Real seconds after which the simulated player closes any window by himself
FOUND = Fraction(robot.WALK, 1000) + 1  # Until the customer without a keyboard has walked down to the row
SPEECH = 15.0  # A new character's
MERCHANT = "bypassvendorkeywordcheck"  # The actor value that the stock perk Merchant sets to 1

# Skyrim.esm keeps its names in another file
TITLES = {**{number: title for _, number, _, title in COPIES}, **{form: GOODS[good].title for form, good in PLAIN}}

Shop = namedtuple("Shop", "faction chest words inverted room")  # Numbers in Skyrim.esm
Good = namedtuple("Good", "kind words worth damage shown")
Offer = namedtuple("Offer", "title thing holder count price")  # holder is a chest, a person or the loose thing itself
Deal = namedtuple("Deal", "person thing count coin holder")  # Below zero the player has sold


class Stock:
    """What Skyrim.esm says about goods, lists and shops. It never changes, so all copies of a game share it."""

    def __init__(self, path):
        self.goods, self.lists, self.boxes, self.chances, self.shops = {}, {}, {}, {}, {}
        lists, shops = {}, []
        for record in iter_records([path], {b"CONT", b"LVLI", b"GLOB", b"FACT", b"FLST", b"MISC", b"WEAP", *CARRIED}):
            number, fields = int(record.key[-6:], 16), record.fields
            if record.kind == b"CONT":
                self.boxes[number] = [struct.unpack("<Ii", row) for row in fields.get(b"CNTO", ())]
            elif record.kind == b"LVLI":
                rows = [struct.unpack("<H2xIH2x", row) for row in fields.get(b"LVLO", ())]
                self.lists[number] = rows, fields[b"LVLD"][0][0], fields[b"LVLF"][0][0], _number(fields, b"LVLG")
            elif record.kind == b"GLOB":
                self.chances[number], = struct.unpack("<f", fields[b"FLTV"][0])
            elif record.kind == b"FLST":
                lists[number] = {int.from_bytes(row, "little") for row in fields.get(b"LNAM", ())}
            elif record.kind == b"FACT":
                if _number(fields, b"DATA") & TRADES and b"VENC" in fields:
                    shops.append((number, fields))
            else:
                self.goods[number] = _good(record.kind, fields, record.flags)
        for number, fields in shops:
            sort, room = struct.unpack_from("<iI", fields[b"PLVD"][0]) if b"PLVD" in fields else (None, 0)
            self.shops[number] = Shop(
                number, _number(fields, b"VENC"), lists.get(_number(fields, b"VEND"), set()),
                bool(fields[b"VENV"][0][9]), room if sort == IN_CELL else None)

    def __deepcopy__(self, memo):
        return self

    def roll(self, base, level, dice):
        """What a refill brings into a chest of this kind, as ({number: count}, the kinds out of levelled lists)."""
        found, rolled = Counter(), set()
        todo = [(form, count, False) for form, count in self.boxes[base]]
        while todo:
            form, count, by_list = todo.pop()
            if form not in self.lists:
                found[form] += count
                rolled |= {form} if by_list else set()
                continue
            rows, chance, flags, figure = self.lists[form]
            chance = self.chances[figure] if figure else chance
            rows = [row for row in rows if row[0] <= level]
            if not flags & (ALL_LEVELS | USE_ALL):
                rows = [row for row in rows if row[0] == max(row[0] for row in rows)]
            times, each = (count, 1) if flags & EACH else (1, count)
            for _ in range(times):
                if rows and dice.random() * 100 >= chance:
                    chosen = rows if flags & USE_ALL else [dice.choice(rows)]
                    todo += [(row[1], row[2] * each, True) for row in chosen]
        return found, rolled


@functools.lru_cache(maxsize=4)
def _stock(path, changed):
    return Stock(path)


def _number(fields, tag):
    return int.from_bytes(fields.get(tag, [b""])[0], "little")


def _good(kind, fields, flags):
    tag, at = WORTH.get(kind, (b"DATA", 0))
    data = fields.get(tag, [b""])[0]
    worth, = struct.unpack_from("<I", data, at) if len(data) >= at + 4 else (0,)
    damage, = struct.unpack_from("<H", data, 8) if kind == b"WEAP" else (0,)
    return Good(kind, frozenset(price_ext.words(fields)), worth, damage, b"FULL" in fields and not flags & NOT_PLAYABLE)


def customer(names=robot.NAMES):
    """The script of a customer without a keyboard who looks at the row once more before the deal.

    robot.py finds the row some three seconds after the window has opened and presses the key at 8.5. The highlight stands
    on a number and not on a thing. On 27 December 2026 the smith's shelf was laid once more in between, one row above
    went, and he bought an Iron Shield of Resist Shock for the ingot. So as soon as the row shows something else, this one
    goes up to the first row and looks again."""
    def name(what):
        return "name", what

    shelf = "call", ("get", name("Menu_mc"), "InventoryLists_mc"), "__get__ItemsList"
    at, here = ("call", shelf, "__get__selectedIndex"), ("call", shelf, "__get__selectedEntry")
    other = "not", ("==", ("get", here, "text"), name("robotName"))
    begin = ("set", "robotAt", -2)  # No row has this number, so the first step always counts as one
    look = [
        ("if", ("==", name("robotStep"), 2), [("if", other, [begin, ("set", "robotStep", 5)])]),
        ("if", ("==", name("robotStep"), 5), [
            ("if", ("==", at, name("robotAt")), [begin, ("set", "robotStep", 1)], [
                ("set", "robotAt", at), ("do", ("call", shelf, "moveSelectionUp"))])]),
        ("do", ("call", name("this"), "robotLook"))]
    return robot.script(names)[:-1] + robot._rows([
        ("put", name("this"), "robotLook", ("get", name("this"), "onEnterFrame")),
        ("put", name("this"), "onEnterFrame", ("function", look))]) + b"\0"


def window(names=robot.NAMES):
    """robot.window() with this customer. open_shops() has to know it: careful=True."""
    return robot.with_script(robot.stock(), customer(names))


class Market:
    """All shops of one game. names are those of the customer without a keyboard, if there is one, and careful says that he
    looks at the row once more. deals has every Deal so far, and refilled the moment at which each shop was filled the last
    time."""

    def __init__(self, stock, names, careful=False):
        self.stock, self.names, self.careful, self.refilled, self.deals = stock, names, careful, {}, []

    def thing(self, game, number):
        """A stock thing by its number. It comes into the game when a list brings it."""
        thing = game.forms.get(number)
        if thing is None:
            kind = SIMPLE[self.stock.goods[number].kind]
            thing = game.add(kind(f"stock {number:06X}"), number, "Skyrim.esm")
        if not hasattr(thing, "words"):
            _describe(thing, self.stock.goods[number], TITLES.get(number, thing.name))
        return thing

    def refill(self, game, chest):
        for thing, count in list(chest.items.items()):
            game.move(thing, count, chest, None)
        found, rolled = self.stock.roll(chest.base.id, game.player.level, game.dice)
        for number, count in found.items():
            game.move(self.thing(game, number), count, None, chest)
        chest.rolled = frozenset(self.thing(game, number) for number in rolled)


def _describe(thing, good, title):
    """Everything that the shops want to know about a thing."""
    thing.title, thing.words, thing.price = title, good.words, good.worth
    thing.damage, thing.shown = good.damage, good.shown


def open_shops(world, skyrim, names=None, careful=False):
    """Let every merchant trade whose chest the plugins of a rehearse.World know.

    With names, those of robot.window(), a customer without a keyboard does the errand that the player's bag tells him
    in each window that a script opens. careful is the one of window(). Without names such a window waits for the test.
    """
    game, path = world.game, Path(skyrim)
    stock = _stock(path, path.stat().st_mtime_ns)
    game.market, game.window = Market(stock, names, careful), None
    game.player.values.setdefault("speechcraft", SPEECH)
    for file, contents in world.files.items():
        if file != "skyrim.esm":
            _read_plugin(world, file, contents)
    for number in stock.goods.keys() & game.forms.keys():
        game.market.thing(game, number)
    # From now on these answer like a merchant or like a chest in a shop. Everything else about them stays
    game.player.__class__ = Trader
    for person in [one for one in game.living if isinstance(one, Actor)]:
        shops = [stock.shops.get(faction.id) for faction in person.factions]
        shops = [shop for shop in shops if shop and shop.chest in game.forms]
        if shops:
            person.__class__, person.shops = Trader, shops
        for chest in (game.forms[shop.chest] for shop in shops):
            if type(chest) is ObjectReference:
                chest.__class__ = Chest
                game.market.refill(game, chest)  # As somebody finds it who comes in for the first time
    return game.market


def _read_plugin(world, file, contents):
    """Describe the goods of a plugin, and give its perks their price lines as (point, factor, what is asked of the
    player, what is asked of the merchant)."""
    files = [*map(str.lower, contents.masters), file]

    def form(raw):
        return world.forms[files[min(raw >> 24, len(files) - 1)], raw & 0xFFFFFF]

    def ask(payload):
        name, what, compare, value, second, _, either = esp.read_condition(payload)
        return Ask(name, form(what), esp.COMPARE[compare], value, second, None, either)

    for record in contents.records:
        thing = form(record.id)
        if isinstance(thing, Item):
            _describe(thing, _good(record.kind, record.grouped(), record.flags), record.text(b"FULL"))
        elif record.kind == b"PERK":
            thing.lines = [(line.point, line.factor, [ask(data) for _, data in line.player],
                            [ask(data) for _, data in line.merchant]) for line in price_ext.entries(record)]


def loose(holder):
    """Whether this is a single thing that lies or hangs somewhere, and no box or person."""
    return isinstance(holder, ObjectReference) and isinstance(holder.base, Item)


def linger(game, seconds):
    """Let real seconds pass, also while a window is open."""
    end = game.clocks["real"] + Fraction(seconds).limit_denominator(1000)
    while game.clocks["real"] < end:
        if not game.turn():
            game.pass_time(("real", end))
    game.settle()


def _later(game, seconds, target, name):
    """Call a function of this module after some real seconds, also while a window is open."""
    thread = Thread(game, f"{target}.{name}", Call(name, target, []))
    thread.wake = "real", game.clocks["real"] + seconds
    game.threads.append(thread)


# Things that behave differently in a shop

class Chest(ObjectReference):
    """What a merchant sells from. rolled are the kinds that levelled lists have brought with the last refill."""

    rolled = frozenset()

    @property
    def empty(self):
        """Kinds that have left an empty entry behind."""
        return {thing for thing in self.rolled if not self.items.get(thing)}

    @native
    def GetItemCount(self, game, item: "Form") -> "Int":
        if isinstance(item, Keyword):
            return super().GetItemCount(game, item)
        return sum(self.items.get(thing, 0) or thing in self.rolled for thing in listed(item))

    @native
    def RemoveItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                   other: "ObjectReference" = None):
        for thing in listed(item):
            if self.items.get(thing):
                game.move(thing, min(count, self.items[thing]), self, other)
            else:
                self.rolled -= {thing}


class Trader(Actor):
    """A merchant, or the player."""

    shops = ()

    @native
    def AddItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False):
        super().AddItem(game, item, count, silent)
        self.heard(game)

    @native
    def RemoveItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                   other: "ObjectReference" = None):
        """More than there is means all of it."""
        for thing in listed(item):
            if self.items.get(thing):
                super().RemoveItem(game, thing, min(count, self.items[thing]), silent, other)
        self.heard(game)

    def heard(self, game):
        """An open window reads its lists again after a script has done something to one of the two."""
        if game.window and game.window.open and self in (game.player, game.window.person):
            game.window.read()

    @native
    def ShowBarterMenu(self, game):
        _later(game, OPENS, self, "Trade")

    @native
    def Trade(self, game):
        """The window is up. Nothing happens if another one is open."""
        if not game.in_menu():
            window = Window(game, self)
            if game.market.names:
                game.menu_until = game.clocks["real"] + Fraction(robot.LEAVE, 1000)
                _later(game, FOUND, window, "Seek")
                _later(game, Fraction(robot.DEAL, 1000), window, "Errand")

    def live(self, game):
        """The game puts his best weapon on him when he comes into sight."""
        before = self.seen
        super().live(game)
        if self.seen and not before:
            arms = [thing for thing in self.items if isinstance(thing, Weapon)]
            best = max(arms, key=lambda thing: getattr(thing, "damage", 0), default=None)
            self.worn = [thing for thing in self.worn if thing not in arms] + ([best] if best else [])


class Window:
    """The barter window of one merchant. offers is what he sells and goods what the player can sell him."""

    def __init__(self, game, person):
        if game.in_menu():
            raise ValueError(f"{person} cannot trade while another window is open")
        self.game, self.person, self.row = game, person, None
        shops = getattr(person, "shops", ())
        self.shop = next((shop for shop in shops if shop.room in (None, person.cell.id)), None)
        if self.shop is None:
            raise ValueError(f"{person} is no merchant or not in his shop")
        self.chest = game.forms[self.shop.chest]
        factors = {price_ext.BUY: 1.0, price_ext.SELL: 1.0}
        for perk in game.player.perks:
            for point, factor, *asks in getattr(perk, "lines", ()):
                if all(holds(game, rows, who) for rows, who in zip(asks, (game.player, person))):
                    factors[point] *= factor
        self.asks, self.pays = price_ext.factors(game.player.values["speechcraft"], *factors.values())
        self.refill()
        game.window, game.menu_until = self, game.clocks["real"] + LONGEST
        self.read()

    @property
    def open(self):
        return self.game.window is self and self.game.in_menu()

    def close(self):
        self.game.window, self.game.menu_until = None, self.game.clocks["real"]

    def refill(self):
        """After two days, and at the first window since the program has been started. Then its clock is at zero."""
        market, game = self.game.market, self.game
        day, real = market.refilled.get(self.shop.faction, (-REFILL, 0))
        if game.day - day >= REFILL or game.clocks["real"] < real:
            market.refill(game, self.chest)
            market.refilled[self.shop.faction] = game.day, game.clocks["real"]

    def read(self):
        """Read both lists. What moves afterwards without the window hearing of it stays in them."""
        game, person = self.game, self.person
        held = [(thing, self.chest, count) for thing, count in self.chest.items.items()]
        held += [(thing, person, count - (thing in person.worn)) for thing, count in person.items.items()]
        held += [(thing.base, thing, 1) for thing in game.names.values() if loose(thing) and thing.cell is person.cell
                 and thing.owner and thing.owner.id == self.shop.faction and not thing.disabled and not thing.carried]
        self.offers = [Offer(thing.title, thing, holder, count, price_ext.shown(thing.price, self.asks))
                       for thing, holder, count in held if count and self.shows(thing)]
        self.goods = [Offer(thing.title, thing, game.player, count, price_ext.shown(thing.price, self.pays, False))
                      for thing, count in game.player.items.items() if self.shows(thing)]

    def shows(self, thing):
        """Whether a thing is on a list. One that no plugin and no list has brought is not known here."""
        if thing is self.game.gold or not getattr(thing, "shown", False):
            return False
        trades = bool(thing.words & self.shop.words) != self.shop.inverted
        return trades or self.game.player.values.get(MERCHANT, 0) > 0

    def find(self, title, rows=None):
        """The first offer with this title, or None. rows can be the player's goods."""
        return next((offer for offer in (self.offers if rows is None else rows) if offer.title == title), None)

    def buy(self, offer, count=1):
        """Returns what the player has paid, or 0 if his purse is too light."""
        game, (_, thing, holder, _, price) = self.game, offer
        coin = price * count
        if game.player.items.get(game.gold, 0) < coin:
            return 0
        if loose(holder):  # It goes on telling the room that it was taken from
            holder.carried = True
            game.move(thing, count, None, game.player)
        else:  # The game would sell what is no longer there. A script has to see to it that nobody can ask for that
            if holder.items.get(thing, 0) < count:
                raise ValueError(f"{count} of {thing} are on the list, but {holder} has {holder.items.get(thing, 0)}")
            game.move(thing, count, holder, game.player)
        game.move(game.gold, coin, game.player, self.chest)
        return self.done(thing, count, coin, holder)

    def sell(self, offer, count=1):
        """Returns what the player has got. It is no more than the merchant has."""
        game, thing, coin = self.game, offer.thing, offer.price * count
        game.move(thing, count, game.player, self.chest)
        got = 0
        for purse in (self.person, self.chest):
            part = min(coin - got, purse.items.get(game.gold, 0))
            if part:
                game.move(game.gold, part, purse, game.player)
                got += part
        return self.done(thing, -count, -got, self.chest)

    def done(self, thing, count, coin, holder):
        self.game.market.deals.append(Deal(self.person, thing, count, coin, holder))
        self.read()
        return abs(coin)

    def errand(self):
        """(title, whether to sell it, the rows on the screen), or None if there is nothing to buy or to sell."""
        number = next((count for thing, count in self.game.player.items.items()
                       if getattr(thing, "title", None) == robot.ERRAND), 3)
        name, what = divmod(number - 1, 3)
        if self.open and name < len(self.game.market.names) and what < 2:
            rows = sorted(self.goods if what else self.offers, key=lambda offer: offer.title)
            return self.game.market.names[name], what, rows

    @native
    def Seek(self, game):
        """The customer without a keyboard finds the row. What he keeps is its number."""
        title, _, rows = self.errand() or (None, None, ())
        self.row = next((i for i, offer in enumerate(rows) if offer.title == title), None)

    @native
    def Errand(self, game):
        """What he does with it. robot.py tells how he is told."""
        title, sells, rows = self.errand() or (None, None, ())
        if self.row is None:
            return
        offer = self.find(title, rows) if game.market.careful else rows[self.row] if self.row < len(rows) else None
        if offer:
            (self.sell if sells else self.buy)(offer)
