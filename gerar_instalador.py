"""
DOIS CLIQUES AQUI e o instalador é gerado.

Ele faz tudo sozinho: instala as ferramentas de build, baixa o FFmpeg
para ir dentro do programa, empacota o app e gera o Setup.exe final em
dist\\YouTube4KDownloaderPro-Setup.exe

Demora alguns minutos na primeira vez (baixa ~150 MB de ferramentas).
Nas próximas, é rápido.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "packaging"))

if __name__ == "__main__":
    print("=" * 64)
    print("  Gerando o instalador do YouTube 4K Downloader PRO")
    print("  Não feche esta janela até aparecer INSTALADOR PRONTO.")
    print("=" * 64)
    print()
    try:
        import build_windows
        code = build_windows.main()
    except Exception:
        traceback.print_exc()
        code = 1
        print()
        print("Deu erro. Copia o texto acima e manda pro Cráudio que ele resolve.")
    print()
    input("Aperte Enter para fechar...")
    raise SystemExit(code)
