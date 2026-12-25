"""Start Skyrim with nobody at the keyboard, follow one test log, then put every setting back.

run(Session(...)) places the test files, starts the game and returns a Result. A journal with
the original bytes is on disk before the first change. After a crash or a power cut,
`python -m integration.session recover` restores the PC from that journal alone.
Ordinary saves are never opened. Each session saves into a new folder, moved away afterwards.
The mod that install.py has installed is out of the game until then. Only a session that names its
plugin without bringing one plays with the installed mod, just as it is.
"""

import argparse
import base64
from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import time

from integration import window
from integration.build_counter import installed_game


def _private(checkout):
    """The folder for sessions. A worktree shares that of its main checkout, because both test the same Skyrim."""
    link = checkout / ".git"  # In a worktree this is a file: gitdir: <main checkout>/.git/worktrees/<name>
    found = link.is_file() and re.match(r"gitdir: (.+)/\.git/worktrees/", link.read_text(encoding="utf-8"))
    return Path(found.group(1) if found else checkout) / ".local" / "sessions"


PRIVATE = _private(Path(__file__).resolve().parents[1])
JOURNAL = "unfinished.jsonl"
RECORD, LOCK = "installed.json", "busy.lock"  # Beside the private folder. install.py uses both.
RECOVER = "python -m integration.session recover"
INSTALL = "python -m integration.install"
BY_HAND = ("Nobody should play before everything is put right by hand. Take the test's plugins out of Plugins.txt and"
           f" its files out of Data. If the mod was installed, run {INSTALL}. If that refuses a file, move it away"
           " first. Finally delete SkyrimCustom.ini beside SkyrimPrefs.ini. Skyrim may then still run in a small silent"
           " window until somebody changes its settings")
GAME, LAUNCHER, EDITOR = "SkyrimSE.exe", "SkyrimSELauncher.exe", "CreationKit.exe"
VERSION, STEAM_APP = "1.7.104.0", "489830"
AUTHOR = "Skyrim Industry"  # In the header of every plugin of this project but the two oldest, made for tests
STEAM_BUSY = "Steam reports a running game"
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # Known to Windows only
# Seconds
POLL = 0.25  # between two looks at the log
HOLD = 10  # for a file that another program is using
CLOSING = 10  # for the window to close once asked
GRACE = 20  # for the launcher to appear after the game has gone without a word
STEAM_LAG = 30  # for Steam to notice that the previous session has ended
FOCUS_RETURNS = 5  # times to take the keyboard back from the starting game
CRASHED = 0xC0000000  # Windows gives a program that crashed an exit code from here on
STAMP = re.compile(r"\[\d\d/\d\d/\d{4} - \d\d:\d\d:\d\d\w*\] ?")  # Papyrus begins each line with it
# A script asks for a picture with a line such as 12|picture|counter open
PICTURE = re.compile(r"(?:^|[|,])\s*picture\s*[|,:]\s*(.*)", re.IGNORECASE)


@dataclass
class Session:
    """What to place, how to begin and how the log ends. Times are in seconds."""
    name: str
    files: dict  # path under Data with forward slashes -> bytes
    plugins: tuple  # switched on after those of other mods, in this order
    log: str  # name given to Debug.OpenUserLog. In "Papyrus", the main log, the engine writes too.
    sentinel: str  # text that only the last line contains, in any letter case
    cell: str  # begin in this cell, by editor ID
    size: tuple = (1280, 720)
    ini: dict = field(default_factory=dict)  # section -> {key: value} for SkyrimCustom.ini
    first_line: float = 180  # from the start to the first line of the log
    silence: float = 120  # between two lines
    total: float = 1800  # from the start to the last line
    exit: float = 60  # from the last line until the game has closed


@dataclass
class Result:
    """How one session went. An empty problems list means every original byte is back.

    Status "finished" means the last line came and nobody had to close the game. If it crashed on
    its way out, the reason says so. Anything else is a failure: "not started", "launcher",
    "no process", "no first line", "silence", "total time", "no exit", "ended early" or
    "interrupted".
    """
    name: str
    folder: Path  # .local/sessions/<time>-<name>, with logs, saves, pictures and result.json
    status: str = "not started"
    reason: str = ""
    lines: list = field(default_factory=list)  # whole log lines without their time stamp
    arrived: list = field(default_factory=list)  # seconds after the start, one per line
    pictures: list = field(default_factory=list)
    missed: int = 0  # Pictures that a script asked for and that failed or show a single colour
    saves: list = field(default_factory=list)  # made by the game, oldest first
    # Seconds after the start: window, first_line, last_line, exit. Also in_front, for how many
    # seconds the game had the keyboard, and focus_returned, how often it was taken back.
    timings: dict = field(default_factory=dict)
    exit_code: int | None = None
    crash: dict | None = None
    problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass
class Places:
    """Where a session works. Rehearsals point all of it at scratch folders."""
    game: Path  # holds SkyrimSE.exe and Data
    profile: Path  # holds SkyrimPrefs.ini, Saves and Logs
    lists: Path  # holds Plugins.txt
    private: Path = PRIVATE
    command: tuple = ()  # starts something else in place of SkyrimSE.exe


def installed():
    """The Skyrim on this PC. Windows knows where the documents folder really is."""
    name = "Skyrim Special Edition"
    documents, local = window.folder("documents"), window.folder("local settings")
    return Places(installed_game(), documents / "My Games" / name, local / name)


# --- May a session start?

