"""The Windows calls behind integration/session.py: one program's window, its picture, processes.

Only focus() moves a window to the front. The module imports on any system. A call that
needs Windows raises ValueError elsewhere.
"""

import ctypes
from ctypes import byref, c_void_p, wintypes
from pathlib import Path
import struct
import sys
import zlib


BOOL, DWORD, HANDLE, HWND, LPCWSTR = (wintypes.BOOL, wintypes.DWORD, wintypes.HANDLE, wintypes.HWND,
                                      wintypes.LPCWSTR)
WM_NULL, WM_CLOSE = 0x0000, 0x0010
CLIENT_AREA, FULL_CONTENT = 1, 2  # PrintWindow flags. The second includes what DirectX drew.
QUERY, SYNCHRONIZE, TERMINATE = 0x1000, 0x100000, 0x0001  # Access rights to a process


class _Program(ctypes.Structure):
    _fields_ = [("size", DWORD), ("usage", DWORD), ("pid", DWORD), ("heap", ctypes.c_size_t),
                ("module", DWORD), ("threads", DWORD), ("parent", DWORD), ("priority", wintypes.LONG),
                ("flags", DWORD), ("name", wintypes.WCHAR * 260)]


def _call(library, name, result, *types):
    """One Windows function with declared types, so that 64-bit handles arrive whole."""
    if sys.platform != "win32":
        raise ValueError(f"{name} needs Windows")
    function = getattr(ctypes.WinDLL(library, use_last_error=True), name)
    function.restype, function.argtypes = result, types
    return function


def owner(handle):
    """The process ID behind a window."""
    pid = DWORD()
    _call("user32", "GetWindowThreadProcessId", DWORD, HWND, c_void_p)(handle, byref(pid))
    return pid.value


def find(pid):
    """The largest visible top-level window of one process, or None."""
    visible = _call("user32", "IsWindowVisible", BOOL, HWND)
    outline = _call("user32", "GetWindowRect", BOOL, HWND, c_void_p)
    kind = ctypes.WINFUNCTYPE(BOOL, HWND, wintypes.LPARAM)
    found = []

    def note(handle, _):
        if visible(handle) and owner(handle) == pid:
            box = wintypes.RECT()
            outline(handle, byref(box))
            found.append(((box.right - box.left) * (box.bottom - box.top), handle))
        return True

    _call("user32", "EnumWindows", BOOL, kind, wintypes.LPARAM)(kind(note), 0)
    return max(found, default=(0, None))[1]


def foreground():
    """The window that has the keyboard, or None."""
    return _call("user32", "GetForegroundWindow", HWND)()


def focus(handle):
    """Give a window the keyboard back. Returns whether that worked.

    Windows ignores this wish from a background program unless it sent the latest input,
    so send a mouse event that moves and presses nothing.
    """
    if _call("user32", "IsIconic", BOOL, HWND)(handle):
        _call("user32", "ShowWindowAsync", BOOL, HWND, ctypes.c_int)(handle, 9)  # Restore
    _call("user32", "mouse_event", None, DWORD, DWORD, DWORD, DWORD, c_void_p)(0, 0, 0, 0, None)
    _call("user32", "SetForegroundWindow", BOOL, HWND)(handle)
    return foreground() == handle


def close(handle):
    """Ask a window to close, like its close button. The program may refuse."""
    _call("user32", "PostMessageW", BOOL, HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)(
        handle, WM_CLOSE, 0, 0)


