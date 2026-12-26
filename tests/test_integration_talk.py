"""Conversations from an invented plan, in the invented game of the people's tests, so that they run anywhere."""

import json
import struct
from struct import pack
import unittest
import wave
from io import BytesIO

from counter_plugin import _z as z
from integration import branch_plugin, esp, people, talk
from integration.branch_plugin import Builder
from integration.esp import Form, condition
from records import DELETED
from tests.test_integration_branch_plugin import SITE
from tests.test_integration_esp import official_file, replace, u32
from tests.test_integration_people import (FACE, GAME, LASTING, PLAN as CREW, VOICE, FinishedMod, Village, archive,
                                           donor, edit, game)


AGREES, REGRETS, THANKS, PROMISES = 0x860, 0x861, 0x862, 0x863
SMITH, SMITHY, HAMMER, ROUGH, VOICES = 0x826, 0x870, 0x871, 0x872, 0x873
SHARED, NEWS, SECRET, TOWN, STORY = 0x880, 0x881, 0x882, 0x883, 0x884
STOCK = {**GAME, ROUGH: (b"VTYP", [(b"EDID", z("RoughVoice"))], 0),
         VOICES: (b"FLST", [(b"LNAM", u32(VOICE)), (b"LNAM", u32(ROUGH))], 0),
         SMITH: (b"NPC_", [(b"ACBS", bytes(24)), (b"VTCK", u32(ROUGH))], 0),
         SMITHY: (b"ACHR", [(b"NAME", u32(SMITH))], LASTING), HAMMER: (b"REFR", [(b"NAME", u32(0x777))], LASTING),
         # The town's quest starts by itself, and the story later. Lines for sharing are there in any case
         TOWN: (b"QUST", [(b"DNAM", u32(0x11, 0, 0))], 0), STORY: (b"QUST", [(b"DNAM", u32(0x100, 0, 0))], 0),
         SHARED: (b"DIAL", [(b"QNAM", u32(STORY)), (b"SNAM", b"IDAT")], 0), AGREES: (b"INFO", [], 0),
         REGRETS: (b"INFO", [], 0), NEWS: (b"DIAL", [(b"QNAM", u32(TOWN)), (b"SNAM", b"CUST")], 0),
         THANKS: (b"INFO", [], 0), SECRET: (b"DIAL", [(b"QNAM", u32(STORY)), (b"SNAM", b"CUST")], 0),
         PROMISES: (b"INFO", [], 0)}
PLAN = {
    "_": "Nobody has ever said any of this",
    "globals": [{"name": "SILoaves", "id": "B10"}, {"name": "SILate", "id": "B11"}],
    "lines": {"agrees": "000860", "regrets": "000861"},
    "quests": [
        {"name": "SITalk", "id": "B20", "priority": 35, "keeper": "SIKeeper",
         "scripts": {"SITalk": {"Branch": "SIBranchQuest", "Loaves": "SILoaves", "Remark": "SIRemark"}},
         "speakers": [{"name": "Orla", "placed": "Orla", "alias": 0, "voice": "SoftVoice"},
                      {"name": "Smith", "placed": "000870", "alias": 3}],
         "topics": [{"name": "SIHello", "id": "B30", "kind": "greeting", "answers": [
             {"id": "B50", "line": "agrees", "who": ["Orla"], "when": [["GetGlobalValue", "SILate", "==", 0]],
              "hours": 2}]}],
         "branches": [
             {"name": "SIBread", "id": "B40", "topics": [
                 {"name": "SIAskBread", "id": "B31", "says": "Do you have bread?", "priority": 70, "who": ["Orla"],
                  "answers": [
                      {"id": "B51", "line": "regrets", "when": [["GetGlobalValue", "SILoaves", "==", 0]],
                       "flags": ["goodbye", "once"]},
                      {"id": "B52", "line": "agrees", "says": "I hear you have <Global=SILoaves> loaves.",
                       "when": [["GetItemCount", "Gold", ">=", 5, "Player"]], "then": ["SITakeOne", "SITakeAll"]},
                      {"id": "B53", "line": "000862", "goes_on": "SITakeOne", "begin": "SIAnswer.Fragment_1"}]},
                 {"name": "SITakeOne", "id": "B32", "says": "One, please.", "answers": [
                     {"id": "B54", "line": "agrees", "end": "SIAnswer.Fragment_0"}]},
                 {"name": "SITakeAll", "id": "B33", "says": "All <Global=SILoaves>, please.", "answers": [
                     {"id": "B55", "words": [["That is a lot.", 1.5], ["Here.", 0.5]], "who": ["Orla"]}]}]},
             {"name": "SIRemarks", "id": "B41", "offer": "never", "topics": [
                 {"name": "SIRemark", "id": "B34", "answers": [
                     {"id": "B56", "line": "agrees", "flags": ["random"]},
                     {"id": "B57", "line": "regrets", "flags": ["random", "last"]}]}]}]},
        {"name": "SIGossip", "id": "B21", "when": [["GetIsVoiceType", "000802", "==", 1]], "branches": [
            {"name": "SIRumors", "id": "B42", "topics": [
                {"name": "SIAskNews", "id": "B35", "kind": "rumor", "answers": [{"id": "B58", "line": "agrees"}]}]}]}]}


