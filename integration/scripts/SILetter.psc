Scriptname SILetter extends ObjectReference
{On the letter from the bank. Works as the stock letter from Constance Michel: a book in the
courier's bag that tells its quest when it has been read.}

SIStory Property Story Auto

Event OnRead()
    Story.Read()
EndEvent
