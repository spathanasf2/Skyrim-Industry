"""Check the window and process helpers without a game. No window opens unless asked for.

To check real pictures, set SI_TEST_WINDOWS=1 on Windows. Two tiny windows then open behind
everything else for about two seconds. They never take the keyboard.
"""

import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

from integration import window


ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}

# A stock control showing a bitmap: red on the left, blue on the right, one green row on top.
TINY_WINDOW = r'''
import ctypes, sys, time
from ctypes import c_int, c_void_p, wintypes
user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
if sys.argv[1] == "sharp":
    user.SetProcessDpiAwarenessContext(c_void_p(-4))
user.CreateWindowExW.restype = gdi.CreateBitmap.restype = wintypes.HANDLE
user.CreateWindowExW.argtypes = (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                 *[c_int] * 4, *[c_void_p] * 4)
user.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, c_void_p)
user.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, *[c_int] * 4, wintypes.UINT)
user.IsWindow.argtypes = (wintypes.HWND,)
never_active, no_taskbar, popup, bitmap = 0x08000000, 0x80, 0x80000000, 0x0E
handle = user.CreateWindowExW(never_active | no_taskbar, "STATIC", None, popup | bitmap, 20, 20, 160, 90,
                              *[None] * 4)
green, red, blue = b"\0\xc8\0\0", b"\0\0\xc8\0", b"\xc8\0\0\0"
rows = green * 160 + (red * 80 + blue * 80) * 89
user.SendMessageW(handle, 0x172, 0, gdi.CreateBitmap(160, 90, 1, 32, rows))
user.SetWindowPos(handle, 1, 0, 0, 0, 0, 0x53)  # Behind the others, shown, not activated
print("ready", flush=True)
message, stop = wintypes.MSG(), time.monotonic() + 2
while time.monotonic() < stop and user.IsWindow(handle):
    while user.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
        user.DispatchMessageW(ctypes.byref(message))
    time.sleep(0.01)
print("stayed" if user.IsWindow(handle) else "closed", flush=True)
'''


def pixels(raw):
    """Decode the plain PNG files that window.png writes."""
    width, height = struct.unpack(">2I", raw[16:24])
    size = struct.unpack(">I", raw[33:37])[0]
    data, stride = zlib.decompress(raw[41:41 + size]), width * 3 + 1
    rows = [data[at + 1:at + stride] for at in range(0, stride * height, stride)]
    return width, height, [[tuple(row[x:x + 3]) for x in range(0, width * 3, 3)] for row in rows]


class PictureTests(unittest.TestCase):
    def test_png_keeps_every_pixel(self):
        rgb = bytes(range(2 * 3 * 3))
        raw = window.png(2, 3, rgb)
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(raw.endswith(struct.pack(">I", 0) + b"IEND" + bytes.fromhex("ae426082")))
        self.assertEqual(pixels(raw), (2, 3, [[(0, 1, 2), (3, 4, 5)], [(6, 7, 8), (9, 10, 11)],
                                              [(12, 13, 14), (15, 16, 17)]]))

    def test_png_rejects_data_of_another_size(self):
        for width, height, size in ((2, 2, 11), (2, 2, 13), (0, 0, 0), (-1, -1, 3)):
            with self.subTest(width=width, height=height), self.assertRaisesRegex(ValueError, "size"):
                window.png(width, height, bytes(size))

    @unittest.skipUnless(WINDOWS and os.environ.get("SI_TEST_WINDOWS"), "SI_TEST_WINDOWS=1 opens windows")
    def test_covered_window_is_copied_whole_and_closes_when_asked(self):
        # One program draws for the display's own scaling. Windows stretches the other, like Skyrim.
        for kind in ("sharp", "stretched"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp:
                program = subprocess.Popen([sys.executable, "-I", "-c", TINY_WINDOW, kind], text=True,
                                           stdout=subprocess.PIPE, **QUIET)
                try:
                    self.assertEqual(program.stdout.readline(), "ready\n")
                    handle = window.find(program.pid)
                    self.assertEqual(window.owner(handle), program.pid)
                    self.assertTrue(window.capture(handle, Path(temp) / "tiny.png"))
                    self.assertNotEqual(window.owner(window.foreground()), program.pid)
                    window.close(handle)
                    self.assertEqual(program.communicate(timeout=5)[0], "closed\n")
                    width, height, rows = pixels((Path(temp) / "tiny.png").read_bytes())
                    self.assertEqual((width, height), (160, 90))
                    self.assertEqual(rows[0], [(0, 200, 0)] * 160)
                    self.assertEqual(rows[1:], [[(200, 0, 0)] * 80 + [(0, 0, 200)] * 80] * 89)
                finally:
                    program.kill()
                    program.communicate()


class ProcessTests(unittest.TestCase):
    def start(self, code):
        program = subprocess.Popen([sys.executable, "-I", "-S", "-c", code], stdin=subprocess.PIPE, **QUIET)
        self.addCleanup(program.wait)
        self.addCleanup(program.kill)
        self.addCleanup(program.stdin.close)
        return program

    @unittest.skipUnless(WINDOWS, "asks Windows")
    def test_a_process_is_known_by_id_and_creation_time(self):
        self.assertIn((os.getpid(), Path(sys.executable).name.lower()),
                      [(pid, name.lower()) for pid, name in window.programs()])
        program = self.start("input()")
        stamp = window.created(program.pid)
        self.assertGreater(stamp, window.created(os.getpid()))
        self.assertIsNone(window.find(program.pid))
        self.assertFalse(window.end(program.pid, stamp - 1))
        self.assertIsNone(program.poll())
        self.assertTrue(window.end(program.pid, stamp))
        self.assertIsNotNone(program.wait(5))
        # The ID is still reserved here, but the process is over.
        self.assertIsNone(window.created(program.pid))
        self.assertFalse(window.end(program.pid, stamp))

    @unittest.skipUnless(WINDOWS, "asks Windows")
    def test_versions_and_folders_come_from_windows(self):
        self.assertTrue(window.version(sys.executable).startswith("%d.%d." % sys.version_info[:2]))
        with self.assertRaisesRegex(ValueError, "no readable version"):
            window.version(__file__)
        self.assertTrue(window.folder("documents").is_absolute())
        self.assertIsInstance(window.remote(), bool)

    def test_elsewhere_each_helper_says_that_it_needs_windows(self):
        calls = ((window.owner, 1), (window.find, 1), (window.foreground,), (window.focus, 1),
                 (window.close, 1), (window.capture, 1, "unused.png"), (window.programs,),
                 (window.created, 1), (window.end, 1, 1), (window.version, "unused.exe"),
                 (window.remote,), (window.stay_awake, True), (window.folder, "documents"))
        for function, *args in calls:
            with self.subTest(function=function.__name__), patch.object(window.sys, "platform", "linux"):
                with self.assertRaisesRegex(ValueError, "needs Windows"):
                    function(*args)

    def test_modules_import_where_the_windows_names_do_not_exist(self):
        hide = ("import ctypes, sys\nsys.platform = 'linux'\nsys.modules['winreg'] = None\n"
                "for name in ('WinDLL', 'WinError', 'windll', 'WINFUNCTYPE', 'FormatError'):\n"
                "    vars(ctypes).pop(name, None)\n"
                "import integration.session, integration.window\n"
                "try:\n    integration.session.installed()\n"
                "except ValueError as error:\n    print(error)\n")
        done = subprocess.run([sys.executable, "-B", "-c", hide], cwd=ROOT, text=True, capture_output=True,
                              **QUIET)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("needs Windows", done.stdout)

