"""The heist with the simulated game in place of Skyrim. Needs the installed game and the Creation Kit."""

from fractions import Fraction
import struct
import unittest
from unittest.mock import patch

from integration import assembly, esp, fake_talk, live, rehearse, session_days, session_heist
from integration.session_heist import NAME, TEST, WATCHMAN, Round, Thief, met
from integration.vm import native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import finished, other_words, play, rewritten, without


def loses(person, thing):
    """Somebody is no longer in this faction, no longer carries this key or no longer follows this package."""
    def change(rows):
        rows[person].fields = [(tag, data) for tag, data in rows[person].fields if tag not in (
            b"SNAM", b"CNTO", b"PKID") or struct.unpack_from("<I", data)[0] != rows[thing].id]
    return change


def nobody_owns_the_bank(rows):
    for person in ("SIClerk", "SISigga"):
        loses(person, "SIBankers")(rows)


def nobody_buries_the_guard(rows):
    """The crew's script has never heard of Skarde."""
    quest = rows["SICrewQuest"]
    attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
    people = attached.scripts[0].properties["People"]
    people.remove(next(form for form in people if form & 0xFFFFFF == session_days.plans()["Skarde"]))
    quest.fields = [(tag, esp.write_scripts(quest.kind, attached) if tag == b"VMAD" else data)
                    for tag, data in quest.fields]


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class HeistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play("heist")

    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        self.assertEqual(self.failed, [])
        for options in (dict(frame=Fraction(16, 1000)), dict(pace=Fraction(1, 60), seed=1), dict(unseen=0)):
            with self.subTest(**options):
                self.assertEqual(play("heist", **options)[0], [])

    def test_fine_and_jail_leave_everybody_his_own_coin(self):
        """In the end the thief has what the script gave him, and the strongbox has gained what the mine brings."""
        vault = self.game.names[f"REFR {session_days.plans()['VaultBox']:06X}"]
        self.assertEqual(self.game.player.items[self.game.gold], 500)
        self.assertGreater(vault.items[self.game.gold], 1120)

    def test_a_broken_mod_is_noticed(self):
        places = session_days.plans()
        for title, change, complaints in (
                ("the strongbox tells nobody who opens it", without(places["VaultBox"], b"VMAD"),
                 ["night: the watch", "day: the watch", "day: a witness", "again: the watch", "Skarde stops",
                  "In jail", "fine: all", "jail: all"]),
                ("nobody owns the bank", nobody_owns_the_bank,
                 ["day: a witness", "again: the watch", "Skarde stops", "fine: all", "jail: all"]),
                ("the gate stays open", without(places["CageGate"], b"VMAD"), ["The gate has shut"]),
                ("Solveig never goes to bed", loses("SIClerk", "SIPackSleep"), ["Solveig is in her room"]),
                ("the watchman has no key", loses("SIWatchman", "SIStrongroomKey"),
                 ["evening: a watchman", "next day: a watchman", "another one: a watchman"]),
                ("nobody buries the guard", nobody_buries_the_guard, ["A day later the body is gone"])):
            with self.subTest(title):
                failed, *_ = play("heist", change)
                self.assertEqual([claim[:len(complaint)] for claim, complaint in zip(failed, complaints)], complaints)
                self.assertEqual(len(failed), len(complaints), failed)

    def test_a_bank_that_closes_late_is_noticed(self):
        with rewritten(lambda scripts: scripts["SIWatch"].properties["closes"].getter, 20.2, 20.5):
            failed, *_ = play("heist")
        self.assertIn("closing time: the door is locked from both sides", failed)

    def test_the_story_goes_on_if_everybody_sees_him_always_or_never(self):
        for sees, complaints in ((False, ["day: a witness", "again: a witness"]), (True, ["night: nobody looks"])):
            def detected(self, game, other: "Actor") -> "Bool":
                return sees

            with self.subTest(sees=sees), patch.object(Thief, "IsDetectedBy", native(detected)):
                failed, *_ = play("heist")
                self.assertEqual([claim[:len(complaint)] for claim, complaint in zip(failed, complaints)], complaints)
                self.assertEqual(len(failed), len(complaints), failed)

    def test_a_guard_who_only_stands_is_noticed(self):
        with patch.object(Round, "WAITS", (10_000,) * 3):
            failed, *_ = play("heist")
        self.assertEqual([claim[:12] for claim in failed], ["Skarde walks"])

    def test_a_thief_who_has_not_been_seen_in_the_strongroom_is_stopped_outside(self):
        """In the running game Skarde stood at the gate with his back to him, and only Solveig had looked."""
        speaks = fake_talk.Talk

        def talk(game, person):
            if game.player.position[1] < session_days.Days().marks["GuardPost"]["at"][1]:
                speaks(game, person)

        with patch.object(fake_talk, "Talk", talk):
            failed, log, _ = play("heist")
        self.assertEqual(failed, [])
        self.assertRegex(log.lower(), r"heist,caught,1,1\d\.\d+,[\d.]+,1")

    def test_the_counter_is_no_stop_when_he_only_passes_it(self):
        """The first two rows are what the running game has shown, in seconds."""
        way = [(1, 0), (None, 18), (2, 21), (None, 45), (1, 48), (None, 50), (0, 51), (None, 114), (1, 115),
               (None, 118)]
        for steps, holds in ((way, True), (way[:-1], True), (way[:4] + [(1, 48), (None, 60)] + way[6:], False),
                             (way[:4] + way[8:], False), ([(0, 0)], False), ([], False)):
            with self.subTest(steps):
                self.assertEqual(session_heist.goes_round(steps)[1], holds)

    def test_every_claim_can_fail(self):
        for old, new, complaint in (
                ("whiterun,20,books,", "whiterun,20,books,1", "The books of"),
                ("heist,courier,0", "heist,courier,-2", "The stock courier"),
                ("heist,door,evening,19.5", "heist,door,evening,20.5", "evening: the door"),
                ("heist,door,closing time,20.2", "heist,door,closing time,21.2", "closing time: the door"),
                ("heist,leaves,0,1", "heist,leaves,1,1", "The locked door"),
                ("heist,round,1,", "heist,round,2,", "Skarde walks"),
                ("heist,sleeps,3,3,0.500000,-503", "heist,sleeps,3,3,0.500000,-338", "Solveig is in her room"),
                ("heist,theft,night,700,0,", "heist,theft,night,700,350,", "night: so it costs"),
                ("heist,theft,day,420,210", "heist,theft,day,420,209", "day: a witness"),
                ("heist,theft,night,700,0,700,", "heist,theft,night,700,0,700,-", "night: nobody looks"),
                ("heist,theft,again,1120,560,", "heist,theft,again,1120,0,", "again: a witness"),
                ("heist,caught,1", "heist,caught,0", "Skarde stops"),
                ("heist,fine,210,0,210", "heist,fine,0,210,210", "The fine"),
                ("heist,fine,210,0,210", "heist,fine,205,0,205", "The fine"),
                ("heist,jailed,0", "heist,jailed,5", "In jail"), ("heist,served,5", "heist,served,0", "He is there"),
                ("heist,back,fine,1120,0", "heist,back,fine,1120,700", "fine: all that"),
                ("heist,back,jail,1120,0,0,0", "heist,back,jail,1120,0,1120,0", "jail: all that"),
                ("heist,gate,1", "heist,gate,0", "The gate"),
                ("heist,guards,dead,1", "heist,guards,dead,0", "Skarde dies"),
                ("heist,guards,evening,1,0,0,0", "heist,guards,evening,1,0,0,1", "evening: a watchman"),
                ("heist,guards,next day,1,1", "heist,guards,next day,1,0", "A day later"),
                ("heist,guards,both dead,1,1,1", "heist,guards,both dead,1,1,0", "The watchman dies"),
                ("heist,guards,another one,1,1,0,0,1", "heist,guards,another one,1,1,0,0,2", "another one: a watchman"),
                ("heist,done", "heist,over", "The session")):
            with self.subTest(complaint):
                failed = [title for title, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertTrue(any(title.startswith(complaint) for title in failed), failed)
                self.assertLess(len(failed), 4)

    def test_an_empty_log_fails_everything(self):
        self.assertEqual({title for title, held, _ in met("") if held}, {"No hour came late"})

    def test_the_session_brings_nothing_but_the_mod_and_its_own_plugin(self):
        with patch.object(assembly, "build", lambda *_, **__: dict(finished())):
            made = live.find("heist").files(rehearse.compiled(TEST.scripts))
        self.assertEqual(made.keys() - finished().keys(), {NAME, f"SEQ/{NAME[:-4]}.seq"})

    def test_the_watchman_is_the_one_whom_the_mod_has_placed(self):
        rows = {row.id & 0xFFFFFF: row for row in esp.load(next(
            data for name, data in finished().items() if name.endswith(".esp"))).records}
        self.assertEqual(rows[rows[WATCHMAN].number(b"NAME") & 0xFFFFFF].name, "SIWatchman")


if __name__ == "__main__":
    unittest.main()