class Tavern(Village):
    def build(self, change=lambda plan: None, stock=STOCK, damage=None, packed=True):
        """The finished file, after a change to a copy of the plan. damage changes the finished records, and packed
        tells whether the recordings come into the package."""
        plan = json.loads(json.dumps(PLAN))
        change(plan)
        skyrim = self.data / "Skyrim.esm"
        skyrim.write_bytes(game(stock))
        found = branch_plugin.stock(self.data, SITE, {**people.wanted(CREW), **talk.wanted(plan)})
        builder = Builder(SITE, found)
        crew, words = people.People(builder, CREW), talk.Talk(builder, plan)
        builder.build()
        crew.add()
        words.add()
        self.recordings, data = words.recordings, builder.plugin.data()
        if damage:
            found = esp.load(data)
            damage({record.id & 0xFFFFFF: record for record in found.records})
            data = esp.dump(found)
        self.found = {record.id & 0xFFFFFF: record for record in talk.check(
            data, skyrim, self.recordings if packed else ()).records}
        self.seq = builder.plugin.start_list()
        return data


class PlanTests(Tavern):
    def setUp(self):
        super().setUp()
        self.build()

    def conditions(self, number):
        return [esp.read_condition(payload) for tag, payload in self.found[number].fields if tag == b"CTDA"]

    def test_topics_and_branches_have_the_official_fields(self):
        quest, branch = u32(0x01000B20), u32(0x01000B40)
        self.assertEqual(self.found[0xB40].fields, [
            (b"EDID", z("SIBread")), (b"QNAM", quest), (b"TNAM", bytes(4)), (b"DNAM", u32(1)),
            (b"SNAM", u32(0x01000B31))])
        self.assertEqual(self.found[0xB31].fields, [
            (b"EDID", z("SIAskBread")), (b"FULL", z("Do you have bread?")), (b"PNAM", pack("<f", 70)),
            (b"BNAM", branch), (b"QNAM", quest), (b"DATA", bytes(4)), (b"SNAM", b"CUST"), (b"TIFC", u32(3))])
        self.assertEqual(self.found[0xB30].fields, [
            (b"EDID", z("SIHello")), (b"PNAM", pack("<f", 50)), (b"QNAM", quest), (b"DATA", b"\0\7\x4f\0"),
            (b"SNAM", b"HELO"), (b"TIFC", u32(1))])
        self.assertEqual((self.found[0xB41].first(b"DNAM"), self.found[0xB35].first(b"DATA")), (u32(0), b"\0\0\2\0"))

    def test_answers_have_the_official_fields_and_follow_each_other(self):
        asks = [condition("GetIsID", Form(0x01000B09)), condition("GetItemCount", Form(0xF), ">=", 5, of=Form(0x14))]
        self.assertEqual(self.found[0xB52].fields, [
            (b"ENAM", bytes(4)), (b"PNAM", u32(0x01000B51)), (b"CNAM", b"\0"), (b"TCLT", u32(0x01000B32)),
            (b"TCLT", u32(0x01000B33)), (b"DNAM", u32(AGREES)), *asks,
            (b"RNAM", z("I hear you have <Global=SILoaves> loaves."))])
        self.assertEqual(self.found[0xB55].fields, [
            (b"ENAM", bytes(4)), (b"PNAM", bytes(4)), (b"CNAM", b"\0"),
            (b"TRDT", pack("<IIIB3xIB3x", 0, 50, 0, 1, 0, 1)), (b"NAM1", z("That is a lot.")), (b"NAM2", b"\0"),
            (b"NAM3", b"\0"), (b"TRDT", pack("<IIIB3xIB3x", 0, 50, 0, 2, 0, 1)), (b"NAM1", z("Here.")),
            (b"NAM2", b"\0"), (b"NAM3", b"\0"), asks[0]])
        groups = {number: record.groups[-1] for number, record in self.found.items() if record.kind == b"INFO"}
        self.assertEqual([number for number, (_, topic) in groups.items() if topic == 0x01000B31],
                         [0xB51, 0xB52, 0xB53])
        flags = {number: struct.unpack("<HH", self.found[number].first(b"ENAM")) for number in groups}
        self.assertEqual(flags, {0xB50: (0, 5461), 0xB51: (5, 0), 0xB52: (0, 0), 0xB53: (0x40, 0), 0xB54: (0, 0),
                                 0xB55: (0, 0), 0xB56: (2, 0), 0xB57: (0x22, 0), 0xB58: (0, 0)})

    def test_everybody_answers_for_himself(self):
        orla, smith = Form(0x01000B09), Form(SMITH)
        both = [("GetIsID", orla, "==", 1, None, 0, True), ("GetIsID", smith, "==", 1, None, 0, False)]
        self.assertEqual(self.conditions(0xB20), both)
        self.assertEqual(self.conditions(0xB54), [])  # Whoever speaks in this quest
        self.assertEqual(self.conditions(0xB53), [("GetIsID", orla, "==", 1, None, 0, False)])  # As for the topic
        self.assertEqual(self.conditions(0xB21), [("GetIsVoiceType", Form(VOICE), "==", 1, None, 0, False)])

    def test_quest_starts_by_itself_and_lists_what_the_sentences_show(self):
        quest = self.found[0xB20]
        self.assertEqual(quest.first(b"DNAM"), pack("<HBBII", 0x111, 35, 0, 0, 0))
        self.assertEqual([payload for tag, payload in quest.fields if tag == b"QTGL"], [u32(0x01000B10)])
        self.assertEqual(self.seq, u32(0x01000800, 0x01000B20, 0x01000B21))
        self.assertEqual([payload for tag, payload in quest.fields if tag in (b"ALST", b"ALID", b"FNAM", b"ALFR")],
                         [u32(0), z("Orla"), u32(0x292), u32(0x01000B0A), u32(3), z("Smith"), u32(0x292), u32(SMITHY)])
        attached = esp.read_scripts(b"QUST", quest.first(b"VMAD"))
        self.assertEqual(attached.scripts[0].properties, {
            "Branch": Form(0x01000800), "Loaves": Form(0x01000B10), "Remark": Form(0x01000B34)})
        self.assertEqual([(alias.number, rows) for alias, rows in attached.aliases],
                         [(0, [esp.Script("SIKeeper")]), (3, [esp.Script("SIKeeper")])])

    def test_answers_call_functions(self):
        for number, events, function in ((0xB53, 1, "Fragment_1"), (0xB54, 2, "Fragment_0")):
            attached = esp.read_scripts(b"INFO", self.found[number].first(b"VMAD"))
            self.assertEqual(attached.fragments, esp.Fragments("SIAnswer", events, [((1,), "SIAnswer", function)]))
            self.assertEqual(attached.scripts, [esp.Script("SIAnswer")])

    def test_texts_of_our_own_are_silent_for_as_long_as_the_plan_says(self):
        """Without a file the game waits much longer. Here only Orla says such texts."""
        file = "Sound/Voice/SkyrimIndustry.esp/SoftVoice/SITalk_SITakeAll_00000B55_{}.wav"
        self.assertEqual(list(self.recordings), [file.format(1), file.format(2)])
        for data, seconds in zip(self.recordings.values(), (1.5, 0.5)):
            with wave.open(BytesIO(data)) as sound:
                self.assertEqual((sound.getnchannels(), sound.getsampwidth(), sound.getframerate()), (1, 2, 8000))
                self.assertEqual(sound.getnframes() / 8000, seconds)
                self.assertFalse(any(sound.readframes(sound.getnframes())))
            self.assertEqual(struct.unpack("<4xI20xIHH", data[:36]), (len(data) - 8, 16000, 2, 16))  # Sizes and speed

    def test_long_names_are_cut_as_the_game_cuts_them(self):
        for quest, topic, expected in (
                ("SITalk", "SIAskAboutBread", "SITalk_SIAskAboutBread"),  # 21 letters
                ("SITalkOfTheTown", "SIAskBread", "SITalkOfTheTown_SIAskBread"),  # Exactly 25
                ("SITalkOfTheTown", "SIAskCandle", "SITalkOfTh_SIAskCandle"),  # One more
                ("SITalkOfTheTown", "SIAskAboutTheBread", "SITalkOfTh_SIAskAboutTheBr"),
                ("SITalkTown", "SIAskAboutTheBread", "SITalkTown_SIAskAboutTheBr"),
                ("SITalkTowns", "SIAskAboutTheBread", "SITalkTown_SIAskAboutTheBr"),
                ("SITalk", "SIAskAboutTheBreadOfTheDay", "SITalk_SIAskAboutTheBreadO")):
            self.assertEqual(talk.voice_file("Mine.esp", quest, topic, 0x01000B55, "Soft", 2),
                             f"Sound/Voice/Mine.esp/Soft/{expected}_00000B55_2.wav")


