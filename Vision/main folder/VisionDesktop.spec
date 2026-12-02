from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_dynamic_libs,
    copy_metadata,
)


MAIN_DIRECTORY = Path(SPECPATH).resolve()
PROJECT_ROOT = MAIN_DIRECTORY.parent
webview_datas = [
    *collect_data_files("webview", subdir="lib"),
    *collect_data_files("webview", subdir="js"),
    *copy_metadata("imageio"),
    *copy_metadata("openai-whisper"),
]
whisper_datas, whisper_binaries, whisper_hiddenimports = collect_all("whisper")
webview_binaries = collect_dynamic_libs("webview")
whisper_model = Path.home() / ".cache" / "whisper" / "base.pt"
if not whisper_model.is_file():
    raise FileNotFoundError(
        f"Download the multilingual Whisper base model before building: {whisper_model}"
    )

analysis = Analysis(
    [str(MAIN_DIRECTORY / "desktop.py")],
    pathex=[str(MAIN_DIRECTORY)],
    binaries=[*webview_binaries, *whisper_binaries],
    datas=[
        *webview_datas,
        *whisper_datas,
        (str(whisper_model), "models/whisper"),
        (str(PROJECT_ROOT / "templates"), "templates"),
        (str(MAIN_DIRECTORY / "static"), "static"),
        (str(PROJECT_ROOT / "Gesture tech"), "Gesture tech"),
        (str(PROJECT_ROOT / "House_Data.csv"), "."),
    ],
    hiddenimports=[
        "clr",
        "clr_loader",
        "pythonnet",
        "webview.platforms.edgechromium",
        "webview.platforms.win32",
        "webview.platforms.winforms",
        *whisper_hiddenimports,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "IPython",
        "matplotlib",
        "pyarrow",
        "zmq",
        "webview.platforms.android",
        "webview.platforms.cef",
        "webview.platforms.cocoa",
        "webview.platforms.gtk",
        "webview.platforms.qt",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(analysis.pure)

executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="VisionDesktop",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)

collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="VisionDesktop",
)