def _steam():
    """The app Steam is running and the signed-in account. 0 means none.

    RunningAppID can stay 0 while a game runs. The game's own key then says so.
    """
    import winreg

    def ask(function, *place):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "\\".join(("Software", "Valve", "Steam", *place))) as key:
                return function(key)
        except OSError:
            return None

    def value(name, *place):
        return ask(lambda key: winreg.QueryValueEx(key, name)[0], *place) or 0

    apps = ask(lambda key: [winreg.EnumKey(key, n) for n in range(winreg.QueryInfoKey(key)[0])], "Apps") or ()
    running = value("RunningAppID") or next((int(app) for app in apps if value("Running", "Apps", app)), 0)
    return running, value("ActiveUser", "ActiveProcess")


def _last_owner(game):
    """The account that last ran this game. Steam's long ID holds it in the low 32 bits."""
    manifest = _content(game.parents[1] / f"appmanifest_{STEAM_APP}.acf") or b""
    found = re.search(rb'"LastOwner"\s+"(\d+)"', manifest)
    return int(found.group(1)) & 0xFFFFFFFF if found else 0


def refusals(places):
    """Why no session may start on this PC now. Empty means one may.

    Account numbers are only compared. No message or file contains them.
    """
    reasons = [f"{name} is running" for name in _running(GAME, LAUNCHER, EDITOR)]
    if not _running("steam.exe"):
        reasons.append("Steam is not running")
    running, account = _steam()
    if running:
        reasons.append(STEAM_BUSY)
    if not account or account != _last_owner(places.game):
        reasons.append("the account signed in to Steam is not the one that last ran this Skyrim")
    if window.remote():
        reasons.append("Skyrim does not start in a remote desktop session")
    found = window.version(places.game / GAME)
    if found != VERSION:
        reasons.append(f"{GAME} is version {found} instead of {VERSION}")
    if (places.private / JOURNAL).exists():
        return [*reasons, f"an earlier session is unfinished, run {RECOVER}"]
    try:
        custom = _content(places.profile / "SkyrimCustom.ini")
        if custom is not None:
            return [*reasons, "a test left SkyrimCustom.ini, but its journal is not in .local/sessions. If this project"
                    f" lies on the PC twice, run {RECOVER} in the other folder. If not: {BY_HAND}"
                    if re.search(rb"(?i)sLocalSavePath *= *SI_\d{8}-", custom) else
                    "SkyrimCustom.ini is already there, and no test has left it. Move it away during the tests"]
        with _alone(places):  # As in run(). What stops a test without files stops every other, too
            _plan(Session("any", {}, (), "any", "any", "any"), places)
    except (OSError, ValueError) as error:
        reasons.append(str(error))
    return reasons


def _check(session):
    """Reject a description that is ambiguous, impossible or reaches outside its own files."""
    def need(condition, message):
        if not condition:
            raise ValueError(message)

    need(re.fullmatch(r"[A-Za-z0-9][\w-]{0,39}", session.name, re.ASCII),
         "a session name is letters, digits, _ and -")
    need(re.fullmatch(r"\w+", session.cell, re.ASCII), "a cell is named by its editor ID")
    need(re.fullmatch(r"[\w ]+", session.log, re.ASCII), "a log name is letters, digits, spaces and _")
    need(session.sentinel.strip() and "\n" not in session.sentinel,
         "the last line needs a text to know it by")
    need(min(session.first_line, session.silence, session.total, session.exit) > 0,
         "time limits must be positive")
    need(len(session.size) == 2 and all(type(side) is int and side > 0 for side in session.size),
         "a window size is two whole numbers")
    device = r"(?!(?:con|prn|aux|nul|com\d|lpt\d) *(?:\.|$))"  # Names that Windows keeps for itself
    for name, content in session.files.items():
        need(all(re.fullmatch(device + r"[\w' -]*\w(\.\w+)*", part, re.ASCII | re.IGNORECASE)
                 for part in name.split("/")), f"{name!r} is not a plain path under Data")
        need(isinstance(content, bytes), f"the content of {name} must be bytes")
    for names in (session.files, session.plugins):
        need(len({name.casefold() for name in names}) == len(names), "a file or plugin is listed twice")
    for name in session.plugins:
        need(re.fullmatch(r"[\w' -]+\.es[mpl]", name, re.ASCII | re.IGNORECASE),
             f"{name!r} is not a plugin name")


# --- The temporary settings

def _custom_ini(session, saves):
    """SkyrimCustom.ini: where to begin and save, and what to log. The person normally has none.

    bActivateFromSave would begin from a save instead. The game froze on that on 25 December 2026.
    Without the setting for the camera it circles around the player after two quiet minutes. Help boxes lie over
    the first menu of each kind, and a save that names a missing plugin asks a question that nobody answers.
    """
    rows = {"General": {"sLocalSavePath": saves + "\\", "sStartingCell": session.cell, "bAlwaysActive": 1,
                        "sIntroSequence": ""},
            "Camera": {"bDisableAutoVanityMode": 1}, "Interface": {"bShowTutorials": 0},
            "SaveGame": {"bDisplayMissingContentDialogue": 0},
            "Papyrus": {"bEnableLogging": 1, "bEnableTrace": 1, "bLoadDebugInformation": 1}}
    for title, extra in session.ini.items():
        # A second section of the same name would be ignored, so join them.
        known = {name.casefold(): name for name in rows}
        section = rows.setdefault(known.get(title.casefold(), title), {})
        for key, value in extra.items():
            if key.casefold() in map(str.casefold, section):
                raise ValueError(f"{key} is set by the runner or twice")
            if re.search(r"[][=;\r\n]", title + key) or re.search(r"[\r\n]", str(value)):
                raise ValueError(f"{key!r} is not one plain setting")
            section[key] = int(value) if isinstance(value, bool) else value  # The game reads True as 0
    lines = [f"; Temporary, from an unattended Skyrim Industry test. Before anybody plays, run {RECOVER}"
             " in the project folder and do what it says. That puts the installed mod back and removes this file."
             " Do not just delete it"]
    for title, section in rows.items():
        lines += [f"[{title}]", *(f"{key}={value}" for key, value in section.items())]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def _setting(data, section, key):
    """Where one value stands in SkyrimPrefs.ini. Exactly one line must set it."""
    wanted, found, current = (section.lower().encode(), key.lower().encode()), [], b""
    for line in re.finditer(rb"[^\r\n]+", data):
        text = line.group().strip()
        if text.startswith(b"[") and text.endswith(b"]"):
            current = text[1:-1].lower()
            continue
        name, equals, value = line.group().partition(b"=")
        if equals and (current, name.strip().lower()) == wanted:
            found.append((line.end() - len(value), line.end()))
    if len(found) != 1:
        raise ValueError(f"SkyrimPrefs.ini sets {key} {len(found)} times in [{section}] instead of once")
    return found[0]