class MistakeTests(Tavern):
    """Each of these would be silent in the game, or somebody else would talk."""

    def refuse(self, name, reason, change=lambda plan: None, **more):
        with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
            self.build(change, **more)

    def test_the_plan_itself_is_sound(self):
        self.build()

    def test_answers_that_say_nothing_or_too_much(self):
        length = "has texts of 1 to 150 letters"
        self.build(edit("B55", words=[["x", 1], ["x" * 150, 1]]))
        for name, reason, change in (
                ("words and a line", "an answer shares a line or has texts", edit("B51", words=[["Yes.", 1]])),
                ("neither", "B51: an answer shares a line or has texts", edit("B51", "line")),
                ("an empty text", length, edit("B55", words=[["", 1]])),
                ("a long text", length, edit("B55", words=[["x" * 151, 1]])),
                ("a text without its time", r"given as \[text, seconds\]", edit("B55", words=["Yes."])),
                ("a text with two times", r"given as \[text, seconds\]", edit("B55", words=[["Yes.", 1, 2]])),
                ("a text for no time", r"given as \[text, seconds\]", edit("B55", words=[["Yes.", 0]])),
                ("the time before the text", "^SITalk: SIBread: SITakeAll: B55: ", edit("B55", words=[[1, "Yes."]])),
                ("a text without a voice", "B55: needs the voice of Smith", edit("B55", who=["Smith"])),
                *((f"{figure} in an answer", "B55: the game fills in figures in the player's sentences only",
                   edit("B55", words=[[f"Only {figure}.", 1]]))
                  for figure in ("<Global=SILoaves>", "<SILoaves>", "%.0f")),
                ("a line that is not there", "missing form 000008FF", edit("B51", line="0008FF")),
                ("a line that is a person", "wrong sort of record", edit("B51", line="000820")),
                ("a line with an unknown name", "B51: nothing is called smiles", edit("B51", line="smiles")),
                ("a link to a missing topic", "B53: nothing is called SITakeTwo", edit("B53", goes_on="SITakeTwo")),
                ("a link to a topic without a number", "B52: SITakeOne has no id", edit("SITakeOne", "id")),
                ("a link to something else", "wrong sort of record", edit("B53", goes_on="SIBread")),
                ("a choice that goes on by itself", "goes on or lets the player choose",
                 edit("B53", then=["SITakeAll"])),
                ("an unknown flag", "an answer can be goodbye", edit("B51", flags=["rude"])),
                ("more than a day", "rests for 24 hours at most", edit("B51", hours=25)),
                ("somebody who does not speak here", "B51: Una does not speak in this quest", edit("B51", who=["Una"])),
                ("a condition on something else", "wrong sort of record",
                 edit("B51", when=[["GetGlobalValue", "SITalk", "==", 1]])),
                ("a condition on nothing", "B51: nothing is called SIBreadPrice",
                 edit("B51", when=[["GetGlobalValue", "SIBreadPrice", "==", 1]])),
                ("a misspelled key", "B51: got an unexpected keyword argument 'sayz'", edit("B51", sayz="Bread?"))):
            self.refuse(name, reason, change)

    def test_sentences_that_the_player_would_not_understand(self):
        def asks(*without, **changes):
            return edit("SIAskBread", *without, **changes)

        shows = "Do you have <Global=SILoaves>?"
        for name, reason, change in (
                ("too long", "SIAskBread: a sentence of the player has 1 to 80 letters, not 81", asks(says="x" * 81)),
                ("empty", "has 1 to 80 letters, not 0", asks(says="")),
                ("blank", "has 1 to 80 letters, not 0", asks(says="  ")),
                *((f"a figure written as {figure}", "a figure is written as <Global=Name>, not as in: ",
                   asks(says=f"Do you have {figure}?"))
                  for figure in ("<Global=SILoaves", "Global=SILoaves>", "<SILoaves>", "<Global:SILoaves>", "%.0f")),
                ("too long before one answer", "B52: a sentence of the player", edit("B52", says="x" * 81)),
                ("a figure that nobody knows", "SITalk: nothing is called SIBuns", asks(says="No <Global=SIBuns>?")),
                ("a fraction", "SIAskBread shows SILoaves, which is a fraction",
                 lambda plan: (asks(says=shows)(plan), edit("SILoaves", kind="f")(plan))),
                ("nothing at all", "SIBread would show the player an empty line", asks("says"))):
            self.refuse(name, reason, change)

        def one_each(plan):  # Each answer has its own sentence, so the topic needs none
            for number in ("B51", "B52", "B53"):
                edit(number, says="Bread?")(plan)
            asks("says")(plan)

        self.build(asks(says=shows))
        self.build(asks(says="x"))
        self.build(asks(says="x" * 80))
        self.build(one_each)
        self.build(lambda plan: (asks("says")(plan), edit("SIBread", offer="at once")(plan)))

    def test_figures_that_stay_as_they_were(self):
        """The game shows the quest's own copies. Only a script can renew them."""
        def bare(**more):
            """One subject with a figure and without any script, unless more keys of its answer bring one."""
            def change(plan):
                quest = plan["quests"][0]
                del quest["keeper"], quest["scripts"]
                quest["speakers"] = [{"name": "Orla", "placed": "Orla"}]
                quest["branches"] = [{"name": "SIBread", "id": "B40", "topics": [
                    {"name": "SIAskBread", "id": "B31", "says": "Any of the <Global=SILoaves>?",
                     "answers": [{"id": "B51", "line": "agrees", **more}]}]}]
            return change

        self.refuse("no script", "SITalk shows figures that no script renews", bare())
        self.build(bare(end="SIAnswer.Fragment_0"))  # It gets the quest from the answer
        self.build(lambda plan: (bare()(plan), edit("SIGossip", scripts={"SINews": {"Talk": "SITalk"}})(plan)))

    def test_topics_that_never_come_up(self):
        for name, reason, change in (
                ("an answer that no longer leads there", "SITakeAll never comes up", edit("B52", then=["SITakeOne"])),
                ("the wrong topic at the beginning", "SIAskBread never comes up",
                 edit("SIBread", topics=PLAN["quests"][0]["branches"][0]["topics"][::-1])),
                ("a subject that is never offered", "SIAskBread never comes up", edit("SIBread", offer="never")),
                ("a remark that no script knows", "SIRemark never comes up", edit("SITalk", scripts={}))):
            self.refuse(name, reason, change)

    def test_choices_without_a_sentence(self):
        self.refuse("no sentence", "SIAskBread has INFO 01000B52, which offers SITakeOne without a sentence",
                    edit("SITakeOne", "says"))
        for change in (edit("B54", says="One."),  # The answer has one, or an answer goes on there by itself
                       edit("B52", then=["SITakeAll"])):
            self.build(lambda plan: (edit("SITakeOne", "says")(plan), change(plan)))

    def test_answers_that_never_have_their_turn(self):
        def before(*, who, then, **more):
            """An answer ahead of the one that agrees, and who gives that one."""
            return edit("SITakeOne", answers=[{"id": "B5A", "line": "regrets", "who": who, **more},
                                              {"id": "B54", "line": "agrees", "who": then}])

        never, orla, smith = "SITakeOne has INFO 01000B54, which never has its turn", ["Orla"], ["Smith"]
        for name, change in {
                "the same person": before(who=orla, then=orla), "everybody": before(who=[], then=orla),
                "all at once": before(who=[], then=[]), "each of them": before(who=["Smith", "Orla"], then=[])}.items():
            self.refuse(name, never, change)
        for name, change in {
                "another person": before(who=orla, then=smith), "one of two": before(who=orla, then=[]),
                "once": before(who=orla, then=orla, flags=["once"]),
                "after a rest": before(who=orla, then=orla, hours=1),
                "by chance": before(who=orla, then=orla, flags=["random"]),
                "on a condition": before(who=orla, then=orla, when=[["GetDead", "==", 0]])}.items():
            with self.subTest(name):
                self.build(change)
        two = [{"id": "B58", "line": "agrees"}, {"id": "B59", "line": "regrets"}]
        self.refuse("anybody", "SIAskNews has INFO 01000B59, which never has its turn", edit("SIAskNews", answers=two))

    def test_talk_that_belongs_to_nobody_or_nowhere(self):
        def speakers(*rows):
            return edit("SITalk", speakers=list(rows))

        orla, smith = PLAN["quests"][0]["speakers"]
        for name, reason, change in (
                ("nobody in particular", "SIGossip: everybody in the game would say this", edit("SIGossip", "when")),
                ("a speaker who is a hammer", "000871 is a REFR", speakers(orla, dict(smith, placed="000871"))),
                ("a speaker who is furniture", "Orla: Oven is nobody", speakers(dict(orla, placed="Oven"))),
                ("a speaker by her record", "Orla: SIBaker is nobody", speakers(dict(orla, placed="SIBaker"))),
                ("somebody twice", "Orla: speaks twice", speakers(orla, dict(orla, alias=1))),
                ("two with one alias", "each alias needs a number of its own", speakers(orla, dict(smith, alias=0))),
                ("a keeper without an alias", "needs the number of an alias", speakers(dict(orla, alias=None))),
                ("an alias without a keeper", "needs the number of an alias", edit("SITalk", "keeper")),
                ("a branch without a topic", "SIBread: needs a topic", edit("SIBread", topics=[])),
                ("a topic without an answer", "SITakeOne has no answer", edit("SITakeOne", answers=[])),
                ("a greeting in a branch", "SITakeOne: exactly these topics", edit("SITakeOne", kind="greeting")),
                ("a subject without a branch", "SIHello: exactly these topics", edit("SIHello", "kind")),
                ("an unknown kind", "SIHello: exactly these topics", edit("SIHello", kind="song")),
                ("an unknown offer", "a branch is offered in one of these ways", edit("SIBread", offer="now")),
                ("the same number twice", "already used", edit("B52", id="B51")),
                ("the same name twice", "used twice", edit("SITakeOne", name="SITakeAll")),
                ("a name of somebody", "used twice", edit("SITakeOne", name="Orla"))):
            self.refuse(name, reason, change)

    def test_lines_that_a_voice_has_not_recorded(self):
        """Orla has the voice of the one whose face she borrows, and the smith one of his own."""
        def voices(soft, rough):
            folder = r"sound\voice\skyrim.esm"
            files = {f"{folder}\\{name}": [f"Quest_Topic_{line:08X}_1.fuz" for line in lines]
                     for name, lines in (("softvoice", soft), ("roughvoice", rough))}
            others = {r"sound\voice\another.esm\roughvoice": [f"Quest_Topic_{REGRETS:08X}_1.fuz"],
                      folder + r"\noise": ["quest_filename_1.fuz"]}
            (self.data / "Skyrim - Voices_xx0.bsa").write_bytes(archive(files | others))

        lines = AGREES, REGRETS, THANKS
        voices(lines, (AGREES, REGRETS))
        self.build()  # The smith gives thanks nowhere
        voices((AGREES, REGRETS), lines)
        self.refuse("a line for her alone", "INFO 01000B53 needs 00000862 from the voice softvoice, which has not")
        voices(lines, (AGREES,))
        self.refuse("a line for everybody", "INFO 01000B57 needs 00000861 from the voice roughvoice")
        self.build(edit("B57", who=["Orla"]))
        for borrows in (1, 2):  # His voice comes with somebody else's face, but not with other habits
            smith = donor("Smith", (b"TPLT", u32(FACE)), borrows=borrows, voice=ROUGH)
            stock = {**STOCK, SMITH: (b"NPC_", smith, 0)}
            if borrows == 1:
                self.build(stock=stock)
            else:
                self.refuse("a voice of his own", "from the voice roughvoice", stock=stock)

        def gossip(plan):
            """Regrets from everybody who has this voice, and nothing else."""
            edit("SIGossip", when=[["GetIsVoiceType", f"{form:06X}", "==", 1]])(plan)
            edit("B58", line="regrets")(plan)
            del plan["quests"][0]

        voices((AGREES,), lines)
        for form in (VOICE, VOICES):  # Alone or in a list
            self.refuse(form, "INFO 01000B58 needs 00000861 from the voice softvoice", gossip)
        form = ROUGH
        self.build(gossip)

    def test_lines_that_nobody_can_be_sure_of(self):
        """Whoever is asked by faction alone may have any voice."""
        reason = "INFO 01000B58 may come from anybody. Name the speakers, or a voice"
        for asks in (["GetInFaction", "000805", "==", 1], ["GetIsVoiceType", "000802", "==", 0],
                     ["GetIsVoiceType", "000802", "==", 1, "Player"]):
            self.refuse(asks, reason, edit("SIGossip", when=[asks]))
        self.build(lambda plan: (edit("SIGossip", when=[["GetInFaction", "000805", "==", 1]])(plan), edit(
            "B58", when=[["GetIsVoiceType", "000802", "==", 1]])(plan)))  # The answer itself can say it

    def test_lines_that_the_game_has_not_read_yet(self):
        """Read in SkyrimSE.exe: it drops the answers of a quest that starts later, and then our link to one of them."""
        self.refuse("a line of the story", "INFO 01000B53 shares 00000863, which belongs to a quest that does not",
                    edit("B53", line="000863"))
        self.build(edit("B53", line="000860"))  # For sharing, although the same quest holds it

    def test_words_of_our_own_need_their_recording(self):
        """Without one they stay for nine seconds."""
        reason = "INFO 01000B55 needs 01000B55 from the voice softvoice, which has not recorded it"
        self.refuse("another voice", reason, edit("Orla", voice="SoftVoices"))
        self.build(edit("Orla", voice="SOFTVOICE"))
        self.refuse("forgotten files", reason, packed=False)

        def share(rows):
            """An answer can share our own line, too. Then it needs the same voice."""
            replace(rows[0xB57], b"DNAM", u32(0x01000B55))

        self.build(edit("B57", who=["Orla"]), damage=share)
        self.refuse("somebody else's words", "INFO 01000B57 needs 01000B55 from the voice roughvoice", damage=share)

    def test_damage_to_the_finished_file(self):
        def field(number, tag, payload):
            return lambda rows: replace(rows[number], tag, payload)

        words = [(b"TRDT", pack("<IIIB3xIB3x", 0, 50, 0, 1, 0, 1)), (b"NAM1", z("Yes."))]
        for name, reason, damage in (
                ("a wrong count of answers", "counts 2 answers and has 3", field(0xB31, b"TIFC", u32(2))),
                ("answers in another order", "INFO 01000B52, which does not follow the answer before it",
                 field(0xB52, b"PNAM", u32(0x01000B53))),
                ("a topic of another branch", "SIBread begins with a topic that is not its own",
                 field(0xB31, b"BNAM", u32(0x01000B41))),
                ("a topic of another quest", "SIRumors begins with a topic that is not its own",
                 field(0xB35, b"QNAM", u32(0x01000B20))),
                ("a topic without a quest", "SITakeOne belongs to no quest", field(0xB32, b"QNAM", None)),
                ("a branch that is a quest", "wrong sort of record", field(0xB31, b"BNAM", u32(0x01000B20))),
                ("a branch that begins with nothing", "missing form 010008AA", field(0xB40, b"SNAM", u32(0x010008AA))),
                ("no way to go on", "INFO 01000B53, which goes on to nothing", field(0xB53, b"TCLT", None)),
                ("a figure that is not listed", "SILoaves, which its quest does not list", field(0xB20, b"QTGL", None)),
                ("words beside a line", "needs either words or a line", lambda rows: rows[0xB51].fields.extend(words)),
                ("neither words nor a line", "needs either words or a line", field(0xB51, b"DNAM", None))):
            self.refuse(name, reason, damage=damage)

    def test_the_first_topic_may_be_any_of_the_branch(self):
        self.build(edit("B54", then=["SIAskBread"]), damage=lambda rows: replace(rows[0xB40], b"SNAM", u32(0x01000B32)))


