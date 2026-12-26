Scriptname SITalk extends Quest
{What people show and do when somebody talks to them. talk.json has the sentences, and when each is on offer.
Here is which page is true at the moment. Everybody tells only what he can know.}

SIBranch Property Branch Auto
SIStory Property Story Auto
SITeller Property Counter Auto
{The account book. Solveig serves from it too.}
Cell Property Bank Auto
MiscObject Property Gold Auto
FormList Property Food Auto
FormList Property Tools Auto
{Pickaxes, an ordinary one first.}
Weapon Property HerPickaxe Auto
{Hallbera's own.}
Actor Property Brokk Auto
Actor Property Asgrim Auto
Actor Property Flavian Auto
Actor Property Hallbera Auto

; What the conditions in talk.json ask for. The player's sentences show some of these numbers
GlobalVariable Property Strike Auto
{1 while wages are late or nobody digs.}
GlobalVariable Property Out Auto
{1 while nobody digs.}
GlobalVariable Property WagesAt Auto
{The next wages: 0 ready to be carried, 1 on the road, 2 with Brokk, 3 kept by the player, who owes them,
4 not in the strongbox, 5 without anybody who signs for them.}
GlobalVariable Property Owing Auto
{What the player owes the bank.}
GlobalVariable Property Lacking Auto
{What Brokk still needs for the next wages.}
GlobalVariable Property Late Auto
{Swords that the guard waits for.}
GlobalVariable Property Dear Auto
{The price of a sword in percent.}
GlobalVariable Property Again Auto
{They dig again, and a sword still costs more than it should: 1 wages were late, 2 pockets were robbed.}
GlobalVariable Property Gone Auto
{Coin missing from the strongbox, as long as somebody feels it. The books of the bank never forget it.}
GlobalVariable Property Short Auto
{What the strongbox lacks for wages that are late. Below zero it holds more than enough.}
GlobalVariable Property Shelf Auto
{Miners' pickaxes at the general store.}
GlobalVariable Property Witnessed Auto
{1 after somebody saw who took coin out of the strongbox.}

; What the player has heard. His sentences tell no more than that, or the list would name the cause before anybody does
GlobalVariable Property Heard Auto
{Where the miners' wages were all that time: 1 it went wrong at the bank, 2 the clerk knows.}
GlobalVariable Property HeardShort Auto
{1 if he has asked the clerk why the wages are late.}
GlobalVariable Property HeardShelf Auto
{1 if he knows of the pickaxe at the general store.}

; The pages, which texts.py has with their words. First Solveig's
Message Property OfferPage Auto
Message Property RoadPage Auto
Message Property DonePage Auto
Message Property OwedPage Auto
Message Property LowPage Auto
Message Property AlonePage Auto
Message Property KeepPage Auto
Message Property GonePage Auto
Message Property SeenPage Auto
Message Property ReturnedPage Auto
Message Property TakingsPage Auto
Message Property LittlePage Auto
Message Property HousePage Auto
Message Property OwnerPage Auto
; Brokk
Message Property BoxPage Auto
Message Property PitPage Auto
Message Property PickedPage Auto
Message Property FullPage Auto
Message Property WaitsPage Auto
Message Property LostPage Auto
Message Property LatePage Auto
Message Property StrikePage Auto
Message Property PartPage Auto
Message Property EnoughPage Auto
Message Property BackPage Auto
Message Property CaptainPaidPage Auto
Message Property NamePage Auto
; The three miners
Message Property MinerPage Auto
Message Property ArmsPage Auto
Message Property SoldPage Auto
Message Property RobbedPage Auto
Message Property LeftPage Auto
Message Property MinerBackPage Auto
Message Property RobbedBackPage Auto
Message Property AsgrimPage Auto
Message Property FlavianPage Auto
Message Property HallberaPage Auto
Message Property GiftPage Auto
; Everybody else
Message Property PorterPage Auto
Message Property PorterEmptyPage Auto
Message Property PorterRobbedPage Auto
Message Property GuardPage Auto
Message Property GuardAgainPage Auto
Message Property RunnerPage Auto
Message Property SmithPage Auto
Message Property SmithBackPage Auto
Message Property CratePage Auto
Message Property RackPage Auto
Message Property QuietSmithPage Auto
Message Property CaptainPage Auto
Message Property QuietCaptainPage Auto
Message Property InnPage Auto
Message Property QuietInnPage Auto
Message Property ShopPage Auto
Message Property QuietShopPage Auto

Float lookedAt = -100.0 ; In seconds since the program started

Event OnInit()
    Refresh()
EndEvent

; Everybody who speaks asks for this while he is near the player. The clock of the program begins anew with every start
; of Skyrim, so a look from later than now belongs to another day and is old.
Function Look()
    Float now = Utility.GetCurrentRealTime()
    If now - lookedAt >= 4.0 || now < lookedAt
        lookedAt = now ; At once, or everybody in the room refreshes the same figures
        Refresh()
    EndIf
EndFunction

; Makes the figures say what the books say. Whoever is in the bank is a visitor. False if the books are in use.
Bool Function Refresh()
    lookedAt = Utility.GetCurrentRealTime()
    If Game.GetPlayer().GetParentCell() == Bank
        Story.Welcome()
    EndIf
    If !Branch.Refresh()
        Return False
    EndIf
    Bool signs = !Brokk.IsDead()
    Int gap = 0 ; Nothing is short while somebody carries them or Brokk has them
    If Branch.Notice != 0 && Branch.WagesOnTheRoad == 0 && Branch.OwedWages > Branch.Pouched
        gap = Branch.OwedWages - Branch.Pouched + Branch.Cushion - Branch.VaultCoin
    EndIf
    Int where = 0
    If signs && Branch.WagesOnTheRoad > 0
        where = 1
    ElseIf Branch.Owing > 0
        where = 3
    ElseIf !signs
        where = 5
    ElseIf Branch.WagesLacking == 0
        where = 2
    ElseIf Branch.VaultCoin < Branch.WagesLacking || gap > 0 ; She pays nobody else what she cannot pay the crew
        where = 4
    EndIf
    Int bad = 0 ; Wages that come late to a crew which goes on digging change nothing for anybody else
    If Branch.CrewState == 0 && Branch.IdleDays > 0 && Branch.SwordPrice > 100
        bad = 2 - (Branch.Recovering as Int)
    EndIf
    Int lost = 0
    If bad > 0 || gap > 0 || where == 4 || Branch.SwordPrice > 100
        lost = Branch.MissingCoin
    EndIf
    Int shelved = Branch.Merchant.GetItemCount(Tools) ; What he has now. The books see it at the next full hour
    Tell(Strike, (Branch.CrewState != 0) as Int)
    Tell(Out, (Branch.CrewState == 2) as Int)
    Tell(WagesAt, where)
    Tell(Owing, Branch.Owing)
    Tell(Lacking, Branch.WagesLacking)
    Tell(Late, Branch.Overdue)
    Tell(Dear, Branch.SwordPrice)
    Tell(Again, bad)
    Tell(Gone, lost)
    Tell(Short, gap)
    Tell(Shelf, shelved)
    If bad != 1 ; What he has heard of old troubles tells nothing about the next ones
        Heard.SetValueInt(0)
    EndIf
    If gap <= 0
        HeardShort.SetValueInt(0)
    EndIf
    If shelved == 0
        HeardShelf.SetValueInt(0)
    EndIf
    Return True
EndFunction

; --- What he hears. These run while the answer begins, because the next list of his sentences is made before it ends.

; From a miner or a smith, once they dig again. An answer about other troubles tells nothing of the bank.
Function HearOfBank()
    If Again.GetValueInt() == 1 && Heard.GetValueInt() == 0
        Heard.SetValueInt(1)
    EndIf
EndFunction

; From Brokk.
Function HearOfClerk()
    Heard.SetValueInt(2)
EndFunction

Function HearOfShort()
    HeardShort.SetValueInt(1)
EndFunction

Function HearOfShelf()
    HeardShelf.SetValueInt(1)
EndFunction

; A sentence shows the quest's own copy of a figure, which has to be renewed.
Function Tell(GlobalVariable figure, Int value)
    If figure.GetValueInt() != value
        figure.SetValueInt(value)
        UpdateCurrentInstanceGlobal(figure)
    EndIf
EndFunction

; --- Solveig

Function Account()
    Counter.Serve(Game.GetPlayer())
    Story.Follow() ; He may have brought the wages back
    Refresh()
EndFunction

Function Books()
    If Branch.Refresh()
        Counter.Books()
    Else
        Counter.Busy()
    EndIf
EndFunction

Function AskWork()
    Refresh()
    Int where = WagesAt.GetValueInt()
    If where == 1
        RoadPage.Show(Branch.WagesOnTheRoad, Branch.DaysToPayroll)
    ElseIf where == 2
        DonePage.Show(Branch.PlayerAccount)
    ElseIf where == 3
        OwedPage.Show(Branch.Owing)
    ElseIf where == 4
        LowPage.Show(Branch.VaultCoin, Branch.WagesLacking)
    ElseIf where == 5
        AlonePage.Show()
    Else
        OfferPage.Show(Branch.WagesLacking, Branch.DaysToPayroll)
    EndIf
EndFunction

Function Carry()
    If !Story.Carry()
        Counter.Busy()
    EndIf
    Refresh()
EndFunction

Function AskKeep()
    KeepPage.Show(Branch.WagesLacking)
EndFunction

; Why the strongbox is short, or was. What she knows for certain comes first. The old families took their own, but wages
; are never late for the little that the first of them fetches. If they are, too little came up from the smithy.
Function AskLittle()
    Bool waited = Branch.Notice != 0 || Again.GetValueInt() == 1
    Bool stolen = Branch.MissingPit > 0 || Branch.MissingLoad > 0
    If Branch.Owing > 0
        OwedPage.Show(Branch.Owing)
    ElseIf Branch.MissingCoin > 0 && Witnessed.GetValueInt() == 1
        SeenPage.Show(Branch.MissingCoin)
    ElseIf Branch.MissingCoin > 0
        GonePage.Show(Branch.MissingCoin)
    ElseIf Branch.MissingTakings == 0 && waited && Branch.Strayed
        ReturnedPage.Show()
    ElseIf Branch.MissingTakings > 0 || (waited && (stolen || Branch.TakenHome <= Branch.Family))
        TakingsPage.Show()
    ElseIf Branch.TakenHome > 0
        LittlePage.Show(Branch.TakenHome)
    Else
        LowPage.Show(Branch.VaultCoin, Branch.WagesLacking)
    EndIf
EndFunction

Function AskHouse()
    HousePage.Show()
EndFunction

Function AskOwner()
    OwnerPage.Show()
EndFunction

Function Repay()
    Counter.Deposit(Game.GetPlayer(), Owing.GetValueInt())
    Refresh()
EndFunction

Function Rescue()
    Int account = Branch.PlayerAccount
    Counter.Deposit(Game.GetPlayer(), Short.GetValueInt())
    If Branch.PlayerAccount > account
        Debug.Notification("Solveig writes it down. It stands on your account at the Gildergate.")
    EndIf
    Refresh()
EndFunction

; --- Brokk

Function AskForeman()
    Refresh()
    Complain()
    If Branch.CrewState == 2 && Branch.Notice == 0
        PickedPage.Show()
    ElseIf Branch.WagesLacking == 0
        FullPage.Show(Branch.DaysToPayroll)
    ElseIf Branch.Notice == 0
        WaitsPage.Show(Branch.Pouched, Branch.DaysToPayroll)
    ElseIf Branch.Owing > 0 && Branch.WagesOnTheRoad == 0
        LostPage.Show(Branch.DaysLost, Branch.OwedWages, Branch.Pouched)
    ElseIf Branch.CrewState == 1
        LatePage.Show(Branch.DaysLost)
    Else
        StrikePage.Show(Branch.DaysLost, Branch.OwedWages, Branch.Pouched)
    EndIf
EndFunction

; What went wrong up at the bank, once they dig again.
Function AskWrong()
    Complain()
    If Branch.CaptainHelped > 0
        CaptainPaidPage.Show(Branch.DaysLost, Branch.CaptainHelped)
    Else
        BackPage.Show(Branch.DaysLost)
    EndIf
EndFunction

; What somebody has stolen from the mine itself comes before anything else that he has to say.
Function Complain()
    If Branch.MissingTakings > 0
        BoxPage.Show(Branch.MissingTakings)
    EndIf
    If Branch.MissingPit > 0
        PitPage.Show(Branch.MissingPit)
    EndIf
EndFunction

Function AskName()
    NamePage.Show()
EndFunction

Function GiveAll()
    Give(Lacking.GetValueInt())
EndFunction

Function GiveHalf()
    Give(300)
EndFunction

; All that the bank gave him. Since eight on payday that is less than Brokk needs.
Function GiveOwed()
    Give(Owing.GetValueInt())
EndFunction

Function Give(Int amount)
    Bool owes = Branch.Owing > 0
    Int result = Story.Hand(amount)
    If result < 0
        Debug.Notification("Brokk is busy. Try again in a moment.")
    ElseIf result == 0
        Debug.Notification("You do not carry that much coin.")
    ElseIf result == 1 && owes && Branch.Owing == 0
        EnoughPage.Show(Branch.Pouched, Branch.WagesLacking)
    ElseIf result == 1
        PartPage.Show(Branch.Pouched, Branch.WagesLacking)
    ElseIf result == 3
        Debug.Notification("Brokk signs. Thirty septims are on your account at the Gildergate.")
    ElseIf result == 4
        Debug.Notification("Brokk has signed for these wages before. He doesn't sign twice.")
    Else
        Debug.Notification("Brokk signs. The Gildergate has credited your account.")
    EndIf
    Refresh()
EndFunction

; --- The miners

Function AskMiner(Actor who)
    Int does = Branch.DayOf(Branch.People.Find(who))
    If does == 3
        LeftPage.Show()
    ElseIf Branch.CrewState != 2 && Again.GetValueInt() == 2
        RobbedBackPage.Show()
    ElseIf Branch.CrewState != 2
        MinerBackPage.Show()
    ElseIf Branch.Notice == 0
        RobbedPage.Show()
    ElseIf who == Hallbera && who.GetItemCount(Tools) == 0
        SoldPage.Show()
    ElseIf does == 1 ; The first hungry day
        ArmsPage.Show(Branch.DaysLost)
    Else
        MinerPage.Show(Branch.DaysLost)
    EndIf
EndFunction

Function AskLife(Actor who)
    If who == Asgrim
        AsgrimPage.Show()
    ElseIf who == Flavian
        FlavianPage.Show()
    Else
        HallberaPage.Show()
    EndIf
EndFunction

Function GiveFood(Actor who)
    who.ShowGiftMenu(True, Food, True, False)
EndFunction

; Coin in a pocket counts at the next full hour, whoever put it there.
Function GiveCoin(Actor who)
    Actor player = Game.GetPlayer()
    If player.GetItemCount(Gold) >= 25
        player.RemoveItem(Gold, 25, False, who)
    EndIf
EndFunction

; One piece, which goes from hand to hand, because the player may have improved it. With the whole list RemoveItem would
; take one of every kind. Hallbera gets her own, the others only if the player has no other.
Function GivePickaxe(Actor who)
    Actor player = Game.GetPlayer()
    Form what = Tools.GetAt(0)
    If player.GetItemCount(what) < 1 || (who == Hallbera && player.GetItemCount(HerPickaxe) > 0)
        what = HerPickaxe
    EndIf
    player.RemoveItem(what, 1, False, who)
EndFunction

; She has her own pickaxe back. She sells it on her second hungry day. Until then somebody has stolen it, and whoever
; brings it back gets no more than her thanks.
Function AskGift()
    If Branch.IdleDays > 1
        GiftPage.Show()
    EndIf
EndFunction

; --- Everybody else

Function AskPorter()
    If Branch.MissingLoad > 0
        PorterRobbedPage.Show(Branch.MissingLoad)
    EndIf
    If Branch.CrewState == 2
        PorterEmptyPage.Show()
    ElseIf Branch.MissingLoad == 0
        PorterPage.Show()
    EndIf
EndFunction

Function AskGuard()
    If Branch.SwordPrice >= 200
        GuardAgainPage.Show()
    Else
        GuardPage.Show()
    EndIf
EndFunction

Function AskRunner()
    RunnerPage.Show()
EndFunction

; Husband and wife say the same. While somebody digs, an empty crate or rack has its cause in the smithy itself. Swords
; that visitors have bought count until the price is the usual one again, also when the rack is full. One alone makes
; no sword dear.
Function AskSmith()
    Bool stolen = Branch.MissingPit > 0 || Branch.MissingLoad > 0
    If Branch.SwordPrice < 115
        QuietSmithPage.Show(Branch.SwordStock)
    ElseIf Again.GetValueInt() > 0
        SmithBackPage.Show()
    ElseIf Branch.CrewState != 2 && Branch.MissingGoods > 0
        CratePage.Show(Branch.MissingGoods)
    ElseIf Branch.CrewState == 0 && Branch.IronStock >= Branch.Buffer && Branch.Bought > 1 && !stolen
        RackPage.Show()
    Else
        SmithPage.Show(Branch.IronStock)
    EndIf
EndFunction

Function AskCaptain()
    If Branch.Overdue > 0
        CaptainPage.Show(Branch.Overdue)
    Else
        QuietCaptainPage.Show()
    EndIf
EndFunction

; The crew learns at eight that there is no pay. She learns it when its corner stays empty in the evening.
Function AskInn()
    Float now = Utility.GetCurrentGameTime()
    Float clock = (now - (now as Int)) * 24.0
    Bool learned = clock < 8.0 || clock >= 18.0 || Branch.DaysLost > 1 || Branch.HungryDays > 1
    If Branch.CrewState != 0 && learned
        InnPage.Show()
    Else
        QuietInnPage.Show()
    EndIf
EndFunction

Function AskShop()
    If Shelf.GetValueInt() > 0
        ShopPage.Show()
    Else
        QuietShopPage.Show()
    EndIf
EndFunction

; The pickaxe of a miner lies in the merchant's pocket. The books see at the next full hour that it is gone.
Function BuyPickaxe()
    Actor player = Game.GetPlayer()
    Actor seller = Branch.Merchant
    Form what = HerPickaxe
    If seller.GetItemCount(what) < 1
        what = Tools.GetAt(0)
    EndIf
    If seller.GetItemCount(what) > 0 && player.GetItemCount(Gold) >= 16
        player.RemoveItem(Gold, 16, False, seller)
        seller.RemoveItem(what, 1, False, player)
    EndIf
    Refresh()
EndFunction
