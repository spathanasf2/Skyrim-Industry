"""A save of the first release goes on with this one, in the simulated game. Its package and that save stay on the PC
that made them, so elsewhere most of this is skipped."""

from pathlib import Path
import struct
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from integration import assembly, esp, journal, rehearse, session_takeover
from integration.fake_people import Actor
from integration.session_takeover import RELEASE, TEST, kept, met, swap
from integration.vm import native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import altered, play, rewritten


def forgets(quest, script, name):
    """A script of this quest has lost a property."""
    def change(payload):
        attached = esp.read_scripts(b"QUST", payload)
        del next(row for row in attached.scripts if row.name == script).properties[name]
        return esp.write_scripts(b"QUST", attached)
    return altered(quest, b"VMAD", change)


ASIDE = altered(0x980, b"DATA", lambda data: struct.pack("<f", struct.unpack_from("<f", data)[0] - 80) + data[4:])
ASLEEP = altered("SICrewQuest", b"DNAM", lambda data: bytes([data[0] & ~esp.START]) + data[1:])


@unittest.skipUnless(creation_kit() and RELEASE.is_dir(), "needs the Creation Kit and the first release's package")
class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, log, _ = play("takeover")
        cls.log = log.lower()

    def test_the_old_town_goes_on(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("takeover,look,"), 12)
        self.assertEqual(self.log.count("|picture|"), 4)

    def test_the_four_come_out_of_the_file_if_the_list_does_not_arrive(self):
        """Skyrim has taken over a list that is new to a script in the one old save that was tried."""
        failed, *_ = play("takeover", forgets("SIBranchQuest", "SIBranch", "People"))
        self.assertEqual(failed, [])

    def test_it_goes_on_without_the_guards_sentence(self):
        """That can be left out if Skyrim does not like it."""
        def without_guards(name, whole=assembly.plan):
            found = whole(name)
            if name == "talk.json":
                found["quests"] = found["quests"][:1]
            return found

        scripts = rehearse.compiled(TEST.scripts)
        with patch.object(assembly, "plan", without_guards):
            mod = assembly.build(creation_kit() / "Data", scripts)
        made = esp.load(session_takeover.watcher(scripts, mod)["SITakenOver.esp"])
        script, = (esp.read_scripts(row.kind, row.first(b"VMAD")).scripts[0] for row in made.records
                   if row.name == "SITakenOverQuest")
        self.assertEqual(len(script.properties["Quests"]), len(session_takeover.QUESTS) - 1)

    def test_a_broken_release_is_noticed(self):
        for title, change, complaint in (
                ("the watch leaves the old gate and the old sign", forgets("SIWatchQuest", "SIWatch", "Retired"),
                 "Doors and signs of the bank in the arch are gone"),
                ("the street door is somewhere else", ASIDE, "Every object stands where this release wants it"),
                ("the quest of the crew does not start", ASLEEP, "Everything new has begun by itself")):
            with self.subTest(title):
                failed, *_ = play("takeover", change)
                self.assertTrue(any(claim.startswith(complaint) for claim in failed), failed)

    def test_one_coin_too_many_is_noticed(self):
        """The captain gives the crew its savings when the new rules begin."""
        with rewritten(lambda scripts: scripts["SIBranch"].function("Migrate"), 279, 280):
            failed, *_ = play("takeover")
        self.assertEqual([claim.split(",")[0] for claim in failed],
                         ["Account", "Books", "So does the journal of the books"])

    def test_a_save_that_is_not_replaced_is_noticed_and_ends(self):
        with patch.object(TEST, "simulated", dict(clamp=True)):
            failed, log, _ = play("takeover")
        self.assertIn("The old save was loaded", failed)
        self.assertIn("The session reached its end", failed)
        self.assertIn("takeover,not_replaced,1", log.lower())

    def test_a_game_that_loads_nothing_is_noticed(self):
        def survive(self, game, killer: "Actor" = None):
            """As if the engine did something else after the player's death."""

        with patch.object(Actor, "Kill", native(survive)):
            failed, log, _ = play("takeover")
        self.assertIn("The old save was loaded", failed)
        self.assertIn("takeover,not_replaced,0", log.lower())

    def test_every_claim_can_fail(self):
        """One wrong word in a good log, and exactly the claim that it is about fails."""
        looks = [line for line in self.log.splitlines() if line.startswith("takeover,look,")]
        poorer = looks[4].rsplit(",", 5)
        for old, new, complaint in (
                ("takeover,quests,7,1,1,1", "takeover,quests,7,1,1,0", "Everything new has begun"),
                ("1,0,0,0\ntakeover,trader", "1,0,0,3\ntakeover,trader", "The books know"),
                ("takeover,hidden,8,1,1,1,1", "takeover,hidden,8,0,1,1,1", "Doors and signs of the bank"),
                ("takeover,hidden,8,1,1,1,1,0,0", "takeover,hidden,8,1,1,1,1,0,1", "Doors and signs of the bank"),
                ("takeover,placed,", "takeover,elsewhere,2432,80.0\ntakeover,placed,1", "Every object stands"),
                ("takeover,business,100,100", "takeover,business,100,0", "The old account can be used"),
                (looks[4], f"{poorer[0]},4189," + ",".join(poorer[2:]), "Books, boxes, pockets and people"),
                ("takeover,there,1,1,1,1,1,1,1,1,1", "takeover,there,15,1,1,1,1,1,1,1,0", "Everybody is where"),
                ("takeover,there,", "takeover,late,1\ntakeover,there,", "No hour came late"),
                ("takeover,letter,0,1,", "takeover,letter,0,0,", "One letter is in the bag"),
                ("takeover,letter,0,1,", "takeover,letter,1,1,", "One letter is in the bag"),
                ("takeover,inside,1", "takeover,inside,0", "The street door leads"),
                ("takeover,again,1", "takeover,again,0", "The next save was loaded"),
                ("takeover,wall,1", "takeover,wall,0", "Swords cost 449 percent"),
                ("takeover,done,1", "", "The session reached its end")):
            with self.subTest(complaint, new=new):
                self.assertIn(old, self.log)
                failed = [claim for claim, held, _ in met(self.log.replace(old, new, 1)) if not held]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)

    def test_a_wrong_page_of_the_journal_is_noticed(self):
        page = "town,284,books,"
        self.assertIn(page, self.log)
        failed = [claim for claim, held, _ in met(self.log.replace(page, page + "1")) if not held]
        self.assertEqual(failed, ["So does the journal of the books"])

    def test_the_week_lived_again_ends_like_the_real_one(self):
        """What the first release said about itself in the running game just before it made that save."""
        lines = (RELEASE / "saves" / "SIAged.0.log").read_text(encoding="utf-8", errors="replace")
        real = {row[3]: row[4] for row in journal.rows(lines) if row[:3] == ["aged", "book", "smithy"]}
        town = kept()
        ours = dict(day=town.hour // 24 + 1, vault=town.vault, mine=town.mine, loans=town.loan,
                    account=town.player_claim,
                    claims=town.mine_claim + town.customer_claim + town.player_claim, own_money=town.equity,
                    iron=town.forge_iron, swords=town.forge_sword, overdue=town.backlog, notice=town.notice,
                    notice_from=town.notice_day, strike_day=town.strike_first, days_lost=town.strike_lost,
                    missing=session_takeover.STOLEN, purse=session_takeover.PURSE)
        self.assertEqual({name: real[name] for name in ours}, {name: str(value) for name, value in ours.items()})


