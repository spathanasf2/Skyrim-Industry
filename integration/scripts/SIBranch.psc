Scriptname SIBranch extends Quest
{The Whiterun branch, the mine that banks there, its crew and the forge that it supplies.

branch.py is the reference for the daily rules, with the same names in the same order.
Change both together. The books are whole numbers. Coin and goods in the boxes, and coin,
food and pickaxes in the pockets of the crew, are also real things, so anyone can add or
remove them. The books always give way to what is there and never ask who moved it.}

ObjectReference Property VaultBox Auto
{The strongbox. Starts empty and never respawns.}
ObjectReference Property MineBox Auto
{The mine's cash box. Holds what the smith paid at noon until the mine banks it at 19:00.}
ObjectReference Property ForgeBox Auto
{Iron and finished swords at the forge. Starts empty and never respawns.}
ObjectReference Property Desk Auto
{Out of reach. Everything taken out of a box or a purse is counted here.}
MiscObject Property Gold Auto
MiscObject Property Iron Auto
Weapon Property Sword Auto
String Property Tag = "" Auto
{Names this branch in the test journal. Leave empty in play.}

; The rest came with the second release and is hidden, because it may be missing: without people and a pit this is a
; town of figures. The battery plays ten of those side by side.
ObjectReference Property PitBox Auto Hidden
{The crate at the mine. Holds what has been dug and not fetched yet.}
Actor[] Property People Auto Hidden
{Brokk, Asgrim, Flavian and Hallbera. Brokk's pocket holds the coin for the next wages. The other
three carry the crew's purse in equal parts.}
FormList Property Meals Auto Hidden
{What a miner can eat out of his own pocket.}
FormList Property Tools Auto Hidden
{Pickaxes. Nobody digs without one.}
Weapon Property Pickaxe Auto Hidden
{A new one from the smith.}
Weapon Property HerPickaxe Auto Hidden
{Hallbera's own. It bears her name.}
Actor Property Porter Auto Hidden
{Ketil. The iron of the day is in his pockets from ten to noon.}
Actor Property Innkeeper Auto Hidden
{Carries what the crew spent at the inn until the next evening.}
Actor Property Merchant Auto Hidden
{Buys and sells old pickaxes for his own coin. They lie in his pocket.}
ObjectReference Property Store Auto Hidden
{The merchant's chest, for when he has no coin on him.}

Int Property Payroll = 600 AutoReadOnly Hidden
Int Property Wage = 150 AutoReadOnly Hidden
{What a crew of four earns in a day.}
Int Property Bread = 75 AutoReadOnly Hidden
{What it eats in a day.}
Int Property Cushion = 500 AutoReadOnly Hidden
{The clerk pays wages only from what lies above this.}
Int Property Fee = 30 AutoReadOnly Hidden
{For whoever carries the wages.}
Int Property Family = 250 AutoReadOnly Hidden
{What one of the old families fetches at somebody's first visit.}
Int Property Reserve = 1200 AutoReadOnly Hidden
Int Property Pile = 30 AutoReadOnly Hidden
Int Property Buffer = 20 AutoReadOnly Hidden
Int Property Room = 40 AutoReadOnly Hidden
Int Property Rack = 10 AutoReadOnly Hidden
Int Property Keep = 2 AutoReadOnly Hidden
{Swords on the rack that no order of the captain takes away.}
Int Property Contract = 50 AutoReadOnly Hidden
Int Property MostOverdue = 20 AutoReadOnly Hidden
Int Property OldTool = 5 AutoReadOnly Hidden
Int Property NewTool = 20 AutoReadOnly Hidden
{A pickaxe at the general store, and a new one from the smith.}

; Opens on the night before a payday. An undisturbed town looks like this every four days.
; Coin
Int vault = 1370
Int town = 600
Int mine = 0
Int crew = 279
Int forge = 600
Int buyer = 7351
Int customer = 0
Int pouch = 0 ; What Brokk holds for the next wages
; Goods
Int mineIron = 20
Int pack = 0 ; On its way to the smith
Int forgeIron = 30
Int forgeSword = 10
Int buyerSword = 60
; What the branch is owed and owes
Int loan = 4800
Int mineClaim = 2170
Int customerClaim = 3000
Int playerClaim = 0
Int advance = 0
Int ahead = 0 ; Swords the captain has paid for and is still owed
; Orders and pay
Int backlog = 0
Int paidDay = 0
Int wagesSent = 0 ; Given to a carrier. Brokk has not signed for it yet
Int signedFor = 0 ; What Brokk has signed for since the last wages
Int owed = 600 ; Wages earned and not paid,
Int dueDay = 1 ; and the day on which they are due
; People at the pit, hungry days in a row, and hands that have taken a dead miner's place
Int hands = 4
Int hungry = 0
Int hired = 0
; Days without iron for the next one, and both prices in percent of a quiet day's
Int dry = 0
Int swordAt = 100
Int ironAt = 100
; Crossings of the town's boundary
Int oreIn = 0
Int swordsOut = 0
Int picksOut = 0
Int coinIn = 0
Int ironIn = 0
Int swordIn = 0

; Today's figures, and the last eight days' output for the order book
Int shiftCash
Int shiftClaim
Bool paid
Bool out = False ; They cannot buy bread and look for food
Int fed = 0 ; Meals eaten out of their own pockets
Int undug = 0 ; Mornings without digging since a sword last had its usual price
Bool felt = False ; Wages have come late since then,
Bool wentAstray = False ; and they had left the bank in time, but somebody kept them on the road
Int helped = 0 ; What the captain has laid on the counter for them since then
Int swordsBought = 0 ; Swords that visitors have taken from the rack since then
Int loaded = 0 ; What the porter took at ten,
Int loadGone = 0 ; and how much was missing at noon since a sword last had its usual price
Int inn = 0 ; What the innkeeper took from the crew last evening and still has,
Int food = 0 ; and what the food seller took
Int noticeKind = 0
Int noticeShort = 0
Int noticeDay = 0
; The last strike: its first day, the coin lacking on that day and the days lost so far. Then
; the captain's part of the latest payroll.
Int strikeFirst = 0
Int strikeShort = 0
Int strikeLost = 0
Int rescue = 0
Int delivered
Int ordered = 5
Int made
Int sold
Int[] madeOn

; Today's page of the vault's ledger, and yesterday's. Line 0 is the coin at midnight,
; then 1 takings, 2 wages, 3 loans and profits, 4 paid in, 5 paid out and 6 the difference
; found at a count.
Int[] page
Int[] lastPage

; What each box held when the books last looked
Int vaultLeft = 0
Int mineLeft = 0
Int ironLeft = 0
Int swordLeft = 0
Int pitLeft = 0
; What counts of the strongbox, the cash box, the crate and the pit found missing, less what came
; back. Below zero somebody has put more in than was ever taken. That is forgotten at midnight, so
; an old gift does not hide a later theft. A theft that has done no harm, or none any more, is
; forgotten too, so it does not explain a later shortage: see Morning() for pit and crate, and
; Shift() for the cash box. The bank never forgets.
Int missing = 0
Int takingsGone = 0
Int goodsGone = 0
Int pitGone = 0

; The same for pockets. Lists have one place for each of the crew, in the order of People
Bool livesHere = False ; Somebody has looked into them, so this town has people
Bool counted = False ; They have been counted and have to be filled again before the books close
Int[] pocketLeft ; Coin
Int[] picks ; Pickaxes
Int[] lunch ; Food, and all of it together
Int rations = 0
Int[] eaten ; Food that is still in the pocket and should not be
Bool[] dead
Bool gift = False ; Somebody has given Hallbera a pickaxe. She does not sell that one
Int packLeft = 0 ; Iron in the porter's pockets
Bool porterDead = False
Int carriesFrom = 0 ; The day from which somebody carries the iron down again
Int till = 0 ; The part of the town's coin that the innkeeper carries, and all that her pocket held
Int tillLeft = 0
Int missed = 0 ; What the town has lost out of her pocket and not got back
Int shelf = 0 ; Pickaxes that the merchant has,
Bool canPay = False ; and whether he can pay for one more
Int heardFrom = 0 ; From this day on the other family knows whose coin lies beside its own

; Which shape the books have. A save of the first release does not know this number and gets 0.
; The next release that changes the books raises Newest and adds a step to Migrate().
Int Property Newest = 2 AutoReadOnly Hidden
Int version = 0

Int epoch = 0 ; Hour of the midnight before day 1
Int hour = -1 ; Last hour already run, counted from the epoch
Bool opened = False
Bool busy = False
Int turn = 0
Int taken = 0 ; How often somebody has had the books to himself

; --- Time

; Can arrive twice, or not at all when the mod joins an existing save.
Event OnInit()
    Wake()
EndEvent

Event OnUpdateGameTime()
    Wake()
EndEvent

; Another try after customers kept the books busy.
Event OnUpdate()
    Wake()
EndEvent

; Whole hours since the calendar began. The margin of 36 seconds absorbs the rounding
; of a 32-bit clock, which would otherwise put a third of the exact hours too early.
Int Function HourNow()
    Float now = Utility.GetCurrentGameTime()
    Int day = now as Int
    Return day * 24 + (((now - day) * 24.0 + 0.01) as Int)
EndFunction

; Catch up, then sleep until the next scheduled action. One call follows a long wait,
; so every missed action runs here in order. If the books are in use, whoever has them works
; the hours off, and a second later this looks again. It never waits, or while days go by there
; would be one more to wait with every ring of the clock.
Function Wake()
    ; Registered first. Whatever happens below, the branch wakes again.
    RegisterForSingleUpdateGameTime(0.25)
    If Begin(0.0)
        Finish()
        Sleep()
    Else
        RegisterForSingleUpdate(1.0)
    EndIf
EndFunction

; The first hour after this one with something to do: 7, 8, 9, 10, 12, 18, 19 and 20. The new page of
; midnight can wait until then.
Int Function NextAfter(Int last)
    Int next = last + 1
    Int clock = next % 24
    While clock < 7 || clock == 11 || (clock > 12 && clock < 18) || clock > 20
        next += 1
        clock = next % 24
    EndWhile
    Return next
EndFunction

; Until the next scheduled hour after the last one that ran. Skyrim counts these timers in
; whole thousandths of a day, about a minute and a half. Without a margin above that this one
; could ring just before the hour. The clock can jump in the middle, for example while the
; player waits, and the timer would then ring as much too late. So look at it once more.
Function Sleep()
    Float asked = -1.0
    While Utility.GetCurrentGameTime() - asked > 0.01
        asked = Utility.GetCurrentGameTime()
        Int day = asked as Int
        RegisterForSingleUpdateGameTime((epoch + NextAfter(hour) - day * 24) - (asked - day) * 24.0 + 0.04)
    EndWhile
EndFunction

; A save made in the middle of a transfer resumes it. If nothing moves, the work was
; lost, for example to a script update, and the boxes are counted again.
Function Loaded()
    If Tag != ""
        Debug.OpenUserLog("SkyrimIndustry")
    EndIf
    If busy
        Int seen = turn
        Utility.Wait(5.0)
        If busy && turn == seen
            busy = False
        EndIf
    EndIf
    Wake()
EndFunction

; --- One change at a time

; Any call outside this script can let another one in. The flag is tested and set with
; no such call in between. The boxes are counted each time. Pockets wait until the clock has
; moved, because what happens at a counter does not ask for them.
Bool Function Begin(Float patience)
    If !Free(patience)
        Return False
    EndIf
    busy = True
    taken += 1
    turn += 1
    If !opened
        Open()
    EndIf
    Migrate(hour)
    If !People && PitBox
        FindPeople()
    EndIf
    Look()
    Int now = HourNow() - epoch
    If People && (hour < now || !livesHere)
        CountPockets()
    EndIf
    While hour < now
        hour += 1
        turn += 1
        RunHour(hour / 24 + 1, hour % 24)
    EndWhile
    Return True
EndFunction

; Whether nobody has the books, now or after some patience.
; Skyrim lets one caller into a script with each picture of the screen, and whoever has slept comes before
; whoever was locked out. Eight callers who look ten times a second fill all pictures. Then the one who has the
; books and comes back from counting a box stands before the door of this script until they give up. After days
; away that took minutes. So everybody looks again a little later each time, ten times in five seconds.
Bool Function Free(Float patience)
    Float pause = 0.1
    While busy && patience > 0.0
        Utility.WaitMenuMode(pause)
        patience -= pause
        pause += 0.1
    EndWhile
    Return !busy
EndFunction

; A save of the first release has taken over the list that is new in the plugin when Skyrim was asked. If another one
; does not, this helps. Only the real town has a pit, so only there somebody is missing then.
Function FindPeople()
    People = new Actor[4]
    People[0] = Game.GetFormFromFile(0x0C83, "SkyrimIndustry.esp") as Actor
    People[1] = Game.GetFormFromFile(0x0C84, "SkyrimIndustry.esp") as Actor
    People[2] = Game.GetFormFromFile(0x0C85, "SkyrimIndustry.esp") as Actor
    People[3] = Game.GetFormFromFile(0x0C86, "SkyrimIndustry.esp") as Actor
EndFunction

; The first payroll is due at 8 on the following morning.
Function Open()
    If Tag != ""
        Debug.OpenUserLog("SkyrimIndustry")
    EndIf
    madeOn = new Int[8]
    Int day = 0
    While day < 8
        madeOn[day] = 5 ; The days before the opening were ordinary ones
        day += 1
    EndWhile
    lastPage = new Int[7]
    page = new Int[7]
    lastPage[0] = vault
    page[0] = vault
    ; Whatever is in the boxes already counts toward the opening stock.
    vaultLeft = VaultBox.GetItemCount(Gold)
    mineLeft = MineBox.GetItemCount(Gold)
    ironLeft = ForgeBox.GetItemCount(Iron)
    swordLeft = ForgeBox.GetItemCount(Sword)
    If PitBox
        pitLeft = PitBox.GetItemCount(Iron)
    EndIf
    epoch = (HourNow() / 24 + 1) * 24
    version = Newest
    opened = True
EndFunction

; A town that has lived by the rules of the first release goes on in the middle of whatever happens
; there, as in adopt() of branch.py. Savings and the smith's larger purse come from the captain. In a
; quiet town pit, crate and rack hold what they would have held by now, counted as dug. Whoever has only
; bought swords there leaves at least eighteen ingots, and less than a day's load means trouble. Trouble
; stays trouble. ran is the last hour that ran. The save may have caught the old script at work, which goes
; on with its old lines and calls these, so everything that touches the books asks for this first.
Function Migrate(Int ran)
    If version >= Newest
        Return
    EndIf
    version = Newest
    Int day = ran / 24 + 1
    Int block = day - (day - 1) % 4
    If paidDay >= block
        dueDay = block + 4
        owed = (day - paidDay) * Wage
        If ran % 24 >= 8
            owed += Wage
        EndIf
    Else
        dueDay = block
        owed = Payroll
    EndIf
    paid = noticeKind == 0
    Int coins = Most(0, Least(279, buyer))
    buyer -= coins
    crew += coins
    coins = Most(0, Least(200, buyer))
    buyer -= coins
    forge += coins
    If noticeKind == 0 && backlog == 0 && forgeIron >= 14
        mineIron += 20
        forgeIron += 10
        forgeSword += 8
        oreIn += 46
    EndIf
    If ran % 24 == 10 || ran % 24 == 11 ; The porter is on his way already
        Leave(day)
    EndIf
EndFunction

; Make the boxes match the books. Whatever others move meanwhile shows at the next look.
Function Finish()
    Migrate(hour)
    If counted
        FillPockets()
    EndIf
    If PitBox
        pitLeft = Stock(PitBox, Iron, pitLeft, mineIron)
    EndIf
    vaultLeft = Stock(VaultBox, Gold, vaultLeft, vault)
    mineLeft = Stock(MineBox, Gold, mineLeft, mine)
    ironLeft = Stock(ForgeBox, Iron, ironLeft, forgeIron)
    swordLeft = Stock(ForgeBox, Sword, swordLeft, forgeSword)
    turn += 1
    busy = False
EndFunction

; Enter in the books whatever was added or removed since the last look.
Function Look()
    Int change = Moved(VaultBox, Gold, vaultLeft, "vault")
    vaultLeft += change
    Book(6, change)
    coinIn += change
    missing -= change
    change = Moved(MineBox, Gold, mineLeft, "mine")
    mineLeft += change
    mine += change
    coinIn += change
    takingsGone -= change
    change = Moved(ForgeBox, Iron, ironLeft, "forge_iron")
    ironLeft += change
    forgeIron += change
    ironIn += change
    goodsGone -= change
    change = Moved(ForgeBox, Sword, swordLeft, "forge_sword")
    swordLeft += change
    forgeSword += change
    swordIn += change
    goodsGone -= change
    If PitBox
        change = Moved(PitBox, Iron, pitLeft, "mine_iron")
        pitLeft += change
        mineIron += change
        ironIn += change
        pitGone -= change
    EndIf
EndFunction

; The same for pockets, and for who has died.
Function CountPockets()
    Bool known = livesHere
    If !known
        pocketLeft = new Int[4]
        lunch = new Int[4]
        eaten = new Int[4]
        picks = new Int[4]
        dead = new Bool[4]
        If Innkeeper
            tillLeft = Innkeeper.GetItemCount(Gold)
        EndIf
        livesHere = True
        Note("people", 1)
    EndIf
    Int before = rations
    rations = 0
    Int i = 0
    While i < 4
        CountMiner(i, known)
        i += 1
    EndWhile
    Note("meals", rations - before)
    If Porter && !porterDead
        CountPorter()
    EndIf
    If Innkeeper
        CountInnkeeper()
    EndIf
    If Merchant
        CountMerchant()
    EndIf
    counted = True
EndFunction

; What a dead miner carried goes to the others when the pockets are filled again. What Brokk held
; for the wages goes back to the strongbox. known is false at the first count, when Hallbera's own
; pickaxe is no gift.
Function CountMiner(Int i, Bool known)
    String who = i as String
    Int change = Moved(People[i], Gold, pocketLeft[i], "pocket" + who)
    pocketLeft[i] = pocketLeft[i] + change
    coinIn += change
    If i == 0
        pouch += change
    Else
        crew += change
        change = People[i].GetItemCount(Tools)
        Note("picks" + who, change - picks[i])
        If i == 3 && known && change > picks[3] && !gift
            gift = True
            Note("gift", 1)
        EndIf
        picks[i] = change
    EndIf
    If !dead[i] && People[i].IsDead()
        Note("dies", i + 1)
        dead[i] = True
        hands = Least(hands, Members())
        If i == 0
            Book(1, pouch)
            mineClaim += pouch
            pouch = 0
        EndIf
    EndIf
    lunch[i] = 0
    If !dead[i]
        lunch[i] = People[i].GetItemCount(Meals)
    EndIf
    rations += lunch[i]
EndFunction

; The load on a dead porter is out of the books. After three days Brokk has found another back,
; without a name, and from then on the load is only a figure.
Function CountPorter()
    Int change = Moved(Porter, Iron, packLeft, "pack")
    packLeft += change
    pack += change
    ironIn += change
    If Porter.IsDead()
        Note("porter_dies", 1)
        ironIn -= pack
        pack = 0
        loaded = 0
        packLeft = 0
        carriesFrom = hour / 24 + 1 + 3
        porterDead = True
    EndIf
EndFunction

; What lies on the innkeeper's body is out of the books too. Whatever is missing from her pocket was the town's coin
; first, but no more than she had of it. That is gone until the crew comes again. If the pocket were filled up tonight,
; a thief could empty it at every full hour.
; Skyrim rolls her own coin anew whenever she is shown again, and what a script has taken out comes back with it. So new
; coin in her pocket is hers, but for what the town has missed since an earlier roll.
Function CountInnkeeper()
    Int change = 0 - till
    If Innkeeper.IsDead()
        Innkeeper = None
    Else
        change = Innkeeper.GetItemCount(Gold) - tillLeft
        tillLeft += change
        change = Least(missed, Most(change, 0 - till))
        missed -= change
    EndIf
    Note("till", change)
    inn += Least(0, change)
    till += change
    town += change
    coinIn += change
EndFunction

Function CountMerchant()
    Int there = 0
    Bool rich = False
    If !Merchant.IsDead()
        there = Merchant.GetItemCount(Tools)
        rich = Merchant.GetItemCount(Gold) >= OldTool || (Store && Store.GetItemCount(Gold) >= OldTool)
    EndIf
    Note("shelf", there - shelf)
    shelf = there
    If rich != canPay
        canPay = rich
        Note("trader", (rich as Int) * 2 - 1)
    EndIf
EndFunction

; The crew's purse lies in equal parts in the pockets of those who are still in town. The first of
; them in the order of People gets the odd coin.
Function FillPockets()
    counted = False
    pocketLeft[0] = Stock(People[0], Gold, pocketLeft[0], pouch)
    Int sharers = 0
    Int i = 1
    While i < 4
        sharers += Present(i) as Int
        i += 1
    EndWhile
    Int rest = Most(0, crew)
    i = 1
    While i < 4
        Int share = 0
        If Present(i)
            share = (rest + sharers - 1) / sharers
            rest -= share
            sharers -= 1
        EndIf
        pocketLeft[i] = Stock(People[i], Gold, pocketLeft[i], share)
        i += 1
    EndWhile
    i = 0
    While i < 4
        If eaten[i] > 0
            Consume(People[i], eaten[i])
            eaten[i] = 0
        EndIf
        i += 1
    EndWhile
    If Porter && !porterDead
        packLeft = Stock(Porter, Iron, packLeft, pack)
    EndIf
    If Innkeeper ; She has coin of her own beside it, so only the difference moves
        If inn > till
            Innkeeper.AddItem(Gold, inn - till, True)
            tillLeft += inn - till
        ElseIf inn < till
            tillLeft -= Pull(Innkeeper, Gold, till - inn, True)
        EndIf
        till = inn
    EndIf
EndFunction

; RemoveItem with a list takes that many of EACH kind on it. That is right only for somebody who
; eats all he has. The others, at most one of the four, go through the kinds one by one.
Function Consume(ObjectReference who, Int count)
    If who.GetItemCount(Meals) <= count
        who.RemoveItem(Meals, count, True)
        Return
    EndIf
    Int i = 0
    While count > 0 && i < Meals.GetSize()
        Form kind = Meals.GetAt(i)
        Int some = Least(count, who.GetItemCount(kind))
        If some > 0
            who.RemoveItem(kind, some, True)
            count -= some
        EndIf
        turn += 1
        i += 1
    EndWhile
EndFunction

Int Function Moved(ObjectReference box, Form item, Int left, String what)
    turn += 1 ; Pockets can take seconds, here and in Stock(). Loaded() has to see that somebody is at work
    Int change = box.GetItemCount(item) - left
    Note(what, change)
    Return change
EndFunction

; Make a box hold what the books say. Returns what should be there now. A figure below
; zero means coin was carried off while it was being paid out. Later income covers it.
Int Function Stock(ObjectReference box, Form item, Int left, Int booked)
    turn += 1
    If booked < 0
        booked = 0
    EndIf
    If booked > left
        box.AddItem(item, booked - left, True)
        Return booked
    ElseIf booked < left
        Return left - Pull(box, item, left - booked, True)
    EndIf
    Return left
EndFunction

; Take up to this many out of a box or purse. Only what reaches the desk was there. It ends there, so
; this is for coin, ingots, swords that somebody hands over and copies from a shelf, but not for pickaxes.
Int Function Pull(ObjectReference box, Form item, Int wanted, Bool quiet)
    If wanted < 1
        Return 0
    EndIf
    box.RemoveItem(item, wanted, quiet, Desk)
    Int got = Desk.GetItemCount(item)
    If got > 0
        Desk.RemoveItem(item, got, True)
    EndIf
    Return got
EndFunction

; --- The daily schedule. Whole numbers only. Nothing here calls outside this script, except when a
; pickaxe is sold or bought. A long wait can contain both.

Function RunHour(Int day, Int clock)
    Migrate(hour - 1)
    If clock == 0
        lastPage = page
        page = new Int[7]
        page[0] = vault
        missing = Most(0, missing)
        takingsGone = Most(0, takingsGone)
        goodsGone = Most(0, goodsGone)
        pitGone = Most(0, pitGone)
    ElseIf clock == 7
        Morning()
    ElseIf clock == 8
        Shift(day)
    ElseIf clock == 9
        Lend()
    ElseIf clock == 10
        Leave(day)
    ElseIf clock == 12
        Deliver()
    ElseIf clock == 18
        Close(day)
    ElseIf clock == 19
        Bank()
    ElseIf clock == 20
        Spend()
        If Tag != ""
            Debug.TraceUser("SkyrimIndustry", Statement())
        EndIf
    EndIf
EndFunction

; The prices of the day follow the stock, before the shops open. Then the guard captain pays ahead for
; overdue swords if the smith cannot afford a day's iron.
Function Morning()
    Int full = Pile + Room - 20 ; Iron at the pit and at the smithy on a quiet morning
    Int gone = Most(0, full - Most(0, mineIron) - Most(0, forgeIron))
    Int blades = Most(0, Rack - Most(0, forgeSword))
    swordAt = Follow(swordAt, Least(600, 100 + 100 * blades / Rack + 150 * gone / full + 25 * backlog / 5 + 10 * dry))
    ironAt = Follow(ironAt, Least(600, 100 + 250 * gone / full + 10 * dry))
    If swordAt == 100 && !out ; Whatever was stolen from pit, crate and porter would have shown by now
        undug = 0
        felt = False
        helped = 0
        swordsBought = 0
        If noticeKind == 0
            wentAstray = False
        EndIf
        goodsGone = 0
        pitGone = 0
        loadGone = 0
    EndIf
    If Most(0, forgeIron) + forge / 20 < 10
        Int more = Most(0, Least(5, Least(backlog - ahead, buyer / Contract)))
        ahead += more
        buyer -= more * Contract
        forge += more * Contract
    EndIf
EndFunction

; One day's step of a price toward what the stock calls for. Up by a quarter, down by a twentieth.
Int Function Follow(Int price, Int wanted)
    If wanted > price
        Return price + Least(wanted - price, price / 4)
    EndIf
    Return price - Least(price - wanted, price / 20)
EndFunction

; Wages for the days worked are due four days after the last ones, or on every morning after that.
; Brokk's pocket pays first, then the clerk, who keeps the cushion in the strongbox. The captain adds
; what is lacking once swords are dear enough: a percent for every two coins, and after two weeks twenty
; percent less on each further day. It is all or nothing. Wages that a carrier has are not paid twice,
; but only for one morning. Then they count as lost.
; A crew that cannot buy bread looks for food, and people leave. Everybody else digs. A meal is as good
; as a day's pay.
Function Shift(Int day)
    shiftCash = vault
    shiftClaim = mineClaim
    delivered = 0
    rescue = 0
    Int lateDays = 0 ; Mornings in a row on which the wages could not be paid, before this one
    If day == strikeFirst + strikeLost
        lateDays = strikeLost
    EndIf
    Bool waiting = day >= dueDay && wagesSent > 0
    If day >= dueDay && !waiting
        owed = Most(owed, Part(Wage, hands)) ; Nobody goes home from a payday with less than a day's wage
    EndIf
    Int own = Least(owed, Most(0, pouch))
    If day >= dueDay && !waiting
        Int gap = Most(0, owed - own - Most(0, vault - Cushion))
        Int alarm = 100 + Least(900, gap) / 2 - 20 * Most(0, lateDays - 14)
        If gap == 0 || (gap <= buyer && swordAt >= alarm)
            Int drawn = owed - own - gap
            Int lent = Most(0, drawn - mineClaim)
            pouch -= own
            Book(2, -drawn)
            mineClaim += lent - drawn
            loan += lent
            buyer -= gap
            advance += gap
            crew += owed
            owed = 0
            signedFor = 0
            dueDay = day + 4
            paidDay = day
            rescue = gap
            helped += gap
            If gap == 0 && swordAt == 100
                takingsGone = 0 ; The strongbox had enough without it
            EndIf
            hired = Least(4 - Living(), hired + 1) ; Somebody new takes a dead miner's place
        EndIf
    EndIf
    paid = day < dueDay
    noticeKind = 0
    noticeShort = 0
    noticeDay = day
    If !paid
        If waiting
            noticeKind = 3
            noticeShort = owed - own
            wagesSent = 0
            wentAstray = True
        Else
            noticeKind = 2
            noticeShort = owed - own + Cushion - vault
        EndIf
        If lateDays == 0
            strikeFirst = day
            strikeShort = noticeShort
            strikeLost = 0
        EndIf
        strikeLost += 1
        felt = True
    EndIf
    fed = 0
    If !paid || crew < Part(Bread, hands)
        fed = Least(hands, Most(0, rations))
    EndIf
    out = hands > 0 && (crew < Part(Bread, hands - fed) || (!paid && owed >= 1800))
    If out
        fed = 0
        hungry += 1
        undug += 1
        If hungry > 3 && hungry % 3 == 1 && hands > 1
            hands -= 1
        EndIf
        Return
    EndIf
    Eat(fed)
    If paid
        hungry = 0
        hands = Least(Members(), hands + 1)
    EndIf
    Int workers = hands
    Int i = 1
    While i < 4
        If Present(i) && picks[i] < 1
            workers -= 1
        EndIf
        i += 1
    EndWhile
    Int dug = Most(0, Least(Part(14, workers), Pile - mineIron))
    mineIron += dug
    oreIn += dug
    owed += Part(Wage, Most(0, workers - fed))
    If paid
        Equip()
    EndIf
EndFunction

; The share of so many hands in what the whole crew digs, earns or eats in a day.
Int Function Part(Int whole, Int many)
    Return whole * many / 4
EndFunction

; The first who has something shares it. It leaves the pockets before the books close.
Function Eat(Int count)
    rations -= count
    Int i = 0
    While livesHere && i < 4
        Int some = Least(count, lunch[i])
        lunch[i] = lunch[i] - some
        eaten[i] = eaten[i] + some
        count -= some
        i += 1
    EndWhile
EndFunction

; Whoever is paid and has no pickaxe buys one and digs from tomorrow on: an old one at the general
; store, or a new one from the smith, who makes it out of an ingot from the pit or his own. An old one
; goes from hand to hand and is never made anew, because the player may have improved it.
Function Equip()
    Int i = 1
    While i < 4
        If Present(i) && picks[i] < 1
            If shelf > 0 && crew >= OldTool
                shelf -= 1
                If Merchant.GetItemCount(HerPickaxe) > 0
                    Merchant.RemoveItem(HerPickaxe, 1, True, People[i])
                Else
                    Merchant.RemoveItem(Pickaxe, 1, True, People[i])
                EndIf
                Merchant.AddItem(Gold, OldTool, True) ; It leaves the crew's pockets when they are filled again
                crew -= OldTool
                coinIn -= OldTool
                picks[i] = 1
            ElseIf crew >= NewTool && (mineIron > 0 || forgeIron > 0)
                crew -= NewTool
                forge += NewTool
                picksOut += 1
                If mineIron > 0
                    mineIron -= 1
                Else
                    forgeIron -= 1
                EndIf
                People[i].AddItem(Pickaxe, 1, True)
                picks[i] = 1
            EndIf
        EndIf
        i += 1
    EndWhile
EndFunction

; From her second hungry day on Hallbera sells her pickaxe to the general store, which pays with coin of
; its own. She never sells one that somebody has given her.
Function SellPickaxe()
    If !out || hungry < 2 || !Present(3) || picks[3] < 1 || !canPay || gift
        Return
    EndIf
    ObjectReference payer = Merchant
    If Merchant.GetItemCount(Gold) < OldTool
        payer = Store
    EndIf
    Int got = Pull(payer, Gold, OldTool, True)
    crew += got
    coinIn += got
    Note("pocket3", got - OldTool) ; Somebody can have robbed him since he was counted
    If People[3].GetItemCount(HerPickaxe) > 0
        People[3].RemoveItem(HerPickaxe, 1, True, Merchant)
    Else
        People[3].RemoveItem(Pickaxe, 1, True, Merchant)
    EndIf
    picks[3] = picks[3] - 1
    shelf += 1
EndFunction

; --- Who is there

Int Function Living()
    If !livesHere
        Return 4
    EndIf
    Int count = 0
    Int i = 0
    While i < 4
        count += (!dead[i]) as Int
        i += 1
    EndWhile
    Return count
EndFunction

; People that the mine has, here or away.
Int Function Members()
    Return Living() + hired
EndFunction

; Whether one of the four is still in town. Brokk never leaves. Hallbera holds out longest, then Asgrim,
; then Flavian. New hands without a name go first.
Bool Function Present(Int who)
    If !livesHere || dead[who]
        Return False
    EndIf
    Int stay = (!dead[0]) as Int
    If who == 0
        Return True
    ElseIf who == 1
        stay += (!dead[3]) as Int
    ElseIf who == 2
        stay += (!dead[1]) as Int + (!dead[3]) as Int
    EndIf
    Return hands > stay
EndFunction

; What each of them does by day: 0 works, 1 waits, 2 looks for food, 3 has left town, 4 begs and keeps
; the gift.
Int Function DayOf(Int who)
    If who == 0 ; He asks at the bank as long as wages are due that he does not hold
        Return (DayNumber >= dueDay && pouch < owed) as Int ; DayNumber is 0 before the first midnight
    ElseIf !Present(who)
        Return 3
    ElseIf !out
        Return (picks[who] < 1) as Int
    ElseIf hungry == 1
        Return 1
    ElseIf who == 3 && gift && picks[3] > 0
        Return 4
    EndIf
    Return 2
EndFunction

; Whether he goes to the inn tonight.
Bool Function HasSupper(Int who)
    Return Present(who) && noticeKind == 0 && !out && crew >= 20
EndFunction

; The mine draws its profit from the coin above the reserve. It repays the captain first. While
; the branch owes more than it owns, the mine leaves the rest to it. The branch lends that coin
; on to the town, so it recovers and nothing lies idle. Only a captain who cannot pay for a
; day's swords gets a loan himself.
Function Lend()
    If noticeKind != 0
        Return ; No profit while wages are late
    EndIf
    Int profit = Most(0, Least(vault - Reserve, mineClaim - 2000))
    Int repaid = Least(profit, advance)
    Int left = Least(profit - repaid, Most(0, 0 - OwnMoney))
    mineClaim -= profit
    Book(3, -profit)
    loan += left
    buyer += repaid
    advance -= repaid
    town += profit - repaid
    Int lent = Most(0, Least(vault - Reserve, 5 * Contract - buyer))
    Book(3, -lent)
    buyer += lent
    loan += lent
EndFunction

; Hallbera is at the general store. The porter takes as much iron as the smith has room for.
Function Leave(Int day)
    SellPickaxe()
    If day >= carriesFrom
        Int more = Most(0, Least(Least(14 - pack, mineIron), Room - Most(0, forgeIron) - pack))
        mineIron -= more
        pack += more
    EndIf
    loaded = pack
EndFunction

; The smith pays for what the porter still has. He takes the rest home.
Function Deliver()
    Int price = 17
    If forgeIron < Buffer
        price = 20
    EndIf
    Int count = Most(0, Least(pack, Least(forge / price, Room - forgeIron)))
    loadGone += Most(0, loaded - pack)
    loaded = 0
    mineIron += pack - count
    pack = 0
    forgeIron += count
    forge -= count * price
    mine += count * price
    delivered = count
EndFunction

; Orders come first, and the rack serves them before a sword is late. Spare capacity refills it.
Function Close(Int day)
    Int funded = buyer / Contract + ahead
    ordered = Least(5, Most(0, funded - backlog))
    Int due = backlog + ordered
    Int wanted = Least(due, funded)
    Int spare = Most(0, forgeSword - Keep)
    made = Least(6, Least(Most(0, wanted + Rack - forgeSword), Most(0, forgeIron) / 2))
    sold = Least(wanted, made + spare)
    forgeIron -= 2 * made
    forgeSword += made - sold
    buyerSword += sold
    Int charged = Most(0, sold - ahead)
    ahead -= sold - charged
    buyer -= charged * Contract
    forge += charged * Contract
    backlog = due - sold
    ; The captain gives up on orders beyond four days' worth.
    Int lapsed = Most(0, backlog - MostOverdue)
    backlog -= lapsed
    ahead = Most(0, ahead - lapsed)
    If forgeIron < 10
        dry = Least(20, dry + 1)
    Else
        dry = Most(0, dry - 1)
    EndIf
    madeOn[day % 8] = made
EndFunction

; Takings that were carried off on the way are covered by later ones first. On the evening before a
; payday, when the strongbox is full, the other old family fetches its coin. It heard of the first a week
; ago.
Function Bank()
    Int today = hour / 24 + 1
    Int takings = Most(0, mine)
    Book(1, takings)
    mineClaim += takings
    mine -= takings
    If noticeKind != 0
        heardFrom = 0 ; A town with bad days of its own is spared this
    ElseIf heardFrom > 0 && today >= heardFrom && today + 1 == dueDay && swordAt == 100
        heardFrom = 0
        Fetch(870)
    EndIf
EndFunction

; Wages, profit and upkeep pass through town and return as the captain's levy. A paid crew spends a
; quarter of its purse, two thirds of that at the inn. One that waits for its pay, or has nothing, buys
; only bread. The Jarl's steward sends the captain a little while strangers have carried off more coin
; than they brought.
Function Spend()
    Int spent = 0
    If noticeKind == 0 && !out
        spent = Most(0, crew) / 4
        food = spent / 3
    Else
        spent = Least(Most(0, crew), Part(Bread, Most(0, hands - fed))) ; Somebody may have died since eight
        food = spent
    EndIf
    inn = spent - food
    crew -= spent
    town += spent
    Int grant = Least(25, Most(0, 0 - coinIn))
    buyer += grant
    coinIn += grant
    Int upkeep = Least(100, buyer)
    buyer -= upkeep
    town += upkeep
    Int profit = Most(0, forge - 600)
    forge -= profit
    town += profit
    Int levy = Most(0, town - 600)
    town -= levy
    buyer += levy
    Int worn = Most(0, buyerSword - 60)
    buyerSword -= worn
    swordsOut += worn
EndFunction

; Every change to the coin in the vault goes through here, so each page adds up.
Function Book(Int line, Int amount)
    vault += amount
    page[line] = page[line] + amount
EndFunction

Int Function Least(Int a, Int b)
    If a < b
        Return a
    EndIf
    Return b
EndFunction

Int Function Most(Int a, Int b)
    If a > b
        Return a
    EndIf
    Return b
EndFunction

; What the smith pays a stranger for one ingot. More than half a sword's price would be a loss.
Int Function Offer()
    Return Least(Contract / 2, 17 * ironAt / 100)
EndFunction

; The first release had this name. Its order book can still be waiting in a save.
Int Function Bid()
    Return Offer()
EndFunction

; What the captain pays a stranger for a late sword. The smith gets what his contract says.
Int Function Reward()
    Return Contract * Least(300, swordAt) / 100
EndFunction

Int Function Retail()
    Return 60 * swordAt / 100
EndFunction

; --- Business with the player. Each returns what really changed hands, or -1 if the
; books were in use for too long. Counts above what is possible are cut down.

; After days away dozens can wait here. If somebody else has taken the books since this one came, and has given them
; back, they are as fresh as this one wants them.
Bool Function Refresh()
    If !IsRunning()
        Start()
    EndIf
    Int before = taken
    If !Free(5.0)
        Return False
    ElseIf taken > before
        Return True
    EndIf
    Begin(0.0) ; They are free, and nobody could come in between
    Finish()
    Return True
EndFunction

Int Function Deposit(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int got = Pull(who, Gold, Least(amount, who.GetItemCount(Gold)), False)
    Book(4, got)
    coinIn += got
    playerClaim += got
    wagesSent = Most(0, wagesSent - got) ; Wages brought back are no longer on the road
    Note("deposit", got)
    Finish()
    Return got
EndFunction

; Hands what Brokk still lacks for the next wages to somebody who carries it. It stays on his account
; until Brokk signs. Nobody who owes the bank gets any, and nobody gets the same wages twice.
Int Function Entrust(Actor who)
    If !Begin(5.0)
        Return -1
    EndIf
    Int due = WagesLacking
    If playerClaim < 0 || wagesSent > 0 || vault < due || (livesHere && dead[0])
        due = 0
    EndIf
    Book(5, -due)
    coinIn -= due
    playerClaim -= due
    wagesSent += due
    Note("entrust", due)
    Finish()
    Pay(who, due)
    Return due
EndFunction

; Brokk takes coin for the wages, whoever's it is, and signs. The mine's account pays it to the giver's.
; He signs for no more than one payroll until it has been paid, so whoever steals it back can bring it
; again, but for nothing, not even the fee. That goes to whoever brings the last of what the clerk has sent.
Int Function HandOver(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    If People && !counted
        CountPockets()
    EndIf
    Int got = 0
    If !livesHere || !dead[0]
        got = Pull(who, Gold, Least(Least(amount, who.GetItemCount(Gold)), WagesLacking), False)
    EndIf
    Int signed = Least(got, Most(0, Most(Payroll, owed) - signedFor))
    signedFor += signed
    If signed > 0 && wagesSent > 0 && got >= wagesSent
        signed += Fee
    EndIf
    Int lent = Most(0, signed - mineClaim)
    pouch += got
    coinIn += got
    playerClaim += signed
    mineClaim += lent - signed
    loan += lent
    wagesSent = Most(0, wagesSent - got)
    Note("hand_over", got)
    Finish()
    Return got
EndFunction

; At a visitor's first call one of the old families has just fetched coin, never so much that the next
; wages are missing.
Int Function FirstVisit()
    If customer > 0
        Return 0
    EndIf
    If !Begin(5.0) ; Now the figures are those of this moment, also after a long wait
        Return -1
    EndIf
    Int due = 0
    If customer == 0 && noticeKind == 0 ; While the crew waits for its wages, every coin that comes is for them
        due = Fetch(Least(Family, vault - WagesLacking))
    EndIf
    If due > 0
        heardFrom = hour / 24 + 1 + 8
    EndIf
    Note("first_visit", due)
    Finish()
    Return due
EndFunction

Int Function Withdraw(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int due = Most(0, Least(amount, Payable()))
    Book(5, -due)
    coinIn -= due
    playerClaim -= due
    Note("withdraw", due)
    Finish()
    Pay(who, due)
    Return due
EndFunction

; What the clerk can hand out of the player's account. The player is last in line: if the
; branch owes more than it owns, that much stays unpaid.
Int Function Payable()
    Return Most(0, Least(playerClaim + Least(0, OwnMoney), vault))
EndFunction

; Sells at one bid, quoted before the sale. The smith turns to visitors only while he is short and wages
; are late or nobody digs. In good times the mine brings enough, so a trade never starves it and nobody
; sells him his own iron.
Int Function SellIron(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int price = Offer()
    Int space = 0
    If forgeIron < Buffer && (noticeKind != 0 || out)
        space = Room - forgeIron
    EndIf
    Int count = Least(Least(amount, who.GetItemCount(Iron)), Least(space, forge / price))
    Int got = Pull(who, Iron, count, False)
    forgeIron += got
    ironIn += got
    forge -= got * price
    coinIn -= got * price
    Note("sell_iron", got)
    Finish()
    Pay(who, got * price)
    Return got
EndFunction

; Fills overdue orders for the guard captain at his price of the day. What the player has in his hands stays his.
Int Function DeliverSwords(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int price = Reward()
    Int spare = SpareSwords(who)
    Int count = Least(Least(amount, spare), Least(backlog, buyer / price))
    If count > 0 && spare < who.GetItemCount(Sword) ; RemoveItem would take those in his hands first, improved or not
        who.UnequipItem(Sword, False, True) ; Out of both hands
    EndIf
    Int got = Pull(who, Sword, count, False)
    backlog -= got
    ahead = Least(ahead, backlog) ; The smith owes no sword that is no longer wanted
    buyerSword += got
    swordIn += got
    buyer -= got * price
    coinIn -= got * price
    Note("deliver_swords", got)
    Finish()
    Pay(who, got * price)
    Return got
EndFunction

; Iron swords that somebody carries beside those in his hands. IsEquipped would tell only of the right one.
Int Function SpareSwords(Actor who)
    Int held = (who.GetEquippedWeapon() == Sword) as Int + (who.GetEquippedWeapon(True) == Sword) as Int
    Return who.GetItemCount(Sword) - held
EndFunction

; Returns the price paid, or 0 if the rack is empty or the purse is too light.
Int Function BuySword(Actor who)
    If !Begin(5.0)
        Return -1
    EndIf
    Int price = Retail()
    If forgeSword < 1 || who.GetItemCount(Gold) < price
        Finish()
        Return 0
    EndIf
    Int got = Pull(who, Gold, price, False)
    If got < price
        Finish()
        Pay(who, got)
        Return 0
    EndIf
    forgeSword -= 1
    swordsBought += 1
    swordIn -= 1
    forge += price
    coinIn += price
    Note("buy_sword", price)
    Finish()
    who.AddItem(Sword, 1, False)
    Return price
EndFunction

; The same, but the branch pays the smith out of the strongbox and charges the account.
Int Function BuyOnAccount(Actor who)
    If !Begin(5.0)
        Return -1
    EndIf
    Int price = Retail()
    If forgeSword < 1 || Payable() < price
        Finish()
        Return 0
    EndIf
    Book(5, -price)
    playerClaim -= price
    forgeSword -= 1
    swordsBought += 1
    swordIn -= 1
    forge += price
    Note("buy_on_account", price)
    Finish()
    who.AddItem(Sword, 1, False)
    Return price
EndFunction

; Swords of the rack that a visitor took from the smith's ordinary barter window. The coin that he paid
; comes out of this chest. Returns how much of it was there.
Int Function SoldOver(ObjectReference chest, Int count, Int coin)
    If !Begin(30.0)
        Return -1
    EndIf
    Int got = Pull(chest, Gold, coin, True)
    forgeSword -= count
    swordsBought += count
    swordIn -= count
    forge += got
    coinIn += got
    Note("window_swords", count)
    Note("window_coin", got)
    Finish()
    Return got
EndFunction

; A private depositor collects cash and keeps it at home.
Int Function CustomerWithdraws(Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int due = Fetch(amount)
    Note("customer_withdraws", due)
    Finish()
    Return due
EndFunction

Int Function Fetch(Int amount)
    Int due = Most(0, Least(amount, Least(customerClaim, vault)))
    Book(5, -due)
    customer += due
    customerClaim -= due
    Return due
EndFunction

Function Pay(Actor who, Int amount)
    If amount > 0
        who.AddItem(Gold, amount, False)
    EndIf
EndFunction

; --- What a visitor can read. Call Refresh first.

; 0 on the day the branch opens.
Int Property DayNumber Hidden
    Int Function Get()
        Return (hour + 24) / 24
    EndFunction
EndProperty

; Mornings until the clerk next hands over a payroll. 0 means at 8 today.
Int Property DaysToPayroll Hidden
    Int Function Get()
        If HourNow() < epoch
            Return 1
        EndIf
        Int today = hour / 24 + 1
        If dueDay > today
            Return dueDay - today
        EndIf
        Return (hour % 24 >= 8) as Int
    EndFunction
EndProperty

Int Property VaultCoin Hidden
    Int Function Get()
        Return Most(0, vault)
    EndFunction
EndProperty

Int Property MineCoin Hidden
    Int Function Get()
        Return Most(0, mine)
    EndFunction
EndProperty

Int Property Loans Hidden
    Int Function Get()
        Return loan + Most(0, 0 - playerClaim)
    EndFunction
EndProperty

Int Property Claims Hidden
    Int Function Get()
        Return mineClaim + customerClaim + Most(0, playerClaim)
    EndFunction
EndProperty

; What the player owes the bank, for example wages that nobody has signed for.
Int Property Owing Hidden
    Int Function Get()
        Return Most(0, 0 - playerClaim)
    EndFunction
EndProperty

; Coin that private depositors have taken home.
Int Property TakenHome Hidden
    Int Function Get()
        Return customer
    EndFunction
EndProperty

; What Brokk holds for the next wages, what he still lacks, and what is on its way to him.
Int Property Pouched Hidden
    Int Function Get()
        Return Most(0, pouch)
    EndFunction
EndProperty

Int Property WagesLacking Hidden
    Int Function Get()
        Return Most(0, Most(Payroll, owed) - Most(0, pouch))
    EndFunction
EndProperty

Int Property WagesOnTheRoad Hidden
    Int Function Get()
        Return wagesSent
    EndFunction
EndProperty

; Wages that the crew has earned and not got.
Int Property OwedWages Hidden
    Int Function Get()
        Return owed
    EndFunction
EndProperty

; Percent of a quiet day's price.
Int Property SwordPrice Hidden
    Int Function Get()
        Return swordAt
    EndFunction
EndProperty

Int Property IronPrice Hidden
    Int Function Get()
        Return ironAt
    EndFunction
EndProperty

; 0 paid and at work, 1 waiting for the pay and still at work, 2 out for food.
Int Property CrewState Hidden
    Int Function Get()
        If out
            Return 2
        EndIf
        Return (noticeKind != 0) as Int
    EndFunction
EndProperty

; Days in a row without bread, and people who are still at the pit.
Int Property HungryDays Hidden
    Int Function Get()
        Return hungry
    EndFunction
EndProperty

Int Property HandsLeft Hidden
    Int Function Get()
        Return hands
    EndFunction
EndProperty

; Mornings on which nobody dug since a sword last had its usual price, whatever the reason.
Int Property IdleDays Hidden
    Int Function Get()
        Return undug
    EndFunction
EndProperty

; What the innkeeper still has of the miners' coin of last evening, the load of today's noon, and iron at the pit.
Int Property InnTakings Hidden
    Int Function Get()
        Return inn
    EndFunction
EndProperty

Int Property LastLoad Hidden
    Int Function Get()
        Return delivered
    EndFunction
EndProperty

Int Property PitIron Hidden
    Int Function Get()
        Return Most(0, mineIron)
    EndFunction
EndProperty

; Ingots that the porter had at ten and no longer at noon.
Int Property MissingLoad Hidden
    Int Function Get()
        Return loadGone
    EndFunction
EndProperty

; Pickaxes of miners that lie at the general store.
Int Property OnTheShelf Hidden
    Int Function Get()
        Return shelf
    EndFunction
EndProperty

Int Property PlayerAccount Hidden
    Int Function Get()
        Return playerClaim
    EndFunction
EndProperty

; What is left for the branch itself once everybody is paid. Below zero it is broke.
Int Property OwnMoney Hidden
    Int Function Get()
        Return vault + loan - mineClaim - customerClaim - playerClaim
    EndFunction
EndProperty

Int Property MineAccount Hidden
    Int Function Get()
        Return mineClaim
    EndFunction
EndProperty

Int Property MissingCoin Hidden
    Int Function Get()
        Return Most(0, missing)
    EndFunction
EndProperty

Int Property MissingTakings Hidden
    Int Function Get()
        Return Most(0, takingsGone)
    EndFunction
EndProperty

Int Property MissingPit Hidden
    Int Function Get()
        Return Most(0, pitGone)
    EndFunction
EndProperty

Int Property MissingGoods Hidden
    Int Function Get()
        Return Most(0, goodsGone)
    EndFunction
EndProperty

Int Property IronStock Hidden
    Int Function Get()
        Return Most(0, forgeIron)
    EndFunction
EndProperty

Int Property SwordStock Hidden
    Int Function Get()
        Return Most(0, forgeSword)
    EndFunction
EndProperty

Int Property Overdue Hidden
    Int Function Get()
        Return backlog
    EndFunction
EndProperty

; What the guard captain ordered last evening. Fewer than five when he runs out of coin.
Int Property LastOrder Hidden
    Int Function Get()
        Return ordered
    EndFunction
EndProperty

; 0 paid, 2 the strongbox is short, 3 the wages are on the road. Set each morning at 8.
Int Property Notice Hidden
    Int Function Get()
        Return noticeKind
    EndFunction
EndProperty

Int Property Shortfall Hidden
    Int Function Get()
        Return noticeShort
    EndFunction
EndProperty

Int Property NoticeFrom Hidden
    Int Function Get()
        Return noticeDay
    EndFunction
EndProperty

; The last strike, for as long as people still feel it.
Bool Property Recovering Hidden
    Bool Function Get()
        Return felt && swordAt > 100
    EndFunction
EndProperty

Int Property StrikeDay Hidden
    Int Function Get()
        Return strikeFirst
    EndFunction
EndProperty

Int Property StrikeGap Hidden
    Int Function Get()
        Return strikeShort
    EndFunction
EndProperty

Int Property DaysLost Hidden
    Int Function Get()
        Return strikeLost
    EndFunction
EndProperty

Int Property CaptainPaid Hidden
    Int Function Get()
        Return rescue
    EndFunction
EndProperty

; The same for as long as people still feel the strike.
Int Property CaptainHelped Hidden
    Int Function Get()
        Return helped
    EndFunction
EndProperty

; Whether the wages of this strike were kept by whoever should have brought them.
Bool Property Strayed Hidden
    Bool Function Get()
        Return wentAstray
    EndFunction
EndProperty

; Swords that visitors have bought from the rack since one last had its usual price.
Int Property Bought Hidden
    Int Function Get()
        Return swordsBought
    EndFunction
EndProperty

; Yesterday's entry on one line of the vault's ledger. Line 7 is the coin left at midnight.
Int Function Entry(Int line)
    If line == 7
        Return page[0]
    EndIf
    Return lastPage[line]
EndFunction

; Swords made on one of the last seven working days. 1 is the latest evening's figure.
Int Function MadeBefore(Int daysAgo)
    Int today = hour / 24 + 1
    If hour % 24 >= 18
        today += 1
    EndIf
    Return madeOn[(today - daysAgo + 8) % 8]
EndFunction

; --- The test journal. Silent in play, where Tag is empty.

; Every change that came from outside the schedule, after the last hour that ran. That is -1
; until the first midnight.
; branch.py repeats these in the same order and must arrive at the same books.
Function Note(String what, Int amount)
    If Tag != "" && amount != 0
        Debug.TraceUser("SkyrimIndustry", Tag + "," + hour + "," + what + "," + amount)
    EndIf
EndFunction

; True while a scheduled hour has passed and has not been run.
Bool Property Behind Hidden
    Bool Function Get()
        Return !opened || NextAfter(hour) <= HourNow() - epoch
    EndFunction
EndProperty

; The day's fourteen figures, every balance in the order of OPENING in branch.py, then what
; was found missing from the strongbox, the cash box, the crate and the pit.
String Function Statement()
    String row = Tag + "," + hour + ",books," + shiftCash + "," + shiftClaim
    row += "," + delivered + "," + (paid as Int) + "," + noticeKind + "," + noticeShort
    row += "," + strikeFirst + "," + strikeShort + "," + strikeLost + "," + rescue
    row += "," + ordered + "," + made + "," + sold + "," + inn
    row += "," + vault + "," + town + "," + mine + "," + crew + "," + forge + "," + buyer + "," + customer + "," + pouch
    row += "," + mineIron + "," + pack + "," + forgeIron + "," + forgeSword + "," + buyerSword
    row += "," + loan + "," + mineClaim + "," + customerClaim + "," + playerClaim + "," + advance
    row += "," + ahead + "," + backlog + "," + paidDay
    row += "," + wagesSent + "," + signedFor + "," + owed + "," + dueDay
    row += "," + hands + "," + hungry + "," + rations + "," + hired + "," + shelf
    row += "," + dry + "," + swordAt + "," + ironAt
    row += "," + oreIn + "," + swordsOut + "," + picksOut
    row += "," + coinIn + "," + ironIn + "," + swordIn
    row += "," + missing + "," + takingsGone + "," + goodsGone + "," + pitGone
    Return row
EndFunction
