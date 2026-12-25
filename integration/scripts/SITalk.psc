Scriptname SITalk extends Quest
{What the people do for somebody who talks to them.}

SIBranch Property Branch Auto
SIStory Property Story Auto
SITeller Property Counter Auto
Cell Property Bank Auto
MiscObject Property Gold Auto
FormList Property Food Auto
FormList Property Tools Auto
Weapon Property HerPickaxe Auto
Actor Property Brokk Auto
Actor Property Asgrim Auto
Actor Property Flavian Auto
Actor Property Hallbera Auto
GlobalVariable Property Strike Auto
GlobalVariable Property Out Auto
GlobalVariable Property WagesAt Auto
GlobalVariable Property Owing Auto
GlobalVariable Property Lacking Auto
GlobalVariable Property Late Auto
GlobalVariable Property Dear Auto
GlobalVariable Property Again Auto
GlobalVariable Property Gone Auto
GlobalVariable Property Short Auto
GlobalVariable Property Shelf Auto
Message Property OfferPage Auto
Message Property LowPage Auto
Message Property RoadPage Auto
Message Property DonePage Auto
Message Property OwedPage Auto
Message Property KeepPage Auto
Message Property LittlePage Auto
Message Property GonePage Auto
Message Property HousePage Auto
Message Property WaitsPage Auto
Message Property StrikePage Auto
Message Property LostPage Auto
Message Property LatePage Auto
Message Property FullPage Auto
Message Property PartPage Auto
Message Property BoxPage Auto
Message Property PickedPage Auto
Message Property NamePage Auto
Message Property SmithPage Auto
Message Property SmithBackPage Auto
Message Property RackPage Auto
Message Property CaptainPage Auto
Message Property InnPage Auto
Message Property ShopPage Auto
Message Property MinerPage Auto
Message Property MinerBackPage Auto
Message Property SoldPage Auto
Message Property RobbedPage Auto
Message Property PorterPage Auto
Message Property PorterEmptyPage Auto
Message Property GuardPage Auto
Message Property RunnerPage Auto
Message Property AsgrimPage Auto
Message Property FlavianPage Auto
Message Property HallberaPage Auto
Message Property QuietSmithPage Auto
Message Property QuietInnPage Auto
Message Property QuietCaptainPage Auto
Message Property QuietShopPage Auto
Message Property BackPage Auto
Message Property LeftPage Auto
Message Property GiftPage Auto
Message Property GuardAgainPage Auto
Message Property PorterRobbedPage Auto
Message Property AlonePage Auto
Message Property TakingsPage Auto
Message Property PitPage Auto
Message Property RobbedBackPage Auto

Float lookedAt = -100.0 ; Seconds since the program started. That clock begins anew with every start of Skyrim

Event OnInit()
    Refresh()
EndEvent

Function Look()
    If Utility.GetCurrentRealTime() - lookedAt >= 4.0 || Utility.GetCurrentRealTime() < lookedAt
        Refresh()
    EndIf
EndFunction

Bool Function Refresh()
    lookedAt = Utility.GetCurrentRealTime()
    If Game.GetPlayer().GetParentCell() == Bank
        Story.Welcome()
    EndIf
    If !Branch.Refresh()
        Return False
    EndIf
    Int where = 0
    If Branch.WagesOnTheRoad > 0
        where = 1
    ElseIf Branch.Owing > 0
        where = 3
    ElseIf Brokk.IsDead() ; Nobody signs any more
        where = 5
    ElseIf Branch.WagesLacking == 0
        where = 2
    ElseIf Branch.VaultCoin < Branch.WagesLacking
        where = 4
    EndIf
    Int gap = 0
    If Branch.Notice != 0
        gap = Branch.OwedWages - Branch.Pouched + 500 - Branch.VaultCoin
        If gap < 0
            gap = 0
        EndIf
    EndIf
    Tell(Strike, (Branch.CrewState != 0) as Int)
    Tell(Out, (Branch.CrewState == 2) as Int)
    Tell(WagesAt, where)
    Tell(Owing, Branch.Owing)
    Tell(Lacking, Branch.WagesLacking)
    Tell(Late, Branch.Overdue)
    Tell(Dear, Branch.SwordPrice)
    where = 0 ; After bad days: 1 the wages were late, 2 they were paid and robbed
    If Branch.CrewState == 0 && Branch.Recovering
        where = 1
    ElseIf Branch.CrewState == 0 && Branch.IdleDays > 0 && Branch.SwordPrice > 100
        where = 2
    EndIf
    Tell(Again, where)
    Tell(Gone, Branch.MissingCoin)
    Tell(Short, gap)
    Tell(Shelf, Branch.Merchant.GetItemCount(Tools)) ; What he has at this moment. The books see it only at the next full hour
    Return True
EndFunction

Function Tell(GlobalVariable figure, Int value)
    If figure.GetValueInt() != value
        figure.SetValueInt(value)
        UpdateCurrentInstanceGlobal(figure)
    EndIf
EndFunction

Function Account()
    Counter.Serve(Game.GetPlayer())
    Refresh()
EndFunction

Function Books()
    If Branch.Refresh()
        Counter.Books()
    EndIf
EndFunction