class PartTests(unittest.TestCase):
    def test_without_a_kept_save_nothing_is_built(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(session_takeover, "RELEASE", Path(folder)), self.assertRaisesRegex(ValueError, "no save"):
                session_takeover.files({})

    def test_only_the_first_finished_save_is_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            saves, slept = Path(folder), []
            first, auto = saves / "Save1_new game.ess", saves / "Autosave1_other.ess"
            auto.write_bytes(b"auto")
            first.write_bytes(b"half")

            def sleep(seconds):
                slept.append(first.read_bytes())
                if len(slept) == 1:
                    first.write_bytes(b"half and the rest")  # The game was still writing

            with patch.object(time, "sleep", sleep):
                swap(saves, threading.Event(), b"old")
            self.assertEqual(slept, [b"half", b"half and the rest"])
            self.assertEqual({path.name: path.read_bytes() for path in saves.iterdir()},
                             {first.name: b"old", auto.name: b"auto"})

    def test_several_games_follow_one_another_and_the_last_save_stays(self):
        with tempfile.TemporaryDirectory() as folder:
            saves, over = Path(folder), threading.Event()
            coming = [("Save1_new game.ess", b"first"), ("Save2_a later one.ess", b"second"), ("Save3.ess", b"own")]
            seen = []

            def sleep(seconds):
                """Meanwhile the game loads what it finds and saves once more."""

            def wait(seconds):
                if coming:
                    name, data = coming.pop(0)
                    seen.append({path.name: path.read_bytes() for path in saves.iterdir()})
                    (saves / name).write_bytes(data)
                return False

            with patch.object(time, "sleep", sleep), patch.object(over, "wait", wait):
                swap(saves, over, b"old", b"older")
                wait(0)
            self.assertEqual({path.name: path.read_bytes() for path in saves.iterdir()}, {
                "Save1_new game.ess": b"old", "Save2_a later one.ess": b"older", "Save3.ess": b"own"})
            self.assertEqual(seen[1], {"Save1_new game.ess": b"old"})  # Before the game has saved again

    def test_nothing_is_replaced_once_the_game_has_ended(self):
        with tempfile.TemporaryDirectory() as folder:
            over = threading.Event()
            over.set()
            (Path(folder) / "Save1.ess").write_bytes(b"new")
            swap(Path(folder), over, b"old")
            self.assertEqual((Path(folder) / "Save1.ess").read_bytes(), b"new")


if __name__ == "__main__":
    unittest.main()
