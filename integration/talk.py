"""Put conversations into the mod: what the player can say to whom, and who answers what.

A plan in the manner of site.json holds every word and every choice. Its lists are the arguments of Talk.fill(), and the
keys of a row are the arguments of the method that reads it. A name can come from any plan of the mod. Six digits stand
for a form in Skyrim.esm.

A quest holds what some people have to say. In it a branch is one subject of the player's list. The branch begins with a
topic, which is one sentence of the player, and more topics can follow. A topic without a branch is an occasion, such as
a greeting. Each topic has answers, and the game gives the first one whose conditions hold. So the general one is last.

An answer shares a recorded line of the stock game, with the movements of the lips. It is heard only from people whose
voice has recorded it. Subtitles are off by default, so words of our own would hardly be noticed. What matters stands in
the player's sentences, which can show figures, and in the box or book that an answer opens.

    found = branch_plugin.stock(data, site, {**people.wanted(crew), **talk.wanted(plan)})
    ...
    words = talk.Talk(builder, plan)  # Now every plan can use these names
    words.add()                       # After the people who speak have been added
    talk.check(builder.plugin.data(), data / "Skyrim.esm", words.recordings)  # Reads the finished file again
"""

import re
import struct

from integration import esp
from integration.esp import Alias, Form, Script, condition, numbers, text
from integration.people import borrows_face
from records import archived, iter_records


# When people say what is in a topic: the name in the files, a category and a number
KINDS = {"subject": (b"CUST", 0, 0), "rumor": (b"RUMO", 0, 2), "greeting": (b"HELO", 7, 79),
         "goodbye": (b"GBYE", 7, 78), "idle": (b"IDLE", 7, 88), "shared": (b"IDAT", 7, 90)}
PICKED = ("subject", "rumor")  # The player picks these. The rest belongs to no branch
OFFERS = {"list": 1, "at once": 2, "never": 0}  # In the player's list, in place of a greeting, or for a script only
FLAGS = {"goodbye": 0x01, "random": 0x02, "once": 0x04, "last": 0x20}  # last ends a row of random answers
GOES_ON = 0x40  # The next topic follows by itself
LONGEST_SENTENCE, LONGEST_ANSWER = 80, 150  # Letters. No official text is longer, apart from two answers
ANYHOW = 0x292  # An alias that may stay empty, and may hold somebody dead, disabled or reserved by another quest
FIGURE = re.compile(r"<Global=(\w+)>", re.IGNORECASE)  # The game fills these in, but only for the player
SLIP = re.compile("[<>%]")  # What a misspelled figure leaves behind. Official texts have these in such tags only
# The path of a recording in lower case, with its plugin, its voice, the number of the answer and that of the text
RECORDING = re.compile(r"sound[\\/]voice[\\/]([^\\/]+)[\\/](\w+)[\\/].*_([0-9a-f]{8})_(\d+)\.\w+")


def branch_fields(quest, start, offer="list"):
    """The fields of a subject. start is the topic that opens it."""
    if offer not in OFFERS:
        raise ValueError(f"a branch is offered in one of these ways: {', '.join(OFFERS)}")
    return [(b"QNAM", numbers("I", quest)), (b"TNAM", bytes(4)), (b"DNAM", numbers("I", OFFERS[offer])),
            (b"SNAM", numbers("I", start))]


def _sentence(tag, says):
    """What the player says, if anything."""
    if says is None:
        return []
    if not says.strip() or len(says) > LONGEST_SENTENCE:
        raise ValueError(f"a sentence of the player has 1 to {LONGEST_SENTENCE} letters, not {len(says.strip())}")
    if SLIP.search(FIGURE.sub("", says)):
        raise ValueError(f"a figure is written as <Global=Name>, not as in: {says}")
    return [(tag, text(says))]


def topic_fields(quest, branch=0, says=None, kind="subject", priority=50):
    """The fields of a topic for Plugin.topic(). Those with a higher priority stand further up in the player's list."""
    if kind not in KINDS or (kind in PICKED) != bool(branch):
        raise ValueError(f"exactly these topics belong to a branch: {', '.join(PICKED)}. Others are "
                         f"{', '.join(name for name in KINDS if name not in PICKED)}")
    name, category, number = KINDS[kind]
    return [*_sentence(b"FULL", says), (b"PNAM", numbers("f", priority)),
            *([(b"BNAM", numbers("I", branch))] if branch else []), (b"QNAM", numbers("I", quest)),
            (b"DATA", numbers("BBH", 0, category, number)), (b"SNAM", name)]


