"""Keep an app's window on a specific monitor; moves it as soon as that monitor appears.

Usage: python screen_pin.py --process notepad.exe --monitor "\\\\.\\DISPLAY2"
       python screen_pin.py --title-contains "My App" --monitor-index 1
       python screen_pin.py --list-monitors
Stdlib only (ctypes), Windows only.
"""
import argparse
import ctypes
import re
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.SetProcessDPIAware()

SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
SW_RESTORE = 9
PROCESS_QUERY_LIMITED = 0x1000
MONITORINFOF_PRIMARY = 1


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32)]


MonitorEnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def get_monitors():
    """Return list of (device_name, work_rect, is_primary), ordered by device name."""
    result = []

    def cb(hmon, _hdc, _rc, _lp):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcWork
        result.append((info.szDevice, (r.left, r.top, r.right, r.bottom),
                       bool(info.dwFlags & MONITORINFOF_PRIMARY)))
        return True

    user32.EnumDisplayMonitors(None, None, MonitorEnumProc(cb), 0)
    return sorted(result, key=lambda m: m[0])


def exe_name(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return buf.value.rsplit("\\", 1)[-1].lower()
    finally:
        kernel32.CloseHandle(h)


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def find_windows(process, title, title_regex=None, cls=None):
    found = []

    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # skip owned windows
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        text = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, text, n + 1)
        if not text.value:
            return True
        if process and exe_name(hwnd) != process.lower():
            return True
        if title and title.lower() not in text.value.lower():
            return True
        if title_regex and not re.search(title_regex, text.value):
            return True
        if cls and class_name(hwnd).lower() != cls.lower():
            return True
        found.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found


def pin(hwnd, work):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    left, top, right, bottom = work
    if left <= cx < right and top <= cy < bottom:
        return
    w, h = r.right - r.left, r.bottom - r.top
    w, h = min(w, right - left), min(h, bottom - top)
    maximized = user32.IsZoomed(hwnd)
    if maximized:
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetWindowPos(hwnd, None, left + (right - left - w) // 2,
                        top + (bottom - top - h) // 2, w, h, SWP_NOZORDER | SWP_NOACTIVATE)
    if maximized:
        user32.ShowWindow(hwnd, 3)  # re-maximize on the new monitor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--process", help="exe name, e.g. app.exe")
    ap.add_argument("--title-contains")
    ap.add_argument("--title-regex", help="regex matched against the window title")
    ap.add_argument("--class-name", help="exact window class name")
    ap.add_argument("--monitor", help=r'device name, e.g. \\.\DISPLAY2')
    ap.add_argument("--monitor-index", type=int, help="0-based index in --list-monitors order")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--list-monitors", action="store_true")
    a = ap.parse_args()

    if a.list_monitors:
        for i, (name, rect, primary) in enumerate(get_monitors()):
            print(i, name, rect, "primary" if primary else "")
        return
    if not (a.process or a.title_contains or a.title_regex or a.class_name) or (a.monitor is None and a.monitor_index is None):
        ap.error("need --process/--title-contains/--title-regex/--class-name and --monitor/--monitor-index")

    while True:
        mons = get_monitors()
        target = None
        if a.monitor:
            target = next((m for m in mons if m[0].lower() == a.monitor.lower()), None)
        elif a.monitor_index < len(mons):
            target = mons[a.monitor_index]
        if target:
            for hwnd in find_windows(a.process, a.title_contains, a.title_regex, a.class_name):
                pin(hwnd, target[1])
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
