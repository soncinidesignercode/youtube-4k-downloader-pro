"""
Gera o instalador do YouTube 4K Downloader PRO para Windows.

Rode NUM Windows (o seu PC ou o GitHub Actions):
    uv run packaging/build_windows.py
ou:
    python packaging/build_windows.py

O que ele faz, sozinho:
1. Instala as ferramentas de build (PyInstaller + dependências do app).
2. Baixa o FFmpeg oficial (build essentials) e coloca ffmpeg.exe/ffprobe.exe
   para irem DENTRO do programa.
3. Empacota o app num .exe com tudo dentro (Python, yt-dlp, interface).
4. Se o Inno Setup estiver instalado, gera o instalador final:
   dist/YouTube4KDownloaderPro-Setup.exe

Quem instala o Setup.exe não precisa baixar mais nada: nem Python, nem
FFmpeg, nem yt-dlp. Instala, abre e usa.
"""
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "packaging")
VENDOR = os.path.join(PACK, "vendor")
DIST = os.path.join(ROOT, "dist")
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def run(cmd, **kw):
    print(">", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def ensure_ffmpeg():
    os.makedirs(VENDOR, exist_ok=True)
    if os.path.isfile(os.path.join(VENDOR, "ffmpeg.exe")):
        print("FFmpeg já está em packaging/vendor")
        return
    print("Baixando FFmpeg (só na máquina que gera o instalador)...")
    zip_path = os.path.join(VENDOR, "ffmpeg.zip")
    urllib.request.urlretrieve(FFMPEG_URL, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            base = os.path.basename(name)
            if base in ("ffmpeg.exe", "ffprobe.exe"):
                with z.open(name) as src, open(os.path.join(VENDOR, base), "wb") as dst:
                    shutil.copyfileobj(src, dst)
                print("extraído:", base)
    os.remove(zip_path)


def ensure_icon():
    """Gera o ícone se ele não estiver no repositório (arquivo binário)."""
    ico = os.path.join(PACK, "app.ico")
    if os.path.isfile(ico):
        return
    from PIL import Image, ImageDraw
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([32, 32, S - 32, S - 32], radius=220, fill=(11, 14, 20, 255))
    d.rounded_rectangle([180, 250, S - 180, S - 250], radius=150, fill=(255, 46, 77, 255))
    d.polygon([(430, 380), (430, 644), (680, 512)], fill=(255, 255, 255, 255))
    img.save(ico, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("Ícone gerado:", ico)


def main():
    if os.name != "nt":
        print("Este build precisa rodar num Windows (seu PC ou GitHub Actions).")
        print("O instalador gerado funciona em qualquer Windows 10/11 64-bit.")
        return 1

    run([sys.executable, "-m", "pip", "install", "--upgrade",
         "pyinstaller", "yt-dlp", "customtkinter", "pillow"])
    ensure_ffmpeg()
    ensure_icon()

    # Empacota: pasta com o .exe + tudo dentro (onedir = abre rápido)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         os.path.join(PACK, "downloader_pro.spec")], cwd=ROOT)

    app_dir = os.path.join(DIST, "YouTube4KDownloaderPro")
    for exe in ("ffmpeg.exe", "ffprobe.exe"):
        shutil.copy2(os.path.join(VENDOR, exe), os.path.join(app_dir, exe))
    print("App empacotado em:", app_dir)

    iscc = shutil.which("ISCC") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if not os.path.isfile(iscc) and shutil.which("winget"):
        print("Instalando o Inno Setup (gerador do Setup.exe) via winget...")
        subprocess.run(["winget", "install", "--id", "JRSoftware.InnoSetup",
                        "-e", "--silent", "--accept-source-agreements",
                        "--accept-package-agreements"], check=False)
        iscc = r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if os.path.isfile(iscc):
        run([iscc, os.path.join(PACK, "installer.iss")])
        print("\nINSTALADOR PRONTO:", os.path.join(DIST, "YouTube4KDownloaderPro-Setup.exe"))
    else:
        print("\nInno Setup não encontrado: o app empacotado já funciona pela pasta")
        print(app_dir)
        print("Para o Setup.exe final, instale o Inno Setup 6 (jrsoftware.org) e rode de novo,")
        print("ou use o GitHub Actions, que já faz tudo sozinho.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
