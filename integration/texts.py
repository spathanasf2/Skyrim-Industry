"""Every page, sheet and letter of the mod, word for word, and a check that the game has room for them.

    python -B -m integration.texts    print each page as the game's box breaks its lines

What somebody has to tell stands on a page, because his voice has recorded no words of ours. The page begins with his
name, unless several people say the same. Everybody knows one link of the chain and points at the next one. Nobody
names a cause that he cannot know.
"""

import textwrap


VISIT, ERRAND = "Visit Solveig at the Gildergate Bank in Whiterun", "Bring the wages to Brokk before eight on payday"
WHERE = "Brokk is at the mine below the drawbridge. At night, try the Bannered Mare."

# Its third paragraph is the only text that says where the bank is
LETTER = ("Letter from Solveig", """\
You don't know me. I asked the courier for somebody who goes armed and finishes things. He thought of you.

Every fourth morning the miners of Stillhammer are owed 600 septims. Our runner is hurt, and I pay whoever carries.

In Whiterun, follow the street from the gate to our sign. Ours is the tall house above it, with two lanterns. We open \
at eight and close at eight. If you come later, the crew sits in the Bannered Mare until eleven. Follow the noise.

Solveig, Gildergate Bank""")
SHEET = "<font face='$HandwrittenFont'><font size='15'>\n{}\n</font></font>"

