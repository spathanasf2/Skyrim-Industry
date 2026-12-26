Scriptname SIBefore extends Quest
{The second release, with the bank behind the arch, gets into trouble three times and is saved each time. Not part of
the mod.

SIMovedIn and SISiege go on with these saves and the release in which the bank lives in its house. They know them by the
number of bones in the player's bag. The script names none of the mod's places, because a save keeps the place of
whatever a script names, and that would hide what a player's own save would do. So everything is measured from the
strongbox, which the town's script names anyway.}

Import SIPaydayTest

SIBranch Property Branch Auto
SIStory Property Journal Auto
SIWatch Property Law Auto
Faction Property Hold Auto
{Keeps the bounty.}
Actor[] Property Staff Auto
{Solveig, Sigga, Skarde, Brokk and Ketil, in the order of SIHouse.}
Actor Property OldOwner Auto
{Severio Pelagia, whose house the bank takes over.}
ObjectReference Property BattleOn Auto
ObjectReference Property BattleOff Auto
{Two marks of the stock game. After the battle for the city the first one is on and the second one off.}
ObjectReference Property CityDoor Auto
{Warmaiden's door, which is always there.}
ObjectReference Property OldDoor Auto
{The inner door of Severio's house, as the stock game has it.}
ObjectReference Property Away Auto
{In a bare room. He waits there while hours go by, because people come and go only where nobody sees it.}
MiscObject Property Gold Auto
MiscObject Property Bone Auto
{Something that nobody else gives him or puts into a cupboard.}
GlobalVariable Property GameHour Auto

Actor player
Bool started = False
Int today = 0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    player = Game.GetPlayer()
    Begin()
    player.AddItem(Gold, 1000, True)
    Robbed()
    Carried()
    Fought()
    Finish("before,done," + today)
EndEvent

; Somebody empties the strongbox on the eve of the first payday, and nobody sees it. In the morning the crew gets no
; wages, Brokk asks for them at the counter, and the thief comes back with a price on his head for something else.
Function Robbed()
    player.MoveTo(Away)
    Utility.Wait(1.0)
    GameHour.SetValue(11.0)
    Utility.Wait(3.0)
    Say("before,paid," + Branch.Deposit(player, 700))
    Until(0, 23.2)
    ObjectReference box = Branch.VaultBox
    box.RemoveItem(Gold, box.GetItemCount(Gold), True, player)
    Utility.Wait(3.0)
    Branch.Refresh()
    Until(1, 9.5)
    Hold.ModCrimeGold(300)
    Utility.Wait(7.0) ; Until the watch has taken note of it
    player.MoveTo(box, -70.0, -40.0, -55.0)
    Keep("robbed")
EndFunction

; He pays the fine, and all the coin is back in the strongbox. On the eve of the next payday he carries the wages for
; the clerk. Skarde dies on that day, a watchman takes his place in the evening, and the carrier is still in the bank
; when it has long been closed.
Function Carried()
    Hold.PlayerPayCrimeGold(True, False)
    player.MoveTo(Away) ; Ends whatever somebody has to say to him
    Utility.WaitMenuMode(12.0)
    Say("before,back," + Law.StillMissing + "," + Hold.GetCrimeGold())
    Until(4, 11.0)
    player.MoveTo(Branch.VaultBox, -692.0, -240.0, -55.0) ; Before the counter
    Utility.Wait(4.0)
    Say("before,carries," + (Journal.Carry() as Int) + "," + Branch.WagesOnTheRoad)
    Staff[2].GetActorBase().SetProtected(False)
    Staff[2].Kill()
    Utility.Wait(3.0)
    Until(4, 22.0)
    player.MoveTo(Branch.VaultBox, -692.0, -240.0, -55.0)
    Keep("carried")
EndFunction

; The battle for the city, as far as it concerns Severio's house: what the quest CWSiege does at its beginning, if the
; player attacks (stage 1, script QF_CWSiege_000954E1). The player saves in the house, where the locked strongroom of
; the bank will be, and has put three bones into Severio's cupboard.
Function Fought()
    player.MoveTo(Away)
    Utility.Wait(3.0)
    Say("before,brought," + Journal.Hand(Branch.WagesLacking))
    Until(5, 11.0)
    BattleOn.Enable()
    BattleOff.Disable()
    OldOwner.Kill()
    OldOwner.MoveToMyEditorLocation()
    player.MoveTo(CityDoor)
    Utility.Wait(4.0)
    player.SetPosition(21900.0, -7584.0, -3550.0)
    player.SetAngle(0.0, 0.0, 68.0)
    Utility.Wait(4.0)
    String row = Known(0x028E18) + "," + Known(0x0FC8A8)
    Say("before,battle," + (BattleOn.IsDisabled() as Int) + "," + (BattleOff.IsDisabled() as Int) + "," + row)
    Picture("the house after the battle, as the stock game leaves it")
    player.MoveTo(OldDoor)
    Utility.Wait(3.0)
    player.SetPosition(-192.0, 500.0, 68.0)
    ObjectReference cupboard = Game.GetForm(0x0C831B) as ObjectReference ; Known only while somebody is there
    Int left = 0
    If cupboard
        cupboard.AddItem(Bone, 3, True)
        left = cupboard.GetItemCount(Bone)
    EndIf
    Say("before,cupboard," + left)
    Keep("fought")
EndFunction

; Is it switched off? For a thing of the stock game that is known only while it is loaded. 9 if it is not known.
Int Function Known(Int number)
    ObjectReference thing = Game.GetForm(number) as ObjectReference
    If thing
        Return thing.IsDisabled() as Int
    EndIf
    Return 9
EndFunction

; Writes down where the player is (1 in the bank, 2 in Severio's house), what he has stolen, his bounty, the wages that
; he carries, whether the watchman and Severio's body are there, which of the staff is in the bank, dead or alive, and
; the books at this moment. Then it saves, before anybody has turned round to him.
;
; The game saves some frames after somebody has asked for it, and this script has to be asleep by then. The next release
; does not have it. If one of its calls is under way in the save, Skyrim gives up at that one: all other calls that were
; under way and all timers are lost, and whatever such a call was made on stays locked for ever.
Function Keep(String title)
    player.AddItem(Bone, 1, True)
    Cell here = player.GetParentCell()
    Cell bank = Branch.VaultBox.GetParentCell()
    String row = title + "," + ((here == bank) as Int + 2 * ((here == OldDoor.GetParentCell()) as Int))
    row += "," + Law.StillMissing + "," + Hold.GetCrimeGold() + "," + Branch.WagesOnTheRoad
    row += "," + ((Law.Deputy.GetParentCell() == bank && !Law.Deputy.IsDisabled()) as Int)
    row += "," + ((OldOwner.IsDead() && OldOwner.GetParentCell() == OldDoor.GetParentCell()) as Int)
    Int i = 0
    While i < Staff.Length
        row += "," + ((Staff[i].GetParentCell() == bank) as Int + 2 * (Staff[i].IsDead() as Int))
        i += 1
    EndWhile
    Say("before,keep," + row)
    Say("before,books," + title + "," + Branch.Statement())
    Game.RequestSave()
    Utility.Wait(6.0) ; Until the file is whole
EndFunction

Function Until(Int day, Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    today = Pass(Branch, GameHour, today, day, hour)
EndFunction