def _with_values(data, values):
    """The same preferences with only these values replaced."""
    for section, key, value in values:
        start, stop = _setting(data, section, key)
        data = data[:start] + value.encode() + data[stop:]
    return data


def _has_values(data, values):
    """Whether these values still stand, however their numbers are written."""
    try:
        return all(float(data[slice(*_setting(data, section, key))]) == float(value)
                   for section, key, value in values)
    except ValueError:
        return False


def _others(data, plugins):
    """The lines of a plugin list that name a plugin other than these."""
    lines = [line.strip() for line in _switched_off(data, plugins).decode("utf-8-sig", "replace").splitlines()]
    return [line for line in lines if line and line[0] != "#"]


def _switched_off(data, plugins):
    """The plugin list without these."""
    skip = {name.casefold().encode() for name in plugins}
    return b"".join(line for line in data.splitlines(True) if line.strip().lstrip(b"*").lower() not in skip)


def _switched_on(data, plugins, instead_of=()):
    """The plugin list with these active and last, in this order, and without those they replace."""
    text = _switched_off(data, (*plugins, *instead_of))
    if text and not text.endswith(b"\n"):
        text += b"\r\n"
    return text + b"".join(b"*" + name.encode() + b"\r\n" for name in plugins)


def _is_on(data, name):
    """Whether a plugin list has this plugin switched on."""
    return b"*" + name.lower().encode() in [line.strip().lower() for line in data.splitlines()]


def _as_before(data, was, plugins):
    """A plugin list that others have changed, but with the lines for these plugins as they were."""
    lines = [line for line in was.splitlines(True) if not _switched_off(line, plugins)]
    return _switched_on(data, (), instead_of=plugins) + b"".join(lines)


def _belongs(path, plugins):
    """Whether a plugin is from this project or needs one of these. Its header names the author and the masters."""
    if not path.is_file():
        return False
    with open(path, "rb") as plugin:
        head = plugin.read(1 << 16).lower()
    return any(name.lower().encode() + b"\0" in head for name in (AUTHOR, *plugins))


# --- Files that survive a crash

def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _patiently(action, *args):
    """Try again for a while if OneDrive, a virus scanner or the closing game holds a file."""
    give_up = time.monotonic() + HOLD
    while True:
        try:
            return action(*args)
        except PermissionError:
            if time.monotonic() > give_up:
                raise
            time.sleep(POLL)


def _content(path):
    """The bytes of a file, or None if there is none."""
    try:
        return _patiently(Path(path).read_bytes)
    except FileNotFoundError:
        return None


def _beside(path):
    return path.with_name(path.name + ".si-new")