PAGES = {  # name: (number, text, buttons)
    # The account book in the bank (SITeller) and the order book at the smithy (SIForgeBook)
    "SICounterText": (0x820, """\
Gildergate Bank

You carry %.0f gold. Your account stands at %.0f.

What you leave here goes into the strongbox behind the barred gate, with everybody else's.

Mornings until payday: %.0f""", (
        "Deposit 100", "Deposit 500", "Deposit all", "Withdraw 100", "Withdraw 500", "Withdraw all",
        "Read the books", "Leave")),
    "SIReportText": (0x821, """\
The books of the Gildergate, day %.0f

Coin in the strongbox: %.0f
Lent out: %.0f
Owed to depositors: %.0f
The bank's own money: %.0f
Coin found missing: %.0f
Wages earned at Stillhammer: %.0f

Wages leave the box every fourth morning at eight. 500 always stay behind for everybody else. If the bank's own \
money falls below zero, that much of your account has to wait.""", (
        "Yesterday's page", "Back")),
    "SILedgerText": (0x822, """\
Yesterday in the strongbox

At midnight: %.0f
The mine's takings: %.0f
Wages for the crew: %.0f
Loans and profits: %.0f
Paid in at the counter: %.0f
Paid out at the counter: %.0f
Difference when counted: %.0f
At the next midnight: %.0f""", ()),
    "SIOrderBookText": (0x899, """\
The smith's order book

Ingots in the crate: %.0f. Missing: %.0f
We pay a stranger for one: %.0f
Swords the guard still waits for: %.0f
The captain gives for a late one: %.0f
Swords for sale: %.0f. From an account: %.0f each
Made on the last two days: %.0f, %.0f

A sword takes two ingots. We buy iron from strangers only in bad times.""", (
        "Sell 5 ingots", "Sell all", "Buy on account", "Deliver one", "Deliver all", "The mine", "Leave")),
    # That of the first release, for a save in the middle of a visit. SIForgeBook.psc says why
    "SIOrdersText": (0x823, """\
The smith's order book

Ingots in the crate: %.0f. Missing: %.0f
We pay a stranger for one: %.0f
Swords the guard still waits for: %.0f
Swords for sale: %.0f, at %.0f each
The guard ordered last evening: %.0f
Made on the last two days: %.0f, %.0f

A sword takes two ingots. We buy iron from strangers only in bad times.""", (
        "Sell 5 ingots", "Sell all", "Buy a sword", "Buy on account", "Deliver one", "Deliver all", "The mine",
        "Leave")),

    # The foreman's sheet, at the smithy, in the bank and at the mine (SINotice)
    "SIOpeningText": (0x824, """\
Stillhammer crew

Pay is at eight in the morning. Be there. Be sober.

Brokk""", ()),
    "SIWorkingText": (0x825, """\
Stillhammer Mine

The iron goes down to Warmaiden's every day at noon. If you want some, ask there.

The crew is full. Don't ask.

Brokk""", ()),
    "SIAfterText": (0x826, """\
Stillhammer crew

We dig again. Whoever has sold his pick, see me.

Brokk""", ()),
    "SIVaultShortText": (0x827, """\
Stillhammer crew

No digging today. Don't ask me when.

Brokk""", ()),

    # Solveig. From here on SITalk picks the page
    "SIClerkOfferText": (0x864, """\
Solveig, clerk of the Gildergate

The miners need %.0f septims before eight on payday. Since Sigga hurt her foot, Brokk climbs up for them himself. He \
hates our stairs.

""" + WHERE + """ The coin stays on your account until he signs. Then thirty are yours.

Mornings until payday: %.0f""", ()),
    "SIClerkRoadText": (0x866, """\
Solveig, clerk of the Gildergate

You are carrying %.0f septims that belong to the miners.

""" + WHERE + """ He wants them in his hand before eight on payday.

Mornings until payday: %.0f""", ()),
    "SIClerkDoneText": (0x867, """\
Solveig, clerk of the Gildergate

Brokk has the next wages. The box is half empty now. On the evening before a payday it is full, and I sleep badly.

Your account stands at %.0f. Take it, or leave it here. That is how most people start.""", ()),
    "SIClerkOwedText": (0x868, """\
Solveig, clerk of the Gildergate

You owe this house %.0f septims. Nobody signed for them.

I don't ask where they are. I only write down whose they are. Put them back, and I have other work for you.""", ()),
    "SIClerkLowText": (0x865, """\
Solveig, clerk of the Gildergate

The strongbox holds %.0f, and the last 500 stay there for everybody else. The miners need %.0f. I can't send what I \
don't have.

The mine's takings arrive at seven every evening. Or somebody brings coin. You, for example.""", ()),
    "SIClerkAloneText": (0x894, """\
Solveig

Nobody signs for the wages any more. The crew comes up by itself at eight on payday, and I count it into their hands.

So there is nothing to carry. I wish there were.""", ()),
    "SIClerkKeepText": (0x869, """\
Solveig

You owe this house %.0f septims until Brokk has signed. What you do on the way is between you and the road.

Every coin has an owner. So have these.""", ()),
    "SIClerkGoneText": (0x870, """\
Solveig

%.0f septims are missing from the box. Nobody signed for them, so the column for names is empty.

Every coin has an owner. I just don't know this one yet.""", ()),
    "SIClerkSeenText": (0x89A, """\
Solveig

%.0f septims are missing from the box. Somebody saw in whose hands they left, and the guard has the name.

Every coin has an owner. These want to go home.""", ()),
    "SIClerkReturnedText": (0x89D, """\
Solveig

The miners' wages left my counter in time. They came back late, and what they did in between is not in my books.

The miners could not wait that long.""", ()),
    "SIClerkTakingsText": (0x895, """\
Solveig

The mine's takings come up from the smithy at seven. For some days there has been less in the bag, and on some \
evenings nothing.

I only write down what arrives. Ask Brokk about the rest.""", ()),
    "SIClerkLittleText": (0x86A, """\
Solveig

The old families have taken %.0f septims home. Each had just learned who else keeps coin in that box.

It was theirs, so I counted it out. The miners don't care whether coin is stolen or only fetched. It isn't there.""",
                          ()),
    "SIClerkHouseText": (0x86B, """\
The three septims on the sign

Torhild Even-Hand came home from the Great War with the pay of a hundred men, and without the men.

She went from farm to farm until every widow had her share. Three septims were left. Nobody could say whose.

So she nailed them to her sign, and people asked her to keep their coin too. Every coin has an owner.""", ()),
    "SIClerkOwnerText": (0x1605, """\
Severio Pelagia's house

He sold it to us. The farm below the city is his too, and he was tired of walking down to his own fields every \
morning.

So he moved out to Pelagia Farm, where Nimriel lives. What was left in his cupboard went with him. It is in a small \
chest out there, by the beds.""", ()),

    # Brokk
    "SIForemanWaitsText": (0x86C, """\
Brokk Ember-Lung, foreman of Stillhammer

Six hundred before eight on payday, in my hand. So far I hold %.0f.

At Embershard they paid us in promises. You can't eat a promise, and it won't hold up a roof.

Mornings until payday: %.0f""", ()),
    "SIForemanFullText": (0x86E, """\
Brokk Ember-Lung, foreman of Stillhammer

All there. I counted it twice. The crew gets it at eight on payday, every one of them, in front of me.

Mornings until payday: %.0f""", ()),
    "SIForemanPartText": (0x86F, """\
Brokk

That makes %.0f. We still need %.0f.

Nobody lives on part of a wage. Is the rest still at the bank, or in your boots?""", ()),
    "SIForemanEnoughText": (0x89E, """\
Brokk

That makes %.0f. Before eight on payday it would have been enough. We have dug since then, and now we need %.0f more.

Nobody lives on part of a wage.""", ()),
    "SIForemanLateText": (0x87D, """\
Brokk Ember-Lung, foreman of Stillhammer

Days without pay: %.0f. We still dig, as long as there is bread in the camp. That won't be long.

I climb up to the bank every morning and stand at that counter. You can't argue with the bottom of a box.""", ()),
    "SIForemanStrikeText": (0x86D, """\
Brokk Ember-Lung, foreman of Stillhammer

Days without pay: %.0f. We are owed %.0f, and I hold %.0f.

The clerk showed me the box. You can't argue with the bottom of a box.

Bring me the coin and we start in the morning.""", ()),
    "SIForemanLostText": (0x871, """\
Brokk Ember-Lung, foreman of Stillhammer

Days without pay: %.0f. We are owed %.0f, and I hold %.0f.

The clerk says our wages left her counter. They never got here. She won't tell me who carried them.

Bring me the coin, and the crew gets it the next morning.""", ()),
    "SIForemanPickedText": (0x888, """\
Brokk

Somebody has been through every pocket in the camp. They were paid, and they have nothing.

I can't pay them twice. Bring bread, or wait for the next payday.""", ()),
    "SIForemanBoxText": (0x872, """\
Brokk

Somebody has been in our cash box at the smithy. It is %.0f septims short. I counted it again with the smith.

If you see coin with iron dust on it, tell me who spent it.""", ()),
    "SIForemanPitText": (0x896, """\
Brokk

Ingots gone from the crate at the pit: %.0f. We dig them out once. We don't dig them out twice for somebody with a \
big bag.

If you see iron without a stamp on it, tell me who sells it.""", ()),
    "SIForemanBackText": (0x889, """\
Brokk

Days without pay: %.0f. By then I knew the bottom of that box better than my own bed.

Then one morning there was enough in it. Where it had been all that time, ask the clerk. I still do.""", ()),
    "SIForemanCaptainText": (0x89B, """\
Brokk

Days without pay: %.0f. By then I knew the bottom of that box better than my own bed.

Then one morning the captain of the guard laid %.0f on the counter. He needs swords more than coin. Where ours had \
been all that time, ask the clerk. I still do.""", ()),
    "SIForemanNameText": (0x87A, """\
Brokk

The crew before us left in one night. When we came, their hammers still leaned on the wall, all in a row.

So, Stillhammer. We don't talk about it down there.""", ()),

    # The three miners, who say the same about hunger. One hunts, one looks for work in the fields and one begs
    "SITrailMinerText": (0x878, """\
Days without pay: %.0f. So we set snares, look for roots and ask strangers. You can't boil iron.

Brokk does the talking for us. He waits for the same coin, only louder.""", ()),
    "SITrailArmsText": (0x89C, """\
Days without pay: %.0f. So we stand here, where everybody can see us. Tomorrow we look for something to eat.

Brokk does the talking for us. He waits for the same coin, only louder.""", ()),
    "SISoldText": (0x880, """\
I sold my pick to Belethor. Five septims. It was bread for a day.

Now somebody only has to bring the coin, and I only have to find something to dig with.""", ()),
    "SIRobbedText": (0x885, """\
Somebody went through our pockets. All of us, in one night. I didn't feel a thing.

Until the next payday we live on snares, roots and strangers. You can't boil iron.""", ()),
    "SILeftText": (0x88A, """\
Whiterun owes me for a week of digging. Here the stew is thin, but nobody promises me a better one tomorrow.

When Brokk holds coin again, he knows where I sit.""", ()),
    "SITrailMinerBackText": (0x879, """\
We dig again. I still owe the inn for the bread.

Ask Brokk what went wrong. He went up to the bank every morning.""", ()),
    "SIRobbedBackText": (0x897, """\
Somebody went through our pockets, all of us in one night. We had been paid, and we had nothing.

We dig again. I keep my coin in my boot now. It hurts, so I know it's there.""", ()),
    "SIAsgrimText": (0x881, """\
Asgrim

I sing down there. When the roof sings back, we leave.""", ()),
    "SIFlavianText": (0x882, """\
Flavian

Half of my next pay is mine. The other half is Hallbera's.

Never play dice with Hallbera.""", ()),
    "SIHallberaText": (0x883, """\
Hallbera

I was the last one out of Embershard. I count heads before I count coin.""", ()),
    "SIGiftText": (0x88B, """\
Hallbera

That's my name on it. He gave me five, and I can guess what he took from you.

I won't sell it a second time. I'd sooner beg.

You're the first in this town who has brought anything back.""", ()),

    # Ketil, Skarde and Sigga
    "SIPorterText": (0x87E, """\
Ketil Half-Load

Iron down at noon, coin up at seven, and half a load each way. That's how I kept my back.

I have a key to the bank, because the clerk shuts the door on the stroke of eight. She'd shut it on me.""", ()),
    "SIPorterEmptyText": (0x87F, """\
Ketil Half-Load

Nobody digs. I still come down at noon with whatever is left of the pile. Some days that is just my legs.

I only carry. Ask Brokk why nobody digs.""", ()),
    "SIPorterRobbedText": (0x893, """\
Ketil Half-Load

Ingots short: %.0f. Up there I counted them into my bag, and down here they were gone.

I didn't feel a thing. The smith says everybody says that.""", ()),
    "SIGuardText": (0x87B, """\
Skarde Cold-Supper

I stood here the last time that box was empty. Nobody shouted. It only got quiet.

And no, there is nothing wrong with my knees.""", ()),
    "SIGuardAgainText": (0x890, """\
Skarde Cold-Supper

It was the same the last time. First the inn went quiet, then the mine, then the forge.

And nobody came to ask me about it then.""", ()),
    "SIRunnerText": (0x87C, """\
Sigga Two-Stairs

They call me Two-Stairs because I take them two at a time. Then one day I took three.

I carried the wages down to Brokk every payday. Never lost a septim. Now I sit here and watch you people walk.""", ()),

    # The town. Whoever has heard them on a quiet day notices the change. Adrianne and Ulfberth share their pages
    "SIQuietSmithText": (0x88C, """\
Swords on the rack: %.0f. Five a day for the guard. That's how we like it.

The iron comes down from Stillhammer at noon. You could tell the hour by Ketil.""", ()),
    "SITrailSmithText": (0x873, """\
We have %.0f ingots, and a sword takes two. What we finish goes to the guard first.

The iron comes from Stillhammer. Or it doesn't. Ask Ketil, who brings it, or one of the crew, if you can find one who \
is digging.""", ()),
    "SITrailSmithBackText": (0x874, """\
The iron comes again, but we don't trust it yet, and the guard ordered first. Until we do, you pay what everybody pays \
who can't wait.

Where it was all that time? Ask the Stillhammer crew. They are back in the Mare.""", ()),
    "SITrailCrateText": (0x898, """\
Somebody has been in the crate outside. Ingots and swords gone: %.0f. I hear a loose horseshoe across the market. This \
I didn't hear.

We make up for it, but the guard gets its five a day first. That takes a while.""", ()),
    "SITrailRackText": (0x887, """\
Somebody buys swords faster than we make them. We finish six a day, and five of those are the guard's.

Iron we have. Time we don't. It gets cheaper when we have both.""", ()),
    "SIQuietCaptainText": (0x88E, """\
Five new swords every evening, paid on delivery. My people have nothing to complain about.

So they complain about their knees.""", ()),
    "SITrailCaptainText": (0x875, """\
Swords on order: %.0f. Until they come, my people share blades with the night watch. The coin is ready.

Ask at the smithy what they are waiting for. I did.""", ()),
    "SIQuietInnText": (0x88D, """\
The corner by the door belongs to Stillhammer. Four of them, every evening from six to eleven.

They are loud, and they pay in coin. I can live with loud.""", ()),
    "SITrailInnText": (0x876, """\
The corner by the door was Stillhammer's. They were loud, and they paid in coin. Now it is quiet, and quiet doesn't pay.

Nobody tells an innkeeper why. Ask one of them, if you meet one outside the walls.""", ()),
    "SIQuietShopText": (0x88F, """\
Nothing unusual. A stuffed skeever, some cheese, my good name.

Come back when somebody in this town needs coin.""", ()),
    "SITrailShopText": (0x877, """\
A miner brought me her pick. Hardly used, with her name burned into the handle. I gave her five.

I never ask why people sell. It spoils the price.""", ()),

    # Things to look at, at the door of the bank and at the mine (SISheet)
    "SIHoursText": (0x884, """\
Gildergate Bank

Open from eight in the morning to eight in the evening.

Knock if there is a fire. For anything else there is tomorrow.""", ()),
    "SIMovedText": (0x1603, """\
Gildergate Bank

We have moved. Take the stairs down to the market and turn right. Ours is the tall house above the street now, with \
two lanterns at the door.

Whatever lay in the strongbox has come along, and so has your account.""", ()),
    "SIShaftText": (0x891, """\
Barred from the inside.

Somebody has scratched into the wood: CREW ONLY. THE ROOF SINGS.""", ()),
}

