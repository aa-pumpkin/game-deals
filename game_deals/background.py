"""Фоновая проверка при закрытом окне: раз в час (в :00) и при входе в систему.

Linux — пользовательский systemd-таймер, Windows — Планировщик заданий и автозагрузка,
macOS — LaunchAgent. Включается переключателем в настройках или `game-deals --background on`.
"""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from .store import CACHE

APP_ID = "dev.pumpkin.GameDeals"
ROOT = Path(__file__).resolve().parent.parent
FROZEN = getattr(sys, "frozen", False)

UNIT_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "systemd/user"
UNIT = "game-deals-check"
WIN_TASK = "GameDeals\\Check"
WIN_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WIN_RUN_NAME = "GameDealsCheck"
MAC_PLIST = Path.home() / "Library/LaunchAgents" / f"{APP_ID}.check.plist"


def command():
    """Как запустить эту же программу: собранный exe/.app, установленный лаунчер или python из папки."""
    if FROZEN:
        return [sys.executable]
    launcher = Path.home() / ".local/bin/game-deals"
    if sys.platform.startswith("linux") and launcher.exists():
        return [str(launcher)]
    py = Path(sys.executable)
    if sys.platform == "win32" and (py.parent / "pythonw.exe").exists():
        py = py.parent / "pythonw.exe"      # без консольного окна
    code = f"import sys; sys.path.insert(0, {str(ROOT)!r}); from game_deals.cli import main; sys.exit(main())"
    return [str(py), "-c", code]


def _run(args, **kw):
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    if sys.platform == "win32":
        kw.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    r = subprocess.run(args, timeout=30, **kw)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or f"{args[0]}: код {r.returncode}").strip())
    return r.stdout


# ---------------- Linux ----------------

def _systemd_quote(a):
    return '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


def _linux(on):
    service, timer = UNIT_DIR / f"{UNIT}.service", UNIT_DIR / f"{UNIT}.timer"
    if not on:
        subprocess.run(["systemctl", "--user", "disable", "--now", f"{UNIT}.timer"], capture_output=True)
        for f in (service, timer):
            f.unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
        return
    exec_start = " ".join(_systemd_quote(a) for a in command() + ["--check"])
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    for f, text in (
        (service, "[Unit]\nDescription=Game Deals: check for new giveaways and sales\n"
                  "After=graphical-session.target\n\n[Service]\nType=oneshot\n"
                  f"ExecStart={exec_start}\n"
                  "# The notification waits for a click in its own process, keep it alive.\nKillMode=process\n"),
        (timer, "[Unit]\nDescription=Game Deals: hourly check\n\n[Timer]\nOnCalendar=hourly\n"
                "OnStartupSec=1min\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n"),
    ):
        f.unlink(missing_ok=True)       # могла остаться ссылка на файл из папки проекта
        f.write_text(text, encoding="utf-8")
    _run(["systemctl", "--user", "daemon-reload"])
    _run(["systemctl", "--user", "enable", "--now", f"{UNIT}.timer"])


def _linux_enabled():
    try:
        return subprocess.run(["systemctl", "--user", "is-enabled", f"{UNIT}.timer"],
                              capture_output=True, text=True).stdout.strip() == "enabled"
    except OSError:
        return False


# ---------------- Windows ----------------

def _xml(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _windows(on):
    import winreg
    cmd = command() + ["--check"]
    if not on:
        subprocess.run(["schtasks", "/Delete", "/TN", WIN_TASK, "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, WIN_RUN_NAME)
        except OSError:
            pass
        return
    # Раз в час в :00; если компьютер был выключен — при первой возможности.
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Game Deals: check for new giveaways and sales</Description></RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>2026-01-01T00:00:00</StartBoundary>
      <Repetition><Interval>PT1H</Interval></Repetition>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>PT10M</ExecutionTimeLimit>
    <Hidden>true</Hidden>
  </Settings>
  <Actions>
    <Exec>
      <Command>{_xml(cmd[0])}</Command>
      <Arguments>{_xml(subprocess.list2cmdline(cmd[1:]))}</Arguments>
    </Exec>
  </Actions>
</Task>
"""
    path = CACHE / "task.xml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-16")
    try:
        _run(["schtasks", "/Create", "/TN", WIN_TASK, "/XML", str(path), "/F"])
    finally:
        path.unlink(missing_ok=True)
    # При входе в систему — через автозагрузку: задаче «при входе» Windows требует прав администратора.
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY) as k:
        winreg.SetValueEx(k, WIN_RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))


def _windows_enabled():
    r = subprocess.run(["schtasks", "/Query", "/TN", WIN_TASK], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return r.returncode == 0


# ---------------- macOS ----------------

def _mac(on):
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, str(MAC_PLIST)], capture_output=True)
    if not on:
        MAC_PLIST.unlink(missing_ok=True)
        return
    MAC_PLIST.parent.mkdir(parents=True, exist_ok=True)
    with open(MAC_PLIST, "wb") as f:
        plistlib.dump({
            "Label": f"{APP_ID}.check",
            "ProgramArguments": command() + ["--check"],
            "StartCalendarInterval": {"Minute": 0},
            "RunAtLoad": True,          # при входе в систему
            "ProcessType": "Background",
            "AbandonProcessGroup": True,    # уведомление ждёт клика после выхода проверки
        }, f)
    _run(["launchctl", "bootstrap", domain, str(MAC_PLIST)])


# ---------------- общее ----------------

def supported():
    return sys.platform in ("win32", "darwin") or sys.platform.startswith("linux")


def enabled():
    try:
        if sys.platform == "win32":
            return _windows_enabled()
        if sys.platform == "darwin":
            return MAC_PLIST.exists()
        return _linux_enabled()
    except OSError:
        return False


def set_enabled(on):
    """Включает или выключает фоновую проверку; при ошибке бросает исключение с понятным текстом."""
    try:
        if sys.platform == "win32":
            _windows(on)
        elif sys.platform == "darwin":
            _mac(on)
        else:
            _linux(on)
    except FileNotFoundError as e:
        raise RuntimeError(f"не найдено {Path(e.filename or '').name or e}") from e


# ---------------- окно открыто? ----------------

_lock = None


def _try_lock(f):
    if sys.platform == "win32":
        import msvcrt
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def hold_window_lock():
    """Окно держит блокировку, пока открыто: фоновая проверка в это время ничего не делает."""
    global _lock
    CACHE.mkdir(parents=True, exist_ok=True)
    f = open(CACHE / "window.lock", "a+")
    try:
        _try_lock(f)
        _lock = f
    except OSError:
        f.close()


def window_running():
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / "window.lock", "a+") as f:
        try:
            _try_lock(f)
        except OSError:
            return True
    return False
