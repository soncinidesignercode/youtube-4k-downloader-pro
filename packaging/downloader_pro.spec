# PyInstaller: empacota o app com Python, yt-dlp, CustomTkinter e Pillow dentro.
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.dirname(os.path.abspath(SPECPATH))
PACK = os.path.join(ROOT, "packaging")

# CustomTkinter carrega temas/fontes de arquivos de dados do pacote
# (assets/themes/blue.json etc.) já na importação; sem coletá-los
# explicitamente, o .exe pode abrir e morrer na tela do usuário.
# yt-dlp importa extratores dinamicamente, então coleta os submódulos.
datas = collect_data_files("customtkinter")
hiddenimports = (
    collect_submodules("yt_dlp")
    + ["customtkinter", "darkdetect", "PIL._tkinter_finder"]
)

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YouTube4KDownloaderPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # sem janela preta de terminal
    icon=os.path.join(PACK, "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="YouTube4KDownloaderPro",
)