def _write(path, data):
    """Finish a copy beside the file, then swap. A crash leaves the old or the new one whole. None deletes it."""
    if data is None:
        return _delete(path)
    with open(_beside(path), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    _patiently(os.replace, _beside(path), path)


def _delete(path):
    """Remove a file or an empty folder, even a read-only one. OneDrive marks folders like that."""
    os.chmod(path, 0o700)
    _patiently(os.rmdir if os.path.isdir(path) else os.unlink, path)


def _need_swappable(path, text=True):
    """Raise ValueError if a new version should not take the place of this file, or if it is no text but should be."""
    there = path.exists()
    if path.is_symlink() or there and path.stat().st_nlink > 1:
        raise ValueError(f"{path.name} is a link. Put a plain copy in its place first")
    if there and not os.access(path, os.W_OK):
        raise ValueError(f"{path.name} is write-protected. Take that off first")
    if text and b"\0" in (_content(path) or b""):
        raise ValueError(f"{path.name} is not plain text")


def _keep(path, data):
    """Write a file and make the folders above it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, data)


def _move(source, target):
    """Copy, then delete the source. After a crash in between, a repeat finishes the move."""
    data, times = _patiently(source.read_bytes), source.stat()
    names = (target, *(target.with_name(f"{target.stem} ({n}){target.suffix}") for n in range(2, 100)))
    target = next(name for name in names if _content(name) in (None, data))
    _keep(target, data)
    os.utime(target, ns=(times.st_atime_ns, times.st_mtime_ns))
    _delete(source)


# --- The mod that install.py has put into the game

def _record_path(places):
    return places.private.with_name(RECORD)


def record(places):
    """What install.py has noted about the installed mod, or None."""
    data = _content(_record_path(places))
    if data is None:
        return None
    try:
        known = json.loads(data)
        return {"when": known["when"], "folders": list(known["folders"]),
                "files": {name: list(sums) for name, sums in dict(known["files"]).items()}}
    except (ValueError, KeyError, TypeError):
        raise ValueError(f".local/{RECORD} is damaged. Delete it and run {INSTALL} again") from None


def _plugins(names):
    return tuple(name for name in names if name.lower().endswith((".esp", ".esm", ".esl")))


def _state(data, sums):
    """What has become of a file with these checksums on record. Until an update is finished, there are two."""
    return ("missing" if data is None else "changed" if _hash(data) not in sums
            else "ours" if len(set(sums)) == 1 else "half updated")


def _mod(places):
    """{path: bytes} of the installed mod. Raises ValueError if it is not whole."""
    known, mod = record(places), {}
    for name, sums in known["files"].items() if known else ():
        path = places.game / "Data" / name
        mod[path] = _content(path)
        if (state := _state(mod[path], sums)) != "ours":
            raise ValueError(f"the installed mod is not whole: {name} is {state}. Repeat {INSTALL} or remove the mod."
                             " If that refuses the file, move it away first")
    return mod


# --- The journal. Its first line is the plan. One line per step follows, each written before the
# step is taken: make folder, write (or take out), start, started, ended, discard, restore,
# collect, remove folder and at last finish, or stopped if something is left to do.

def _hold(path, mode, busy="a session is being played or put back right now"):
    """Open the journal or the lock for this process alone. The hold ends with the process, however that ends.

    Windows also refuses to delete a file that is open.
    """
    file = _patiently(open, path, mode, 0)
    try:
        if sys.platform == "win32":
            import msvcrt
            file.seek(1 << 30)  # Far behind the text, which others may still read
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        raise ValueError(busy) from None
    return file


def _alone(places):
    """Keep everybody else away from the game's files until the returned file is closed.

    install.py does this for as long as it works. A session does it only while it makes its plan and
    puts its journal on disk, because install.py stops if there is a journal.
    """
    path = places.private.with_name(LOCK)
    path.parent.mkdir(parents=True, exist_ok=True)
    return _hold(path, "ab", "the mod is being installed or a session is beginning right now. Try again afterwards")


def _add(journal, data):
    journal.seek(0, os.SEEK_END)
    if journal.write(data) != len(data):
        raise OSError("the disk is full")
    os.fsync(journal.fileno())


def _begin(path, plan):
    """Put the plan on disk and return the journal. Only one session at a time can do so."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        journal = _hold(path, "x+b")
    except FileExistsError:
        raise ValueError(f"an earlier session is unfinished, run {RECOVER}") from None
    try:
        _add(journal, json.dumps(plan).encode() + b"\n")
    except OSError:
        journal.close()
        _delete(path)  # Nothing has been changed yet
        raise
    return journal


def _note(journal, step, **details):
    """Put one step on disk before it is done."""
    line = json.dumps({"step": step, "time": round(time.time(), 2), **details})
    _add(journal, b"\n" + line.encode())  # On a new line, even after one that a crash cut short


def _try_note(journal, step, **details):
    """Record a step on the way back, which compares contents and needs no records.

    So it goes on when the disk is too full to take one.
    """
    try:
        _note(journal, step, **details)
    except OSError:
        pass


def _changed_at(path):
    """When a file, or the list of files in a folder, last changed. Opens neither."""
    return os.stat(path).st_mtime_ns if os.path.exists(path) else None


def _original(row):
    return None if row["was"] is None else base64.b64decode(row["was"])


def _read(journal):
    """The plan and the steps so far. No plan means it was cut short, before any change."""
    journal.seek(0)
    first, newline, rest = journal.read().partition(b"\n")
    if not newline:
        return None, []
    try:
        plan, steps = json.loads(first), []
        if any(row["was"] is not None and _hash(_original(row)) != row["was_hash"] for row in plan["files"]):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"the journal {'/'.join(Path(journal.name).parts[-3:])} is damaged, so nothing was put back."
                         f" Move it away. {BY_HAND}") from None
    for line in rest.split(b"\n"):
        try:
            steps.append(json.loads(line.strip(b"\0")))  # A power cut can leave zeros behind the last step
        except ValueError:
            pass  # Blank, or cut short by a crash, so the step was never taken
    return plan, steps


