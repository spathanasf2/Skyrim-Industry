Scriptname SIAnswer extends TopicInfo Hidden
{On every answer that does something. The game finds these functions by their numbers, which talk.json names.
The person who speaks comes with the call.}

Function Fragment_0(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).Account()
EndFunction

Function Fragment_1(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).Books()
EndFunction

Function Fragment_2(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskWork()
EndFunction

Function Fragment_3(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).Carry()
EndFunction

Function Fragment_4(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskKeep()
EndFunction

Function Fragment_5(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskLittle()
EndFunction

Function Fragment_6(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskHouse()
EndFunction

Function Fragment_7(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).Repay()
EndFunction

Function Fragment_8(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).Rescue()
EndFunction

Function Fragment_9(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskForeman()
EndFunction

Function Fragment_10(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GiveAll()
EndFunction

Function Fragment_11(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GiveHalf()
EndFunction

Function Fragment_12(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskName()
EndFunction

Function Fragment_13(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskMiner(akSpeakerRef as Actor)
EndFunction

Function Fragment_14(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskLife(akSpeakerRef as Actor)
EndFunction

Function Fragment_15(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskGuard()
EndFunction

Function Fragment_16(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskRunner()
EndFunction

Function Fragment_17(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskPorter()
EndFunction

Function Fragment_18(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskSmith()
EndFunction

Function Fragment_19(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskCaptain()
EndFunction

Function Fragment_20(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskInn()
EndFunction

Function Fragment_21(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskShop()
EndFunction

Function Fragment_22(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GiveFood(akSpeakerRef as Actor)
EndFunction

Function Fragment_23(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GivePickaxe(akSpeakerRef as Actor)
EndFunction

Function Fragment_24(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskWrong()
EndFunction

Function Fragment_25(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GiveCoin(akSpeakerRef as Actor)
EndFunction

Function Fragment_26(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskGift()
EndFunction

Function Fragment_27(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).BuyPickaxe()
EndFunction

Function Fragment_28(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).GiveOwed()
EndFunction

Function Fragment_29(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).HearOfBank()
EndFunction

Function Fragment_30(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).HearOfClerk()
EndFunction

Function Fragment_31(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).HearOfShort()
EndFunction

Function Fragment_32(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).HearOfShelf()
EndFunction

Function Fragment_33(ObjectReference akSpeakerRef)
    (GetOwningQuest() as SITalk).AskOwner()
EndFunction
