# PyInstaller spec for the Windows and macOS builds: pyinstaller packaging/game-deals.spec
import re
import sys
from pathlib import Path

root = Path(SPECPATH).parent
version = re.search(r'"(.+)"', (root / "game_deals/__init__.py").read_text()).group(1)
mac = sys.platform == "darwin"

a = Analysis(
    [str(root / "packaging/game-deals.py")],
    pathex=[str(root)],
    datas=[(str(root / "game_deals/data"), "game_deals/data")],
    hiddenimports=[f"gi.repository.{m}" for m in ("Gtk", "Gdk", "Gsk", "Adw", "Gio", "GLib", "Pango", "Graphene")],
    hooksconfig={
        "gi": {
            "module-versions": {"Gtk": "4.0", "Gdk": "4.0", "Gsk": "4.0", "Adw": "1"},
            "icons": ["Adwaita", "hicolor"],
            "themes": [],
            "languages": ["ru"],
        },
    },
    excludes=["tkinter", "unittest", "pydoc"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="GameDeals",
    console=False,
    icon=str(root / ("packaging/game-deals.icns" if mac else "packaging/game-deals.ico")),
)
coll = COLLECT(exe, a.binaries, a.datas, name="GameDeals")

if mac:
    app = BUNDLE(
        coll,
        name="Game Deals.app",
        icon=str(root / "packaging/game-deals.icns"),
        bundle_identifier="dev.pumpkin.GameDeals",
        version=version,
        info_plist={
            "CFBundleDisplayName": "Game Deals",
            "CFBundleShortVersionString": version,
            "CFBundleVersion": version,
            "LSApplicationCategoryType": "public.app-category.games",
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
        },
    )