def answer_fields(shares=0, words=(), then=(), conditions=(), says=None):
    """The fields of an answer for Plugin.answer(). It shares a recorded line or has texts of our own.

    then are the topics that it leads to. says is what the player says to get this answer, in place of the topic's
    own sentence.
    """
    if bool(shares) == bool(words) or not all(0 < len(word) <= LONGEST_ANSWER for word in words):
        raise ValueError(f"an answer shares a line or has texts of 1 to {LONGEST_ANSWER} letters")
    if any(map(SLIP.search, words)):
        raise ValueError("the game fills in figures in the player's sentences only")
    fields = [(b"TCLT", numbers("I", link)) for link in then] + ([(b"DNAM", numbers("I", shares))] if shares else [])
    for i, word in enumerate(words, 1):  # In a neutral mood
        fields += [(b"TRDT", numbers("II4xB3xIB3x", 0, 50, i, 0, 1)), (b"NAM1", text(word)), (b"NAM2", b"\0"),
                   (b"NAM3", b"\0")]
    return [*fields, *conditions, *_sentence(b"RNAM", says)]


def voice_file(plugin, quest, topic, form, voice, number=1):
    """Where the game looks for the recording of a text of our own, below Data.

    quest, topic and voice are editor IDs. The rule was read in SkyrimSE.exe and holds for 74,587 of the 74,700 stock
    recordings.
    """
    if len(quest) + len(topic) > 25:
        quest = quest[:10]
        topic = topic[:25 - len(quest)]
    return f"Sound/Voice/{plugin}/{voice}/{quest}_{topic}_{form & 0xFFFFFF:08X}_{number}.wav"


def silence(seconds, rate=8000):
    """A silent recording, which keeps a text without a voice for that long. One channel of 16 bits."""
    data = bytes(2 * round(seconds * rate))
    return (b"RIFF" + numbers("I", 36 + len(data)) + b"WAVEfmt " + numbers("IHHIIHH", 16, 1, 1, rate, 2 * rate, 2, 16)
            + b"data" + numbers("I", len(data)) + data)


def wanted(plan):
    """What branch_plugin.stock() has to read for a plan: the people of the game who speak in it."""
    placed = [row.get("placed", "") for quest in plan.get("quests", ()) for row in quest.get("speakers", ())]
    return {digits: (int(digits, 16), b"ACHR") for digits in placed if re.fullmatch("[0-9A-F]{6}", digits)}