def _plan(session, places):
    """Every change this session will make, with the bytes that stand there now. Only reads."""
    ident = f"{time.strftime('%Y%m%d-%H%M%S')}-{session.name}"
    data = places.game / "Data"
    saves, logs = places.profile / f"SI_{ident}", places.profile / "Logs" / "Script"
    prefs, listed = places.profile / "SkyrimPrefs.ini", places.lists / "Plugins.txt"
    log = "Papyrus.0.log" if session.log.casefold() == "papyrus" else f"User/{session.log}.0.log"
    values = [("Display", "bFull Screen", "0"), ("Display", "bBorderless", "0"),
              ("Display", "iSize W", str(session.size[0])), ("Display", "iSize H", str(session.size[1])),
              ("AudioMenu", "fAudioMasterVolume", "0.0000")]
    mod, brought = _mod(places), {data / name: content for name, content in session.files.items()}
    met = [name for name in session.plugins if data / name not in brought]  # The test meets these as they are
    for name in met:
        if not (data / name).is_file():
            raise ValueError(f"{name} is neither among the files nor installed")
    before, off = _content(listed) or b"", []
    if any(data / name in mod for name in met):
        mod = {}  # So nothing of the installed mod may change
    else:
        off += _plugins(path.name for path in mod)
        for line in _others(before, (*session.plugins, *off)):
            if _belongs(data / line.lstrip("*"), off):
                off.append(line.lstrip("*"))
    add = [name for name in session.plugins if name not in met or not _is_on(before, name)]
    for path in (listed, prefs, *mod):
        _need_swappable(path, text=path not in mod)
    # With SkyrimCustom.ini every game begins in the test cell, and ordinary saves are out of reach. So it comes
    # before the mod goes and leaves after the mod is back. A save that is opened and written without the mod
    # loses all it holds of it. None means that a file goes away. The game finds scripts and start lists by name,
    # so one that the mod left there would stand in for one that the test forgot.
    contents = {prefs: _with_values(_content(prefs) or b"", values),
                places.profile / "SkyrimCustom.ini": _custom_ini(session, saves.name),
                listed: _switched_on(before, add, instead_of=off), **dict.fromkeys(mod), **brought}

    old_logs = [path.relative_to(logs).as_posix() for path in logs.rglob("*") if path.is_file()]
    for name in old_logs:  # The game would push these aside and in the end delete them
        if PurePosixPath(name).name.casefold().startswith(("papyrus.", f"{session.log.casefold()}.")):
            raise ValueError(f"the log {name} from another session is in the way")
    for path in (places.private / ident, saves, *(path for path in contents if path not in (listed, prefs, *mod))):
        if os.path.lexists(path):
            raise ValueError(f"{path.name} is already there")
    for path in map(_beside, contents):
        if os.path.lexists(path):
            raise ValueError(f"{path.name} is left over from an interruption. Repeat what was interrupted or delete it")
    folders = []
    for path in (*contents, saves / "any", logs / "User" / "any"):
        folders += [parent for parent in reversed(path.parents)
                    if not parent.exists() and parent not in folders]
    rows = []
    for path, content in contents.items():
        was = mod[path] if path in mod else _content(path)
        rows.append({"path": str(path), "was": None if was is None else base64.b64encode(was).decode(),
                     "was_hash": None if was is None else _hash(was), "ours": _hash(content or b"")})
    plan = {"name": session.name, "folder": ident, "folders": [str(path) for path in folders],
            "files": rows, "prefs": str(prefs), "values": values, "list": str(listed),
            "plugins": [*session.plugins, *off], "met": met, "saves": str(saves), "logs": str(logs),
            "saves_need_mod": any(_is_on(before, name) for name in (*session.plugins, *off)),
            "old_logs": old_logs, "log": log,
            "untouched": {str(path): _changed_at(path)
                          for path in (places.profile / "Saves", places.profile / "Skyrim.ini")}}
    return plan, contents


def _apply(journal, plan, contents):
    """Make the planned changes, if everything still is as the plan found it."""
    for name in plan["folders"]:
        _note(journal, "make folder", path=name)
        os.mkdir(name)
    for row in plan["files"]:
        path = Path(row["path"])
        if _content(path) != _original(row):
            raise ValueError(f"{path.name} changed while the session was being prepared")
        _note(journal, "write", path=str(path))
        _write(path, contents[path])
    for row in plan["files"]:
        if _hash(_content(row["path"]) or b"") != row["ours"]:
            raise ValueError(f"{Path(row['path']).name} did not arrive whole")


# --- Putting everything back

def _alive(step):
    """Whether this step started a game that is still running."""
    stamp = step.get("created")
    return stamp is not None and window.created(step["pid"]) == stamp


def _running(*wanted):
    """Which of these programs are running, by file name."""
    names = {name.casefold() for _, name in window.programs()}
    return [name for name in wanted if name.casefold() in names]


def _busy(steps):
    """The game or launcher, if one is running. Both write settings as they close."""
    return _running(GAME, LAUNCHER) or [GAME for step in steps if _alive(step)]


def _guards(plan, custom):
    """Whether a game with this SkyrimCustom.ini keeps to the session's own folder for saves."""
    return Path(plan["saves"]).name.lower().encode() in custom.lower()


def _still_ours(plan, steps, row, now):
    """Whether a file that has changed since is still the session's to undo.

    The game saves settings as it closes. A plugin list must name the same other plugins as
    before. Preferences must be just what the runner saw the game leave, or still be silent and
    in a window, of whatever size, if they were not like that before. SkyrimCustom.ini must name
    our folder for saves. Left alone, it would begin every game there.
    """
    was = _original(row) or b""
    if not now.strip(b"\0\r\n "):
        return True  # Nobody's edit. The power went while the game was writing the file
    if row["path"] == plan["list"]:
        return _others(now, plan["plugins"]) == _others(was, plan["plugins"])
    if row["path"] == plan["prefs"]:
        ours = [value for value in plan["values"] if not value[1].startswith("iSize")]
        return (any(step.get("left") == _hash(now) for step in steps)
                or _has_values(now, ours) and not _has_values(was, ours))
    return _guards(plan, now)


def _keep_guard(plan, row, result):
    """Leave SkyrimCustom.ini alone while the mod is not back yet, and say who has to watch the saves until then."""
    result.problems.append("SkyrimCustom.ini stays until then, so that nobody opens an ordinary save without the mod"
                           if _guards(plan, _content(row["path"]) or b"") else
                           "Nobody should open a save until then, because the mod may be out of the game")


