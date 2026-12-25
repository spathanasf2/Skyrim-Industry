"""Rehearse unattended sessions with an invented game program in scratch folders. No Skyrim."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stdout
import io
from itertools import repeat
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import install, session, window
from integration.esp import Plugin


ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
PERSON = 7  # The window of whoever sits at this invented PC
ACCOUNT = 77
OWNER = 76561197960265728 + ACCOUNT  # The same account as Steam writes it into its files
PREFS = (b"[Display]\r\niSize H=1440\r\niSize W=2560\r\nbFull Screen=1\r\nbBorderless=1\r\nfGamma=1.0000\r\n"
         b"[AudioMenu]\r\nfAudioMasterVolume=1.0000\r\nfVal7=1.0000\r\n[Launcher]\r\nuLastAspectRatio=0\r\n")
LISTED = b"# This file is used by the game.\n*Liked.esp\n"
FILES = {"SITest.esp": b"TES4 plugin", "Scripts/SITest.pex": b"\xfa\x57script",
         "SEQ/SITest.seq": b"\0\x08\0\x01"}
# The mod of the person who plays here. The test brings the last file, too, in a version of its own.
MOD = {"SIMod.esp": b"TES4 mod", "SEQ/SIMod.seq": b"\1\x08\0\0", "Scripts/SIMod.pex": b"\xfa\x57mod",
       "Scripts/SITest.pex": b"\xfa\x57older"}
NEWER = {name: content + b" newer" for name, content in MOD.items()}
DATA = "steamapps/common/Game/Data/"
CRASH = ("<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><EventData>"
         "<Data Name='AppName'>SkyrimSE.exe</Data><Data Name='ModuleName'>d3d11.dll</Data>"
         "<Data Name='ExceptionCode'>c0000005</Data><Data Name='FaultingOffset'>1a2b</Data>"
         "<Data Name='ProcessCreationTime'>%#x</Data>"
         "<Data Name='AppPath'>C:\\private\\SkyrimSE.exe</Data></EventData></Event>")

FAKE_GAME = r'''
"""Stands in for Skyrim. It knows the settings files and folders, and nothing about the runner.

good      plays the battery and quits        talk      never comes to an end
brisk     the same without pauses            crash     breaks off inside a line
mute      never writes a line                late      crashes as it closes
hang      stops after two lines              gone      ends at once
linger    stays open after the last line     launcher  opens a launcher instead
stubborn  even when asked to close
"""
import os, subprocess, sys, time
from pathlib import Path

profile, lists, data, desk = map(Path, sys.argv[1:5])
act, me, born = sys.argv[5], os.getpid(), time.monotonic()


def appear(name):
    (desk / f"new-{me}").write_text(name)
    os.replace(desk / f"new-{me}", desk / str(me))


def wait(seconds):
    """Idle like a window: close when asked, and never outlive the tests."""
    until = time.monotonic() + seconds
    while time.monotonic() < until and time.monotonic() - born < 30:
        if (desk / f"close-{me}").exists() and act != "stubborn":
            leave()
        time.sleep(0.01)


def settings(name):
    rows, section = {}, ""
    for line in (profile / name).read_text("ascii").splitlines():
        if line.startswith("["):
            section = line[1:-1].lower() + "/"
        elif "=" in line and line[0] != ";":
            key, _, value = line.partition("=")
            rows.setdefault(section + key.strip().lower(), value.strip())
    return rows


def crash():
    os._exit(-0x3FFFFFFB)  # Windows sees C0000005, an access violation


def leave():
    """The real game saves its settings as it closes, sometimes with changes of its own."""
    if act in ("good", "brisk"):
        path = profile / "SkyrimPrefs.ini"
        text = path.read_bytes().replace(b"iSize W=1280", b"iSize W=1284")  # The size it settled for
        if act == "good":  # Somebody has pressed Alt+Enter
            text = text.replace(b"bFull Screen=0", b"bFull Screen=1")
        path.write_bytes(text.replace(b"Volume=0.0000", b"Volume=0.000000") + b"[New]\r\nbSeen=1\r\n")
        path = lists / "Plugins.txt"
        active = [row for row in path.read_bytes().split() if row[:1] == b"*"]
        path.write_bytes(b"# Rewritten\n" + b"\n".join(active) + b"\n")
    if act == "late":
        crash()
    os._exit(0)


if act == "a launcher":
    appear("SkyrimSELauncher.exe")
    while not (desk / "leave").exists() and time.monotonic() - born < 30:
        time.sleep(0.01)
    sys.exit()
if act == "launcher":
    subprocess.Popen([sys.executable, "-I", "-S", __file__, *sys.argv[1:5], "a launcher"])
if act in ("launcher", "gone"):
    sys.exit(3)
appear("SkyrimSE.exe")
custom, prefs = settings("SkyrimCustom.ini"), settings("SkyrimPrefs.ini")
saves = profile / custom["general/slocalsavepath"].rstrip("\\")
start = custom.get("general/sstartingcell")
if custom.get("general/bactivatefromsave") == "1" and not start:
    start = " ".join(f"{path.name} {path.read_text()}" for path in saves.iterdir())
logging = custom.get("papyrus/benablelogging") == custom.get("papyrus/benabletrace") == "1"
if act == "mute" or not start or not logging or custom["general/sintrosequence"]:
    wait(30)  # In the main menu, where no script runs

log = open(profile / "Logs/Script/User/SITest.0.log", "w", newline="\r\n")
number = 0


def write(text):
    for part in (text[:9], text[9:]) if act != "brisk" else (text,):  # A reader may see half a line
        log.write(part)
        log.flush()
        time.sleep(0.004 if act != "brisk" else 0)


def say(name, value=""):
    global number
    number += 1
    write(f"[12/24/2026 - 01:15:{number % 60:02}PM] {number}|{name}|{value}\n")


write("[12/24/2026 - 01:15:00PM] SITest log opened (PC)\n")
say("start", start)
keys = "bfull screen", "bborderless", "isize w", "isize h"
say("window", " ".join(prefs["display/" + key] for key in keys))
if act == "hang":
    wait(30)
if act == "crash":
    write("[12/24/2026 - 01:15:09PM] 3|coins|12")
    crash()
while act == "talk":
    say("still here")
    wait(0.02)
say("sound", prefs["audiomenu/faudiomastervolume"] + ", unfocused " + custom["general/balwaysactive"])
say("plugins", " ".join(row for row in (lists / "Plugins.txt").read_text().split() if row[0] == "*"))
say("files", " ".join(sorted(p.relative_to(data).as_posix() for p in data.rglob("*") if p.is_file())))
say("steam", os.environ["SteamAppId"] + " " + os.environ["SteamGameId"])
say("extra", custom.get("papyrus/fupdatebudgetms", "none"))
say("picture", "counter open")
wait(0.05)
for name in ("Save1_new.ess", "Save2_new.ess"):
    (saves / name).write_bytes(b"TESV_SAVEGAME " + name.encode())
    os.utime(saves / name, (1e9 + number, 1e9 + number))
    say("save", name)
say("DONE")  # Papyrus may change letter case
write("[12/24/2026 - 01:15:59PM] Log closed\n")
log.close()
if act in ("linger", "stubborn"):
    wait(30)
leave()
'''


def created(pid):
    """Creation time of a live process on Linux, where window.created is not available."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
    except OSError:
        return None
    return None if fields[0] == "Z" else int(fields[19])


def end(pid, stamp):
    if stamp is None or created(pid) != stamp:
        return False
    os.kill(pid, signal.SIGKILL)
    while created(pid) == stamp:
        time.sleep(0.01)
    return True


class Desk:
    """A desktop made of files. A window has the number of its process."""
    def __init__(self, folder):
        self.folder, self.front, self.seen, self.awake = folder, PERSON, set(), []

    def programs(self):
        rows = [(int(path.name), path.read_text()) for path in self.folder.glob("[0-9]*")]
        return [row for row in rows if window.created(row[0]) is not None] + [(4, "steam.exe")]

    def find(self, pid):
        return pid if (self.folder / str(pid)).exists() else None

    def foreground(self):
        for pid, name in self.programs():
            if name == session.GAME and pid not in self.seen:  # A starting game comes forward once
                self.seen.add(pid)
                self.front = pid
        return self.front

    def focus(self, handle):
        self.front = handle
        return True

    def close(self, handle):
        (self.folder / f"close-{handle}").touch()

    def capture(self, handle, path):
        path.write_bytes(window.png(1, 1, b"\1\2\3"))
        return True


def furnish(root):
    """A small installation, a profile with an ordinary save, and the fake game."""
    game = root / "steamapps" / "common" / "Game"
    for path, content in {
            root / "steamapps" / f"appmanifest_{session.STEAM_APP}.acf":
                b'"AppState"\n{\n\t"LastOwner"\t\t"%d"\n}\n' % OWNER,
            game / session.GAME: b"MZ", game / "Data" / "Skyrim.esm": b"TES4",
            root / "profile" / "SkyrimPrefs.ini": PREFS, root / "profile" / "Skyrim.ini": b"[General]\r\n",
            root / "profile" / "Saves" / "Save1_ordinary.ess": b"TESV_SAVEGAME private",
            root / "lists" / "Plugins.txt": LISTED, root / "fake.py": FAKE_GAME.encode()}.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (root / "desk").mkdir()
    return root


def registry(keys):
    """A stand-in for winreg. keys holds the values of each key by its path."""
    @contextmanager
    def open_key(_, path):
        if path not in keys:
            raise FileNotFoundError(path)
        yield path

    def value(path, name):
        if name not in keys[path]:
            raise FileNotFoundError(name)
        return keys[path][name], 4

    def below(path):
        return [key.rsplit("\\", 1)[1] for key in keys if key.rsplit("\\", 1)[0] == path]

    return SimpleNamespace(HKEY_CURRENT_USER=1, OpenKey=open_key, QueryValueEx=value,
                           QueryInfoKey=lambda path: (len(below(path)), 0, 0), EnumKey=lambda path, n: below(path)[n])


