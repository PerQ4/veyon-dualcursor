# -*- mode: python ; coding: utf-8 -*-
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP = os.path.join(ROOT, "app")
QML = os.path.join(ROOT, "qt6")
ICON = os.path.join(APP, "assets", "student.ico")

a = Analysis(
    [os.path.join(QML, "student_main.py")],
    pathex=[ROOT, APP],
    binaries=[],
    datas=[
        (os.path.join(QML, "qml"), os.path.join("qt6", "qml")),
        (os.path.join(APP, "assets"), os.path.join("app", "assets")),
        (ICON, os.path.join("app", "assets")),
    ],
    hiddenimports=["_veyon_core"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="VeyonStudentQt6",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=ICON,
)
