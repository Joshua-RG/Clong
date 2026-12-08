# -*- mode: python ; coding: utf-8 -*-
"""Especificación oficial de PyInstaller para compilar Clong.exe en Windows.

Compilación:
    pyinstaller --noconfirm --clean clong.spec

El ejecutable resultante se genera en `dist/Clong.exe`.
Los datos persistentes (`clong_data.json`) se guardan siempre junto a `Clong.exe`
mediante `src/core/paths.py` (`sys.frozen` / `sys.executable`), nunca en `_MEIPASS`.
"""

from pathlib import Path
import struct

import _sounddevice_data

ROOT = Path(SPECPATH).resolve()

# Incluir la hoja de estilos QSS dentro del bundle (_MEIPASS/src/ui/styles.qss).
datas = [
    (str(ROOT / "src" / "ui" / "styles.qss"), "src/ui"),
]

# Incluir únicamente la DLL de PortAudio correspondiente a la arquitectura Windows actual.
portaudio_dir = Path(_sounddevice_data.__file__).resolve().parent / "portaudio-binaries"
arch_bits = struct.calcsize("P") * 8
portaudio_dlls = (
    ["libportaudio64bit.dll", "libportaudio64bit-asio.dll"]
    if arch_bits == 64
    else ["libportaudio32bit.dll", "libportaudio32bit-asio.dll"]
)
binaries = [
    (str(portaudio_dir / dll_name), "_sounddevice_data/portaudio-binaries")
    for dll_name in portaudio_dlls
    if (portaudio_dir / dll_name).exists()
]

# Excluir módulos pesados no utilizados para mantener Clong.exe liviano y rápido.
excludes = [
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtConcurrent",
    "PySide6.QtDataVisualization",
    "PySide6.QtDBus",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtHttpServer",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtNetworkAuth",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtPrintSupport",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtSvg",
    "PySide6.QtSvgWidgets",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtUiTools",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
    "tkinter",
    "pytest",
    "unittest",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["_sounddevice_data"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Clong",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "clong.ico"),
)
