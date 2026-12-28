Scriptname SICrew extends Quest
{Tells the four people of the mine what the books know about them, and puts them where they belong when nobody
can see it. Their packages in the plugin do the rest.

Variable06 of a person says what he does by day: 0 works, 1 waits, 2 looks for food, 3 has left town, 4 begs and
keeps the pickaxe that somebody gave her. Variable07 is 1 while he goes to the inn tonight. People choose a package
again at every full hour, and every fifteen seconds while they are near the player. EvaluatePackage only saves these
seconds.}

SIBranch Property Branch Auto
Actor[] Property People Auto
{The foreman, the hunter, the one who looks for work in the field, and the one who sells her pickaxe. SIBranch has these
four in the same order, and they are told what to do. Behind them come the porter, the clerk, the runner and the guard.
Porter and runner are only put in their places. The other two never leave the bank and find theirs alone.}
ObjectReference[] Property Berths Auto
{A mark beside each bedroll, in the same order. The bedroll is there as long as its mark is.}
Weapon Property Bow Auto
{Belongs to the hunter. He wears it only while he hunts.}
Int[] Property Owners Auto
{Where a package leads: whose it is, by his place in People, the package, a mark there, and how far from it is still
there.}
Package[] Property Plans Auto
ObjectReference[] Property Places Auto
Float[] Property Reaches Auto

Float lookedAt = 0.0
Package[] did ; What each of them was doing at the last look
Float[] died ; The day on which somebody was first found dead

Event OnInit()
    Look()
EndEvent

Event OnUpdateGameTime()
    Look()
EndEvent

; Another try after customers kept the books busy.
Event OnUpdate()
    Look()
EndEvent

; The branch works at full hours. This asks a few minutes later, once for however long the wait was.
Function Look()
    Float now = Utility.GetCurrentGameTime() * 24.0
    RegisterForSingleUpdateGameTime(1.1 - (now - (now as Int)))
    If !did
        did = new Package[8]
        died = new Float[8]
    EndIf
    If !Branch.Refresh() ; In use. Without this the next look would take the gap for a jump of the clock
        RegisterForSingleUpdate(3.0)
        Return
    EndIf
    Bool jumped = now - lookedAt > 1.5
    Bool told = False
    If now > lookedAt ; Whoever has waited longer for the bank comes back with an older hour
        lookedAt = now
    EndIf
    Int i = 0
    While i < People.Length
        If People[i].IsDead()
            Bury(i)
        ElseIf i < 4 && Tell(i, Branch.DayOf(i), Branch.HasSupper(i) as Int)
            told = True
        EndIf
        If jumped ; Hours went by at once, and he may still have the business of the hour before
            People[i].EvaluatePackage()
        EndIf
        i += 1
    EndWhile
    If jumped || told ; They choose a moment later. Settle would still find the old business and give them another hour
        Utility.Wait(1.0)
    EndIf
    i = 0
    While i < People.Length
        If i < 4
            MakeBed(i, jumped)
        EndIf
        Settle(i, jumped)
        i += 1
    EndWhile
EndFunction

; True if that was new to him.
Bool Function Tell(Int who, Int does, Int evening)
    Actor person = People[who]
    Int before = person.GetActorValue("Variable06") as Int
    If (before == does && person.GetActorValue("Variable07") as Int == evening)
        Return False
    EndIf
    person.SetActorValue("Variable06", does)
    person.SetActorValue("Variable07", evening)
    If who == 1 && before != does
        If does == 2 && person.GetItemCount(Bow) > 0 ; The game would make one that he does not have
            person.EquipItem(Bow, True, True)
        Else
            person.UnequipItem(Bow, True, True)
        EndIf
    EndIf
    person.EvaluatePackage()
    Return True
EndFunction

; His bedroll is there unless he has left town or is dead. The books say so of all but the foreman, whose bedroll goes
; with his body. It goes and comes while nobody looks, or after a wait.
Function MakeBed(Int who, Bool jumped)
    ObjectReference berth = Berths[who]
    Bool away = Branch.DayOf(who) == 3 || People[who].IsDisabled()
    If berth.IsDisabled() != away && (jumped || !SIPlace.Near(Game.GetPlayer(), berth, 6000.0))
        If away
            berth.DisableNoWait()
        Else
            berth.EnableNoWait()
        EndIf
    EndIf
EndFunction

; The game never removes the body of somebody who is in an alias, and all eight are. So it lies there for a day and goes
; when nobody looks. A miner's coin has left his pocket at the first count after his death.
Function Bury(Int who)
    Actor person = People[who]
    Float now = Utility.GetCurrentGameTime()
    If died[who] == 0.0
        died[who] = now
    ElseIf now - died[who] >= 1.0 && !person.IsDisabled() && !SIPlace.Near(Game.GetPlayer(), person, 6000.0)
        person.DisableNoWait()
    EndIf
EndFunction

; People whom nobody sees walk their ways too, and can be late. The walk to the inn takes about an hour. Whoever has had
; the same business for an hour and is not there yet is put there, if neither he nor the place can be seen. After a wait
; or a journey the place does not count: the player has only just opened his eyes.
Function Settle(Int who, Bool jumped)
    Actor person = People[who]
    Package does = person.GetCurrentPackage()
    If does != did[who]
        did[who] = does
        If !jumped
            Return
        EndIf
    EndIf
    Int row = Plans.Length - 1
    While row >= 0 && (Owners[row] != who || Plans[row] != does)
        row -= 1
    EndWhile
    If row < 0 || person.IsDead() || SIPlace.Near(person, Places[row], Reaches[row])
        Return
    EndIf
    Actor player = Game.GetPlayer()
    If !SIPlace.Near(player, person, 6000.0) && (jumped || !SIPlace.Near(player, Places[row], 6000.0))
        person.MoveTo(Places[row])
        Apart(who)
        person.EvaluatePackage()
    EndIf
EndFunction

; Several of them can have the same place to go to, and would stand inside one another.
Function Apart(Int who)
    Int other = 0
    While other < who
        If People[other].GetDistance(People[who]) < 20.0
            People[who].MoveTo(People[other], 60.0 * Math.sin(who * 120.0), 60.0 * Math.cos(who * 120.0))
            Return
        EndIf
        other += 1
    EndWhile
EndFunction