@contextmanager
def rehearsal(root, act="good"):
    """Everything the runner asks of Windows and Steam, answered by the scratch PC."""
    desk, game = Desk(root / "desk"), root / "steamapps" / "common" / "Game"
    folders = root / "profile", root / "lists", game / "Data", desk.folder
    # In a virtual environment sys.executable only starts the real interpreter, which then has another number
    python = getattr(sys, "_base_executable", sys.executable)
    command = (python, "-I", "-S", str(root / "fake.py"), *map(str, folders), act)
    answers = dict(programs=desk.programs, find=desk.find, owner=lambda handle: handle,
                   foreground=desk.foreground, focus=desk.focus, close=desk.close, capture=desk.capture,
                   remote=lambda: False, version=lambda path: session.VERSION, stay_awake=desk.awake.append)
    if not WINDOWS:
        answers.update(created=created, end=end)

    def events(query):
        """Windows records the crash of the game that was started last."""
        if act not in ("crash", "late"):
            return ""
        with open(root / "private" / session.JOURNAL, "rb") as journal:
            return CRASH % next(step["created"] for step in session._read(journal)[1] if "pid" in step)

    # A killed program loses nothing that it has written, so only watch() flushes for real.
    with patch.multiple(window, **answers), patch.object(os, "fsync", lambda number: None), patch.multiple(
            session, POLL=0.02, HOLD=1, CLOSING=5, GRACE=0.3, STEAM_LAG=0, _steam=lambda: (0, ACCOUNT),
            _events=events):
        yield session.Places(game, root / "profile", root / "lists", root / "private", command)


def die(root, step, how):
    """Play a session in a process of its own, which ends for good at this journal step.

    It dies either "before" the step is on record, once it is "recorded" but not done, or when
    it is "half" done and a finished copy is about to take the place of the old file.
    """
    left, note = int(step), session._note

    def count(journal, name, **details):
        nonlocal left
        left -= 1
        if left < 0 and how == "before":
            os._exit(86)
        note(journal, name, **details)
        if left < 0 and how == "recorded":
            os._exit(86)

    def replace(source, target, swap=os.replace):
        if left < 0:
            os._exit(86)
        swap(source, target)

    with rehearsal(Path(root), "brisk") as places, patch.object(session, "_note", count), patch.object(
            os, "replace", replace):
        session.run(battery(), places)
    os._exit(0)


def watch(root):
    """Play a session in a process of its own and print each broken promise.

    Python reports every file operation here before it happens. Each change to the PC must be
    on record and flushed to disk by then, and nothing may look into the ordinary saves.
    """
    root, broken, flushed, looking = Path(root), [], {}, False
    journal, fsync = root / "private" / session.JOURNAL, os.fsync

    def flush(number):
        fsync(number)
        flushed[os.fstat(number).st_ino] = os.fstat(number).st_size

    def safe(path):
        now = os.stat(path)
        return flushed.get(now.st_ino) == now.st_size

    def look(event, args):
        nonlocal looking
        if looking or event not in ("open", "os.listdir", "os.scandir", "os.rename", "os.mkdir", "os.rmdir",
                                    "os.remove", "os.chmod"):
            return
        looking = True
        path = Path(str(args[1 if event == "os.rename" else 0]))
        if root / "profile" / "Saves" in (path, *path.parents):
            broken.append(f"{event} looked at {path.name}")
        reads = (event in ("os.listdir", "os.scandir") or event == "open" and set(args[1] or "r") <= set("rb")
                 or event == "os.mkdir" and path.is_dir())
        if not reads and any(root / part in path.parents for part in ("steamapps", "profile", "lists")):
            planned = json.loads(journal.read_bytes().split(b"\n")[-1]).get("path", "")
            # New content goes into a copy beside the file, which then takes its place.
            if not safe(journal) or str(path) != (planned + ".si-new" if event == "open" else planned):
                broken.append(f"{event} {path.name} without a flushed record")
            if event == "os.rename" and not safe(args[0]):
                broken.append(f"{path.name} was swapped in before it was flushed")
        looking = False

    with rehearsal(root, "brisk") as places, patch.object(os, "fsync", flush):
        sys.addaudithook(look)
        result = session.run(battery(), places)
    print(json.dumps([result.status, len(flushed), broken]), flush=True)
    os._exit(0)


def battery(**changes):
    """A session with room to spare, so that a busy PC does not fail the tests."""
    options = dict(name="test", files=FILES, plugins=("SITest.esp",), log="SITest", sentinel="|done|",
                   cell="SIRoom", first_line=20, silence=20, total=40, exit=20)
    return session.Session(**{**options, **changes})


def pc(root):
    """Every folder and byte that a session must leave as it found it."""
    paths = [path for part in ("steamapps", "profile", "lists") for path in (root / part).rglob("*")]
    return {path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
            for path in (*paths, *root.glob(session.RECORD))}


def lay_out(root, state):
    """Bring the invented PC into a state that pc() has described."""
    for part in ("steamapps", "profile", "lists"):
        shutil.rmtree(root / part)
    for name, content in state.items():
        path = root / name if content is None else (root / name).parent
        path.mkdir(parents=True, exist_ok=True)
        if content is not None:
            (root / name).write_bytes(content)


def link(place, target):
    """Let one folder stand in for another, the way that needs no special rights."""
    if WINDOWS:
        import _winapi
        _winapi.CreateJunction(str(target), str(place))
    else:
        place.symlink_to(target)


def changed(result, name):
    """The note about a file that the game has saved with changes of its own."""
    return f"{name} changed during the session. That version is {result.folder.name}/after/{name}"


class ScratchCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Spiele für Ж"  # Paths are not always plain
        self.root.mkdir()

    def pc(self, name="pc", mod=None):
        root = furnish(self.root / name)
        if mod:
            with rehearsal(root) as places:
                install.install(mod, places)
        return root

    def alone(self, function, *args):
        """Call a function of this module in a new process."""
        code = f"import sys; from tests import test_integration_session as t; t.{function}(*sys.argv[1:])"
        return subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)], cwd=ROOT, text=True,
                              capture_output=True, timeout=60, **QUIET)

    def kill(self, root, step, how="recorded"):
        done = self.alone("die", root, step, how)
        self.assertEqual((done.returncode, done.stderr), (86, ""))
        return root

    def wait_for(self, condition):
        give_up = time.monotonic() + 20
        while not condition():
            self.assertLess(time.monotonic(), give_up)
            time.sleep(0.01)

    def steps(self, mod=None):
        """The journal steps of one whole session, in order."""
        root = self.pc("whole", mod)
        with rehearsal(root, "brisk") as places:
            result = session.run(battery(), places)
        with open(result.folder / "journal.jsonl", "rb") as journal:
            return [row["step"] for row in session._read(journal)[1]]

    def die_everywhere(self, mod=None, look=lambda left: None):
        """Kill the runner at every step and recover each time. look sees what each death left behind."""
        steps = self.steps(mod)
        deaths = [(0, "before"), *((at, "recorded") for at in range(len(steps))),
                  *((at, "half") for at, step in enumerate(steps) if step == "write")]
        roots = [self.pc("%s-%s" % death, mod) for death in deaths]
        before = [pc(root) for root in roots]
        with ThreadPoolExecutor(2) as pool:  # Each runner also starts a game
            list(pool.map(lambda root, death: self.kill(root, *death), roots, deaths))
        for (at, how), root, was in zip(deaths, roots, before):
            with self.subTest(step=steps[at], at=at, how=how), rehearsal(root) as places:
                look(pc(root))
                self.assertEqual(session.recover(places.private).problems, [])
                self.check_clean(root, was)
                self.assertIsNone(session.recover(places.private))
                self.check_clean(root, was)
        return steps

    def cut_everywhere(self, mod=None):
        """Recover with every beginning of a journal, as if a power cut had taken the rest."""
        steps = self.steps(mod)
        for last in ("start", "ended"):  # Before the game has run, and afterwards
            root = self.pc(last, mod)
            before = pc(root)
            self.kill(root, steps.index(last))
            journal, staged = root / "private" / session.JOURNAL, pc(root)
            whole = journal.read_bytes()
            ends = [at for at in range(whole.index(b"\n") + 1, len(whole)) if whole[at] == ord("\n")]
            for number, end in enumerate((*ends, len(whole))):
                left = session._read(io.BytesIO(whole[:end]))[1]
                self.assertEqual(len(left), number)
                # A power cut may leave zeros in place of the next step.
                self.assertEqual(session._read(io.BytesIO(whole[:end] + b"\0" * 99))[1], left)
                with self.subTest(last=last, steps=number), rehearsal(root) as places:
                    lay_out(root, staged)
                    journal.write_bytes(whole[:end] + b'\n{"step": "wri')
                    self.assertEqual(session.recover(places.private).problems, [])
                    self.check_clean(root, before)

    def command(self, root, *args):
        """The exit code and the output of the command line."""
        screen = io.StringIO()
        with rehearsal(root) as places, patch.multiple(
                session, PRIVATE=places.private, installed=lambda: places), patch.object(
                sys, "argv", ["session", *args]), redirect_stdout(screen):
            return session.main(), screen.getvalue()

    def check_clean(self, root, before):
        self.assertEqual(pc(root), before)
        self.assertFalse((root / "private" / session.JOURNAL).exists())


