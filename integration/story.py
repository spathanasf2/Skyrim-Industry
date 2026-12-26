"""The letter that the stock courier brings, and the errand "Payday" with its two lines in the journal.

SIStory.psc does the rest. The words are in texts.py. What people say is the business of talk.json.
"""

from integration import texts
from integration.esp import ONCE, START, model, numbers, text


# What the letter shares with the letters of the stock game, and the quest that sends the courier
WANTED = {"Courier": (0x039F82, b"QUST"), "NoteTaken": (0x0C7A54, b"SNDR"), "Paper": (0x0937A2, b"KYWD"),
          "NoteInHand": (0x01541B, b"STAT")}
SCRIPTS = ("SIStory", "SILetter", "SITalk", "SIAnswer", "SISpeaker", "SITeller", "SINotice", "SIForgeBook")
IDS = {"SIStoryQuest": 0x860, "SILetter": 0x861}
# Number of the line in SIStory.psc, its words, and who carries its mark on the compass, wherever he is
GOALS = (5, texts.VISIT, "Solveig"), (10, texts.ERRAND, "Brokk")
MISCELLANEOUS = 6  # The journal shows such a quest line by line, without its name


class Story:
    """Adds the letter and the quest to a branch_plugin.Builder, once everybody in GOALS is known to it."""

    def __init__(self, builder):
        self.builder, self.plugin, self.link = builder, builder.plugin, builder.link
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in IDS.items()])

    def add(self):
        texts.check()
        self.letter()
        self.quest()

    def letter(self):
        """A note that weighs and costs nothing. Its script hears when somebody has read it."""
        title, body = texts.LETTER
        self.plugin.add(b"BOOK", IDS["SILetter"], "SILetter", [
            (b"OBND", bytes(12)), (b"FULL", text(title)), model(r"Clutter\Books\Note02.nif"),
            (b"DESC", text(texts.SHEET.format(body).replace("\n", "\r\n"))), self.link(b"YNAM", "NoteTaken"),
            (b"KSIZ", numbers("I", 1)), self.link(b"KWDA", "Paper"),
            (b"DATA", numbers("BBHiIf", 0, 0, 0, -1, 0, 0)),  # It teaches nothing, which is -1
            self.link(b"INAM", "NoteInHand"), (b"CNAM", b"\0")],
            [self.builder.script("SILetter", Story="SIStoryQuest")])

    def quest(self):
        """Each goal is a line in the journal, with an alias for the person whom it leads to."""
        goals, people = [], []
        for place, (number, words, person) in enumerate(GOALS):
            goals += [(b"QOBJ", numbers("H", number)), (b"FNAM", bytes(4)), (b"NNAM", text(words)),
                      (b"QSTA", numbers("ii", place, 0))]
            people += [(b"ALST", numbers("I", place)), (b"ALID", text(person)), (b"FNAM", bytes(4)),
                       self.link(b"ALFR", person), (b"VTCK", bytes(4)), (b"ALED", b"")]
        self.plugin.add(b"QUST", IDS["SIStoryQuest"], "SIStoryQuest", [
            (b"FULL", text("Payday")), (b"DNAM", numbers("HBBII", START | ONCE, 50, 0, 0, MISCELLANEOUS)),
            (b"NEXT", b""), *goals, (b"ANAM", numbers("I", len(GOALS))), *people],
            [self.builder.script("SIStory", Branch="SIBranchQuest", Courier="Courier", Letter="SILetter")])
