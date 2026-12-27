Scriptname SIRooms extends Quest
{Rooms over the shops and under the roofs of Whiterun and Riften. The fewer homes of a town somebody lives in, the more
of these rooms have boards before their windows. Light, a lamp and bedding belong to the others.

Each room has one unseen mark. Everything there follows that mark or its opposite, so this only switches marks. A room
never changes before somebody's eyes. It waits until the player is indoors, elsewhere, or has turned away from it.}

GlobalVariable[] Property Homes Auto
{For each town the homes in which somebody lives. The land counts them every evening.}
Int[] Property First Auto
{For each town the place of its first mark, and at the end how many marks there are.}
ObjectReference[] Property Marks Auto
{In each town in the order in which the rooms empty.}
Int[] Property Few Auto
{For each mark: with so many homes, or fewer, nobody lives in this room.}
Int[] Property Full Auto
{For each town the homes of a full one. It lets every room.}
GlobalVariable Property Boards Auto
{Whoever has another mod that moves these houses can set it to 0. Then no boards hang in the air.}

; Called after every evening, every absence and every load. Returns at once, so that nobody has to wait for the rooms.
Function News()
    RegisterForSingleUpdate(0.2)
EndFunction

Event OnUpdate()
    Int left = 0
    Int town = 0
    While town < Homes.Length
        left += Go(town)
        town += 1
    EndWhile
    If left > 0
        RegisterForSingleUpdate(15.0)
    EndIf
EndEvent

; Brings the rooms of a town in line with its homes. Returns how many are in sight and have to wait.
Int Function Go(Int town)
    Int lived = Homes[town].GetValueInt()
    If lived <= 0
        Return 0 ; The land has not said anything yet
    ElseIf Boards.GetValueInt() == 0
        lived = 9999
    EndIf
    ; Indoors the player has no world, and a mark that is not loaded has none either. So ask for the room first
    Actor player = Game.GetPlayer()
    Cell here = player.GetParentCell()
    Bool indoors = here && here.IsInterior()
    WorldSpace outside = player.GetWorldSpace()
    Int left = 0
    Int i = First[town]
    While i < First[town + 1]
        ObjectReference mark = Marks[i]
        Bool empty = mark.IsDisabled()
        ; Somebody moves in again two homes later. Or one family that comes and goes would move the boards every week
        If (!empty && lived <= Few[i]) || (empty && (lived >= Few[i] + 2 || lived >= Full[town]))
            If !indoors && mark.GetWorldSpace() == outside && !Behind(mark, player)
                left += 1
            ElseIf empty
                mark.EnableNoWait()
            Else
                mark.DisableNoWait()
            EndIf
        EndIf
        i += 1
    EndWhile
    Return left
EndFunction

; More than about 100 degrees away from where the player looks.
Bool Function Behind(ObjectReference mark, Actor player)
    Float x = mark.GetPositionX() - player.GetPositionX()
    Float y = mark.GetPositionY() - player.GetPositionY()
    Float turn = player.GetAngleZ()
    Return x * Math.Sin(turn) + y * Math.Cos(turn) < -0.17 * Math.Sqrt(x * x + y * y)
EndFunction
