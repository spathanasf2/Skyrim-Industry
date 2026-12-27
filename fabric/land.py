"""The land that the rules live on: ten towns, their ground, their people, the goods. Every row is flat, so that the script in the game
can have the very same rows. What was read in the installed files and what was chosen stands beside each row.
Read: ../land/land.json (people, ground, roads), ../people/tools/shares.py (peoples), ../nature/tools/climate.py (rain and snow).

NUMBERS THAT NEVER MOVE. A save keeps every row with the length and the meaning that it had. So the rows have their full length from the
beginning, and later towns, grounds and people fill places that are empty today: 0 to 14 towns (and the hall of each), 15 the far harbour,
16 to 79 grounds, 80 to 223 other places of work, 224 to 509 people, 510 the visitor.
"""
import os

BIG = int(os.environ.get("FABRIC_BIG", 1))  # Only for trials.py: the same land with so many times as many people, fields and places
NAMES = "Whiterun", "Haafingar", "Eastmarch", "Reach", "Rift", "Pale", "Winterhold", "Hjaalmarch", "Falkreath", "Riverwood"
WARES = "food", "ale", "wood", "ore", "tools", "arms", "cloth", "fine"  # And two that nobody can carry: a guard's week, safe keeping
TRADES = "farm", "mill", "mine", "smithy", "inn", "tailor", "watch", "strongroom", "cart", "band", "hall"
HEADS = "farmers", "woodcutters", "miners", "smiths", "brewers", "tailors", "guards", "keepers", "carters", "robbers"
PEOPLES = "Nord", "Imperial", "Breton", "Redguard", "Orc", "Elf", "Dunmer", "Beastfolk"
FAITHS, SIDES = ("Talos", "the Eight", "gods of their own"), ("the Empire", "the Stormcloaks")

TOWNS, OUT, WIDE, GOODS, CARRIED, KINDS, MARKS = 10, 15, 16, 10, 8, 11, 13
GROUND0, FREE = 16, 16 + 64 * BIG
PLACES = FREE + 144 * BIG
P0, FOLKS = PLACES, 240 * BIG
LAST = P0 + FOLKS  # The first number after the people of today
STRANGER = 510 if BIG == 1 else LAST + 2
FOOD, ALE, WOOD, ORE, TOOL, ARMS, CLOTH, FINE, GUARD, KEEPING = range(10)
FARM, MILL, MINE, SMITHY, INN, TAILOR, WATCH, KEEP, CART, BAND, HALL = range(11)
ROUGH, FAITH0, SIDE0, GOODNOTE, BOTH = 2, 8, 11, 600 * BIG, 1000 * BIG
def wide(row, empty=0):
    row = tuple(row)
    return row + (empty,) * (WIDE - len(row))



# --- The towns. People: read, scaled from 876 to 240 households, Riverwood a little more than its share so that it is a village and
# not a yard. Beds: chosen, so that a town can take in half as many again
FOLK = wide(n * BIG for n in (33, 34, 36, 42, 45, 15, 10, 9, 8, 8))
BEDS = wide(n * BIG for n in (50, 52, 54, 60, 66, 24, 18, 16, 16, 14))
WILD = wide((n * BIG for n in (3, 3, 4, 3, 4, 2, 1, 2, 3, 2)), 1)  # How many homes can live from what grows wild. Chosen
LORD = wide((0, 0, 1, 0, 1, 1, 1, 0, 0, 0))  # Read: 0 the Empire, 1 the Stormcloaks, on the first day of the game
# Days on foot with a load, after the measured ways: half an hour of the land is three hours of the road. The last column is the way out of
# the land: by ship from Solitude, Windhelm and Dawnstar, over the passes from Riften, Markarth and Falkreath
_WAYS = ((0, 2, 2, 2, 2, 2, 2, 1, 2, 1), (2, 0, 3, 2, 4, 1, 2, 1, 2, 3), (2, 3, 0, 3, 2, 2, 1, 2, 3, 2), (2, 2, 3, 0, 4, 2, 4, 2, 2, 2), (2, 4, 2, 4, 0, 3, 2, 3, 2, 2),
         (2, 1, 2, 2, 3, 0, 1, 1, 2, 3), (2, 2, 1, 4, 2, 1, 0, 2, 3, 3), (1, 1, 2, 2, 3, 1, 2, 0, 2, 2), (2, 2, 3, 2, 2, 2, 3, 2, 0, 1), (1, 3, 2, 2, 2, 3, 3, 2, 1, 0))