class Talk:
    """Adds the conversations of a plan to the plugin of a branch_plugin.Builder.

    recordings has silent files for the texts of our own, by their path below Data. They belong into the package, and
    check() looks for them.
    """

    def __init__(self, builder, plan):
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        self.lines, self.speakers, self.voices, self.recordings = {}, {}, {}, {}
        quests = plan.get("quests", ())
        branches = [row for quest in quests for row in quest.get("branches", ())]
        topics = [row for owner in (*quests, *branches) for row in owner.get("topics", ())]
        builder.learn([row for row in (*plan.get("globals", ()), *quests, *branches, *topics) if "name" in row])

    def add(self):
        self.builder.each([self.plan], self.fill)

    def fill(self, globals=(), lines=None, quests=()):
        """lines gives names of our own to recorded lines: {name: six digits}."""
        self.lines = lines or {}
        self.builder.each(globals, self.builder.figure)
        self.builder.each(quests, self.quest)

    def quest(self, name, id, speakers=(), when=(), branches=(), topics=(), priority=30, scripts=(), keeper=None):
        """What some people have to say. It starts by itself.

        when are conditions for all of it. Without speakers they alone decide who says it, and one of them has to name
        the voice (GetIsVoiceType). A higher priority wins where several quests have an answer. Those for the towns of
        the stock game have 30. keeper is a script for an alias on each speaker. It can renew the figures in the
        player's sentences while the speaker is near. The game shows its own copy of a global, until a script calls
        UpdateCurrentInstanceGlobal on the quest.
        """
        self.speakers, self.voices, aliases = {}, {}, []
        self.builder.each(speakers, self.speaker, aliases=aliases, keeper=keeper)
        rules = [*self.asks(self.speakers), *self.builder.conditions(when)]
        if not rules:
            raise ValueError("everybody in the game would say this. Name speakers or a condition")
        rows = [row for owner in ({"topics": topics}, *branches) for one in owner.get("topics", ())
                for row in (one, *one.get("answers", ()))]
        figures = dict.fromkeys(figure for row in rows for figure in FIGURE.findall(row.get("says") or ""))
        self.plugin.quest(int(id, 16), name, self.builder.attach(scripts)["scripts"], aliases, start=True, once=True,
                          priority=priority, conditions=rules, shows=[self.raw(figure) for figure in figures])
        self.builder.each(topics, self.topic, quest=name)
        self.builder.each(branches, self.branch, quest=name)

    def speaker(self, name, placed, aliases, keeper, alias=None, voice=None):
        """Somebody who speaks. placed is where the person stands, in one of our plans or in the game.

        alias is a number that never changes, because saves refer to it. Only texts of our own need the voice, by its
        editor ID.
        """
        if name in self.speakers:
            raise ValueError("speaks twice")
        raw, stock = self.raw(placed), self.builder.stock.get(placed)
        ours = self.plugin.records.get(raw)
        if ours and ours.kind == b"ACHR":
            base = Form.from_bytes(ours.first(b"NAME"), "little")
        elif stock:
            base = self.plugin.ref(stock.ref(int.from_bytes(stock.fields[b"NAME"][0], "little")))
        else:
            raise ValueError(f"{placed} is nobody. Add our people first, and give talk.wanted(plan) to stock()")
        if (alias is None) != (keeper is None):
            raise ValueError("needs the number of an alias if the quest has a keeper, and only then")
        self.speakers[name], self.voices[name] = base, voice
        if keeper:
            aliases.append(Alias(alias, name, raw, (Script(keeper),), ANYHOW))

    def asks(self, who):
        """Conditions that hold for these speakers only."""
        unknown = [name for name in who if name not in self.speakers]
        if unknown:
            raise ValueError(f"{', '.join(unknown)} does not speak in this quest")
        return [condition("GetIsID", self.speakers[name], either=i < len(who)) for i, name in enumerate(who, 1)]

    def branch(self, name, id, quest, topics, offer="list"):
        """One subject. The first of its topics opens it, and answers lead to the others."""
        if not topics:
            raise ValueError("needs a topic to begin with")
        self.builder.each(topics, self.topic, quest=quest, branch=name)
        fields = branch_fields(self.raw(quest), self.raw(topics[0]["name"]), offer)
        self.plugin.add(b"DLBR", int(id, 16), name, fields)

    def topic(self, name, id, answers, quest, branch=None, says=None, kind="subject", priority=50, who=()):
        """What the player says, or another occasion to speak. who names those who answer, otherwise all speakers do."""
        fields = topic_fields(self.raw(quest), self.raw(branch) if branch else 0, says, kind, priority)
        topic = self.plugin.topic(int(id, 16), name, fields)
        self.builder.each(answers, self.answer, topic=topic, names=(quest, name), usual=who)

    def answer(self, id, topic, names, usual, line=None, words=(), who=(), when=(), says=None, then=(), goes_on=None,
               flags=(), hours=0, scripts=(), begin=None, end=None):
        """What is said, by whom and when.

        line is a recorded line, by its name in lines or by its digits. words are texts of our own as [text, seconds].
        then are topics that the player can pick next, and goes_on is one that follows by itself. hours have to pass
        before the answer is given again. begin and end name functions that take the speaker as an ObjectReference,
        as Builder.attach() describes. They run when the answer begins and when it has been spoken.
        """
        if set(flags) - FLAGS.keys() or then and goes_on:
            raise ValueError(f"an answer can be {', '.join(FLAGS)}, and either goes on or lets the player choose")
        if not all(isinstance(word, list) and len(word) == 2 and word[1] > 0 for word in words):
            raise ValueError(f"texts of our own are given as [text, seconds], not {words}")
        who = who or usual
        fields = answer_fields(
            self.raw(self.lines.get(line, line)) if line else 0, [word for word, _ in words],
            [self.raw(link) for link in ([goes_on] if goes_on else then)],
            [*self.asks(who), *self.builder.conditions(when)], says)
        bits = sum(FLAGS[flag] for flag in set(flags)) | (GOES_ON if goes_on else 0)
        form = self.plugin.answer(topic, int(id, 16), fields, bits, hours, **self.builder.attach(scripts, begin, end))
        for i, (_, seconds) in enumerate(words, 1):
            for name in who or self.speakers:
                if not self.voices[name]:
                    raise ValueError(f"needs the voice of {name} for a silent recording")
                path = voice_file(self.plugin.name, *names, form, self.voices[name], i)
                self.recordings[path] = silence(seconds)