class SessionTests(ScratchCase):
    def test_a_whole_session_obeys_its_description_and_leaves_no_trace(self):
        root = self.pc()
        before = pc(root)
        with rehearsal(root) as places:
            result = session.run(battery(ini={"papyrus": {"fUpdateBudgetMS": 2.4}}), places)
            self.assertEqual(window.stay_awake.__self__, [True, False])  # What the PC was asked, in order
        self.assertEqual((result.status, result.exit_code, result.crash), ("finished", 0, None))
        self.assertEqual(result.reason, "the last line arrived, then the game closed by itself")
        self.assertEqual((result.problems, result.notes), ([], [changed(result, "Plugins.txt"),
                                                                changed(result, "SkyrimPrefs.ini")]))
        self.assertEqual(result.lines, [
            "SITest log opened (PC)", "1|start|SIRoom", "2|window|0 0 1280 720",
            "3|sound|0.0000, unfocused 1", "4|plugins|*Liked.esp *SITest.esp",
            "5|files|SEQ/SITest.seq SITest.esp Scripts/SITest.pex Skyrim.esm", "6|steam|489830 489830",
            "7|extra|2.4", "8|picture|counter open", "9|save|Save1_new.ess", "10|save|Save2_new.ess",
            "11|DONE|", "Log closed"])
        self.check_clean(root, before)
        self.assertNotIn("STEAMAPPID", map(str.upper, os.environ))

        folder = root / "private" / result.folder.name
        self.assertRegex(folder.name, r"^\d{8}-\d{6}-test$")
        self.assertEqual(result.pictures, [folder / "pictures" / "01-counter-open.png"])
        self.assertTrue(result.pictures[0].read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(result.saves, [folder / "saves" / f"Save{n}_new.ess" for n in (1, 2)])
        self.assertEqual(result.saves[1].read_bytes(), b"TESV_SAVEGAME Save2_new.ess")
        self.assertIn(b"11|DONE|\r\n", (folder / "logs" / "User" / "SITest.0.log").read_bytes())
        self.assertIn(b"bFull Screen=1", (folder / "after" / "SkyrimPrefs.ini").read_bytes())
        stored = json.loads((folder / "result.json").read_text())
        self.assertEqual((stored["status"], stored["lines"]), ("finished", result.lines))
        self.assertEqual(stored["saves"], ["saves/Save1_new.ess", "saves/Save2_new.ess"])
        self.assertNotIn(str(self.root.parent), (folder / "result.json").read_text())

        # The file that keeps ordinary saves out of reach comes before the plugins change and goes after they are back.
        with open(folder / "journal.jsonl", "rb") as journal:
            steps = session._read(journal)[1]
        for step, order in (("write", 1), ("restore", -1)):
            paths = [Path(row["path"]).name for row in steps if row["step"] == step][::order]
            self.assertEqual((len(paths), paths[:3]), (6, ["SkyrimPrefs.ini", "SkyrimCustom.ini", "Plugins.txt"]))

        times = result.timings
        self.assertEqual(len(result.arrived), len(result.lines))
        self.assertEqual(sorted(result.arrived), result.arrived)
        self.assertLessEqual(times["window"], times["first_line"])
        self.assertLess(times["first_line"], times["last_line"])
        self.assertLessEqual(times["last_line"], times["exit"])
        self.assertEqual(times["focus_returned"], 1)

    def test_every_failure_has_its_own_status_and_still_restores(self):
        closed, ended = ["the game closed when asked"], ["the game had to be ended"]
        crash = "Windows recorded a crash with code c0000005 in d3d11.dll"
        cases = (("mute", dict(first_line=1.5), "no first line", closed),
                 ("hang", dict(silence=0.5), "silence", closed),
                 ("talk", dict(total=1.5), "total time", closed),
                 ("linger", dict(exit=0.3), "no exit", closed),
                 ("stubborn", dict(exit=0.3), "no exit", ended),
                 ("crash", {}, "ended early", [crash, "the log was cut off inside its last line"]),
                 ("late", {}, "finished", [crash]),
                 ("gone", {}, "no process", []), ("missing", {}, "no process", []))
        for act, changes, status, notes in cases:
            with self.subTest(act=act):
                root = self.pc(act)
                before = pc(root)
                with rehearsal(root, act) as places:
                    if act == "missing":
                        places.command = (str(root / "no such program"),)
                    if act == "stubborn":
                        session.CLOSING = 0.3
                    result = session.run(battery(**changes), places)
                self.assertEqual((result.status, result.notes, result.problems), (status, notes, []))
                # Whoever reads the result can see what stood on the screen.
                seen = [path.name for path in result.pictures if "the-end" in path.name]
                self.assertEqual(len(seen), notes in (closed, ended))
                self.assertEqual(result.crash is not None, act in ("crash", "late"))
                if act == "crash":
                    self.assertEqual(result.exit_code, 0xC0000005 if WINDOWS else 5)
                    self.assertEqual(result.lines[-1], "2|window|0 0 1280 720")
                if act == "late" and WINDOWS:  # Elsewhere this exit code means nothing
                    self.assertRegex(result.reason, "crashed with code 0xc0000005")
                self.check_clean(root, before)

    def test_settings_wait_until_an_unexpected_launcher_has_closed(self):
        root = self.pc()
        before = pc(root)
        with rehearsal(root, "launcher") as places:
            session.GRACE = 20
            result = session.run(battery(exit=0.3), places)
            self.assertEqual(result.status, "launcher")
            self.assertRegex(result.problems[0], "SkyrimSELauncher.exe is still running")
            self.assertTrue((places.profile / "SkyrimCustom.ini").exists())
            with self.assertRaisesRegex(ValueError, "SkyrimSELauncher.exe is running.*unfinished"):
                session.run(battery(), places)
            (root / "desk" / "leave").touch()
            self.assertEqual(session.recover(places.private).problems, [])
        self.check_clean(root, before)

    def test_an_interrupted_runner_closes_the_game_and_restores(self):
        root = self.pc()
        before = pc(root)

        def interrupt(*_):
            raise KeyboardInterrupt

        # The second one comes while the runner takes its last picture.
        with rehearsal(root, "hang") as places, patch.object(window, "focus", interrupt), patch.object(
                session, "_picture", interrupt):
            with self.assertRaises(KeyboardInterrupt):
                session.run(battery(), places)
        self.check_clean(root, before)
        stored = json.loads(next((root / "private").glob("*/result.json")).read_text())
        self.assertEqual((stored["status"], stored["notes"]), ("interrupted", ["the game closed when asked"]))

    def test_an_impatient_interrupt_ends_the_game_at_once(self):
        root, start, games = self.pc(), subprocess.Popen, []
        before = pc(root)

        def interrupt(*_):
            raise KeyboardInterrupt

        with rehearsal(root, "stubborn") as places, patch.object(window, "close", interrupt), patch.object(
                subprocess, "Popen", lambda *args, **more: games.append(start(*args, **more)) or games[-1]):
            with self.assertRaises(KeyboardInterrupt):
                session.run(battery(exit=0.3), places)
        self.assertIsNotNone(games[0].wait(5))
        self.check_clean(root, before)

    def test_a_game_that_could_not_be_put_on_record_is_not_left_running(self):
        root, note = self.pc(), session._note
        before = pc(root)

        def full(journal, step, **details):
            if step == "started":
                raise OSError(28, "the disk is full")
            note(journal, step, **details)

        with rehearsal(root, "hang") as places, patch.object(session, "_note", full):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("interrupted", []))
        self.assertIn("the disk is full", result.reason)
        self.assertIsNotNone(result.exit_code)
        self.check_clean(root, before)

    def test_a_file_that_changes_during_the_preparation_stops_the_session(self):
        root, note = self.pc(), session._note
        listed = root / "lists" / "Plugins.txt"

        def change(journal, step, **details):
            note(journal, step, **details)
            listed.write_bytes(LISTED + b"*New.esp\n")

        with rehearsal(root) as places, patch.object(session, "_note", change):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("not started", []))
        self.assertEqual(result.reason, "Plugins.txt changed while the session was being prepared")
        self.assertEqual(listed.read_bytes(), LISTED + b"*New.esp\n")
        listed.write_bytes(LISTED)
        self.check_clean(root, pc(self.pc("untouched")))

    def test_a_twin_from_another_checkout_keeps_its_files(self):
        # Two checkouts have two journals, so an equal file belongs to whoever has recorded it.
        root, note = self.pc(), session._note
        twin = root / "steamapps" / "common" / "Game" / "Data" / "SITest.esp"

        def place(journal, step, **details):
            note(journal, step, **details)
            if step == "make folder":
                twin.write_bytes(FILES["SITest.esp"])

        with rehearsal(root) as places, patch.object(session, "_note", place):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("not started", []))
        self.assertEqual(result.reason, "SITest.esp changed while the session was being prepared")
        self.assertEqual(twin.read_bytes(), FILES["SITest.esp"])

    def test_a_plugin_list_edited_during_the_session_is_kept_and_reported(self):
        root = self.pc()
        listed = root / "lists" / "Plugins.txt"

        def edit(result, pid, name):
            listed.write_bytes(listed.read_bytes() + b"*Another.esp\n")

        with rehearsal(root, "linger") as places, patch.object(session, "_picture", edit):
            result = session.run(battery(exit=0.3), places)
        original = f"{result.folder.name}/before/Plugins.txt"
        self.assertEqual(result.problems, [
            f"Plugins.txt was changed by something else and left alone. The original is {original}."
            " Copy that back, or accept the change with recover --keep"])
        self.assertIn(b"*Another.esp", listed.read_bytes())
        self.assertEqual((result.folder / "before" / "Plugins.txt").read_bytes(), LISTED)
        self.assertEqual((root / "profile" / "SkyrimPrefs.ini").read_bytes(), PREFS)

    def test_a_changed_skyrimcustom_cannot_begin_the_next_game_in_the_test_cell(self):
        root = self.pc()
        before, custom = pc(root), root / "profile" / "SkyrimCustom.ini"

        def rewrite(*_):
            custom.write_bytes(custom.read_bytes().replace(b"\r\n", b"\n") + b"[Added]\nbNew=1\n")

        with rehearsal(root) as places:
            with patch.object(session, "_picture", rewrite):
                result = session.run(battery(), places)
            self.assertEqual((result.status, result.problems), ("finished", []))
            self.assertIn(changed(result, "SkyrimCustom.ini"), result.notes)
            self.assertIn(b"[Added]", (result.folder / "after" / "SkyrimCustom.ini").read_bytes())
            self.check_clean(root, before)
            # The game may also delete it.
            with patch.object(session, "_picture", lambda *_: custom.unlink()):
                self.assertEqual(session.run(battery(name="again"), places).problems, [])
        self.check_clean(root, before)

    def test_a_touched_ordinary_save_folder_is_reported(self):
        root = self.pc()
        stray = root / "profile" / "Saves" / "Autosave1.ess"
        with rehearsal(root) as places, patch.object(session, "_picture", lambda *_: stray.touch()):
            result = session.run(battery(), places)
        self.assertEqual(result.status, "finished")
        self.assertIn("Saves changed during the session. No test should do that", result.notes)
        self.assertNotIn("Skyrim.ini", " ".join(result.notes))

    def test_trouble_while_preparing_is_a_refusal(self):
        root, read = self.pc(), session._content
        before = pc(root)

        def held(path):
            if Path(path).name == "Plugins.txt":
                raise PermissionError(13, "in use")
            return read(path)

        with rehearsal(root) as places:
            with patch.object(session, "_content", held):
                with self.assertRaisesRegex(ValueError, "not started: .*in use"):
                    session.run(battery(), places)
            with patch.object(session, "_add", side_effect=OSError(28, "the disk is full")):
                with self.assertRaisesRegex(ValueError, "not started: .*the disk is full"):
                    session.run(battery(), places)
        self.check_clean(root, before)

    def test_settings_that_a_swap_would_harm_are_refused(self):
        root = self.pc()
        with rehearsal(root) as places:
            for path in (places.profile / "SkyrimPrefs.ini", places.lists / "Plugins.txt"):
                plain = path.read_bytes()
                path.write_bytes(plain.decode().encode("utf-16"))
                # What begins with "not started" is what the status command says, too.
                with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "not started: .*not plain text"):
                    session.run(battery(), places)
                path.write_bytes(plain)
                os.link(path, root / "second name")
                with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "not started: .* is a link"):
                    session.run(battery(), places)
                self.assertTrue(os.path.samefile(path, root / "second name"))
                (root / "second name").unlink()
                if WINDOWS:
                    os.chmod(path, stat.S_IREAD)
                    with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "started: .*write-protected"):
                        session.run(battery(), places)
                    os.chmod(path, stat.S_IWRITE)

    def test_a_linked_folder_keeps_its_own_files(self):
        root = self.pc()
        links = root / "steamapps" / "common" / "Game" / "Data" / "Scripts", root / "profile" / "Logs"
        for number, place in enumerate(links):
            target = root / f"elsewhere {number}"
            target.mkdir()
            (target / "Theirs.pex").write_bytes(b"theirs")
            link(place, target)
        before = pc(root)
        with rehearsal(root, "brisk") as places:
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("finished", []))
        self.check_clean(root, before)
        for number, place in enumerate(links):
            self.assertTrue(os.path.samefile(place, root / f"elsewhere {number}"))
            self.assertEqual([path.name for path in place.iterdir()], ["Theirs.pex"])

    def test_any_sign_of_a_running_game_counts(self):
        """On 24 December 2026 another game ran while Steam's RunningAppID was 0."""
        steam = r"Software\Valve\Steam"
        idle = {steam: {"RunningAppID": 0}, steam + r"\ActiveProcess": {"ActiveUser": 78}, steam + r"\Apps": {},
                steam + r"\Apps\10": {"Installed": 1}, steam + r"\Apps\20": {"Running": 0}}
        for keys, found in ((idle, (0, 78)), ({**idle, steam + r"\Apps\30": {"Running": 1}}, (30, 78)),
                            ({**idle, steam: {"RunningAppID": 40}}, (40, 78)), ({}, (0, 0))):
            with patch.dict(sys.modules, winreg=registry(keys)):
                self.assertEqual(session._steam(), found)

    def test_a_failed_picture_does_not_stop_the_battery(self):
        root = self.pc()
        with rehearsal(root) as places, patch.object(window, "capture", side_effect=ValueError("no answer")):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.pictures, result.missed), ("finished", [], 1))
        self.assertEqual(result.notes[0], "no picture of counter-open: no answer")

    def test_a_picture_of_nothing_counts_as_missed(self):
        for shows, missed in ((True, 0), (False, 1)):
            with rehearsal(self.pc(f"shows {shows}")) as places, patch.object(window, "capture", lambda *_: shows):
                result = session.run(battery(), places)
            self.assertEqual((result.status, len(result.pictures), result.missed), ("finished", 1, missed))

    def test_the_keyboard_is_not_fought_over(self):
        game, tries = SimpleNamespace(pid=5, returncode=None, poll=lambda: None), []
        result = session.Result("test", self.root)
        with rehearsal(self.pc()), patch.object(window, "foreground", lambda: 5), patch.object(
                window, "focus", lambda handle: bool(tries.append(handle))):
            status, _ = session._follow(battery(first_line=0.5), game, repeat([]), time.monotonic(), PERSON,
                                        result)
        self.assertEqual((status, tries), ("no first line", [PERSON] * session.FOCUS_RETURNS))
        self.assertEqual(result.timings["focus_returned"], 0)

    def test_refuses_an_unready_pc_and_names_no_account(self):
        root, steam = self.pc(), (1, "steam.exe")
        cases = (
            ("programs", lambda: [steam, (2, "skyrimse.EXE")], "SkyrimSE.exe is running"),
            ("programs", lambda: [steam, (2, "SkyrimSELauncher.exe")], "SkyrimSELauncher.exe is running"),
            ("programs", lambda: [steam, (2, "CreationKit.exe")], "CreationKit.exe is running"),
            ("programs", lambda: [(2, "other.exe")], "Steam is not running"),
            ("_steam", lambda: (620, ACCOUNT), "Steam reports a running game"),
            ("_steam", lambda: (0, 78), "account"), ("_steam", lambda: (0, 0), "account"),
            ("remote", lambda: True, "remote desktop"),
            ("version", lambda path: "1.6.1170.0", "1.6.1170.0 instead of 1.7.104.0"))
        with rehearsal(root) as places:
            before = pc(root)
            self.assertEqual(session.refusals(places), [])
            for name, answer, reason in cases:
                target = session if name.startswith("_") else window
                with self.subTest(reason=reason), patch.object(target, name, answer):
                    with self.assertRaisesRegex(ValueError, reason) as caught:
                        session.run(battery(), places)
                    self.assertNotRegex(str(caught.exception), rf"\b({ACCOUNT}|78|{OWNER})\b")
            manifest = places.game.parents[1] / f"appmanifest_{session.STEAM_APP}.acf"
            manifest.write_bytes(b"no owner")
            with patch.object(session, "_steam", lambda: (0, 0)):
                self.assertRegex(session.refusals(places)[0], "account")
            manifest.write_bytes(before["steamapps/" + manifest.name])
        self.check_clean(root, before)
        self.assertFalse((root / "private").exists())

    def test_nothing_that_is_already_there_gets_replaced(self):
        root = self.pc()
        with rehearsal(root) as places:
            for path in (places.profile / "SkyrimCustom.ini", places.game / "Data" / "sitest.esp",
                         places.game / "Data" / "SEQ" / "SITest.seq", places.lists / "Plugins.txt.si-new",
                         places.profile / "Logs" / "Script" / "Papyrus.2.log",
                         places.profile / "Logs" / "Script" / "User" / "SITest.0.log"):
                if path.name == "sitest.esp" and not WINDOWS:
                    path = path.with_name("SITest.esp")
                made = not path.parent.exists()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"somebody's")
                before = pc(root)
                with self.subTest(path=path.name):
                    with self.assertRaisesRegex(ValueError, "already there|in the way|started: .*interruption"):
                        session.run(battery(), places)
                self.check_clean(root, before)
                shutil.rmtree(path.parent) if made else path.unlink()
            # Logs that the game leaves alone do not matter, and stay.
            other = places.profile / "Logs" / "Script" / "User" / "Another.0.log"
            other.parent.mkdir(parents=True)
            other.write_bytes(b"somebody's")
            before = pc(root)
            self.assertEqual(session.run(battery(), places).status, "finished")
        self.check_clean(root, before)

    def test_rejects_a_careless_description_before_any_change(self):
        root = self.pc()
        paths = ("../x.pex", "/x.pex", "C:/x.pex", "a\\b.pex", "a//b.pex", "a/", "NUL.pex", "Scripts/com1",
                 "x.pex ", "SITEST.ESP")
        cases = (
            dict(name="../up"), dict(cell=""), dict(cell="A Room"), dict(log="a/b"),
            dict(sentinel=" "), dict(silence=0), dict(size=(1280, 0)), dict(size=(1280.0, 720)),
            *(dict(files={"SITest.esp": b"TES4", name: b""}) for name in paths),
            dict(files={"SITest.esp": "text"}), dict(plugins=("Missing.esp",)), dict(plugins=("Skyrim",)),
            dict(plugins=("SITest.esp", "sitest.ESP")), dict(ini={"General": {"BALWAYSACTIVE": 0}}),
            dict(ini={"general": {"sstartingcell": "Other"}}), dict(ini={"Papyrus": {"a": "1\r\n[General]"}}))
        with rehearsal(root) as places:
            before = pc(root)
            for changes in cases:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    session.run(battery(**changes), places)
            prefs = places.profile / "SkyrimPrefs.ini"
            for text in (PREFS.replace(b"iSize W", b"iSize"), PREFS + b"[Display]\r\niSize W=1\r\n"):
                prefs.write_bytes(text)
                with self.assertRaisesRegex(ValueError, "iSize W . times"):
                    session.run(battery(), places)
            prefs.write_bytes(PREFS)
        self.check_clean(root, before)


