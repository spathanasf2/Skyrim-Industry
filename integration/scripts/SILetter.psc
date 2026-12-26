Scriptname SILetter extends ObjectReference
{On the letter from the bank. The stock letter from Constance Michel works the same way: a book in the
courier's bag that tells its quest when it has been read.}

SIStory Property Story Auto

Event OnRead()
    Story.Read()
EndEvent