# Check

def _asked(row, function):
    """What the speaker has to be by the conditions of an answer or a quest, as far as this function asks for it."""
    asked = [esp.read_condition(payload) for tag, payload in row.fields if tag == b"CTDA"]
    return {first for name, first, compare, value, _, of, _ in asked
            if (name, compare, value, of) == (function, "==", 1, 0)}


def _said(topic, answers):
    """Whether the player has something to say there."""
    return topic.first(b"FULL") or all(one.first(b"RNAM") for one in answers.get(topic.id, ()))


def _check_quest(row, rows, answers, reached):
    """Refuse figures that stay as they were at the start, because no script has anything to do with the quest."""
    given = [one for topic, given in answers.items() if rows[topic].number(b"QNAM") == row.id for one in given]
    if row.first(b"QTGL") and row.id not in reached and not any(one.first(b"VMAD") for one in (row, *given)):
        raise ValueError("shows figures that no script renews")


def _check_branch(row, rows, answers, reached):
    """Refuse a subject that opens with somebody else's topic, or without anything for the player to say."""
    start = rows.get(row.number(b"SNAM"))
    if start is None or (start.number(b"BNAM"), start.number(b"QNAM")) != (row.id, row.number(b"QNAM")):
        raise ValueError("begins with a topic that is not its own")
    if row.number(b"DNAM") == OFFERS["list"] and start.first(b"SNAM") == b"CUST" and not _said(start, answers):
        raise ValueError("would show the player an empty line")


def _check_topic(row, rows, answers, reached):
    """Refuse a topic that never comes up or has no answer, and a figure that cannot be shown."""
    quest = rows.get(row.number(b"QNAM"))
    if quest is None or row.id not in answers:
        raise ValueError("has no answer" if quest else "belongs to no quest")
    if row.number(b"BNAM") and row.id not in reached:
        raise ValueError("never comes up, because nothing leads to it")
    _check_answers(answers[row.id], quest, rows, answers)
    listed = {rows[form].name.lower(): rows[form].first(b"FNAM") for form in (
        int.from_bytes(payload, "little") for tag, payload in quest.fields if tag == b"QTGL") if form in rows}
    for sentence in (row.text(b"FULL"), *(one.text(b"RNAM") for one in answers[row.id])):
        for name in FIGURE.findall(sentence):
            kind = listed.get(name.lower())
            if kind not in (b"s", b"l"):
                raise ValueError(f"shows {name}, which " + ("its quest does not list" if kind is None else
                                                            "is a fraction and would have two decimals"))


def _check_answers(given, quest, rows, answers):
    """Refuse a broken row of answers, and an answer that says nothing, leads to nothing or never has its turn."""
    before, served = 0, set()  # For those who are served, one of the answers so far always fits. None is everybody
    for one in given:
        if one.number(b"PNAM") != before:
            raise ValueError(f"has {one}, which does not follow the answer before it")
        before = one.id
        if (one.first(b"DNAM") is None) == (one.first(b"TRDT") is None):
            raise ValueError(f"has {one}, which needs either words or a line to share")
        flags, rest = struct.unpack("<HH", one.first(b"ENAM"))
        leads = [int.from_bytes(payload, "little") for tag, payload in one.fields if tag == b"TCLT"]
        if flags & GOES_ON and not leads:
            raise ValueError(f"has {one}, which goes on to nothing")
        silent = [rows[form].name for form in leads if form in rows and not _said(rows[form], answers)]
        if silent and not flags & GOES_ON:
            raise ValueError(f"has {one}, which offers {', '.join(silent)} without a sentence for the player")
        people = _asked(one, "GetIsID")
        who = people or _asked(quest, "GetIsID") or {None}
        if None in served or who <= served:
            raise ValueError(f"has {one}, which never has its turn, because an answer before it always fits")
        asks = sum(tag == b"CTDA" for tag, _ in one.fields)
        if asks == len(people) and not rest and not flags & (FLAGS["random"] | FLAGS["once"]):
            served |= who


