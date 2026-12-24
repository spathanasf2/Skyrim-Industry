Scriptname SIBranch extends Quest
{The Whiterun branch, the mine that banks there and the forge it supplies.

branch.py is the reference for the daily rules, with the same names in the same order.
Change both together. The books are whole numbers. Coin in the strongbox and the mine's
cash box and goods in the forge crate are also real items, so anyone can add or remove
them. The books always give way to what is physically there and never ask who moved it.}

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

Int Property Payroll = 600 AutoReadOnly Hidden
Int Property Reserve = 1200 AutoReadOnly Hidden
Int Property Buffer = 20 AutoReadOnly Hidden
Int Property Room = 30 AutoReadOnly Hidden
Int Property Rack = 2 AutoReadOnly Hidden
Int Property Contract = 50 AutoReadOnly Hidden
Int Property MostOverdue = 20 AutoReadOnly Hidden

; Opens on the night before a payday. An undisturbed town looks like this every four days.
; Coin
Int vault = 1370
Int town = 600
Int mine = 0
Int crew = 0
Int forge = 400
Int buyer = 7830
Int customer = 0
; Goods
Int mineIron = 0
Int forgeIron = 20
Int forgeSword = 2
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
; Crossings of the town's boundary
Int oreIn = 0
Int swordsOut = 0
Int coinIn = 0
Int ironIn = 0
Int swordIn = 0

; Today's figures, and the last eight days' output for the order book
Int shiftCash
Int shiftClaim
Bool prepaid
Bool paid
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
; What counts of the strongbox, the cash box and the crate found missing, less what came back.
; Below zero somebody has put more in than was ever taken. That is forgotten at midnight, so
; an old gift does not hide a later theft.
Int missing = 0
Int takingsGone = 0
Int goodsGone = 0

Int epoch = 0 ; Hour of the midnight before day 1
Int hour = -1 ; Last hour already run, counted from the epoch
Bool opened = False
Bool busy = False
Int turn = 0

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
; so every missed action runs here in order.
Function Wake()
    ; Registered first. Whatever happens below, the branch wakes again.
    RegisterForSingleUpdateGameTime(0.25)
    If Begin(5.0)
        Finish()
        Sleep()
    Else
        RegisterForSingleUpdate(1.0)
    EndIf
EndFunction

; The first hour after this one with something to do.
Int Function NextAfter(Int last)
    Int next = last + 1
    Int clock = next % 24
    While clock != 7 && clock != 8 && clock != 9 && clock != 12 && clock != 18 && clock != 19 && clock != 20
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
; no such call in between.
Bool Function Begin(Float patience)
    While busy && patience > 0.0
        Utility.WaitMenuMode(0.1)
        patience -= 0.1
    EndWhile
    If busy
        Return False
    EndIf
    busy = True
    turn += 1
    If !opened
        Open()
    EndIf
    Look()
    Int now = HourNow() - epoch
    While hour < now
        hour += 1
        turn += 1
        RunHour(hour / 24 + 1, hour % 24)
    EndWhile
    Return True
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
    epoch = (HourNow() / 24 + 1) * 24
    opened = True
EndFunction

; Make the boxes match the books. Whatever others move meanwhile shows at the next look.
Function Finish()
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
EndFunction

Int Function Moved(ObjectReference box, Form item, Int left, String what)
    Int change = box.GetItemCount(item) - left
    Note(what, change)
    Return change
EndFunction

; Make a box hold what the books say. Returns what should be there now. A figure below
; zero means coin was carried off while it was being paid out. Later income covers it.
Int Function Stock(ObjectReference box, Form item, Int left, Int booked)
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

; Take up to this many out of a box or purse. Only what reaches the desk was there.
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

; --- The daily schedule. Whole numbers only, no calls outside this script.

Function RunHour(Int day, Int clock)
    If clock == 0
        lastPage = page
        page = new Int[7]
        page[0] = vault
        missing = Most(0, missing)
        takingsGone = Most(0, takingsGone)
        goodsGone = Most(0, goodsGone)
    ElseIf clock == 7
        Morning()
    ElseIf clock == 8
        Shift(day)
    ElseIf clock == 9
        Lend()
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

; The guard captain pays ahead for overdue swords if the smith cannot afford a day's iron.
Function Morning()
    If Most(0, forgeIron) + forge / 20 < 10
        Int more = Most(0, Least(5, Least(backlog - ahead, buyer / Contract)))
        ahead += more
        buyer -= more * Contract
        forge += more * Contract
    EndIf
EndFunction

; The crew is paid once per four-day block, in coin, or tries again next morning. The coin
; comes out of the strongbox. If the payroll before was late or missing, the captain hands
; the crew what the strongbox lacks. The branch lends the mine whatever its account lacks.
Function Shift(Int day)
    Int block = day - (day - 1) % 4
    shiftCash = vault
    shiftClaim = mineClaim
    prepaid = paidDay >= block
    delivered = 0
    Int gap = Most(0, Payroll - Most(0, vault))
    Bool rescued = block > 1 && paidDay != block - 4 && gap <= buyer
    If !prepaid && (rescued || gap == 0)
        Int drawn = Payroll - gap
        Int lent = Most(0, drawn - mineClaim)
        Book(2, -drawn)
        mineClaim += lent - drawn
        loan += lent
        buyer -= gap
        advance += gap
        crew += Payroll
        paidDay = day
        rescue = gap
    EndIf
    paid = paidDay >= block
    noticeKind = 0
    noticeShort = 0
    noticeDay = day
    If paid
        Int dug = 10
        If forgeIron < Buffer
            dug = 14
        EndIf
        dug = Most(0, Least(dug, 40 - mineIron))
        mineIron += dug
        oreIn += dug
    Else
        noticeKind = 2
        noticeShort = Payroll - vault
        If day != strikeFirst + strikeLost
            strikeFirst = day
            strikeShort = noticeShort
            strikeLost = 0
        EndIf
        strikeLost += 1
    EndIf