def _put_back(journal, plan, steps, row, result, keep):
    """Return one file to its original bytes, unless something else has changed it."""
    path, was, now = Path(row["path"]), _original(row), _content(row["path"])
    if _beside(path).exists():
        _try_note(journal, "discard", path=str(_beside(path)))
        _delete(_beside(path))
    if now == was:
        return
    if now is not None and _hash(now) != row["ours"]:
        if _still_ours(plan, steps, row, now):
            _keep(result.folder / "after" / path.name, now)
            result.notes.append(f"{path.name} changed during the session. That version is"
                                f" {result.folder.name}/after/{path.name}")
        else:
            origin, cure = "It did not exist before", "Delete it"
            if was is not None:
                _keep(result.folder / "before" / path.name, was)
                origin, cure = f"The original is {result.folder.name}/before/{path.name}", "Copy that back"
            if not keep:
                result.problems.append(f"{path.name} was changed by something else and left alone. {origin}."
                                       f" {cure}, or accept the change with recover --keep")
                return
            result.notes.append(f"{path.name} was changed by something else, and that stays. {origin}")
            if row["path"] != plan["list"]:
                return
            was = _as_before(now, was or b"", plan["plugins"])  # The session still undoes its own change
    _try_note(journal, "restore", path=str(path))
    _keep(path, was)  # Somebody may have tidied the folder away
    if _content(path) != was:
        raise OSError("the original bytes did not arrive whole")


def _lost_its_end(plan, done):
    """Whether the PC shows a step of the session that its journal does not know."""
    def ours(row):
        try:
            return row["ours"] != row["was_hash"] and _hash(_content(row["path"]) or b"") == row["ours"]
        except OSError:
            return False  # In use. Another file may tell

    return (("start", None) not in done and (Path(plan["logs"]) / plan["log"]).exists()
            or any(("write", row["path"]) not in done and ours(row) for row in plan["files"]))


def _restore(journal, plan, steps, result, recovering, keep):
    """Undo the recorded steps in reverse. Compares content, so one that was cut short does not matter."""
    def attempt(name, action, *args):
        try:
            action(*args)
        except OSError as error:  # Go on with the rest. The journal stays for another try.
            result.problems.append(f"{name} could not be put back: {error.strerror or error}")

    done = {(step["step"], step.get("path")) for step in steps}
    if recovering and _lost_its_end(plan, done):  # Then every planned step may have been taken
        done = {("start", None), *(("write", row["path"]) for row in plan["files"]),
                *(("make folder", name) for name in plan["folders"])}
    for row in reversed(plan["files"]):  # What the test has added goes first and makes room
        name = Path(row["path"]).name
        if ("write", row["path"]) not in done:
            continue
        if name == "SkyrimCustom.ini" and result.problems and plan.get("saves_need_mod"):  # Unknown to old journals
            attempt(name, _keep_guard, plan, row, result)
        else:
            attempt(name, _put_back, journal, plan, steps, row, result, keep)
    moves = [(plan["saves"], "saves", "*", [])]
    if ("start", None) in done:
        moves.append((plan["logs"], "logs", "*.log", plan["old_logs"]))
    for source, target, pattern, old in moves:
        for path in sorted(Path(source).rglob(pattern)):
            name = path.relative_to(source)
            if path.is_file() and name.as_posix() not in old:
                _try_note(journal, "collect", path=str(path))
                attempt(path.name, _move, path, result.folder / target / name)
    for name in reversed(plan["folders"]):
        if ("make folder", name) in done and os.path.isdir(name):
            _try_note(journal, "remove folder", path=name)
            try:
                _delete(name)
            except OSError as error:  # An empty folder too many harms nobody
                result.notes.append(f"the folder {Path(name).name} was kept: {error.strerror}")


def _lines(data):
    """Whole log lines without their time stamp, and the unfinished rest."""
    *whole, rest = data.split(b"\n")
    texts = (line.decode("utf-8", "replace").rstrip("\r") for line in whole)
    return [text[stamp.end():] if (stamp := STAMP.match(text)) else text for text in texts], rest


def _store(plan, result, name):
    """Add what the collected files tell, then write the result beside them."""
    result.saves = sorted((result.folder / "saves").rglob("*.ess"), key=lambda path: (path.stat().st_mtime_ns, path))
    whole, rest = _lines(_content(result.folder / "logs" / plan["log"]) or b"")
    result.lines = result.lines or whole
    if rest:
        result.notes.append("the log was cut off inside its last line")
    text = json.dumps(asdict(result), indent=1,
                      default=lambda path: path.relative_to(result.folder).as_posix())
    _keep(result.folder / name, text.encode())


def _settle(journal, result, seconds, recovering=False, keep=False):
    """Restore the PC, store the result and only then retire the journal.

    Waits for the game first. Whatever fails becomes a problem, and then the journal stays.
    """
    try:
        plan, steps = _read(journal)
        give_up = time.monotonic() + seconds
        while (busy := _busy(steps)) and time.monotonic() < give_up:
            time.sleep(POLL)
        if busy:
            result.problems.append(f"{busy[0]} is still running, so nothing was put back yet."
                                   f" Close it, then run {RECOVER}")
        else:
            _restore(journal, plan, steps, result, recovering, keep)
        for name, before in plan["untouched"].items() if not recovering else ():
            if _changed_at(name) != before:
                result.notes.append(f"{Path(name).name} changed during the session. No test should do that")
        _store(plan, result, "recovered.json" if recovering else "result.json")
    except (OSError, ValueError) as error:
        result.problems.append(f"the session could not be wound up: {error}")
    _try_note(journal, "stopped" if result.problems else "finish")
    journal.close()
    if not result.problems:
        try:
            _patiently(os.replace, journal.name, result.folder / "journal.jsonl")
        except FileNotFoundError:
            pass  # Somebody ran recover in this very moment, and it was faster
        except OSError as error:
            result.problems.append(f"the journal could not be put away: {error.strerror}")


# --- The game itself