NUMBERS = {  # Which properties and functions of SIBranch stand in place of each %.0f. purse is the player's gold
    "SICounterText": "purse PlayerAccount DaysToPayroll",
    "SIReportText": "DayNumber VaultCoin Loans Claims OwnMoney MissingCoin OwedWages",
    "SILedgerText": "Entry(0) Entry(1) Entry(2) Entry(3) Entry(4) Entry(5) Entry(6) Entry(7)",
    "SIOrderBookText":
        "IronStock MissingGoods Offer() Overdue Reward() SwordStock Retail() MadeBefore(2) MadeBefore(1)",
    "SIOrdersText": "IronStock MissingGoods Bid() Overdue SwordStock Retail() LastOrder MadeBefore(2) MadeBefore(1)",
    "SIClerkOfferText": "WagesLacking DaysToPayroll",
    "SIClerkRoadText": "WagesOnTheRoad DaysToPayroll",
    "SIClerkDoneText": "PlayerAccount",
    "SIClerkOwedText": "Owing",
    "SIClerkLowText": "VaultCoin WagesLacking",
    "SIClerkKeepText": "WagesLacking",
    "SIClerkGoneText": "MissingCoin",
    "SIClerkSeenText": "MissingCoin",
    "SIClerkLittleText": "TakenHome",
    "SIForemanWaitsText": "Pouched DaysToPayroll",
    "SIForemanFullText": "DaysToPayroll",
    "SIForemanPartText": "Pouched WagesLacking",
    "SIForemanEnoughText": "Pouched WagesLacking",
    "SIForemanLateText": "DaysLost",
    "SIForemanStrikeText": "DaysLost OwedWages Pouched",
    "SIForemanLostText": "DaysLost OwedWages Pouched",
    "SIForemanBoxText": "MissingTakings",
    "SIForemanPitText": "MissingPit",
    "SIForemanBackText": "DaysLost",
    "SIForemanCaptainText": "DaysLost CaptainHelped",
    "SITrailMinerText": "DaysLost",
    "SITrailArmsText": "DaysLost",
    "SIPorterRobbedText": "MissingLoad",
    "SIQuietSmithText": "SwordStock",
    "SITrailSmithText": "IronStock",
    "SITrailCrateText": "MissingGoods",
    "SITrailCaptainText": "Overdue"}

