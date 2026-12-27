Scriptname SIStreet extends Quest
{Tells the parts of the mod that show the land that it has new numbers. SIFabricClock calls News() once after every
evening, every absence and every load. A part only makes a note of it and does its work a moment later, each at a moment
of its own. So nobody holds up the clock, and nobody the others.}

SIWares Property Wares Auto Hidden
{Hidden like the other two, because the land can be built without them. A test says when one is forgotten.}
SIRooms Property Rooms Auto Hidden
SIUsher Property Usher Auto Hidden

Function News()
    If Wares
        Wares.News()
    EndIf
    If Rooms
        Rooms.News()
    EndIf
    If Usher
        Usher.News()
    EndIf
EndFunction