def _new_lines(path):
    """For each request, the whole lines added to a log since the last one."""
    file, position, rest = None, 0, b""
    while True:
        lines = []
        try:
            with open(path, "rb") as stream:
                now = os.fstat(stream.fileno())
                if now.st_ino != file or now.st_size < position:  # A new log has taken its place
                    file, position, rest = now.st_ino, 0, b""
                stream.seek(position)
                block = stream.read()
            position += len(block)
            lines, rest = _lines(rest + block)
        except (FileNotFoundError, PermissionError):
            pass
        yield lines


def _picture(result, pid, name):
    """Photograph the game window where it stands. Returns whether that shows anything. If not, a note says why."""
    label = re.sub(r"[^\w-]+", "-", name, flags=re.ASCII).strip("-")[:60] or "picture"
    path = result.folder / "pictures" / f"{len(result.pictures) + 1:02}-{label}.png"
    try:
        handle = window.find(pid)
        if handle is None:
            raise ValueError("the game has no window")
        path.parent.mkdir(parents=True, exist_ok=True)
        shows = window.capture(handle, path)
        if not shows:
            result.notes.append(f"the picture {path.name} is a single colour")
        result.pictures.append(path)
        return shows
    except (OSError, ValueError) as error:
        result.notes.append(f"no picture of {label}: {error}")
        return False


def _arrivals(tail, began, result):
    """Add the lines that have arrived since the last look. Returns the time and these lines."""
    now, lines = round(time.monotonic() - began, 2), next(tail)
    result.lines += lines
    result.arrived += [now] * len(lines)
    return now, lines


def _follow(session, game, tail, began, person, result):
    """Read the log until the game has ended or a limit is reached. Returns status and reason."""
    last, timings, tries = None, result.timings, 0
    timings.update(in_front=0.0, focus_returned=0)
    while True:
        ended = game.poll() is not None  # Asked first, so that no final line is missed
        now, lines = _arrivals(tail, began, result)
        for line in lines:
            last = now
            timings.setdefault("first_line", now)
            if asked := PICTURE.search(line):
                result.missed += not _picture(result, game.pid, asked.group(1))
            if session.sentinel.casefold() in line.casefold():
                timings.setdefault("last_line", now)
        done = timings.get("last_line")
        if ended:
            timings.setdefault("exit", now)
            if done is not None:
                how = "crashed" if game.returncode >= CRASHED else "ended"
                return "finished", "the last line arrived, then the game " + (
                    f"{how} with code {game.returncode:#x}" if game.returncode else "closed by itself")
            if last is not None:
                return "ended early", f"the game ended with code {game.returncode:#x} before the last line"
        if _running(LAUNCHER):
            return "launcher", f"{LAUNCHER} appeared, so the direct start did not work"
        if ended:
            if now - timings["exit"] > GRACE:
                return "no process", f"the game ended with code {game.returncode:#x} without a single line"
        elif done is not None:
            if now - done > session.exit:
                return "no exit", f"the game was still open {session.exit:g} seconds after the last line"
        elif now > session.total:
            return "total time", f"the last line did not arrive within {session.total:g} seconds"
        elif last is None and now > session.first_line:
            return "no first line", f"no script wrote a line within {session.first_line:g} seconds"
        elif last is not None and now - last > session.silence:
            return "silence", f"no new line for {session.silence:g} seconds"
        front = window.foreground()
        if front is not None and window.owner(front) == game.pid:
            timings["in_front"] = round(timings["in_front"] + POLL, 2)
            # A starting game takes the keyboard, perhaps more than once. Later on, whoever puts
            # it there wants it there.
            if person is not None and tries < (FOCUS_RETURNS if last is None else 1):
                tries += 1
                timings["focus_returned"] += window.focus(person)
        elif front is not None:
            person = front
        if not ended and "window" not in timings and window.find(game.pid) is not None:
            timings["window"] = now
        time.sleep(POLL)


def _stop(pid, stamp):
    """Ask the window to close, then end the process. Touches only this very process."""
    if stamp is None or window.created(pid) != stamp:
        return "the game had already gone"
    try:
        handle = window.find(pid)
        if handle is not None:
            window.close(handle)
            give_up = time.monotonic() + CLOSING
            while window.created(pid) == stamp and time.monotonic() < give_up:
                time.sleep(POLL)
    finally:  # Do not wait any longer if somebody presses Ctrl+C again
        ended = window.end(pid, stamp)
    if ended:
        return "the game had to be ended"
    return "the game could not be ended" if window.created(pid) == stamp else "the game closed when asked"


def _events(query):
    """The latest matching entry of the Windows application log as XML text, or nothing."""
    try:
        return subprocess.run(["wevtutil", "qe", "Application", f"/q:{query}", "/f:xml", "/c:1", "/rd:true"],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=QUIET, timeout=5).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _crash(pid, stamp, code):
    """What Windows recorded about a crash of this one process, or None."""
    query = ("*[System[Provider[@Name='Application Error'] and EventID=1000]"
             f" and EventData[Data[@Name='ProcessId']='{pid:#x}']]")
    # The record can follow a crash by a few seconds. The exit code tells whether to wait for it.
    for pause in (0, 1, 1, 1, 1) if code >= CRASHED else (0,):
        time.sleep(pause)
        found = dict(re.findall(r"<Data Name=['\"](\w+)['\"]>([^<]*)</Data>", _events(query)))
        # An earlier process had the same ID if the creation times are more than a second apart.
        if found and abs(int(found.get("ProcessCreationTime", "0"), 16) - stamp) < 10 ** 7:
            return {key: found.get(key, "") for key in ("AppName", "ModuleName", "ExceptionCode",
                                                        "FaultingOffset")}