def png(width, height, rgb):
    """Encode rows of 8-bit red, green and blue as a PNG file."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    stride = width * 3
    if width < 1 or height < 1 or len(rgb) != stride * height:
        raise ValueError("the picture size does not match its data")
    rows = b"".join(b"\0" + rgb[at:at + stride] for at in range(0, len(rgb), stride))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def _pixels(handle):
    """Width, height and colours of a window's inside, even while other windows cover it."""
    # A window that has stopped answering would block PrintWindow for good.
    if not _call("user32", "SendMessageTimeoutW", wintypes.LPARAM, HWND, wintypes.UINT, wintypes.WPARAM,
                 wintypes.LPARAM, wintypes.UINT, wintypes.UINT, c_void_p)(
                     handle, WM_NULL, 0, 0, 2, 2000, None):
        raise ValueError("the window does not answer")
    box = wintypes.RECT()
    _call("user32", "GetClientRect", BOOL, HWND, c_void_p)(handle, byref(box))
    width, height = box.right, box.bottom
    if width < 1 or height < 1:
        raise ValueError("the window has no visible inside")
    # 32-bit rows from the top down, blue first
    layout = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    bits, drop = c_void_p(), _call("gdi32", "DeleteObject", BOOL, HANDLE)
    select = _call("gdi32", "SelectObject", HANDLE, HANDLE, HANDLE)
    canvas = _call("gdi32", "CreateCompatibleDC", HANDLE, HANDLE)(None)
    bitmap = _call("gdi32", "CreateDIBSection", HANDLE, HANDLE, ctypes.c_char_p, wintypes.UINT, c_void_p,
                   HANDLE, DWORD)(canvas, layout, 0, byref(bits), None, 0)
    try:
        if not bitmap:
            raise ValueError("no memory for the picture")
        unused = select(canvas, bitmap)
        drawn = _call("user32", "PrintWindow", BOOL, HWND, HANDLE, wintypes.UINT)(
            handle, canvas, CLIENT_AREA | FULL_CONTENT)
        _call("gdi32", "GdiFlush", BOOL)()
        raw = ctypes.string_at(bits, width * height * 4)
        select(canvas, unused)
    finally:
        drop(bitmap)
        _call("gdi32", "DeleteDC", BOOL, HANDLE)(canvas)
    if not drawn:
        raise ValueError("Windows could not copy the window")
    rgb = bytearray(width * height * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = raw[2::4], raw[1::4], raw[0::4]
    return width, height, bytes(rgb)


def capture(handle, path):
    """Save the inside of a window as a PNG without bringing it forward.

    Returns False if the whole picture is one colour, the usual sign of a failed copy.
    """
    # On a scaled display, sizes depend on who asks. Ask the way the window itself would,
    # or the picture is cropped or has black bars.
    scaling = _call("user32", "SetThreadDpiAwarenessContext", c_void_p, c_void_p)
    before = scaling(_call("user32", "GetWindowDpiAwarenessContext", c_void_p, HWND)(handle))
    try:
        width, height, rgb = _pixels(handle)
    finally:
        scaling(before)
    Path(path).write_bytes(png(width, height, rgb))
    return rgb != rgb[:3] * (width * height)


def programs():
    """Every running program as (process ID, file name)."""
    step = (BOOL, HANDLE, c_void_p)
    first, following = (_call("kernel32", name, *step) for name in ("Process32FirstW", "Process32NextW"))
    listing = _call("kernel32", "CreateToolhelp32Snapshot", HANDLE, DWORD, DWORD)(2, 0)
    row, found = _Program(size=ctypes.sizeof(_Program)), []
    more = first(listing, byref(row))
    while more:
        found.append((row.pid, row.name))
        more = following(listing, byref(row))
    _call("kernel32", "CloseHandle", BOOL, HANDLE)(listing)
    if not found:
        raise ValueError("Windows did not list the running programs")
    return found


def _with_process(pid, rights, action):
    """Run action(handle, creation time) on a live process. None if there is no such process."""
    handle = _call("kernel32", "OpenProcess", HANDLE, DWORD, BOOL, DWORD)(rights, False, pid)
    if not handle:
        return None
    try:
        times = (wintypes.FILETIME * 4)()
        known = _call("kernel32", "GetProcessTimes", BOOL, HANDLE, *[c_void_p] * 4)(
            handle, *(byref(time) for time in times))
        alive = _call("kernel32", "WaitForSingleObject", DWORD, HANDLE, DWORD)(handle, 0) == 0x102
        if known and alive:
            return action(handle, times[0].dwHighDateTime << 32 | times[0].dwLowDateTime)
    finally:
        _call("kernel32", "CloseHandle", BOOL, HANDLE)(handle)


def created(pid):
    """Creation time of a live process, or None. IDs are reused, the pair is not."""
    return _with_process(pid, QUERY | SYNCHRONIZE, lambda _, stamp: stamp)


def end(pid, stamp):
    """End a process if it is still the one created at this moment. Returns whether that ended it."""
    def finish(handle, found):
        return (found == stamp
                and _call("kernel32", "TerminateProcess", BOOL, HANDLE, wintypes.UINT)(handle, 1)
                and _call("kernel32", "WaitForSingleObject", DWORD, HANDLE, DWORD)(handle, 5000) == 0)

    return bool(_with_process(pid, QUERY | SYNCHRONIZE | TERMINATE, finish))


def version(path):
    """The file version of a program, such as 1.7.104.0."""
    measure = _call("version", "GetFileVersionInfoSizeW", DWORD, LPCWSTR, c_void_p)
    read = _call("version", "GetFileVersionInfoW", BOOL, LPCWSTR, DWORD, DWORD, c_void_p)
    query = _call("version", "VerQueryValueW", BOOL, c_void_p, LPCWSTR, c_void_p, c_void_p)
    size = measure(str(path), None)
    data, block, length = ctypes.create_string_buffer(size + 1), c_void_p(), wintypes.UINT()
    if not (size and read(str(path), 0, size, data) and query(data, "\\", byref(block), byref(length))):
        raise ValueError(f"{Path(path).name} has no readable version")
    high, low = struct.unpack_from("<2I", ctypes.string_at(block, 16), 8)
    return f"{high >> 16}.{high & 0xFFFF}.{low >> 16}.{low & 0xFFFF}"


def remote():
    """Whether this is a remote desktop session, where Skyrim refuses to start."""
    return bool(_call("user32", "GetSystemMetrics", ctypes.c_int, ctypes.c_int)(0x1000))


def stay_awake(wanted):
    """Keep the PC and its screen on for this program, or let Windows decide again.

    Changes no setting. Windows forgets the wish when the program ends.
    """
    _call("kernel32", "SetThreadExecutionState", DWORD, DWORD)(0x80000003 if wanted else 0x80000000)


def folder(name):
    """The person's documents or local settings folder, wherever Windows has moved it."""
    buffer = ctypes.create_unicode_buffer(260)
    ask = _call("shell32", "SHGetFolderPathW", wintypes.LONG, HWND, ctypes.c_int, HANDLE, DWORD, c_void_p)
    if ask(None, {"documents": 5, "local settings": 28}[name], None, 0, buffer):
        raise ValueError(f"Windows did not name the {name} folder")
    return Path(buffer.value)
