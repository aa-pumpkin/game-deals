import sys

if "--check" in sys.argv[1:]:
    # Фоновая проверка (systemd-таймер): без GTK, только сеть и уведомления.
    from .notify import check
    sys.exit(check())

from .app import main

sys.exit(main())