# The foreman's sheets tell what everybody can see. The rest is for whoever asks around
SHEETS = ("SIOpeningText", "SIWorkingText", "SIAfterText", "SIVaultShortText")
NEVER_ON_A_SHEET = ("bank", "gold", "wage", "strongbox", "stolen", "thief", "robbed")

# What fits. In the game's own font a page with one line more would grow out of its frame. A letter in the size that
# SHEET asks for should have sixteen lines on its first leaf. One of them stays free, because nobody has seen that yet
ROWS, WIDTH = 13, 45
LETTER_ROWS, LETTER_WIDTH = 15, 50
BUTTON_ROW, BUTTON, BUTTON_LETTER = 1150, 50, 8  # Buttons share a row of 1,280. Each is so much wider than its letters


def rows(body, width=WIDTH):
    """The lines of a text as the game breaks them, with four digits for every number."""
    return [row for part in body.replace("%.0f", "1234").split("\n") for row in textwrap.wrap(part, width) or [""]]


def faults():
    """What the game would cut off or show as nonsense without a complaint, and what no sheet may say."""
    for name, (_, body, buttons) in PAGES.items():
        if len(rows(body)) > ROWS:
            yield f"{name} has {len(rows(body))} lines, and the box has room for {ROWS}"
        if sum(BUTTON + BUTTON_LETTER * len(button) for button in buttons) > BUTTON_ROW:
            yield f"{name} has more buttons than fit side by side"
        if not body.count("%") == body.count("%.0f") == len(NUMBERS.get(name, "").split()) <= 9:
            yield f"{name} needs one %.0f for each of the figures that NUMBERS names, nine at most, and no other %"
        if name in SHEETS and ("%" in body or any(letter.isdigit() for letter in body)
                               or any(word in body.lower() for word in NEVER_ON_A_SHEET)):
            yield f"{name} says more than a tired foreman would pin up"
    lines = len(rows(LETTER[1], LETTER_WIDTH))
    if lines > LETTER_ROWS:
        yield f"the letter has {lines} lines, and its first leaf has room for {LETTER_ROWS}"


def check():
    """Refuse to build a mod with such texts."""
    if found := list(faults()):
        raise ValueError(". ".join(found))


if __name__ == "__main__":
    for name, (number, body, buttons) in PAGES.items():
        print(f"\n{number:X} {name}. {NUMBERS.get(name, 'No numbers')}")
        print("\n".join(f"   | {row}" for row in rows(body)))
        print("".join(f"   [{button}]" for button in buttons))
    print("\n".join(["", *faults(), f"{len(PAGES)} pages"]))