class FinishedTalkTests(FinishedMod):
    """talk.json in the finished mod, compared with the recordings of the installed game."""

    def test_the_plan_of_the_mod_fits_the_installed_game(self):
        talk.check(self.build(talk), self.SKYRIM)

    def test_mistakes_that_only_the_installed_game_shows(self):
        for name, reason, line in (
                ("a line that is not there", "missing form 00FFFFF0", "FFFFF0"),
                ("a coin", "0000000F .*wrong sort", "00000F"),
                ("what a miner has recorded", "INFO 01000B93 needs 00066257 from the voice femaleeven", "066257")):
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                talk.check(self.build(talk, edit("B93", line=line)), self.SKYRIM)  # The clerk's greeting


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class OfficialTalkTests(unittest.TestCase):
    """The talk of a stock file comes out the same, as far as it uses what talk.py has."""

    @classmethod
    def setUpClass(cls):
        cls.records = [record for record in esp.load(official_file().read_bytes()).records
                       if record.version == esp.VERSION and not record.flags & DELETED]

    def number(self, record, tag):
        return int.from_bytes(record.first(tag) or b"", "little")

    def test_branches_and_topics(self):
        offers, kinds = ({number: name for name, number in table.items()} for table in (
            talk.OFFERS, {name: data for name, data in talk.KINDS.items()}))
        same = 0
        for record in self.records:
            if record.kind == b"DLBR" and self.number(record, b"DNAM") in offers:
                made = talk.branch_fields(self.number(record, b"QNAM"), self.number(record, b"SNAM"),
                                          offers[self.number(record, b"DNAM")])
                self.assertEqual(made, record.fields[1:])
            elif record.kind == b"DIAL":
                _, category, number = struct.unpack("<BBH", record.first(b"DATA"))
                kind = kinds.get((record.first(b"SNAM"), category, number))
                if kind is None or record.first(b"DATA")[0]:
                    continue
                made = talk.topic_fields(self.number(record, b"QNAM"), self.number(record, b"BNAM"),
                                         "Text" if record.first(b"FULL") else None, kind,
                                         struct.unpack("<f", record.first(b"PNAM"))[0])
                self.assertEqual([(tag, b"" if tag == b"FULL" else data) for tag, data in made],
                                 [(tag, b"" if tag == b"FULL" else data) for tag, data in record.fields
                                  if tag not in (b"EDID", b"TIFC")])
            else:
                continue
            same += 1
        self.assertGreater(same, 100)

    def test_answers(self):
        """Texts are numbers in a stock file, and people there have more moods than ours."""
        texts = b"TRDT", b"NAM1", b"NAM2", b"NAM3", b"RNAM"
        extras, same = {b"EDID", b"SNAM", b"ANAM", b"TWAT", b"ONAM", b"TPIC"}, 0
        for record in self.records:
            tags = [tag for tag, _ in record.fields]
            if record.kind != b"INFO" or extras & set(tags) or (b"DNAM" in tags) == (b"TRDT" in tags):
                continue
            made = talk.answer_fields(
                self.number(record, b"DNAM"), ["Text"] * tags.count(b"TRDT"),
                [int.from_bytes(data, "little") for tag, data in record.fields if tag == b"TCLT"],
                [row for row in record.fields if row[0] in (b"CTDA", b"CIS2")], "Text" if b"RNAM" in tags else None)
            start = tags.index(b"CNAM") + 1
            self.assertEqual([(tag, b"" if tag in texts else data) for tag, data in made],
                             [(tag, b"" if tag in texts else data) for tag, data in record.fields[start:]])
            same += 1
        self.assertGreater(same, 100)


if __name__ == "__main__":
    unittest.main()