def _play(journal, session, places, plan, result):
    """Start the game, follow it and see that it has ended. Fills in the result."""
    person = window.foreground()
    # Without these two, Steam opens the launcher. Only the game's own environment gets them.
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in ("STEAMAPPID", "STEAMGAMEID")}
    env.update(SteamAppId=STEAM_APP, SteamGameId=STEAM_APP)
    _note(journal, "start")
    result.status, result.reason = "interrupted", "the runner was stopped"
    try:
        game = subprocess.Popen(list(places.command) or [str(places.game / GAME)], cwd=places.game, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, creationflags=QUIET)
    except OSError as error:
        result.status, result.reason = "no process", f"Windows did not start the game: {error.strerror}"
        return
    began, stamp = time.monotonic(), window.created(game.pid)
    tail = _new_lines(Path(plan["logs"]) / plan["log"])
    try:
        _note(journal, "started", pid=game.pid, created=stamp)
        result.status, result.reason = _follow(session, game, tail, began, person, result)
    finally:
        try:
            if game.poll() is None:
                _picture(result, game.pid, "the end")
        finally:  # Even if somebody presses Ctrl+C again
            if game.poll() is None:
                result.notes.append(_stop(game.pid, stamp))
            _arrivals(tail, began, result)
            try:
                result.exit_code = game.wait(CLOSING)
                _note(journal, "ended", left=_hash(_content(plan["prefs"]) or b""))
            except subprocess.TimeoutExpired:
                result.notes.append("the game did not end")
            except OSError:
                pass  # Without this record, the preferences have to be judged by their values
    if stamp is not None and result.exit_code is not None:
        result.crash = _crash(game.pid, stamp, result.exit_code)
    if result.crash:
        result.notes.append(f"Windows recorded a crash with code {result.crash['ExceptionCode']}"
                            f" in {result.crash['ModuleName']}")


def run(session, places=None):
    """Play one unattended session. Returns its Result once the PC is as it was.

    Raises ValueError, with nothing changed, if it may not start. Whatever goes wrong later
    is in the Result. If its problems list is not empty, something is left to put back. Do
    what the messages say, then call recover.
    """
    _check(session)
    places = places or installed()
    give_up = time.monotonic() + STEAM_LAG
    while (reasons := refusals(places)) == [STEAM_BUSY] and time.monotonic() < give_up:
        time.sleep(1)
    if reasons:
        raise ValueError("not started: " + ", ".join(reasons))
    try:
        with _alone(places):
            plan, contents = _plan(session, places)
            journal = _begin(places.private / JOURNAL, plan)
    except OSError as error:
        raise ValueError(f"not started: {error}") from error
    result = Result(session.name, places.private / plan["folder"])
    result.notes += [f"{name} was not among the files, so the test met the installed one" for name in plan["met"]]
    with journal:
        try:
            window.stay_awake(True)  # On battery, Windows sleeps after minutes without a key press
            _apply(journal, plan, contents)
            _play(journal, session, places, plan, result)
        except (OSError, ValueError) as error:
            result.reason = str(error)
        finally:
            _settle(journal, result, session.exit)
            window.stay_awake(False)
    return result


def recover(private=PRIVATE, *, stop=False, keep=False, seconds=60):
    """Finish an interrupted session from its journal. Returns its Result, or None without one.

    Waits this many seconds for the game to close. With stop, first closes the game that the
    session started. With keep, accepts files that something else has changed. In the plugin list
    only the lines of others then stay changed. Raises ValueError if the session is being played or
    put back right now, or if its journal is damaged.
    """
    path = Path(private) / JOURNAL
    try:
        journal = _hold(path, "r+b")
    except FileNotFoundError:
        return None
    with journal:
        plan, steps = _read(journal)
        if plan is None:  # Nothing had been changed. Keep it all the same, in case the disk lost the rest.
            journal.close()
            _patiently(os.replace, path, path.with_name("cut-short.jsonl"))
            return None
        result = Result(plan["name"], path.parent / plan["folder"], "interrupted",
                        f"the runner was stopped after the step: {_last(steps)}")
        for step in filter(_alive, steps) if stop else ():
            result.notes.append(_stop(step["pid"], step["created"]))
        _settle(journal, result, seconds, True, keep)
    return result


def _last(steps):
    return steps[-1]["step"] if steps else "plan"


def _unfinished(path):
    """Say in one sentence how far the session of this journal has come."""
    with open(path, "rb") as journal:
        plan, steps = _read(journal)
    try:
        _hold(path, "r+b").close()
        state = f"It is unfinished, run {RECOVER}"
    except ValueError:
        state = "It is being played or put back right now."
    return f"Session {plan['name'] if plan else 'without a plan'}, last step: {_last(steps)}. {state}"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="say whether a session is unfinished and whether one may start")
    again = commands.add_parser("recover", help="put everything back after an interrupted session")
    again.add_argument("--stop", action="store_true", help="first close the game that the session started")
    again.add_argument("--keep", action="store_true", help="accept files that something else has changed")
    args = parser.parse_args()
    try:
        if args.command == "recover":
            result = recover(PRIVATE, stop=args.stop, keep=args.keep)
            if result:
                for line in (*result.notes, *result.problems):
                    print(line)
                print(("Not everything is back yet." if result.problems else "Every setting is back.")
                      + f" The log and saves are in .local/sessions/{result.folder.name}")
                return int(bool(result.problems))
            print("Nothing to recover.")
        elif (PRIVATE / JOURNAL).exists():
            print(_unfinished(PRIVATE / JOURNAL))
            return 1
        reasons = refusals(installed())
        print("No unfinished session. "
              + ("Not ready: " + ", ".join(reasons) if reasons else "Ready to start one."))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