class RecoveryTests(ScratchCase):
    def test_every_byte_returns_wherever_the_runner_dies(self):
        self.assertEqual(list(dict.fromkeys(self.die_everywhere())), [
            "make folder", "write", "start", "started", "ended", "restore", "collect", "remove folder", "finish"])

    def test_every_byte_returns_wherever_the_journal_was_cut(self):
        self.cut_everywhere()

    def test_recovery_works_after_the_checkout_has_moved(self):
        root = self.pc()
        before = pc(root)
        self.kill(root, self.steps().index("ended"))
        moved = (root / "private").rename(root / "moved")
        with rehearsal(root):
            result = session.recover(moved)
        self.assertEqual((result.problems, result.folder.parent, len(result.saves)), ([], moved, 2))
        self.assertFalse((root / "private").exists())
        self.assertEqual(pc(root), before)

    def test_a_full_disk_cannot_stop_the_way_back(self):
        class Full(io.FileIO):
            def write(self, data):
                if full:
                    raise OSError(28, "the disk is full")
                return super().write(data)

        def fill(journal, step, note=session._note, **details):
            nonlocal full
            note(journal, step, **details)
            full = full or step == last

        for last in ("write", "started", "ended", "restore", "remove folder"):
            root, full = self.pc(last), False
            before = pc(root)
            with self.subTest(last=last), rehearsal(root, "brisk") as places, patch.object(
                    session, "_note", fill), patch.object(
                    session, "open", lambda path, mode, _=0: Full(path, mode), create=True):
                self.assertIn("the disk is full", " ".join(session.run(battery(), places).problems))
                # Deleting needs no room, so the next game begins as usual and without the test's files.
                self.assertFalse((places.profile / "SkyrimCustom.ini").exists())
                self.assertEqual({name for name in pc(root) if name.startswith("steamapps")},
                                 {name for name in before if name.startswith("steamapps")})
                last, full = "never", False
                self.assertEqual(session.recover(places.private).problems, [])
                self.check_clean(root, before)

    @unittest.skipUnless(WINDOWS, "only Windows refuses to delete what is read-only")
    def test_what_onedrive_marks_read_only_is_removed_too(self):
        root = self.pc()
        before = pc(root)

        def mark(journal, step, note=session._note, **details):
            note(journal, step, **details)
            if step == "ended":
                for name in set(pc(root)) - set(before):
                    os.chmod(root / name, stat.S_IREAD)

        with rehearsal(root, "brisk") as places, patch.object(session, "_note", mark):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("finished", []))
        self.check_clean(root, before)

    def test_recovery_waits_for_a_game_it_knows_only_by_name(self):
        root = self.pc()
        before = pc(root)
        self.kill(root, self.steps().index("started"), "before")
        self.wait_for(lambda: list((root / "desk").glob("[0-9]*")))
        with rehearsal(root) as places:
            self.assertEqual(session.recover(places.private).lines[-1], "Log closed")
        self.check_clean(root, before)

    def test_recovery_can_close_the_game_that_was_left_running(self):
        root = self.pc()
        before = pc(root)
        with rehearsal(root, "hang") as places:
            plan, contents = session._plan(battery(), places)
            with session._begin(places.private / session.JOURNAL, plan) as journal:
                session._apply(journal, plan, contents)
                game = subprocess.Popen(places.command, **QUIET)
                self.addCleanup(game.wait)
                session._note(journal, "start")
                session._note(journal, "started", pid=game.pid, created=window.created(game.pid))
            self.wait_for(lambda: window.find(game.pid))
            result = session.recover(places.private, seconds=0.1)
            self.assertRegex(result.problems[0], "SkyrimSE.exe is still running")
            self.assertIsNone(game.poll())
            result = session.recover(places.private, stop=True)
            self.assertEqual((result.status, result.problems), ("interrupted", []))
            self.assertEqual(result.notes, ["the game closed when asked"])
        self.check_clean(root, before)

    def test_changes_by_somebody_else_are_kept_and_reported(self):
        root = self.kill(self.pc(), self.steps().index("ended"))
        profile, data = root / "profile", root / "steamapps" / "common" / "Game" / "Data"
        edits = {profile / "SkyrimPrefs.ini": PREFS.replace(b"iSize W=2560", b"iSize W=1920"),
                 root / "lists" / "Plugins.txt": LISTED + b"*Another.esp\n*SITest.esp\n",
                 profile / "SkyrimCustom.ini": b"[General]\r\nuGridsToLoad=5\r\n",
                 data / "SITest.esp": b"TES4 edited"}
        for path, content in {**edits, data / "SEQ" / "Another.seq": b"theirs"}.items():
            path.write_bytes(content)
        with rehearsal(root) as places:
            for _ in range(2):  # Asking again changes nothing
                result = session.recover(places.private)
                self.assertEqual({text.split()[0] for text in result.problems}, {path.name for path in edits})
                self.assertEqual({path: path.read_bytes() for path in edits}, edits)
            self.assertEqual((result.folder / "before" / "SkyrimPrefs.ini").read_bytes(), PREFS)
            self.assertEqual((result.folder / "before" / "Plugins.txt").read_bytes(), LISTED)
            # The rest is back, except for a new folder that now holds a file of theirs.
            self.assertFalse((data / "Scripts").exists())
            self.assertEqual([path.name for path in (data / "SEQ").iterdir()], ["Another.seq"])
            self.assertEqual(len(result.notes), 1)
            self.assertIn("the folder SEQ was kept: ", result.notes[0])
            with self.assertRaisesRegex(ValueError, "unfinished"):
                session.run(battery(), places)
            # The person puts one file right and keeps the others.
            (root / "lists" / "Plugins.txt").write_bytes(LISTED)
            shutil.rmtree(result.folder / "before")
            result = session.recover(places.private, keep=True)
            self.assertEqual(result.problems, [])
            self.assertIn("SkyrimPrefs.ini was changed by something else", " ".join(result.notes))
            self.assertEqual((result.folder / "before" / "SkyrimPrefs.ini").read_bytes(), PREFS)
            touched = {path.name for path in edits if path.read_bytes() != edits[path]}
            self.assertEqual(touched, {"Plugins.txt"})
            self.assertIsNone(session.recover(places.private))

    def test_later_edits_count_even_if_the_person_always_plays_silent_and_in_a_window(self):
        root = self.pc()
        prefs = root / "profile" / "SkyrimPrefs.ini"
        quiet = session._with_values(PREFS, [("Display", "bFull Screen", "0"),
                                             ("Display", "bBorderless", "0"),
                                             ("AudioMenu", "fAudioMasterVolume", "0.0000")])
        for original, same in ((PREFS, True), (quiet, False)):
            prefs.write_bytes(original)
            with self.subTest(same=same), rehearsal(root) as places:
                plan, contents = session._plan(battery(), places)
                row = next(row for row in plan["files"] if row["path"] == str(prefs))
                later = contents[prefs].replace(b"fGamma=1.0000", b"fGamma=1.2000")
                self.assertEqual(session._still_ours(plan, [], row, later), same)
                self.assertTrue(session._still_ours(plan, [{"left": session._hash(later)}], row, later))

    def test_settings_that_a_power_cut_left_empty_are_put_back(self):
        ended = self.steps().index("ended")
        for name, content in (("empty", b""), ("zeros", b"\0" * 99)):  # The game was writing them when the power went
            root = self.pc(name)
            before = pc(root)
            self.kill(root, ended)
            for path in (root / "profile" / "SkyrimPrefs.ini", root / "lists" / "Plugins.txt"):
                path.write_bytes(content)
            with self.subTest(name), rehearsal(root) as places:
                self.assertEqual(session.recover(places.private).problems, [])
                self.check_clean(root, before)

    def test_files_that_were_never_written_are_nobodys_problem(self):
        root = self.kill(self.pc(), 0)  # The first folder was planned but not even made
        logs, prefs = root / "profile" / "Logs", root / "profile" / "SkyrimPrefs.ini"
        (logs / "Script").mkdir(parents=True)
        (logs / "Script" / "Papyrus.0.log").write_bytes(b"theirs")
        prefs.write_bytes(b"theirs")
        before = pc(root)
        with rehearsal(root) as places:
            result = session.recover(places.private)
        self.assertEqual((result.problems, result.notes), ([], []))
        self.check_clean(root, before)

    def test_a_file_in_use_is_tried_again_and_otherwise_left_for_later(self):
        root = self.pc()
        before, replace, refused = pc(root), os.replace, []
        self.kill(root, self.steps().index("ended"))

        def held(source, target):
            if target == root / "profile" / "SkyrimPrefs.ini" and len(refused) < limit:
                refused.append(target)
                raise PermissionError(13, "in use")
            replace(source, target)

        with rehearsal(root) as places, patch.object(session, "HOLD", 0.3), patch.object(os, "replace", held):
            limit = 1000
            self.assertEqual(session.recover(places.private).problems,
                             ["SkyrimPrefs.ini could not be put back: in use"])
            wrong = {name for name, content in pc(root).items() if before.get(name, 0) != content}
            self.assertEqual(wrong, {"profile/SkyrimPrefs.ini", "profile/SkyrimPrefs.ini.si-new"})
            limit = len(refused) + 3
            self.assertEqual(session.recover(places.private).problems, [])
        self.check_clean(root, before)

    def test_every_written_file_is_read_back(self):
        replace = os.replace

        def spoil(source, target):
            if Path(target).name == name:
                Path(source).write_bytes(b"half")
            replace(source, target)

        root, name = self.pc("placing"), "SITest.esp"
        with rehearsal(root) as places, patch.object(os, "replace", spoil):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.reason), ("not started", "SITest.esp did not arrive whole"))
        self.assertRegex(result.problems[0], "SITest.esp was changed by something else.*did not exist before")

        root, name = self.kill(self.pc("restoring"), self.steps().index("ended")), "Plugins.txt"
        with rehearsal(root) as places, patch.object(os, "replace", spoil):
            result = session.recover(places.private)
        self.assertEqual(result.problems, [
            "Plugins.txt could not be put back: the original bytes did not arrive whole"])
        self.assertTrue((places.private / session.JOURNAL).exists())

    def test_each_step_is_on_disk_before_its_change_and_ordinary_saves_stay_closed(self):
        for name, mod in (("plain", None), ("with the mod", MOD)):
            done = self.alone("watch", self.pc(name, mod))
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            status, flushed, broken = json.loads(done.stdout)
            self.assertEqual((status, broken), ("finished", []))
            self.assertGreater(flushed, 10)

    def test_a_journal_cut_short_or_damaged_does_no_harm(self):
        root = self.pc()
        before = pc(root)
        self.kill(root, self.steps().index("start"))
        journal = root / "private" / session.JOURNAL
        whole = journal.read_bytes()
        with rehearsal(root) as places:
            wrong = whole.replace(b'"was": "', b'"was": "AAAA', 1)
            for damaged in (wrong, b"{}\n", b"\0" * 50 + b"\n"):
                journal.write_bytes(damaged)
                with self.subTest(damaged=damaged[:20]), self.assertRaisesRegex(ValueError, "damaged"):
                    session.recover(places.private)
                self.assertEqual(journal.read_bytes(), damaged)
            # The last record was cut short, so its step was never taken.
            journal.write_bytes(whole + b'\n{"step": "sta')
            self.assertEqual(session.recover(places.private).problems, [])
            self.check_clean(root, before)
            # The plan itself was cut short, so nothing had been changed. It is kept all the same.
            journal.write_bytes(whole[:200])
            self.assertIsNone(session.recover(places.private))
            self.assertEqual(journal.with_name("cut-short.jsonl").read_bytes(), whole[:200])
        self.check_clean(root, before)

    def test_a_session_that_is_being_played_is_left_alone(self):
        root, looked = self.pc(), []
        before, journal = pc(root), root / "private" / session.JOURNAL

        def look(*_):  # The script asks for a picture in the middle of the game.
            looked.append(pc(root))
            with self.assertRaisesRegex(ValueError, "SkyrimSE.exe is running.*unfinished"):
                session.run(battery(), places)
            with self.assertRaisesRegex(ValueError, "unfinished"):
                session._begin(journal, {})
            with self.assertRaisesRegex(ValueError, "right now"):
                session.recover(places.private, stop=True)
            self.assertEqual(self.command(root, "status"), (
                1, "Session test, last step: started. It is being played or put back right now.\n"))
            if WINDOWS:  # Not even a careless clean-up can take the journal away
                with self.assertRaises(PermissionError):
                    journal.unlink()
            self.assertEqual(pc(root), looked[0])

        with rehearsal(root) as places, patch.object(session, "_picture", look):
            self.assertEqual(session.run(battery(), places).status, "finished")
        self.assertEqual(len(looked), 1)
        self.check_clean(root, before)


