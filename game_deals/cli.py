"""Точка входа: окно или служебные команды."""

import sys
import time

from . import __version__

USAGE = """Usage: game-deals [option]
  (no option)           open the window
  --check               check for new giveaways and sales once and notify (used by the scheduler)
  --background on|off   turn the hourly background check on or off
  --background status   show whether the background check is on
  --version             print the version"""


def _log_to_file():
    """В собранной оконной версии нет консоли: ошибки пишем в game-deals.log в папке кэша."""
    if sys.stderr is not None and sys.stdout is not None:
        return
    try:
        from .store import CACHE
        CACHE.mkdir(parents=True, exist_ok=True)
        log = open(CACHE / "game-deals.log", "a", encoding="utf-8", buffering=1)
        log.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(sys.argv[1:])}\n")
        sys.stderr = sys.stderr or log
        sys.stdout = sys.stdout or log
    except OSError:
        pass


def main(argv=None):
    _log_to_file()
    args = sys.argv[1:] if argv is None else argv
    if "--version" in args:
        print(f"game-deals {__version__}")
        return 0
    if "--help" in args or "-h" in args:
        print(USAGE)
        return 0
    if "--check" in args:
        # Фоновая проверка: без GTK, только сеть и уведомления.
        from .notify import check
        return check()
    if "--background" in args:
        from . import background
        i = args.index("--background")
        what = args[i + 1] if i + 1 < len(args) else "status"
        if what == "status":
            print("on" if background.enabled() else "off")
            return 0
        if what not in ("on", "off"):
            print(USAGE, file=sys.stderr)
            return 2
        try:
            background.set_enabled(what == "on")
        except Exception as e:
            print(f"game-deals: {e}", file=sys.stderr)
            return 1
        return 0
    from .app import main as app_main
    return app_main(smoke="--smoke" in args)