_ABROAD = 0, 12, 12, 11, 12, 14, 0, 0, 10, 0
DAYS = [0] * (WIDE * WIDE)
for _t in range(TOWNS):
    for _u in range(TOWNS):
        DAYS[_t * WIDE + _u] = _WAYS[_t][_u]
    DAYS[_t * WIDE + OUT] = DAYS[OUT * WIDE + _t] = _ABROAD[_t]
DAYS = tuple(DAYS)
# --- The ground. Farms, forests and mines of each town after the census. The names are for the tales and still have to be checked on the
# map. Stillhammer is the mine of release 2, below the drawbridge of Whiterun. The city has no forest: its wood comes from Riverwood
GROUND = ((("Battle-Born Farm", "Pelagia Farm", "Chillfurrow Farm"), (), ("Stillhammer",)),
          (("Katla's Farm", "the fields of Dragon Bridge"), ("Solitude's mill", "Dragon Bridge's mill"), ("the vein at Dragon Bridge",)),
          (("Hlaalu Farm", "Brandy-Mug Farm", "Hollyfrost Farm"), ("Mixwater Mill",), ("Darkwater's mine", "Kynesgrove's mine")),
          (("Salvius Farm",), ("the wood of Karthwasten",), ("Left Hand Mine", "Karthwasten's mine", "Cidhna Mine")),
          (("Snow-Shod Farm", "Merryfair Farm", "Sarethi Farm", "Fellstar Farm"), ("Heartwood Mill", "Ivarstead's mill"), ("Redbelly Mine",)),
          (("Loreius Farm",), ("Anga's Mill",), ("Iron-Breaker Mine", "Quicksilver Mine")),
          (("Winterhold's nets",), ("the wood of Winterhold",), ("Whistling Mine",)),
          (("Morthal's marsh",), ("Morthal's mill",), ("Rockwallow Mine",)),
          (("Corpselight Farm",), ("Half-Moon Mill", "Falkreath's mill"), ("Bilegulch Mine",)),
          (("the gardens of Riverwood",), ("Riverwood's mill",), ()))
PLOT, BESIDE, SITES = [-1] * (WIDE * 3), [-1] * FREE, []  # The first ground of a town and kind, and after each ground the next one like it
for _t, _town in enumerate(GROUND):
    for _k, _row in enumerate(_town):
        for _name in _row:
            for _ in range(BIG):
                _f = GROUND0 + len(SITES)
                SITES.append((_t, _k, _name))
                BESIDE[_f], PLOT[_t * 3 + _k] = PLOT[_t * 3 + _k], _f