class InstalledTests(ScratchCase):
    """Somebody plays with the mod on this PC, so install.py has put it into the game."""

    def test_the_game_sees_the_test_in_place_of_the_mod(self):
        same = {"SITest.esp": b"TES4 older", "Scripts/SITest.pex": b"older", "Scripts/SIGone.pex": b"gone"}
        cases = [("another plugin", MOD, "SITest.esp"), ("the same plugin", same, "SITest.esp")]
        if WINDOWS:  # Elsewhere other letter case means another file
            cases.append(("another spelling", same, "sitest.ESP"))
        for name, mod, plugin in cases:
            root, seen = self.pc(name, mod), []
            before = pc(root)

            def look(*_):
                seen.append(pc(root))
                (next(places.profile.glob("SI_*")) / "Save3_cut.ess").touch()  # What a dying game may leave

            with self.subTest(mod=name), rehearsal(root) as places:
                with patch.object(session, "_picture", look):
                    result = session.run(battery(plugins=(plugin,)), places)
                self.assertEqual((result.status, result.problems, len(result.saves)), ("finished", [], 3))
                self.assertEqual(result.notes, [changed(result, "Plugins.txt"), changed(result, "SkyrimPrefs.ini")])
                self.assertIn(f"4|plugins|*Liked.esp *{plugin}", result.lines)
                there = {name[len(DATA):]: content for name, content in seen[0].items()
                         if name.startswith(DATA) and content is not None}
                self.assertEqual(there, {**FILES, "Skyrim.esm": b"TES4"})
                self.check_clean(root, before)
                self.assertEqual(install.status(places)[1:], [f"  {next(iter(mod))} is switched on"])

    def test_a_test_that_names_the_installed_plugin_meets_the_mod_as_it_is(self):
        mod, seen, plugins = {**MOD, "SIMore.esp": b"TES4 more"}, [], ("SIMod.esp", "SITest.esp")
        root, files = self.pc(mod=mod), {name: content for name, content in FILES.items() if name not in MOD}
        (root / "lists" / "Plugins.txt").write_bytes(b"*SIMod.esp\n*Liked.esp\n*SIMore.esp\n")  # Sorted by the person
        before = pc(root)
        with rehearsal(root) as places, patch.object(session, "_picture", lambda *_: seen.append(pc(root))):
            with self.assertRaisesRegex(ValueError, "SITest.pex is already there"):  # Never a mixture of both
                session.run(battery(plugins=plugins), places)
            self.check_clean(root, before)
            result = session.run(battery(plugins=plugins, files=files), places)
        self.assertEqual((result.status, result.problems), ("finished", []))
        self.assertIn("4|plugins|*SIMod.esp *Liked.esp *SIMore.esp *SITest.esp", result.lines)
        self.assertEqual(result.notes[0], "SIMod.esp was not among the files, so the test met the installed one")
        self.assertEqual({name: seen[0].get(DATA + name) for name in {**mod, **files}}, {**mod, **files})
        self.check_clean(root, before)

    def test_what_belongs_to_the_mod_is_off_even_without_a_record(self):
        """An earlier test or a mod manager may have left a plugin of this project. Another one may need the mod."""
        root, stock = self.pc(mod=MOD), "Skyrim.esm"
        for plugin in (Plugin("SIOld.esp", (stock,), session.AUTHOR), Plugin("Other.esp", (stock,), "Somebody else"),
                       Plugin("Patch.esp", (stock, "SIMOD.esp"), "Somebody else")):
            (root / DATA / plugin.name).write_bytes(plugin.files()[plugin.name])
            with open(root / "lists" / "Plugins.txt", "a") as listed:
                listed.write(f"*{plugin.name}\n")
        before = pc(root)
        with rehearsal(root) as places:
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("finished", []))
        self.assertIn("4|plugins|*Liked.esp *Other.esp *SITest.esp", result.lines)
        self.check_clean(root, before)

    def test_every_byte_returns_wherever_the_runner_dies(self):
        def look(left):
            """Whoever starts Skyrim now has the whole mod, or else no way to an ordinary save."""
            if "profile/SkyrimCustom.ini" not in left:
                self.assertIn(b"*SIMod.esp", left["lists/Plugins.txt"])
                self.assertEqual({name: left.get(DATA + name) for name in MOD}, MOD)

        self.assertEqual(self.die_everywhere(MOD, look).count("restore"), 9)

    def test_every_byte_returns_wherever_the_journal_was_cut(self):
        self.cut_everywhere(MOD)

    def test_folders_that_somebody_has_tidied_away_are_made_again(self):
        root = self.pc(mod=MOD)
        before = pc(root)
        self.kill(root, self.steps(MOD).index("ended"))
        for name in ("SEQ", "Scripts"):  # They held nothing but files of the test
            shutil.rmtree(root / DATA / name)
        with rehearsal(root) as places:
            self.assertEqual(session.recover(places.private).problems, [])
        self.check_clean(root, before)

    def test_ordinary_saves_stay_out_of_reach_until_the_mod_is_back(self):
        root, replace, held = self.pc(mod=MOD), os.replace, True
        before, script, custom = pc(root), root / DATA / "Scripts" / "SIMod.pex", root / "profile" / "SkyrimCustom.ini"

        def swap(source, target):
            if held and target == script:
                raise PermissionError(13, "in use")
            replace(source, target)

        with rehearsal(root) as places, patch.object(session, "HOLD", 0), patch.object(os, "replace", swap):
            result = session.run(battery(), places)
            self.assertEqual([text.split()[0] for text in result.problems], ["SIMod.pex", "SkyrimCustom.ini"])
            self.assertIn(result.folder.name.encode(), custom.read_bytes())
            guard = custom.read_bytes()
            for others in (b"[General]\r\nuGridsToLoad=5\r\n", None):  # Now nothing keeps the saves out of reach
                custom.unlink()
                if others:
                    custom.write_bytes(others)
                self.assertEqual(session.recover(places.private).problems[1:], [
                    "Nobody should open a save until then, because the mod may be out of the game"])
            custom.write_bytes(guard)
            held = False
            self.assertEqual(session.recover(places.private).problems, [])
        self.check_clean(root, before)

    def test_the_way_out_of_a_damaged_journal_brings_the_mod_back(self):
        root = self.kill(self.pc(mod=MOD), self.steps(MOD).index("ended"))
        journal, listed = root / "private" / session.JOURNAL, root / "lists" / "Plugins.txt"
        journal.write_bytes(journal.read_bytes().replace(b'"was": "', b'"was": "AAAA', 1))
        with rehearsal(root) as places:
            with self.assertRaisesRegex(ValueError, "private/unfinished.jsonl is damaged.* Finally delete Skyrim"
                                        ".* small silent window"):
                session.recover(places.private)
            journal.unlink()
            # From now on it is as if somebody had cleaned the private folder. Status says the same.
            advice = " ".join(session.refusals(places))
            self.assertRegex(advice, f"^a test left SkyrimCustom.ini, .* run {session.RECOVER} in the other folder")
            self.assertTrue(advice.endswith(session.BY_HAND), advice)
            listed.write_bytes(session._switched_off(listed.read_bytes(), ["SITest.esp"]))
            with self.assertRaisesRegex(ValueError, "not from this command: Scripts/SITest.pex in"):
                install.install(MOD, places)
            (root / DATA / "Scripts" / "SITest.pex").unlink()
            install.install(MOD, places)
            (places.profile / "SkyrimCustom.ini").unlink()
            self.assertEqual(install.status(places)[1:], ["  SIMod.esp is switched on"])

    def test_an_accepted_plugin_list_has_the_mod_on_and_the_test_off(self):
        root = self.kill(self.pc(mod=MOD), self.steps(MOD).index("ended"))
        listed, custom = root / "lists" / "Plugins.txt", root / "profile" / "SkyrimCustom.ini"
        listed.write_bytes(listed.read_bytes() + b"*Another.esp\n")
        with rehearsal(root) as places:
            self.assertEqual(session.refusals(places), [f"an earlier session is unfinished, run {session.RECOVER}"])
            result = session.recover(places.private)
            self.assertEqual([text.split()[0] for text in result.problems], ["Plugins.txt", "SkyrimCustom.ini"])
            self.assertTrue(custom.exists())  # The mod is still off, so ordinary saves stay out of reach
            self.assertEqual(session.recover(places.private, keep=True).problems, [])
            self.assertFalse(custom.exists())
            self.assertEqual(listed.read_bytes(), b"# Rewritten\n*Liked.esp\n*Another.esp\n*SIMod.esp\r\n")

    def test_a_file_that_somebody_else_changes_is_kept_and_reported(self):
        root = self.kill(self.pc(mod=MOD), self.steps(MOD).index("ended"))
        scripts, custom = root / DATA / "Scripts", root / "profile" / "SkyrimCustom.ini"
        edits = {scripts / "SITest.pex": b"edited", scripts / "SIMod.pex": b"theirs"}
        for path, content in edits.items():
            path.write_bytes(content)
        with rehearsal(root) as places:
            for _ in range(2):  # Asking again changes nothing
                result = session.recover(places.private)
                self.assertEqual({text.split()[0] for text in result.problems},
                                 {custom.name, *(path.name for path in edits)})
                self.assertTrue(custom.exists())
                self.assertEqual({path: path.read_bytes() for path in edits}, edits)
                for path in edits:
                    self.assertEqual((result.folder / "before" / path.name).read_bytes(), MOD[f"Scripts/{path.name}"])
            # The person puts one file right and keeps the other. Then the mod is not whole any more.
            (scripts / "SITest.pex").write_bytes(MOD["Scripts/SITest.pex"])
            result = session.recover(places.private, keep=True)
            self.assertEqual((result.problems, custom.exists()), ([], False))
            self.assertIn("SIMod.pex was changed by something else", " ".join(result.notes))
            self.assertEqual({name: (root / DATA / name).read_bytes() for name in MOD},
                             {**MOD, "Scripts/SIMod.pex": b"theirs"})
            with self.assertRaisesRegex(ValueError, "not whole: Scripts/SIMod.pex"):
                session.run(battery(), places)

    def test_an_edit_that_comes_just_before_the_change_is_kept(self):
        root, note = self.pc(mod=MOD), session._note
        before, script = pc(root), root / DATA / "Scripts" / "SIMod.pex"

        def edit(journal, step, **details):
            note(journal, step, **details)
            script.write_bytes(b"edited")

        with rehearsal(root) as places, patch.object(session, "_note", edit):
            result = session.run(battery(), places)
        self.assertEqual((result.status, result.problems), ("not started", []))
        self.assertEqual(result.reason, "SIMod.pex changed while the session was being prepared")
        self.check_clean(root, {**before, DATA + "Scripts/SIMod.pex": b"edited"})

    def test_a_mod_that_is_not_whole_stops_the_session_with_advice_that_helps(self):
        def cut_short(root):  # The record and the plugin are already new, the other files are not
            left = iter((session._write, session._write))
            with rehearsal(root) as places, patch.object(session, "_write", lambda *args: next(left)(*args)):
                self.assertRaises(StopIteration, install.install, NEWER, places)

        script = DATA + "Scripts/SIMod.pex"
        wrong = json.dumps({"when": "today", "folders": [], "files": {"SIMod.esp": None}}).encode()
        cases = [("missing", lambda root: (root / script).unlink(), "Scripts/SIMod.pex is missing", ()),
                 ("changed", lambda root: (root / script).write_bytes(b"edited"), "SIMod.pex is changed", (script,)),
                 ("cut short", cut_short, "SIMod.esp is half updated", ())]
        for number, record in enumerate((b"", b"\0" * 50, b'{"files": {', b"{}", b"[]", wrong)):
            cases.append((f"damaged {number}", lambda root, record=record: (root / session.RECORD).write_bytes(record),
                          "installed.json is damaged", (session.RECORD,)))
        for name, harm, reason, away in cases:
            root = self.pc(name, MOD)
            harm(root)
            before = pc(root)
            with self.subTest(case=name), rehearsal(root) as places:
                with self.assertRaisesRegex(ValueError, f"not started: .*{reason}.*{session.INSTALL}"):
                    session.run(battery(), places)
                with patch.object(session, "refusals", lambda places: []):  # It was whole a moment ago
                    with self.assertRaisesRegex(ValueError, reason):
                        session.run(battery(), places)
                self.assertRegex(self.command(root, "status")[1], f"Not ready: .*{reason}")
                self.check_clean(root, before)
                if away:  # What the advice says to move away or to delete, because install.py refuses it, too
                    with self.assertRaises(ValueError):
                        install.install(MOD, places)
                    self.check_clean(root, before)
                    for file in away:
                        (root / file).unlink()
                install.install(MOD, places)
                self.assertEqual(session.refusals(places), [])

    def test_only_what_the_record_knows_is_replaced(self):
        root = self.pc(mod=MOD)
        data, extra = root / DATA, root / DATA / "SEQ" / "SITest.seq"
        with rehearsal(root) as places:
            extra.write_bytes(FILES["SEQ/SITest.seq"])  # Even the very same bytes
            before = pc(root)
            with self.assertRaisesRegex(ValueError, "SITest.seq is already there"):
                session.run(battery(), places)
            self.check_clean(root, before)
            extra.unlink()
            os.link(data / "SIMod.esp", root / "second name")
            with self.assertRaisesRegex(ValueError, "SIMod.esp is a link"):
                session.run(battery(), places)
            self.assertTrue(os.path.samefile(data / "SIMod.esp", root / "second name"))

    def test_a_session_and_an_installation_never_work_at_the_same_time(self):
        root, refusals = self.pc(mod=MOD), []

        def attempt(others):
            now = pc(root)
            for other in others:
                with self.assertRaises(ValueError) as refused:
                    other()
                refusals.append(str(refused.exception).split(".")[0])
            self.assertEqual(pc(root), now)

        def disturbed(function, *others):
            """The same function, but the others try to work just before and just after it."""
            def call(*args, **more):
                attempt(others)
                answer = function(*args, **more)
                attempt(others)
                return answer
            return call

        def installing():
            install.install(NEWER, places)

        def removing():
            install.remove(places)

        def playing():
            with patch.object(session, "refusals", lambda places: []):  # It looked a moment ago
                session.run(battery(), places)

        everybody = installing, removing, playing
        busy = "the mod is being installed or a session is beginning right now"
        with rehearsal(root) as places:
            before = pc(root)
            with patch.multiple(session, _plan=disturbed(session._plan, *everybody),
                                _begin=disturbed(session._begin, *everybody),
                                _add=disturbed(session._add, installing, removing)):
                self.assertEqual(session.run(battery(), places).problems, [])
            self.check_clean(root, before)
            self.assertEqual(set(refusals), {busy, "a test session is not finished"})
            for work, left in ((installing, NEWER), (removing, dict.fromkeys(NEWER))):
                refusals.clear()
                with patch.object(install, "_ready", disturbed(install._ready, *everybody)), patch.multiple(
                        session, _write=disturbed(session._write, *everybody),
                        _delete=disturbed(session._delete, *everybody)):
                    work()
                self.assertEqual(set(refusals), {busy})
                self.assertEqual({name: pc(root).get(DATA + name) for name in NEWER}, left)