EndFunction

; The mine draws its profit from the coin above the reserve. It repays the captain first. While
; the branch owes more than it owns, the mine leaves the rest to it. The branch lends that coin
; on to the town, so it recovers and nothing lies idle. Only a captain who cannot pay for a
; day's swords gets a loan himself.
Function Lend()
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

Function Deliver()
    Int price = Bid()
    Int count = Least(Least(14, mineIron), Least(forge / price, Room - forgeIron))
    count = Most(0, count)
    mineIron -= count
    forgeIron += count
    forge -= count * price
    mine += count * price
    delivered = count
EndFunction

; Orders come first. Spare capacity refills the rack, which is not used for orders.
Function Close(Int day)
    Int funded = buyer / Contract + ahead
    ordered = Least(5, Most(0, funded - backlog))
    Int due = backlog + ordered
    Int wanted = Least(due, funded)
    Int spare = Most(0, forgeSword - Rack)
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
    madeOn[day % 8] = made
EndFunction

; Takings that were carried off on the way are covered by later ones first.
Function Bank()
    Int takings = Most(0, mine)
    Book(1, takings)
    mineClaim += takings
    mine -= takings
EndFunction

; Wages, profit and upkeep pass through town and return as the captain's levy.
Function Spend()
    Int spent = Least(100, buyer)
    buyer -= spent
    town += spent
    spent = Least(150, crew)
    crew -= spent
    town += spent
    spent = Most(0, forge - 400)
    forge -= spent
    town += spent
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

Int Function Bid()
    If forgeIron < Buffer
        Return 20
    EndIf
    Return 17
EndFunction

Int Function Retail()
    Return Least(120, 60 + 6 * backlog)
EndFunction

; --- Business with the player. Each returns what really changed hands, or -1 if the
; books were in use for too long. Counts above what is possible are cut down.

Bool Function Refresh()
    If !IsRunning()
        Start()
    EndIf
    If !Begin(5.0)
        Return False
    EndIf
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
    Note("deposit", got)
    Finish()
    Return got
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

; Sells at one bid, quoted before the sale. The smith turns to visitors only while he is
; short. While the crew works he also keeps room for the mine, so an honest trade never
; starves it.
Int Function SellIron(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int price = Bid()
    Int space = Buffer - forgeIron
    If space > 0 && noticeKind != 0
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

; Fills overdue orders for the guard captain at the contract price.
Int Function DeliverSwords(Actor who, Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int count = Least(Least(amount, who.GetItemCount(Sword)), Least(backlog, buyer / Contract))
    Int got = Pull(who, Sword, count, False)
    backlog -= got
    ahead = Least(ahead, backlog) ; The smith owes no sword that is no longer wanted
    buyerSword += got
    swordIn += got
    buyer -= got * Contract
    coinIn -= got * Contract
    Note("deliver_swords", got)
    Finish()
    Pay(who, got * Contract)
    Return got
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
    swordIn -= 1
    forge += price
    Note("buy_on_account", price)
    Finish()
    who.AddItem(Sword, 1, False)
    Return price
EndFunction

; A private depositor collects cash and keeps it at home.
Int Function CustomerWithdraws(Int amount)
    If !Begin(5.0)
        Return -1
    EndIf
    Int due = Most(0, Least(amount, Least(customerClaim, vault)))
    Book(5, -due)
    customer += due
    customerClaim -= due
    Note("customer_withdraws", due)
    Finish()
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
        Int block = today - (today - 1) % 4
        Int due = today
        If paidDay >= block
            due = block + 4
        ElseIf hour % 24 >= 8
            due = today + 1
        EndIf
        Return due - today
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
        Return loan
    EndFunction
EndProperty

Int Property Claims Hidden
    Int Function Get()
        Return mineClaim + customerClaim + playerClaim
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

; 0 paid, 2 the vault is short. Posted each morning at 8. 1 belongs to an older set of rules.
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

; The last strike, for as long as people still feel it: while swords are late, and four days more.
Bool Property Recovering Hidden
    Bool Function Get()
        Int since = noticeDay - (strikeFirst + strikeLost - 1)
        Return strikeLost > 0 && (since <= 4 || (since <= 20 && backlog > 0))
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
; was found missing from each box.
String Function Statement()
    String row = Tag + "," + hour + ",books," + shiftCash + "," + shiftClaim + "," + (prepaid as Int)
    row += "," + delivered + "," + (paid as Int) + "," + noticeKind + "," + noticeShort
    row += "," + strikeFirst + "," + strikeShort + "," + strikeLost + "," + rescue
    row += "," + ordered + "," + made + "," + sold
    row += "," + vault + "," + town + "," + mine + "," + crew + "," + forge + "," + buyer + "," + customer
    row += "," + mineIron + "," + forgeIron + "," + forgeSword + "," + buyerSword
    row += "," + loan + "," + mineClaim + "," + customerClaim + "," + playerClaim + "," + advance
    row += "," + ahead + "," + backlog + "," + paidDay + "," + oreIn + "," + swordsOut
    row += "," + coinIn + "," + ironIn + "," + swordIn
    row += "," + missing + "," + takingsGone + "," + goodsGone
    Return row
EndFunction
