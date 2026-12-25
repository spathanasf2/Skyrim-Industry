"""The letter and the errand, written as sections 6 and 10 of the specification ask."""
from integration import texts
from integration.esp import ONCE, START, model, numbers, text
WANTED = {"Courier": (0x039F82, b"QUST"), "NoteTaken": (0x0C7A54, b"SNDR"), "Paper": (0x0937A2, b"KYWD"), "NoteInHand": (0x01541B, b"STAT")}
SCRIPTS = ("SIStory", "SILetter", "SITalk", "SIAnswer", "SISpeaker", "SITeller", "SINotice", "SIForgeBook")
class Story:
    def __init__(self, builder, plan=None):
        self.b = builder; builder.learn([{"name": "SIStoryQuest", "id": "860"}, {"name": "SILetter", "id": "861"}])
    def add(self):
        b, p = self.b, self.b.plugin
        title, body = texts.LETTER
        p.add(b"BOOK", 0x861, "SILetter", [(b"OBND", bytes(12)), (b"FULL", text(title)), model(r"Clutter\Books\Note02.nif"), (b"DESC", text(texts.SHEET.format(body).replace("\n", "\r\n"))),
              b.link(b"YNAM", "NoteTaken"), (b"KSIZ", numbers("I", 1)), b.link(b"KWDA", "Paper"), (b"DATA", numbers("BBHiIf", 0, 0, 0, -1, 0, 0)), b.link(b"INAM", "NoteInHand"), (b"CNAM", b"\0")],
              [b.script("SILetter", Story="SIStoryQuest")])
        p.add(b"QUST", 0x860, "SIStoryQuest", [(b"FULL", text("Payday")), (b"DNAM", numbers("HBBII", START | ONCE, 50, 0, 0, 6)), (b"NEXT", b""),
            *(f for i, (number, words) in enumerate(((5, texts.VISIT), (10, texts.ERRAND))) for f in ((b"QOBJ", numbers("H", number)), (b"FNAM", bytes(4)), (b"NNAM", text(words)), (b"QSTA", numbers("ii", i, 0)))),
            (b"ANAM", numbers("I", 2)),
            *(f for i, n in enumerate(("Solveig", "Brokk")) for f in ((b"ALST", numbers("I", i)), (b"ALID", text(n)), (b"FNAM", bytes(4)), b.link(b"ALFR", n), (b"VTCK", bytes(4)), (b"ALED", b"")))],
            [b.script("SIStory", Branch="SIBranchQuest", Courier="Courier", Letter="SILetter")])