class DetailTests(ScratchCase):
    def test_the_temporary_settings_file_holds_exactly_what_was_asked(self):
        extra = {"GENERAL": {"uGridsToLoad": 5, "bTest": True}, "Display": {"iLocation X": 0}}
        logging = ("[Camera]\r\nbDisableAutoVanityMode=1\r\n[Interface]\r\nbShowTutorials=0\r\n"
                   "[SaveGame]\r\nbDisplayMissingContentDialogue=0\r\n"
                   "[Papyrus]\r\nbEnableLogging=1\r\nbEnableTrace=1\r\nbLoadDebugInformation=1\r\n")
        comment, _, rest = session._custom_ini(battery(ini=extra, cell="SIRoom"), "SI_1").partition(b"\r\n")
        # Without this file the next game would open ordinary saves while the mod is away.
        self.assertRegex(comment.decode(), f"^; .* run {session.RECOVER} in the project folder and do what it says.*"
                         " Do not just delete it$")
        self.assertEqual(rest.decode(), "[General]\r\nsLocalSavePath=SI_1\\\r\nsStartingCell=SIRoom\r\n"
                         f"bAlwaysActive=1\r\nsIntroSequence=\r\nuGridsToLoad=5\r\nbTest=1\r\n{logging}"
                         "[Display]\r\niLocation X=0\r\n")

    def test_only_the_named_preferences_change(self):
        before = (b"[General]\r\niSize W=5\r\n[display]\r\n;iSize W=6\r\nISIZE W = 2560 \r\niSize Wide=7\n"
                  b"[AudioMenu]\nfAudioMasterVolume=1.0000")
        values = [("Display", "iSize W", "1280"), ("AudioMenu", "fAudioMasterVolume", "0.0000")]
        after = session._with_values(before, values)
        self.assertEqual(after, before.replace(b" 2560 ", b"1280").replace(b"=1.0000", b"=0.0000"))
        self.assertEqual([session._has_values(data, values) for data in (before, after)], [False, True])
        self.assertTrue(session._has_values(after.replace(b"0.0000", b"0"), values))

    def test_test_plugins_are_switched_on_last_and_in_order(self):
        for before, after in ((b"", b""), (b"# note\n*Liked.esp", b"# note\n*Liked.esp\r\n"),
                              (b"*b.ESP\r\nLiked.esp\r\nA.esp\r\n", b"Liked.esp\r\n")):
            with self.subTest(before=before):
                self.assertEqual(session._switched_on(before, ("B.esp", "A.esp")),
                                 after + b"*B.esp\r\n*A.esp\r\n")
                self.assertEqual(session._switched_on(b"*MOD.esp\r\nMod.esp\n" + before, ("B.esp", "A.esp"),
                                                      instead_of=("Mod.esp", "a.esp")),
                                 after + b"*B.esp\r\n*A.esp\r\n")

    def test_an_accepted_list_keeps_what_others_have_changed(self):
        was, now = b"*Mod.esp\n*Liked.esp\nOff.esp", b"# new\n*New.esp\n*Liked.esp\n*off.ESP"
        self.assertEqual(session._as_before(now, was, ("MOD.esp", "Off.esp")),
                         b"# new\n*New.esp\n*Liked.esp\n*Mod.esp\nOff.esp")

    def test_plugin_lists_are_compared_by_the_plugins_of_others(self):
        before = "\ufeff# note\r\n*Liked.esp\r\nMüller.esp\r\n".encode()
        for after, same in (("# rewritten\n*Liked.esp\nMüller.esp\n*SITEST.esp", True),
                            ("*Müller.esp\n*Liked.esp", False), ("*Liked.esp\n", False),
                            ("*Liked.esp\nMüller.esp\n*New.esp", False)):
            with self.subTest(after=after):
                others = session._others(after.encode(), ["SITest.esp"])
                self.assertEqual(others == session._others(before, ["SITest.esp"]), same)

    def test_a_worktree_shares_the_private_folder_of_its_main_checkout(self):
        main = self.root / "main"
        tree, copy = main / ".local" / "next", self.root / "copy"
        for folder in (main / ".git", tree, copy):
            folder.mkdir(parents=True)
        (tree / ".git").write_text(f"gitdir: {main.as_posix()}/.git/worktrees/next\n", encoding="utf-8")
        self.assertEqual([session._private(checkout) for checkout in (main, tree, copy)],
                         [folder / ".local" / "sessions" for folder in (main, main, copy)])

    def test_collected_files_never_replace_earlier_ones(self):
        source, target = self.root / "made", self.root / "kept" / "SITest.0.log"
        for content in (b"first", b"second", b"second"):  # The last one repeats a move that was cut short
            source.write_bytes(content)
            session._move(source, target)
            self.assertFalse(source.exists())
        self.assertEqual({path.name: path.read_bytes() for path in target.parent.iterdir()},
                         {"SITest.0.log": b"first", "SITest.0 (2).log": b"second"})

    def test_only_whole_lines_are_read_and_a_new_log_starts_over(self):
        log = self.root / "log"
        tail = session._new_lines(log)
        self.assertEqual(next(tail), [])
        stamp = b"[01/02/2026 - 03:04:05AM] "
        with open(log, "wb", buffering=0) as stream:
            stream.write(stamp + b"1|coins|12")
            self.assertEqual(next(tail), [])
            stream.write(b"00\r\nno stamp\n" + stamp)
            self.assertEqual(next(tail), ["1|coins|1200", "no stamp"])
            stream.write(b"\xe9\n")
            self.assertEqual(next(tail), ["\ufffd"])
        log.write_bytes(b"new\n")
        self.assertEqual((next(tail), next(tail)), (["new"], []))

    def test_pictures_are_asked_for_by_a_field_of_their_own(self):
        for line, name in (("12|picture|counter open", "counter open"), ("tour,Picture,forge", "forge"),
                           ("picture: 3", "3"), ("7|note|a picture of the bank", None),
                           ("8|pictures|2", None)):
            with self.subTest(line=line):
                found = session.PICTURE.search(line)
                self.assertEqual(found and found.group(1), name)

    def test_only_the_very_same_process_is_stopped(self):
        root = self.pc()
        other = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE, **QUIET)
        self.addCleanup(other.communicate, b"\n")
        with rehearsal(root):
            stamp = window.created(other.pid)
            for wrong in (stamp + 1, None):
                self.assertEqual(session._stop(other.pid, wrong), "the game had already gone")
        self.assertIsNone(other.poll())

    def test_a_crash_record_is_read_for_one_process_only(self):
        asked, born = [], 0x1DD930195AB16DF
        with patch.object(session, "_events", lambda query: asked.append(query) or CRASH % born):
            self.assertEqual(session._crash(0x1ABC, born + 9, 0), {
                "AppName": "SkyrimSE.exe", "ModuleName": "d3d11.dll", "ExceptionCode": "c0000005",
                "FaultingOffset": "1a2b"})
            # An earlier program had the same number. The clock plays no part, as somebody may set it.
            self.assertIsNone(session._crash(0x1ABC, born + 10 ** 8, 0))
        self.assertIn("Data[@Name='ProcessId']='0x1abc'", asked[0])

    def test_a_crash_record_may_come_late_or_never(self):
        crashed, born = 0xC0000005, 0x1DD930195AB16DF
        for code, answers, looks in ((crashed, ["", "", CRASH % born], 3), (crashed, [""] * 5, 5),
                                     (0, [""], 1)):
            left = list(answers)
            with self.subTest(code=code, looks=looks), patch.object(time, "sleep"), patch.object(
                    session, "_events", lambda query: left.pop(0)):
                self.assertEqual(session._crash(5, born, code) is not None, answers[-1] != "")
                self.assertEqual(len(answers) - len(left), looks)
        for error in (subprocess.TimeoutExpired("wevtutil", 5), FileNotFoundError()):
            with patch.object(subprocess, "run", side_effect=error):
                self.assertEqual(session._events("*"), "")

    @unittest.skipUnless(WINDOWS, "asks Windows")
    def test_the_real_event_log_can_be_asked(self):
        self.assertIsNone(session._crash(os.getpid(), window.created(os.getpid()), 0))

    def test_commands_report_and_recover(self):
        root = self.pc()
        before, custom = pc(root), root / "profile" / "SkyrimCustom.ini"
        ready = "No unfinished session. Ready to start one.\n"
        self.assertEqual(self.command(root, "status"), (0, ready))
        self.assertEqual(self.command(root, "recover"), (0, "Nothing to recover.\n" + ready))
        self.kill(root, self.steps().index("ended"))
        self.assertEqual(self.command(root, "status"), (
            1, f"Session test, last step: ended. It is unfinished, run {session.RECOVER}\n"))
        custom.write_bytes(b"mine")
        code, text = self.command(root, "recover")
        self.assertEqual(code, 1)
        self.assertRegex(text, "SkyrimCustom.ini was changed by something else")
        self.assertRegex(text, "Not everything is back yet")
        custom.unlink()
        code, text = self.command(root, "recover")
        self.assertEqual(code, 0)
        self.assertRegex(text, r"Every setting is back\. The log and saves are in \.local/sessions/.*-test\n")
        self.assertTrue(text.isascii())  # So that it can be printed anywhere
        self.assertEqual(self.command(root, "status"), (0, ready))
        self.check_clean(root, before)
        # Without a journal, only the file itself can tell where it comes from.
        left = session._custom_ini(battery(), "SI_20261225-120000-test")
        for content, answer in ((b"[General]\r\nuGridsToLoad=5\r\n", "SkyrimCustom.ini is already there, and no test"),
                                (left, "a test left SkyrimCustom.ini")):
            custom.write_bytes(content)
            for words in ("status", "recover"):
                self.assertRegex(self.command(root, words)[1], f"Not ready: {answer}")
