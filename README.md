# YouTube 4K Downloader PRO

Baixe vídeos do YouTube em até **4K**, corte os trechos que quiser e pegue a
**transcrição completa** com tempos — tudo num programa só, em português.

## O que ele faz

- **Fila de links** — cole vários vídeos de uma vez
- **Prévia antes de baixar** — capa, título, duração, qualidades e tamanho estimado
- **Qualidades** — 4K, 1440p, 1080p, 720p, melhor disponível, MP3 e áudio original
- **Cortes** — baixe só os trechos (pode ser mais de um no mesmo vídeo)
- **Transcrição** — legenda manual ou automática em TXT com tempos, TXT limpo,
  SRT, VTT ou JSON, com busca dentro do texto
- **Extras** — legenda PT/EN, capa do vídeo, descrição, capítulos
- **Cancelar e retomar** — parou no meio, continua de onde parou
- **Histórico** e pular vídeos já baixados
- **Atualizador automático** — o programa avisa quando sai versão nova e
  instala por cima, mantendo suas configurações

## Como instalar (Windows)

1. Baixe o `YouTube4KDownloaderPro-Setup.exe` na página de **Releases**
2. Instale (não precisa de Python, FFmpeg nem mais nada — vai tudo dentro)
3. Abra pelo atalho e use

> Na primeira instalação o Windows pode mostrar um aviso do SmartScreen
> (programa sem assinatura paga): clique em **Mais informações →
> Executar assim mesmo**.

## Para desenvolvedores

- `app.py` — o programa (Python + yt-dlp + CustomTkinter)
- `gerar_instalador.py` — dois cliques e ele gera o instalador no seu PC
- `packaging/` — PyInstaller + Inno Setup (veja `packaging/BUILD.md`)
- `.github/workflows/build-windows.yml` — gera o instalador na nuvem e
  publica a Release quando uma tag `vX.Y` é criada
