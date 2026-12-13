"""Windows mouse, keyboard and screen. The only file that acts on the desktop. Points are physical pixels."""
import ctypes
import os
import time
from contextlib import contextmanager
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per monitor, so pixels match the screenshot
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = ctypes.c_short

class Mouse(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

class Keyboard(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

class Either(ctypes.Union):
    _fields_ = [("mouse", Mouse), ("keyboard", Keyboard)]

class Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("value", Either)]

def send(event):
    if user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input)) != 1:
        raise OSError("Windows refused the input. The window may be running as administrator.")

def mouse(flags, data=0):
    send(Input(0, Either(mouse=Mouse(0, 0, data & 0xFFFFFFFF, flags, 0, 0))))

def keyboard(vk, up=False):
    extended = 0x21 <= vk <= 0x2E or vk == 0x5B
    send(Input(1, Either(keyboard=Keyboard(vk, 0, extended | up*2, 0, 0))))

KEYS = {"return": 0x0D, "enter": 0x0D, "tab": 0x09, "escape": 0x1B, "esc": 0x1B, "space": 0x20,
        "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
        "pageup": 0x21, "prior": 0x21, "pagedown": 0x22, "next": 0x22,
        "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
        "arrowleft": 0x25, "arrowup": 0x26, "arrowright": 0x27, "arrowdown": 0x28,
        "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "super": 0x5B, "win": 0x5B, "meta": 0x5B,
        **{f"f{n}": 0x6F+n for n in range(1, 13)}}

def keys(combo):
    """Virtual keys for a combination such as ctrl+s or Page_Down."""
    found = []
    for name in combo.split("+"):
        name = name.strip()
        vk = KEYS.get(name.lower().replace("_", ""))
        if vk is None:
            scan = user32.VkKeyScanW(name) if len(name) == 1 else -1
            if scan == -1:
                raise ValueError(f"Unknown key: {name!r}")
            found += [k for bit, k in ((1, 0x10), (2, 0x11), (4, 0x12)) if scan >> 8 & bit]
            vk = scan & 0xFF
        found.append(vk)
    return found

@contextmanager
def held(combo):
    down = []
    try:
        for vk in keys(combo) if combo else []:
            keyboard(vk)
            down.append(vk)
        yield
    finally:
        for vk in reversed(down):
            keyboard(vk, up=True)

def press(combo):
    with held(combo):
        pass

def type_text(text):
    for char in text.replace("\r\n", "\n"):
        if char in "\n\t":
            press("enter" if char == "\n" else "tab")
            continue
        units = char.encode("utf-16-le")
        for up in (0, 2):
            for i in range(0, len(units), 2):
                send(Input(1, Either(keyboard=Keyboard(0, int.from_bytes(units[i:i+2], "little"), 4 | up, 0, 0))))

def size():
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

def move(x, y):
    user32.SetCursorPos(int(x), int(y))

BUTTONS = {"left": (2, 4), "right": (8, 16), "middle": (32, 64)}

def click(button="left", times=1):
    down, up = BUTTONS[button]
    for _ in range(times):
        mouse(down)
        mouse(up)

def drag(start, end):
    move(*start)
    mouse(2)
    try:
        for i in range(1, 11):
            move(*(a+(b-a)*i/10 for a, b in zip(start, end)))
            time.sleep(.02)
    finally:
        mouse(4)

def scroll(direction, amount):
    across = direction in ("left", "right")
    mouse(0x1000 if across else 0x800, 120*amount*(1 if direction in ("up", "right") else -1))

def launch(target):
    """Start an application by name, or show an https address in the default browser."""
    os.startfile(target)

def on_tab_strip(x, y):
    """Is the point on the top edge of the active browser, where its tabs are? Explorer ignores middle clicks, so it does not count."""
    if window_class() not in ("Chrome_WidgetWin_1", "MozillaWindowClass"):  # Chrome and Edge, Firefox
        return False
    window, box = foreground(), wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(window), ctypes.byref(box))
    # shortcut: a fixed 44 units, the usual height of a tab strip. Ask Windows for the element if a browser differs.
    top = max(box.top, 0)  # a maximized window starts a few pixels above the screen
    return box.left <= x < box.right and top <= y < top + 44*user32.GetDpiForWindow(wintypes.HWND(window))/96

def foreground():
    return user32.GetForegroundWindow()

def window_class():
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(foreground(), name, 64)
    return name.value

def terminal_focused():
    return window_class() in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS")

def screenshot():
    from PIL import ImageGrab
    return ImageGrab.grab()

def hotkey(pressed, vk=0x77):
    """Call pressed() on every F8, in any application. Blocks, so give it a thread."""
    if not user32.RegisterHotKey(None, 1, 0x4000, vk):
        raise OSError("F8 is already taken by another application")
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x312:
            pressed()
