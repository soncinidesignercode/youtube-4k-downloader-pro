# Como gerar o instalador (Setup.exe)

Objetivo: um único `YouTube4KDownloaderPro-Setup.exe` que instala em
qualquer Windows 10/11 64-bit **sem baixar mais nada** — Python, yt-dlp,
interface e FFmpeg vão todos dentro do programa.

## O que vai dentro do instalador

| Peça | Para quê |
|---|---|
| Python embutido | roda o app sem o usuário instalar Python |
| yt-dlp | motor de download |
| CustomTkinter + Pillow | interface e capa do vídeo |
| ffmpeg.exe + ffprobe.exe | juntar vídeo+áudio em 4K, cortar trechos, MP3 |
| Ícone + atalhos | área de trabalho e menu Iniciar |
| Desinstalador | remove tudo limpo pelo Painel de Controle |

Configurações, histórico e cookies ficam em
`%APPDATA%\YouTube4KDownloaderPro` (sobrevivem a atualização).

## As duas rotas para gerar (escolha uma)

O instalador precisa ser **gerado** numa máquina Windows — é assim que
todo programa Windows nasce. Depois de gerado, ele roda em qualquer PC.

### Rota A — GitHub Actions (recomendada, zero esforço no seu PC)

1. Criar um repositório no GitHub com esta pasta (pode ser privado).
2. Aba **Actions** → **Gerar instalador Windows** → **Run workflow**.
3. Baixar o artefato `YouTube4KDownloaderPro-Setup` no fim da execução.

O workflow já está pronto em `.github/workflows/build-windows.yml`:
ele instala Python + Inno Setup na nuvem, baixa o FFmpeg, empacota e
entrega o Setup.exe. Cada versão nova = um clique.

### Rota B — Gerar no seu próprio PC (uma vez)

```powershell
uv run packaging/build_windows.py
```

Ele instala as ferramentas de build, baixa o FFmpeg, empacota o app e,
se o Inno Setup 6 estiver instalado, gera
`dist\YouTube4KDownloaderPro-Setup.exe`.

## Avisos honestos

- **SmartScreen**: como o instalador não tem assinatura digital paga,
  o Windows pode mostrar "O Windows protegeu seu PC" na primeira vez.
  É só clicar em "Mais informações → Executar assim mesmo". Assinatura
  digital é um certificado pago à parte, opcional.
- **Atualizar o yt-dlp**: na versão instalada ele vai embutido, então
  atualizar = gerar/instalar a versão nova do Setup por cima (suas
  configurações são mantidas). O YouTube muda de tempos em tempos;
  gerar uma versão nova leva um clique na Rota A.
- Tamanho estimado do instalador: ~80–120 MB (FFmpeg é a maior parte).

## Atualizador automático

O app verifica sozinho se saiu versão nova (ao abrir, se o interruptor
estiver ligado em Ajustes > Atualizações) e também pelo botão
"Verificar atualizações". Achando versão maior, ele avisa, baixa o
Setup.exe e instala por cima em silêncio, reabrindo já atualizado.

Para publicar uma versão nova:

1. Suba o número da versão em `app.py` (`APP_VERSION`) e em
   `packaging/installer.iss` (`AppVersion`).
2. Gere o Setup.exe (Rota A ou B).
3. Publique numa **Release** do repositório com a tag da versão
   (ex.: `v3.3`) e o `YouTube4KDownloaderPro-Setup.exe` anexado.
   Na Rota A, criar a tag já gera e publica tudo sozinho.
4. No app, em Ajustes > Atualizações, o repositório fica no formato
   `usuario/repositorio` (uma vez só; fica salvo).

Quem já tem o programa instalado recebe o aviso na próxima vez que abrir.