Function AskWork()
    Refresh()
    Int where = WagesAt.GetValueInt()
    If where == 1
        RoadPage.Show(Branch.WagesOnTheRoad, Branch.DaysToPayroll)
    ElseIf where == 3
        OwedPage.Show(Branch.Owing)
    ElseIf where == 2
        DonePage.Show(Branch.PlayerAccount)
    ElseIf where == 4
        LowPage.Show(Branch.VaultCoin, Branch.WagesLacking)
    ElseIf where == 5
        AlonePage.Show()
    Else
        OfferPage.Show(Branch.WagesLacking, Branch.DaysToPayroll)
    EndIf
EndFunction

Function Carry()
    Story.Carry()
    Refresh()
EndFunction

Function AskKeep()
    KeepPage.Show(Branch.WagesLacking)
EndFunction

; What she knows about it, the likeliest cause first
Function AskLittle()
    If Branch.Owing > 0
        OwedPage.Show(Branch.Owing)
    ElseIf Branch.MissingCoin > 0
        GonePage.Show(Branch.MissingCoin)
    ElseIf Branch.MissingTakings > 0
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

Function Repay()
    Counter.Deposit(Game.GetPlayer(), Owing.GetValueInt())
    Refresh()
EndFunction

Function Rescue()
    Counter.Deposit(Game.GetPlayer(), Short.GetValueInt())
    Refresh()
EndFunction

Function AskForeman()
    Refresh()
    If Branch.MissingTakings > 0
        BoxPage.Show(Branch.MissingTakings)
    EndIf
    If Branch.MissingPit > 0
        PitPage.Show(Branch.MissingPit)
    EndIf
    If Branch.CrewState == 2 && Branch.Notice == 0
        PickedPage.Show()
    ElseIf Branch.WagesLacking == 0
        FullPage.Show(Branch.DaysToPayroll)
    ElseIf Branch.Notice == 0
        WaitsPage.Show(Branch.Pouched, Branch.DaysToPayroll)
    ElseIf Branch.Owing > 0
        LostPage.Show(Branch.DaysLost, Branch.OwedWages, Branch.Pouched)
    ElseIf Branch.CrewState == 1
        LatePage.Show(Branch.DaysLost)
    Else
        StrikePage.Show(Branch.DaysLost, Branch.OwedWages, Branch.Pouched)
    EndIf
EndFunction

Function GiveAll()
    Give(Lacking.GetValueInt())
EndFunction

Function GiveHalf()
    Give(300)
EndFunction

Function Give(Int amount)
    Int result = Story.Hand(amount)
    If result < 0
        Debug.Notification("Brokk is busy. Try again in a moment.")
    ElseIf result == 0
        Debug.Notification("You do not carry that much coin.")
    ElseIf result == 1
        PartPage.Show(Branch.Pouched, Branch.WagesLacking)
    ElseIf result == 3
        Debug.Notification("Brokk signs. Thirty septims are on your account at the Gildergate.")
    Else
        Debug.Notification("Brokk signs. The Gildergate has credited your account.")
    EndIf
    Refresh()
EndFunction

Function AskName()
    NamePage.Show()
EndFunction

; What went wrong up at the bank
Function AskWrong()
    BackPage.Show(Branch.DaysLost)
EndFunction

Int Function PlaceOf(Actor who)
    If who == Asgrim
        Return 1
    ElseIf who == Flavian
        Return 2
    EndIf
    Return 3
EndFunction

Function AskMiner(Actor who)
    If Branch.DayOf(PlaceOf(who)) == 3
        LeftPage.Show()
    ElseIf Branch.CrewState != 2 && Again.GetValueInt() == 2
        RobbedBackPage.Show()
    ElseIf Branch.CrewState != 2
        MinerBackPage.Show()
    ElseIf Branch.Notice == 0
        RobbedPage.Show()
    ElseIf who == Hallbera && who.GetItemCount(Tools) == 0
        SoldPage.Show()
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

Function AskPorter()
    If Branch.CrewState == 2
        PorterEmptyPage.Show()
    ElseIf Branch.MissingLoad > 0
        PorterRobbedPage.Show(Branch.MissingLoad)
    Else
        PorterPage.Show()
    EndIf
EndFunction

; On an ordinary day he has nothing to complain about. The rack alone is to blame only if somebody has bought it empty.
Function AskSmith()
    If Branch.SwordPrice < 115
        QuietSmithPage.Show(Branch.SwordStock)
    ElseIf Again.GetValueInt() > 0
        SmithBackPage.Show()
    ElseIf Branch.CrewState == 0 && Branch.IronStock >= 20 && Branch.SwordStock < 10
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

Function AskInn()
    If Branch.CrewState != 0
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

; The pickaxe of a miner lies in the merchant's pocket. The books see at the next full hour that it is gone.
Function BuyPickaxe()
    Actor player = Game.GetPlayer()
    Actor seller = Branch.Merchant
    Form what = HerPickaxe
    If seller.GetItemCount(what) < 1
        what = Branch.Pickaxe
    EndIf
    If seller.GetItemCount(what) > 0 && player.GetItemCount(Gold) >= 16
        player.RemoveItem(Gold, 16, False, seller)
        seller.RemoveItem(what, 1, False, player)
    EndIf
    Refresh()
EndFunction

; She has her own pickaxe back.
Function AskGift()
    GiftPage.Show()
EndFunction

Function GivePickaxe(Actor who)
    ; One piece. RemoveItem with the whole list would hand over one of every kind
    Actor player = Game.GetPlayer()
    Form mine = Tools.GetAt(0)
    If player.GetItemCount(mine) < 1 || (who == Hallbera && player.GetItemCount(HerPickaxe) > 0)
        mine = HerPickaxe
    EndIf
    player.RemoveItem(mine, 1, False, who)
EndFunction