PLOT, BESIDE = tuple(PLOT), tuple(BESIDE)
SOILS = (120, 100, 100), (95, 105, 95), (100, 90, 110), (75, 85, 130), (120, 110, 95), (90, 105, 120), (90, 90, 100), (90, 100, 100), (90, 130, 90), (80, 120, 100)  # How rich farm, forest and vein are in the middle of a hold. Chosen
SLEEPS = wide((3, 5, 5, 5, 4, 3, 3, 3, 3, 3), 3)  # Beds that the inn of a town lets. Chosen
ROOM = 5, 4, 5  # Hands that can work well on one farm, in one forest, in one mine
WEAR = 60, 130, 90  # What a day's work takes from it, in parts of a million. A mine lasts four hands about eight years
HEAL = 14, 12, 0  # And how it comes back in a week, in parts of a thousand of what is missing
# --- The sky. Rough weather in percent of the days and how cold a hold is: read as shares, the degrees (in tenths) are chosen
ROUGHS = wide((10, 15, 40, 10, 10, 45, 55, 40, 45, 10))
MILD = wide((0, -10, -40, 10, 40, -60, -90, -30, 10, 0))
SUN = -80, -60, -10, 40, 90, 130, 150, 140, 100, 50, -10, -60  # Morning Star to Evening Star
GAP = 30, 24, 18, 14, 10, 10, 14, 20, 28, 34, 36, 34  # Weeks of sales that a farm wants to have in its barn, by month: most after the harvest
# --- The goods. Prices are for ten pieces. What a hand makes in a thousand days with gear, what a piece is made of, what a cart holds
RATE = 5500, 3000, 4000, 4000, 300, 250, 800, 120, 1200, 0
RAW1 = 0, FOOD, 0, 0, ORE, ORE, FOOD, ORE, 0, 0
OF1 = 0, 1, 0, 0, 6, 8, 8, 14, 0, 0
RAW2 = 0, 0, 0, 0, WOOD, WOOD, WOOD, WOOD, 0, 0
OF2 = 0, 0, 0, 0, 3, 1, 1, 2, 0, 0
ROT = 6, 5, 0, 0, 0, 0, 0, 0, 1000, 0  # Parts of a thousand a week. A guard's week cannot be kept
LOAD = 200, 130, 100, 130, 10, 10, 30, 10, 0, 0  # What one goes to market with: a pack beast and a man
START = 22, 55, 30, 32, 600, 680, 320, 1300, 100, 60  # The first day, and what the stock game's prices stand for
ABROAD = 32, 72, 32, 30, 850, 480, 360, 1080  # What a far harbour pays and asks. So high that coin neither gathers nor runs out in forty years
FOREIGN, HARBOUR = 3, 8  # The mark of a merchant from another land, and how many of their ships find room in a harbour or below a pass
WANT = ALE, ALE, CLOTH, WOOD, TOOL, FINE, ARMS, FINE, CLOTH, FINE  # The fuller the purse, the more of this row is open
WANTS = len(WANT)
LEAST = 7, 1, 4, 8, 1, 1, 1, 1, 1, 1  # How many pieces somebody wants at least
MOST = 0, 21, 100, 0, 6, 3, 8, 6, 0, 0  # And at most in a week, for pleasure
NEAT = 0, 0, 6, 0, 60, 0, 0, 0, 0, 0  # Days that a piece keeps a house in good order
MAKES = FOOD, WOOD, ORE, TOOL, ALE, CLOTH, GUARD, KEEPING, FOOD, FOOD, FOOD
MAKER = FARM, INN, MILL, MINE, SMITHY, SMITHY, TAILOR, SMITHY, WATCH, KEEP  # Which trade makes a good
PURSE, PIECES = 500, 40  # Coins in a purse, of 3 cm each, as the owner has decided, and how many purses or sacks lie in one place at most
POW = 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024
MEAL = 1  # Pieces of food a day
SIGNS = 20  # Numbers that each town shows to the street
# --- The people. Percent of each people in each hold after the named people of the census, and their faiths, which are a guess
CENSUS = ((69, 12, 3, 8, 0, 5, 3, 0), (45, 20, 14, 8, 0, 9, 2, 2), (57, 12, 4, 3, 8, 5, 9, 2), (28, 7, 38, 5, 16, 3, 1, 2), (50, 11, 1, 0, 9, 5, 15, 9),
          (72, 8, 4, 4, 4, 3, 3, 2), (58, 7, 9, 3, 6, 9, 6, 2), (66, 8, 12, 5, 0, 6, 3, 0), (70, 12, 4, 3, 5, 5, 1, 0), (69, 12, 7, 4, 0, 8, 0, 0))
PRAY = (60, 40), (10, 90), (10, 80), (5, 95), (0, 20), (0, 80), (0, 20), (0, 20)
BAD = 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0  # Which memories make somebody look for comfort