def _check_lines(rows, answers, skyrim, recordings):
    """Refuse an answer that nobody would hear.

    A shared line has to be there when the game reads our answers. By then it has only read those of its own that are
    meant for sharing (IDAT) or belong to a quest which starts by itself. And whatever is said, by whatever voice,
    needs a recording. Without one a shared line is lost, and words of our own stay for nine seconds.
    """
    known, homes, topic = {}, {}, None
    for record in iter_records([skyrim], {b"NPC_", b"VTYP", b"FLST", b"QUST", b"DIAL", b"INFO"}):
        if record.kind == b"DIAL":
            topic = record.fields
        elif record.kind == b"INFO":  # The answers to a topic follow it
            homes[int(record.key[-8:], 16)] = topic
        else:
            known[int(record.key[-8:], 16)] = record.fields
    known |= {row.id: row.grouped() for row in rows.values() if row.kind == b"NPC_"}
    files = [file for path in skyrim.parent.glob("Skyrim - Voices*.bsa") for file in archived(path)]
    heard = {(file[1] == "skyrim.esm", file[2], int(file[3], 16)) for file in map(
        RECORDING.fullmatch, [*files, *map(str.lower, recordings)]) if file}

    def number(fields, tag):
        return int.from_bytes(fields.get(tag, [b""])[0], "little")

    def voices(row):
        """The names of all voices that the conditions leave. A name is empty where the game decides who speaks."""
        forms = []
        for person in _asked(row, "GetIsID"):
            while person in known and borrows_face(known[person]):
                person = number(known[person], b"TPLT")
            forms.append(number(known.get(person, {}), b"VTCK"))
        for form in () if forms else _asked(row, "GetIsVoiceType"):
            forms += [int.from_bytes(one, "little") for one in known.get(form, {}).get(b"LNAM", ())] or [form]
        return [known.get(form, {}).get(b"EDID", [b"\0"])[0][:-1].decode("cp1252").lower() for form in forms]

    for topic, given in answers.items():
        quest = rows.get(rows[topic].number(b"QNAM"))
        for row in given if quest else ():  # Not those of the game's own quests
            line = row.number(b"DNAM") or row.id
            home, stock = homes.get(line), not line >> 24
            if home and home[b"SNAM"][0] != b"IDAT" and not known[number(home, b"QNAM")][b"DNAM"][0][0] & 1:
                raise ValueError(f"{row} shares {line:08X}, which belongs to a quest that does not start by itself")
            speakers = voices(row) or voices(quest)
            if not speakers:
                raise ValueError(f"{row} may come from anybody. Name the speakers, or a voice with GetIsVoiceType")
            for voice in speakers:
                if voice and (stock, voice, line & 0xFFFFFF) not in heard and (files or not stock):
                    raise ValueError(f"{row} needs {line:08X} from the voice {voice}, which has not recorded it")


def check(data, skyrim, recordings=()):
    """Read the finished plugin again and refuse talk that would not come about. Returns the contents.

    Every person and every shared line of the game is looked up in Skyrim.esm, whose path is given, and in the voice
    archive beside it. recordings are the paths of our own files, such as Talk.recordings or all files of the mod.
    Functions that an answer calls are the business of branch_plugin.check_scripts().
    """
    found = esp.check(data, skyrim)
    rows, answers = {row.id: row for row in found.records}, {}
    # What the player's list, an answer or a script leads to
    reached = {row.number(b"SNAM") for row in found.records if row.kind == b"DLBR" and row.number(b"DNAM")}
    for row in found.records:
        reached |= {getattr(link, "quest", link) for tag, link, _ in esp.links(row) if tag in (b"TCLT", b"VMAD")}
        if row.kind == b"INFO":
            answers.setdefault(row.groups[-1][1], []).append(row)
    rules = {b"QUST": _check_quest, b"DLBR": _check_branch, b"DIAL": _check_topic}
    for row in found.records:
        if row.kind in rules and row.id >> 24 == len(found.masters):
            try:
                rules[row.kind](row, rows, answers, reached)
            except ValueError as error:
                raise ValueError(f"{row} {error}") from error
    _check_lines(rows, answers, skyrim, recordings)
    return found
