# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "yt-dlp",
#     "customtkinter",
#     "pillow",
# ]
# ///
"""
YouTube 4K Downloader PRO
=========================
Versão melhorada do app original do Rodrigo (D:\\Antigravity\\youtube_downloader_4k).

O que tem de novo em relação ao original:
- Fila: vários links de uma vez (um por linha), baixa um atrás do outro e
  continua mesmo se um falhar, com resumo no final.
- Prévia antes de baixar: título, canal, duração, data, resolução máxima
  disponível e tamanho estimado.
- Botão Cancelar de verdade (o original não tinha como parar).
- Vários trechos no mesmo vídeo: "34:08-45:00; 1:02:00-1:10:30".
- Qualidades 4K / 1440p / 1080p / 720p / melhor / áudio MP3 / áudio original.
- Preferência de codec: qualidade máxima ou H.264+AAC (mais leve no CapCut).
- Extras úteis para cortes: legenda PT/EN em .srt, thumbnail, descrição,
  capítulos embutidos e metadados.
- Presets de pasta dos canais (CortexPlay / Setor Gearhead / Downloads).
- Retomada automática, novas tentativas, download em fragmentos paralelos
  (mais rápido), limite de velocidade opcional e pular já baixados.
- Histórico em arquivo, abrir o arquivo baixado, copiar o caminho.
- Erros traduzidos para português claro, com o que fazer.
- Aviso de espaço em disco antes de começar.
- Verificação do FFmpeg e da versão do motor (yt-dlp) no rodapé.

Use apenas para vídeos seus, com permissão do dono ou de uso livre.
"""

import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
import yt_dlp
from yt_dlp.utils import download_range_func

try:
    from yt_dlp.utils import DownloadCancelled
except Exception:  # versões antigas do yt-dlp
    class DownloadCancelled(Exception):
        pass

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

FROZEN = getattr(sys, "frozen", False)  # True quando roda como .exe instalado
if FROZEN:
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    # Instalado em "Arquivos de Programas" a pasta do app não é gravável:
    # configurações, histórico e cookies ficam no AppData do usuário.
    DATA_DIR = os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~"),
        "YouTube4KDownloaderPro")
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = APP_DIR
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
LOG_PATH = os.path.join(DATA_DIR, "historico.log")
ARCHIVE_PATH = os.path.join(DATA_DIR, "ja_baixados.txt")
APP_NAME = "YouTube 4K Downloader PRO"
APP_VERSION = "3.2"

QUALITIES = [
    "4K (até 2160p)",
    "1440p (2K)",
    "1080p (Full HD)",
    "720p (HD)",
    "Melhor disponível",
    "Áudio MP3 320 kbps",
    "Áudio original (sem converter)",
]
CODEC_PREFS = [
    "Qualidade máxima (VP9/AV1)",
    "Preferir H.264 + AAC (leve no CapCut)",
]
AUTH_METHODS = [
    "Padrão (direto, sem cookies)",
    "Firefox (login do navegador)",
    "Arquivo cookies.txt",
]
NAME_TEMPLATES = [
    "Título",
    "Canal - Título",
    "Data - Título [id]",
]

DEFAULT_CONFIG = {
    "download_folder": os.path.join(os.path.expanduser("~"), "Downloads"),
    "selected_quality": QUALITIES[0],
    "codec_pref": CODEC_PREFS[0],
    "auth_method": AUTH_METHODS[0],
    "cookie_file_path": "",
    "name_template": NAME_TEMPLATES[0],
    "subtitles": False,
    "thumbnail": False,
    "description": False,
    "chapters": True,
    "playlist_all": False,
    "skip_downloaded": False,
    "speed_limit_mbps": "",
    "beep": True,
    "transcript_with_video": False,
    "transcript_lang": "Português",
    "transcript_format": "TXT com tempos",
    "update_repo": "soncinidesignercode/youtube-4k-downloader-pro",
    "auto_check_updates": True,
}

# Presets de pasta (só aparecem úteis se existirem; senão o app cria ao usar)
FOLDER_PRESETS = [
    ("Downloads", os.path.join(os.path.expanduser("~"), "Downloads")),
    ("CortexPlay", r"D:\Canal Cortex Play\Download"),
    ("Setor Gearhead", r"D:\Canal Setor GearHead\Downloads"),
    ("Documentos\\Vídeos", os.path.join(os.path.expanduser("~"), "Documents", "Videos")),
]


# ----------------------------------------------------------------------------
# Utilidades (testáveis sem interface)
# ----------------------------------------------------------------------------

def load_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = {**DEFAULT_CONFIG, **data}
            # Migra valores do app antigo para os novos rótulos
            if cfg["selected_quality"] not in QUALITIES:
                old = str(cfg["selected_quality"])
                if "1080" in old:
                    cfg["selected_quality"] = "1080p (Full HD)"
                elif "Áudio" in old or "Audio" in old:
                    cfg["selected_quality"] = "Áudio MP3 320 kbps"
                elif "Melhor" in old:
                    cfg["selected_quality"] = "Melhor disponível"
                else:
                    cfg["selected_quality"] = QUALITIES[0]
            if cfg["auth_method"] not in AUTH_METHODS:
                old = str(cfg["auth_method"])
                if "Firefox" in old:
                    cfg["auth_method"] = AUTH_METHODS[1]
                elif "Arquivo" in old:
                    cfg["auth_method"] = AUTH_METHODS[2]
                else:
                    cfg["auth_method"] = AUTH_METHODS[0]
            if cfg["codec_pref"] not in CODEC_PREFS:
                cfg["codec_pref"] = CODEC_PREFS[0]
            if cfg["name_template"] not in NAME_TEMPLATES:
                cfg["name_template"] = NAME_TEMPLATES[0]
            return cfg
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)


def parse_urls(text):
    """Extrai links de um texto qualquer, sem repetir, na ordem colada."""
    urls = []
    seen = set()
    for raw in _URL_RE.findall(text or ""):
        url = raw.rstrip(").,;!?\"'")
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def parse_timestamp(s):
    """'01:30', '1:05:20', '90' ou 'fim' -> segundos (float) ou None."""
    if s is None:
        return None
    s = str(s).strip().lower()
    if not s:
        return None
    if s in ("fim", "final", "end"):
        return math.inf
    parts = s.split(":")
    try:
        nums = [float(p.replace(",", ".")) for p in parts]
    except ValueError:
        return None
    if any(n < 0 for n in nums):
        return None
    if len(nums) == 1:
        return nums[0]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return None


def parse_ranges(text):
    """
    '34:08-45:00; 1:02:00-1:10:30' -> [(2048.0, 2700.0), (3720.0, 4230.0)]
    Aceita separador ';' ou quebra de linha, e fim vazio/'fim'.
    Levanta ValueError com mensagem clara se algo estiver errado.
    """
    ranges = []
    chunks = re.split(r"[;\n]+", text or "")
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.split(r"\s*(?:-|–|—|até|ate)\s*", chunk, maxsplit=1)
        if len(m) != 2:
            raise ValueError(
                f"Trecho '{chunk}' sem intervalo. Use início-fim, ex.: 34:08-45:00"
            )
        start = parse_timestamp(m[0]) if m[0].strip() else 0.0
        end = parse_timestamp(m[1]) if m[1].strip() else math.inf
        if start is None or end is None:
            raise ValueError(f"Tempo inválido em '{chunk}'. Use mm:ss ou hh:mm:ss.")
        if start >= end:
            raise ValueError(f"Em '{chunk}', o início precisa ser menor que o fim.")
        ranges.append((start, end))
    if not ranges:
        raise ValueError("Informe pelo menos um trecho, ex.: 34:08-45:00")
    return ranges


def format_seconds(seconds):
    if seconds is None:
        return "?"
    if seconds == math.inf:
        return "fim"
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h:02d}h{m:02d}m{sec:02d}s"
    return f"{m:02d}m{sec:02d}s"


def format_duration(seconds):
    if not seconds:
        return "?"
    return format_seconds(seconds).replace("h", ":").replace("m", ":").rstrip("s")


def format_bytes(n):
    if not n:
        return "?"
    units = ["B", "KB", "MB", "GB", "TB"]
    v = float(n)
    for u in units:
        if v < 1024 or u == units[-1]:
            return f"{v:.1f} {u}" if u != "B" else f"{int(v)} B"
        v /= 1024
    return f"{v:.1f} TB"


def ranges_label(ranges):
    return " + ".join(
        f"[{format_seconds(a)} a {format_seconds(b)}]" for a, b in ranges
    )


def build_format(quality, codec_pref):
    """Retorna (seletor de formato, opções extras) para a qualidade pedida."""
    prefer_h264 = codec_pref.startswith("Preferir H.264")
    heights = {
        "4K (até 2160p)": 2160,
        "1440p (2K)": 1440,
        "1080p (Full HD)": 1080,
        "720p (HD)": 720,
    }
    if quality == "Áudio MP3 320 kbps":
        return "bestaudio/best", {
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }],
        }
    if quality == "Áudio original (sem converter)":
        return "bestaudio/best", {}
    h = heights.get(quality)
    cap = f"[height<={h}]" if h else ""
    if prefer_h264:
        # H.264 + AAC primeiro (leve no CapCut); se não existir nessa
        # altura (YouTube costuma ter H.264 só até 1080p), cai para o
        # melhor formato disponível em vez de falhar.
        fmt = (
            f"bv*{cap}[vcodec^=avc1]+ba[acodec^=mp4a]"
            f"/bv*{cap}+ba/b{cap}/best"
        )
    else:
        fmt = f"bv*{cap}+ba/b{cap}/best"
    return fmt, {"merge_output_format": "mp4"}


def name_template_for(choice, ranges=None):
    base = {
        "Título": "%(title)s",
        "Canal - Título": "%(uploader)s - %(title)s",
        "Data - Título [id]": "%(upload_date>%Y-%m-%d)s - %(title)s [%(id)s]",
    }.get(choice, "%(title)s")
    if ranges:
        base += " " + ranges_label(ranges)
    return base + ".%(ext)s"


def friendly_error(err_text):
    """Traduz os erros mais comuns para português claro + o que fazer."""
    e = (err_text or "").lower()
    if "cancel" in e:
        return "Download cancelado por você."
    if "not a bot" in e or "sign in to confirm" in e and "age" not in e:
        return ("O YouTube pediu confirmação de login (anti-robô). "
                "Troque a autenticação para 'Firefox' logado ou selecione um "
                "cookies.txt novo e tente de novo.")
    if "confirm your age" in e or "age-restricted" in e or "inappropriate" in e:
        return ("Vídeo com restrição de idade. Use a autenticação 'Firefox' "
                "logado na sua conta ou um cookies.txt válido.")
    if "private video" in e:
        return "Vídeo privado: só baixa com a conta que tem acesso a ele."
    if "video unavailable" in e or "removed" in e or "no longer available" in e:
        return "Vídeo indisponível (removido, bloqueado na região ou link errado)."
    if "is live" in e or "live event will begin" in e or "premieres in" in e:
        return "É uma live/estreia que ainda não terminou. Tente depois que acabar."
    if "http error 403" in e:
        return ("O YouTube recusou o acesso (403). Use o botão 'Atualizar motor' "
                "no rodapé do app ou tente com autenticação Firefox.")
    if "http error 429" in e or "too many requests" in e:
        return "Muitos pedidos em pouco tempo (429). Espere alguns minutos e tente de novo."
    if "ffmpeg" in e:
        return ("Problema com o FFmpeg (necessário para juntar vídeo+áudio em 4K). "
                "Confira se ele está instalado e no PATH do Windows.")
    if "no space" in e or "disk full" in e:
        return "Acabou o espaço em disco na pasta de destino."
    if "unable to download" in e or "timed out" in e or "connection" in e:
        return "Falha de conexão. Confira a internet e tente de novo — ele retoma de onde parou."
    if "unsupported url" in e:
        return "Esse link não é de um vídeo reconhecido. Confira o link colado."
    return err_text.strip()[:600]


def ffmpeg_path():
    """FFmpeg embutido no instalador primeiro; depois o do sistema."""
    candidates = [
        os.path.join(APP_DIR, "ffmpeg.exe"),
        os.path.join(APP_DIR, "vendor", "ffmpeg.exe"),
        os.path.join(getattr(sys, "_MEIPASS", ""), "ffmpeg.exe"),
        os.path.join(APP_DIR, "ffmpeg"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return shutil.which("ffmpeg")


def log_history(line):
    try:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {line}\n")
    except Exception:
        pass



# ----------------------------------------------------------------------------
# Transcrição (legenda manual ou automática -> texto limpo com tempos)
# ----------------------------------------------------------------------------

TRANSCRIPT_LANGS = ["Português", "English", "Automático"]
TRANSCRIPT_FORMATS = ["TXT com tempos", "TXT limpo", "SRT", "VTT", "JSON"]

_LANG_KEYS = {
    "Português": ["pt-orig", "pt-BR", "pt", "pt-PT"],
    "English": ["en-orig", "en", "en-US", "en-GB"],
    "Automático": ["pt-orig", "pt-BR", "pt", "en-orig", "en"],
}


def _clean_cue_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = text.replace("\n", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def parse_json3_cues(data):
    cues = []
    for ev in (data or {}).get("events") or []:
        segs = ev.get("segs") or []
        text = _clean_cue_text("".join(s.get("utf8", "") for s in segs))
        if not text:
            continue
        start = (ev.get("tStartMs") or 0) / 1000.0
        dur = (ev.get("dDurationMs") or 0) / 1000.0
        cues.append({"start": start, "end": start + max(dur, 0.5), "text": text})
    return cues


def _parse_vtt_time(s):
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    return None


def parse_vtt_cues(text):
    cues = []
    blocks = re.split(r"\n\s*\n", (text or "").replace("\r\n", "\n"))
    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        timing = None
        body = []
        for ln in lines:
            if "-->" in ln:
                timing = ln
            elif timing is not None:
                body.append(ln)
        if not timing or not body:
            continue
        a, _, b = timing.partition("-->")
        start = _parse_vtt_time(a)
        end = _parse_vtt_time(b.split()[0]) if b.split() else None
        txt = _clean_cue_text(" ".join(body))
        if start is None or not txt:
            continue
        cues.append({"start": start, "end": end or start + 2.0, "text": txt})
    return cues


def clean_cues(cues):
    """Remove repetições típicas da legenda automática (texto rolante)."""
    out = []
    for cue in sorted(cues, key=lambda c: c["start"]):
        text = cue["text"].strip()
        if not text:
            continue
        if out:
            prev = out[-1]
            if text == prev["text"]:
                prev["end"] = max(prev["end"], cue["end"])
                continue
            if text.startswith(prev["text"]) and len(text) > len(prev["text"]):
                prev["text"] = text
                prev["end"] = max(prev["end"], cue["end"])
                continue
            if prev["text"].endswith(text):
                continue
        out.append(dict(cue))
    return out


def pick_caption_track(info, lang_pref="Português"):
    """
    Retorna (idioma, fonte, formatos) preferindo legenda MANUAL no idioma
    pedido; depois automática. fonte = 'manual' ou 'automática'.
    """
    wanted = _LANG_KEYS.get(lang_pref, _LANG_KEYS["Automático"])
    for source, pool in (("manual", (info or {}).get("subtitles") or {}),
                         ("automática", (info or {}).get("automatic_captions") or {})):
        for key in wanted:
            if pool.get(key):
                return key, source, pool[key]
        # qualquer variante do idioma (pt-*, en-*)
        prefixes = tuple(k.split("-")[0] + "-" for k in wanted)
        for key in sorted(pool):
            if key.startswith(prefixes) and pool[key]:
                return key, source, pool[key]
    if lang_pref == "Automático":
        for source, pool in (("manual", (info or {}).get("subtitles") or {}),
                             ("automática", (info or {}).get("automatic_captions") or {})):
            for key in sorted(pool):
                if pool[key]:
                    return key, source, pool[key]
    return None, None, None


def fetch_transcript(info, lang_pref="Português"):
    """Baixa e limpa a transcrição. Levanta ValueError se não houver legenda."""
    lang, source, formats = pick_caption_track(info, lang_pref)
    if not formats:
        raise ValueError(
            "Esse vídeo não tem legenda/transcrição disponível nesse idioma. "
            "Tente 'Automático' ou outro idioma.")
    chosen = None
    for ext in ("json3", "vtt", "srv3", "ttml"):
        for f in formats:
            if f.get("ext") == ext and f.get("url"):
                chosen = f
                break
        if chosen:
            break
    if chosen is None:
        chosen = next((f for f in formats if f.get("url")), None)
    if not chosen:
        raise ValueError("A legenda existe, mas sem endereço para baixar.")
    req = urllib.request.Request(
        chosen["url"], headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    if chosen.get("ext") == "json3":
        cues = parse_json3_cues(json.loads(raw))
    else:
        cues = parse_vtt_cues(raw)
    cues = clean_cues(cues)
    if not cues:
        raise ValueError("A transcrição veio vazia.")
    return {"lang": lang, "source": source, "cues": cues,
            "title": (info or {}).get("title", "video"),
            "channel": (info or {}).get("uploader") or (info or {}).get("channel") or "",
            "url": (info or {}).get("webpage_url") or ""}


def _stamp(seconds, srt=False):
    ms = int(round((seconds - int(seconds)) * 1000))
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if srt:
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    if h:
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"


def cues_to_text(cues, with_timestamps=True):
    """Agrupa falas em parágrafos legíveis (frase completa ou ~45s)."""
    paragraphs = []
    current, current_start, last_end = [], None, None
    for cue in cues:
        if current_start is None:
            current_start = cue["start"]
        gap = cue["start"] - last_end if last_end is not None else 0
        current.append(cue["text"])
        last_end = cue["end"]
        joined = " ".join(current)
        long_enough = cue["end"] - current_start >= 45
        sentence_end = joined.rstrip().endswith((".", "!", "?", "…"))
        if (long_enough and sentence_end) or gap > 4 or cue["end"] - current_start >= 90:
            paragraphs.append((current_start, joined))
            current, current_start = [], None
    if current:
        paragraphs.append((current_start, " ".join(current)))
    lines = []
    for start, text in paragraphs:
        text = re.sub(r"\s+", " ", text).strip()
        lines.append(f"[{_stamp(start)}] {text}" if with_timestamps else text)
    return "\n\n".join(lines) + "\n"


def cues_to_srt(cues):
    out = []
    for i, cue in enumerate(cues, 1):
        out.append(f"{i}\n{_stamp(cue['start'], srt=True)} --> "
                   f"{_stamp(cue['end'], srt=True)}\n{cue['text']}\n")
    return "\n".join(out)


def cues_to_vtt(cues):
    out = ["WEBVTT\n"]
    for cue in cues:
        out.append(f"{_stamp(cue['start'], srt=True).replace(',', '.')} --> "
                   f"{_stamp(cue['end'], srt=True).replace(',', '.')}\n{cue['text']}\n")
    return "\n".join(out)


def render_transcript(result, fmt):
    cues = result["cues"]
    if fmt == "TXT limpo":
        return cues_to_text(cues, with_timestamps=False), "txt"
    if fmt == "SRT":
        return cues_to_srt(cues), "srt"
    if fmt == "VTT":
        return cues_to_vtt(cues), "vtt"
    if fmt == "JSON":
        payload = {"title": result["title"], "channel": result["channel"],
                   "url": result["url"], "language": result["lang"],
                   "source": result["source"],
                   "cues": [{"start": round(c["start"], 3),
                             "end": round(c["end"], 3),
                             "text": c["text"]} for c in cues]}
        return json.dumps(payload, ensure_ascii=False, indent=2), "json"
    header = (f"{result['title']}\n"
              f"Canal: {result['channel']}  •  Idioma: {result['lang']}  •  "
              f"Fonte: legenda {result['source']}\n{result['url']}\n\n")
    return header + cues_to_text(cues, with_timestamps=True), "txt"


def safe_filename(title, limit=120):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title or "video")
    name = re.sub(r"\s+", " ", name).strip(" .")
    return (name[:limit].rstrip() or "video")



# ----------------------------------------------------------------------------
# Atualizador automático (GitHub Releases)
# ----------------------------------------------------------------------------
# Como funciona:
# 1. O app pergunta ao GitHub qual é a versão mais nova publicada.
# 2. Se for maior que a instalada, avisa e oferece atualizar.
# 3. Baixa o Setup.exe da versão nova e instala por cima, em silêncio,
#    mantendo configurações e histórico. Depois reabre o app atualizado.
# Para publicar uma versão nova: gerar o Setup.exe e subir numa Release
# do repositório com a tag da versão (ex.: v3.2). Só isso.

def parse_version(v):
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(n) for n in nums[:3]) or (0,)


def is_newer(remote, local):
    r, l = parse_version(remote), parse_version(local)
    r += (0,) * (3 - len(r))
    l += (0,) * (3 - len(l))
    return r > l


def parse_release(data):
    """Extrai versão, notas e o Setup.exe de uma Release do GitHub."""
    if not data:
        return None
    version = (data.get("tag_name") or data.get("name") or "").strip().lstrip("vV")
    setup_url, setup_name = None, None
    for asset in data.get("assets") or []:
        name = asset.get("name") or ""
        if name.lower().endswith(".exe") and "setup" in name.lower():
            setup_url = asset.get("browser_download_url")
            setup_name = name
            break
    if not version:
        return None
    return {"version": version, "notes": (data.get("body") or "").strip(),
            "setup_url": setup_url, "setup_name": setup_name,
            "page_url": data.get("html_url") or ""}


def fetch_latest_release(repo):
    """repo = 'usuario/repositorio'. Levanta ValueError com mensagem clara."""
    repo = (repo or "").strip().strip("/")
    if "/" not in repo:
        raise ValueError("Informe o repositório no formato usuario/repositorio "
                         "na aba Ajustes > Atualizações.")
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers={
        "User-Agent": "YouTube4KDownloaderPro",
        "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError("Repositório ou Release não encontrado. "
                             "Confira o nome em Ajustes > Atualizações.")
        raise ValueError(f"O GitHub respondeu erro {e.code}. Tente de novo depois.")
    except Exception as e:
        raise ValueError(f"Sem conexão com o GitHub agora ({e}).")
    release = parse_release(data)
    if not release:
        raise ValueError("Nenhuma versão publicada encontrada no repositório.")
    return release


# ----------------------------------------------------------------------------
# Interface
# ----------------------------------------------------------------------------

class DownloaderApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("940x900")
        self.minsize(820, 720)
        self.configure(fg_color="#0B0E14")

        self.cfg = load_config()
        self.cancel_event = threading.Event()
        self.is_working = False
        self.last_file = None
        self._queue_total = 0
        self._queue_done = 0

        # Variáveis ligadas à configuração salva
        self.download_folder = tk.StringVar(value=self.cfg["download_folder"])
        self.selected_quality = tk.StringVar(value=self.cfg["selected_quality"])
        self.codec_pref = tk.StringVar(value=self.cfg["codec_pref"])
        self.auth_method = tk.StringVar(value=self.cfg["auth_method"])
        self.cookie_file_path = tk.StringVar(value=self.cfg["cookie_file_path"])
        self.name_template = tk.StringVar(value=self.cfg["name_template"])
        self.speed_limit = tk.StringVar(value=str(self.cfg["speed_limit_mbps"]))

        self.opt_subtitles = tk.BooleanVar(value=bool(self.cfg["subtitles"]))
        self.opt_thumbnail = tk.BooleanVar(value=bool(self.cfg["thumbnail"]))
        self.opt_description = tk.BooleanVar(value=bool(self.cfg["description"]))
        self.opt_chapters = tk.BooleanVar(value=bool(self.cfg["chapters"]))
        self.opt_playlist = tk.BooleanVar(value=bool(self.cfg["playlist_all"]))
        self.opt_skip = tk.BooleanVar(value=bool(self.cfg["skip_downloaded"]))
        self.opt_beep = tk.BooleanVar(value=bool(self.cfg["beep"]))
        self.opt_transcript = tk.BooleanVar(value=bool(self.cfg.get("transcript_with_video", False)))
        self.tr_lang = tk.StringVar(value=self.cfg.get("transcript_lang", "Português"))
        self.tr_format = tk.StringVar(value=self.cfg.get("transcript_format", "TXT com tempos"))
        self.update_repo = tk.StringVar(value=self.cfg.get("update_repo", ""))
        self.opt_auto_update = tk.BooleanVar(
            value=bool(self.cfg.get("auto_check_updates", True)))
        self._transcript = None  # último resultado da aba Transcrição
        self._thumb_image = None
        self.enable_cut = tk.BooleanVar(value=False)

        self._build_ui()
        self._refresh_footer()
        if self.opt_auto_update.get() and self.update_repo.get().strip():
            self.after(2500, lambda: self._check_updates(silent=True))
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # -- configuração -------------------------------------------------------
    def _persist(self, *_):
        self.cfg.update({
            "download_folder": self.download_folder.get(),
            "selected_quality": self.selected_quality.get(),
            "codec_pref": self.codec_pref.get(),
            "auth_method": self.auth_method.get(),
            "cookie_file_path": self.cookie_file_path.get(),
            "name_template": self.name_template.get(),
            "speed_limit_mbps": self.speed_limit.get().strip(),
            "subtitles": self.opt_subtitles.get(),
            "thumbnail": self.opt_thumbnail.get(),
            "description": self.opt_description.get(),
            "chapters": self.opt_chapters.get(),
            "playlist_all": self.opt_playlist.get(),
            "skip_downloaded": self.opt_skip.get(),
            "beep": self.opt_beep.get(),
            "transcript_with_video": self.opt_transcript.get(),
            "transcript_lang": self.tr_lang.get(),
            "transcript_format": self.tr_format.get(),
            "update_repo": self.update_repo.get().strip(),
            "auto_check_updates": self.opt_auto_update.get(),
        })
        save_config(self.cfg)

    def _on_close(self):
        if self.is_working:
            if not messagebox.askyesno(
                "Download em andamento",
                "Tem download rodando. Fechar mesmo assim? "
                "O arquivo parcial fica na pasta e retoma na próxima vez.",
            ):
                return
            self.cancel_event.set()
        self._persist()
        self.destroy()

    # -- construção da tela (v3: abas, cards e botões arredondados) --------
    # Paleta PRO
    BG = "#0B0E14"
    CARD = "#151B28"
    CARD2 = "#1C2434"
    ACCENT = "#FF2E4D"
    ACCENT_HOVER = "#D61F3D"
    VIOLET = "#7C3AED"
    BLUE = "#2563EB"
    GREEN = "#16A34A"
    MUTED = "#94A3B8"
    TEXT = "#F1F5F9"

    QUALITY_SHORT = ["4K", "1440p", "1080p", "720p", "Melhor", "MP3", "Áudio"]
    CODEC_SHORT = ["Qualidade máxima", "H.264 p/ CapCut"]

    def _btn(self, parent, text, command, color=None, hover=None, width=None,
             height=40, font_size=13, outline=False):
        kwargs = dict(text=text, command=command, height=height,
                      corner_radius=18,
                      font=ctk.CTkFont(size=font_size, weight="bold"))
        if width:
            kwargs["width"] = width
        if outline:
            kwargs.update(fg_color="transparent", border_width=1,
                          border_color="#334155", text_color=self.TEXT,
                          hover_color=self.CARD2)
        else:
            kwargs.update(fg_color=color or self.BLUE,
                          hover_color=hover or "#1D4ED8", text_color="white")
        return ctk.CTkButton(parent, **kwargs)

    def _card(self, parent, title=None, subtitle=None):
        card = ctk.CTkFrame(parent, corner_radius=20, fg_color=self.CARD,
                            border_width=1, border_color="#232C3F")
        card.pack(fill="x", padx=6, pady=(0, 14))
        if title:
            ctk.CTkLabel(card, text=title, text_color=self.TEXT,
                         font=ctk.CTkFont(size=15, weight="bold")).pack(
                             anchor="w", padx=18, pady=(14, 0))
        if subtitle:
            ctk.CTkLabel(card, text=subtitle, text_color=self.MUTED,
                         font=ctk.CTkFont(size=12)).pack(
                             anchor="w", padx=18, pady=(2, 0))
        return card

    def _switch(self, parent, text, var):
        sw = ctk.CTkSwitch(parent, text=text, variable=var, command=self._persist,
                           progress_color=self.ACCENT, button_color="#E2E8F0",
                           button_hover_color="white", text_color=self.TEXT,
                           font=ctk.CTkFont(size=13))
        sw.pack(anchor="w", padx=18, pady=5)
        return sw

    def _build_ui(self):
        # ---------- Cabeçalho ----------
        header = ctk.CTkFrame(self, corner_radius=22, fg_color=self.CARD,
                              border_width=1, border_color="#232C3F")
        header.pack(fill="x", padx=16, pady=(16, 12))
        logo = ctk.CTkFrame(header, corner_radius=16, fg_color=self.ACCENT,
                            width=58, height=58)
        logo.pack(side="left", padx=(18, 14), pady=16)
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="▶", text_color="white",
                     font=ctk.CTkFont(size=26, weight="bold")).place(
                         relx=0.5, rely=0.5, anchor="center")
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", fill="x", expand=True, pady=14)
        trow = ctk.CTkFrame(titles, fg_color="transparent")
        trow.pack(anchor="w")
        ctk.CTkLabel(trow, text="YouTube 4K Downloader", text_color=self.TEXT,
                     font=ctk.CTkFont(size=26, weight="bold")).pack(side="left")
        badge = ctk.CTkFrame(trow, corner_radius=10, fg_color=self.VIOLET)
        badge.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(badge, text=" PRO ", text_color="white",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(padx=6, pady=2)
        ctk.CTkLabel(
            titles,
            text="Baixe em 4K, corte trechos, pegue a transcrição e organize seus canais.",
            text_color=self.MUTED, font=ctk.CTkFont(size=13)).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(header, text=f"v{APP_VERSION}", text_color=self.MUTED,
                     font=ctk.CTkFont(size=12)).pack(side="right", padx=18)

        # ---------- Abas ----------
        tabs = ctk.CTkTabview(
            self, corner_radius=20, fg_color=self.BG,
            segmented_button_fg_color=self.CARD2,
            segmented_button_selected_color=self.ACCENT,
            segmented_button_selected_hover_color=self.ACCENT_HOVER,
            segmented_button_unselected_color=self.CARD2,
            segmented_button_unselected_hover_color="#27324A",
            text_color=self.TEXT)
        tabs.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        tab_dl = tabs.add("  ⬇  Baixar  ")
        tab_tr = tabs.add("  📝  Transcrição  ")
        tab_cfg = tabs.add("  ⚙  Ajustes  ")
        tab_hist = tabs.add("  🕘  Histórico  ")
        self.tabs = tabs

        self._build_download_tab(tab_dl)
        self._build_transcript_tab(tab_tr)
        self._build_settings_tab(tab_cfg)
        self._build_history_tab(tab_hist)

    def _scroll(self, parent):
        frame = ctk.CTkScrollableFrame(parent, corner_radius=0, fg_color=self.BG)
        frame.pack(fill="both", expand=True)
        return frame

    # ---------- Aba Baixar ----------
    def _build_download_tab(self, tab):
        # Barra de ação FIXA no rodapé da aba: baixar/cancelar/progresso
        # sempre visíveis, sem precisar rolar até o fim da página.
        self._dl_footer = ctk.CTkFrame(tab, corner_radius=20, fg_color=self.CARD,
                                       border_width=1, border_color="#2A3550")
        self._dl_footer.pack(side="bottom", fill="x", padx=6, pady=(8, 6))
        root = self._scroll(tab)

        card = self._card(root, "🔗  Links do vídeo",
                          "Cole um ou vários links, um por linha. A fila baixa um atrás do outro.")
        self.url_box = ctk.CTkTextbox(card, height=76, corner_radius=16,
                                      fg_color=self.CARD2, text_color=self.TEXT,
                                      font=ctk.CTkFont(size=13))
        self.url_box.pack(fill="x", padx=18, pady=(12, 10))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))
        self._btn(row, "📋  Colar", self._paste, width=120).pack(side="left", padx=(0, 10))
        self._btn(row, "Limpar", lambda: self.url_box.delete("1.0", "end"),
                  width=110, outline=True).pack(side="left", padx=(0, 10))
        self.preview_btn = self._btn(row, "👁  Ver prévia do vídeo",
                                     self._start_preview, color=self.GREEN,
                                     hover="#15803D")
        self.preview_btn.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.quick_download_btn = self._btn(
            row, "⬇  Baixar", self._start_download, color=self.ACCENT,
            hover=self.ACCENT_HOVER, width=150)
        self.quick_download_btn.pack(side="right")

        # Prévia com capa
        pcard = self._card(root)
        prow = ctk.CTkFrame(pcard, fg_color="transparent")
        prow.pack(fill="x", padx=18, pady=16)
        self.thumb_label = ctk.CTkLabel(
            prow, text="capa do\nvídeo", width=240, height=135, corner_radius=16,
            fg_color=self.CARD2, text_color=self.MUTED,
            font=ctk.CTkFont(size=13))
        self.thumb_label.pack(side="left", padx=(0, 16))
        pinfo = ctk.CTkFrame(prow, fg_color="transparent")
        pinfo.pack(side="left", fill="both", expand=True)
        self.preview_title = ctk.CTkLabel(
            pinfo, text="Nenhum vídeo consultado ainda",
            text_color=self.TEXT, font=ctk.CTkFont(size=16, weight="bold"),
            wraplength=520, justify="left")
        self.preview_title.pack(anchor="w")
        self.preview_meta = ctk.CTkLabel(
            pinfo, text="Cole um link e clique em “Ver prévia” para ver capa, canal, "
                        "duração, resolução máxima e tamanho estimado.",
            text_color=self.MUTED, font=ctk.CTkFont(size=13),
            wraplength=520, justify="left")
        self.preview_meta.pack(anchor="w", pady=(6, 0))
        pactions = ctk.CTkFrame(pinfo, fg_color="transparent")
        pactions.pack(anchor="w", pady=(12, 0))
        self._btn(pactions, "🖼  Baixar capa", self._download_cover,
                  height=36, font_size=12, outline=True).pack(side="left", padx=(0, 8))
        self._btn(pactions, "📋  Copiar título", self._copy_preview_title,
                  height=36, font_size=12, outline=True).pack(side="left", padx=(0, 8))
        self._btn(pactions, "🔖  Capítulos", self._copy_chapters,
                  height=36, font_size=12, outline=True).pack(side="left", padx=(0, 8))
        self._btn(pactions, "📝  Transcrever", self._transcribe_preview,
                  height=36, font_size=12, color=self.ACCENT,
                  hover=self.ACCENT_HOVER).pack(side="left")

        # Qualidade + codec em pílulas
        qcard = self._card(root, "🎬  Qualidade e formato")
        ctk.CTkLabel(qcard, text="Qualidade", text_color=self.MUTED,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(
                         anchor="w", padx=18, pady=(12, 4))
        self.quality_seg = ctk.CTkSegmentedButton(
            qcard, values=self.QUALITY_SHORT, corner_radius=16, height=42,
            fg_color=self.CARD2, selected_color=self.ACCENT,
            selected_hover_color=self.ACCENT_HOVER,
            unselected_color=self.CARD2, unselected_hover_color="#27324A",
            text_color=self.TEXT, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_quality_seg)
        self.quality_seg.pack(fill="x", padx=18)
        self.quality_seg.set(self.QUALITY_SHORT[
            QUALITIES.index(self.selected_quality.get())])
        ctk.CTkLabel(qcard, text="Codec", text_color=self.MUTED,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(
                         anchor="w", padx=18, pady=(12, 4))
        self.codec_seg = ctk.CTkSegmentedButton(
            qcard, values=self.CODEC_SHORT, corner_radius=16, height=42,
            fg_color=self.CARD2, selected_color=self.VIOLET,
            selected_hover_color="#6D28D9",
            unselected_color=self.CARD2, unselected_hover_color="#27324A",
            text_color=self.TEXT, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_codec_seg)
        self.codec_seg.pack(fill="x", padx=18)
        self.codec_seg.set(self.CODEC_SHORT[
            CODEC_PREFS.index(self.codec_pref.get())])
        ctk.CTkLabel(
            qcard,
            text="Dica: no YouTube, H.264 costuma existir só até 1080p. Para 4K de "
                 "verdade, use “Qualidade máxima” (MP4 VP9/AV1).",
            text_color=self.MUTED, font=ctk.CTkFont(size=11)).pack(
                anchor="w", padx=18, pady=(8, 14))

        # Pasta
        fcard = self._card(root, "📁  Salvar em")
        frow = ctk.CTkFrame(fcard, fg_color="transparent")
        frow.pack(fill="x", padx=18, pady=(12, 8))
        ctk.CTkEntry(frow, textvariable=self.download_folder, height=42,
                     corner_radius=16, fg_color=self.CARD2, text_color=self.TEXT,
                     font=ctk.CTkFont(size=12)).pack(
                         side="left", fill="x", expand=True, padx=(0, 10))
        self._btn(frow, "Escolher", self._browse_folder, width=120,
                  height=42).pack(side="right")
        prow2 = ctk.CTkFrame(fcard, fg_color="transparent")
        prow2.pack(fill="x", padx=18, pady=(0, 16))
        for label, path in FOLDER_PRESETS:
            self._btn(prow2, label, lambda p=path: self._set_folder(p),
                      height=34, font_size=12, outline=True).pack(
                          side="left", padx=(0, 8))

        # Corte
        ccard = self._card(root, "✂️  Trecho do vídeo",
                           "Vários trechos separados por ;  —  ex.: 34:08-45:00; 1:02:00-1:10:30")
        cut_sw = ctk.CTkSwitch(
            ccard, text="Baixar só trecho(s) específico(s)", variable=self.enable_cut,
            command=self._toggle_cut, progress_color=self.ACCENT,
            button_color="#E2E8F0", button_hover_color="white",
            text_color=self.TEXT, font=ctk.CTkFont(size=13))
        cut_sw.pack(anchor="w", padx=18, pady=5)
        self.cut_entry = ctk.CTkEntry(
            ccard, height=42, corner_radius=16, state="disabled",
            fg_color=self.CARD2, text_color=self.TEXT,
            placeholder_text="Início-fim, ex.: 34:08-45:00  (fim vazio = até o final)",
            font=ctk.CTkFont(size=13))
        self.cut_entry.pack(fill="x", padx=18, pady=(4, 16))

        # Extras
        ecard = self._card(root, "✨  Extras para os cortes",
                           "Tudo que ajuda na hora de montar o pacote do canal.")
        self._switch(ecard, "📝  Transcrição completa (.txt com tempos)", self.opt_transcript)
        self._switch(ecard, "💬  Legenda PT/EN (.srt)", self.opt_subtitles)
        self._switch(ecard, "🖼  Thumbnail do vídeo (.jpg)", self.opt_thumbnail)
        self._switch(ecard, "📄  Descrição + dados do vídeo", self.opt_description)
        self._switch(ecard, "🔖  Capítulos e metadados no MP4", self.opt_chapters)
        ctk.CTkFrame(ecard, fg_color="transparent", height=8).pack()

        # Progresso + ações (no rodapé fixo, fora da rolagem)
        acard = self._dl_footer
        self.status_label = ctk.CTkLabel(
            acard, text="Pronto para baixar.", text_color=self.TEXT,
            font=ctk.CTkFont(size=14, weight="bold"))
        self.status_label.pack(anchor="w", padx=18, pady=(12, 4))
        self.progress_bar = ctk.CTkProgressBar(
            acard, height=16, corner_radius=10, fg_color=self.CARD2,
            progress_color=self.ACCENT)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=18)
        self.details_label = ctk.CTkLabel(
            acard, text="", text_color=self.MUTED, font=ctk.CTkFont(size=12))
        self.details_label.pack(anchor="w", padx=18, pady=(4, 8))
        arow = ctk.CTkFrame(acard, fg_color="transparent")
        arow.pack(fill="x", padx=18, pady=(0, 12))
        self.download_btn = self._btn(
            arow, "⬇   BAIXAR AGORA", self._start_download,
            color=self.ACCENT, hover=self.ACCENT_HOVER, height=52, font_size=17)
        self.download_btn.configure(corner_radius=22)
        self.download_btn.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.cancel_btn = self._btn(
            arow, "✕  Cancelar", self._cancel, width=150, height=52,
            font_size=14, outline=True)
        self.cancel_btn.configure(corner_radius=22, state="disabled")
        self.cancel_btn.pack(side="right")
        brow = ctk.CTkFrame(acard, fg_color="transparent")
        brow.pack(fill="x", padx=18, pady=(0, 12))
        for text, cmd in [("📂  Abrir pasta", self._open_folder),
                          ("▶  Abrir último arquivo", self._open_last),
                          ("📋  Copiar caminho", self._copy_last)]:
            self._btn(brow, text, cmd, height=38, font_size=12,
                      outline=True).pack(side="left", fill="x", expand=True,
                                         padx=(0, 8))

        # Registro
        rcard = self._card(root, "🧾  Registro")
        self.log_box = ctk.CTkTextbox(rcard, height=130, corner_radius=16,
                                      fg_color=self.CARD2, text_color=self.TEXT,
                                      font=ctk.CTkFont(size=12))
        self.log_box.pack(fill="x", padx=18, pady=(12, 16))
        self.log_box.configure(state="disabled")

    def _on_quality_seg(self, short):
        self.selected_quality.set(QUALITIES[self.QUALITY_SHORT.index(short)])
        self._persist()

    def _on_codec_seg(self, short):
        self.codec_pref.set(CODEC_PREFS[self.CODEC_SHORT.index(short)])
        self._persist()

    # ---------- Aba Transcrição ----------
    def _build_transcript_tab(self, tab):
        root = self._scroll(tab)
        card = self._card(
            root, "📝  Transcrição do vídeo",
            "Pega a legenda manual ou automática e entrega texto limpo, "
            "com tempos, pronto para achar o corte exato.")
        self.tr_url = ctk.CTkEntry(
            card, height=46, corner_radius=16, fg_color=self.CARD2,
            text_color=self.TEXT, font=ctk.CTkFont(size=13),
            placeholder_text="Cole o link do vídeo aqui...")
        self.tr_url.pack(fill="x", padx=18, pady=(14, 10))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 10))
        self._btn(row, "📋  Colar", self._tr_paste, width=120).pack(side="left", padx=(0, 10))
        self._btn(row, "Usar link da aba Baixar", self._tr_use_download_link,
                  outline=True).pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(card, text="Idioma", text_color=self.MUTED,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(
                         anchor="w", padx=18, pady=(4, 4))
        self.tr_lang_seg = ctk.CTkSegmentedButton(
            card, values=TRANSCRIPT_LANGS, corner_radius=16, height=42,
            fg_color=self.CARD2, selected_color=self.ACCENT,
            selected_hover_color=self.ACCENT_HOVER,
            unselected_color=self.CARD2, unselected_hover_color="#27324A",
            text_color=self.TEXT, font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda v: (self.tr_lang.set(v), self._persist()))
        self.tr_lang_seg.pack(fill="x", padx=18)
        self.tr_lang_seg.set(self.tr_lang.get()
                             if self.tr_lang.get() in TRANSCRIPT_LANGS else "Português")
        ctk.CTkLabel(card, text="Formato do arquivo", text_color=self.MUTED,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(
                         anchor="w", padx=18, pady=(12, 4))
        self.tr_format_seg = ctk.CTkSegmentedButton(
            card, values=TRANSCRIPT_FORMATS, corner_radius=16, height=42,
            fg_color=self.CARD2, selected_color=self.VIOLET,
            selected_hover_color="#6D28D9",
            unselected_color=self.CARD2, unselected_hover_color="#27324A",
            text_color=self.TEXT, font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda v: (self.tr_format.set(v), self._persist()))
        self.tr_format_seg.pack(fill="x", padx=18)
        self.tr_format_seg.set(self.tr_format.get()
                               if self.tr_format.get() in TRANSCRIPT_FORMATS
                               else "TXT com tempos")
        self.tr_btn = self._btn(card, "📝   BAIXAR TRANSCRIÇÃO",
                                self._start_transcript, color=self.ACCENT,
                                hover=self.ACCENT_HOVER, height=54, font_size=16)
        self.tr_btn.configure(corner_radius=22)
        self.tr_btn.pack(fill="x", padx=18, pady=(16, 8))
        self.tr_stats = ctk.CTkLabel(
            card, text="O arquivo é salvo na mesma pasta de destino da aba Baixar.",
            text_color=self.MUTED, font=ctk.CTkFont(size=12))
        self.tr_stats.pack(anchor="w", padx=18, pady=(0, 16))

        pcard = self._card(root, "👁  Prévia da transcrição")
        srow = ctk.CTkFrame(pcard, fg_color="transparent")
        srow.pack(fill="x", padx=18, pady=(12, 0))
        self.tr_search_entry = ctk.CTkEntry(
            srow, height=40, corner_radius=16, fg_color=self.CARD2,
            text_color=self.TEXT, font=ctk.CTkFont(size=13),
            placeholder_text="Buscar uma palavra ou trecho na transcrição...")
        self.tr_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.tr_search_entry.bind("<Return>", lambda _e: self._tr_search())
        self._btn(srow, "🔎  Buscar", self._tr_search, height=40).pack(side="right")
        self.tr_search_label = ctk.CTkLabel(
            pcard, text="", text_color=self.MUTED, font=ctk.CTkFont(size=12))
        self.tr_search_label.pack(anchor="w", padx=18, pady=(6, 0))
        self.tr_box = ctk.CTkTextbox(pcard, height=320, corner_radius=16,
                                     fg_color=self.CARD2, text_color=self.TEXT,
                                     font=ctk.CTkFont(size=13))
        self.tr_box.pack(fill="x", padx=18, pady=(12, 10))
        self.tr_box.insert("1.0", "A transcrição aparece aqui depois de baixar.")
        self.tr_box.configure(state="disabled")
        row2 = ctk.CTkFrame(pcard, fg_color="transparent")
        row2.pack(fill="x", padx=18, pady=(0, 16))
        self._btn(row2, "📋  Copiar texto", self._tr_copy, outline=True).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        self._btn(row2, "💾  Salvar como...", self._tr_save_as, outline=True).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        self._btn(row2, "📂  Abrir pasta", self._open_folder, outline=True).pack(
            side="left", fill="x", expand=True)

    # ---------- Aba Ajustes ----------
    def _build_settings_tab(self, tab):
        root = self._scroll(tab)

        ucard = self._card(
            root, "🚀  Atualizações do programa",
            "Quando sair uma versão nova, o app avisa, baixa e se atualiza "
            "sozinho com um clique — mantendo suas configurações.")
        ctk.CTkLabel(ucard, text=f"Versão instalada: v{APP_VERSION}",
                     text_color=self.TEXT,
                     font=ctk.CTkFont(size=13, weight="bold")).pack(
                         anchor="w", padx=18, pady=(12, 8))
        urow = ctk.CTkFrame(ucard, fg_color="transparent")
        urow.pack(fill="x", padx=18)
        ctk.CTkEntry(urow, textvariable=self.update_repo, height=44,
                     corner_radius=16, fg_color=self.CARD2, text_color=self.TEXT,
                     font=ctk.CTkFont(size=13),
                     placeholder_text="Repositório no GitHub: usuario/repositorio").pack(
                         side="left", fill="x", expand=True, padx=(0, 10))
        self.update_btn = self._btn(urow, "🔎  Verificar atualizações",
                                    lambda: self._check_updates(silent=False),
                                    color=self.ACCENT, hover=self.ACCENT_HOVER,
                                    height=44)
        self.update_btn.pack(side="right")
        self._switch(ucard, "Verificar automaticamente ao abrir o programa",
                     self.opt_auto_update)
        self.update_status = ctk.CTkLabel(
            ucard, text="As versões novas são publicadas nas Releases do "
                        "repositório acima.",
            text_color=self.MUTED, font=ctk.CTkFont(size=12),
            wraplength=760, justify="left")
        self.update_status.pack(anchor="w", padx=18, pady=(4, 16))


        acard = self._card(root, "🔐  Autenticação",
                           "Só precisa se o YouTube pedir login ou o vídeo for +18.")
        arow = ctk.CTkFrame(acard, fg_color="transparent")
        arow.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkOptionMenu(
            arow, values=AUTH_METHODS, variable=self.auth_method,
            command=self._on_auth_change, height=44, width=320, corner_radius=16,
            fg_color=self.CARD2, button_color=self.CARD2,
            button_hover_color="#27324A", text_color=self.TEXT,
            font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 10))
        self.cookie_btn = self._btn(arow, "Selecionar cookies.txt",
                                    self._browse_cookie, height=44, outline=True)
        if self.auth_method.get() == AUTH_METHODS[2]:
            self.cookie_btn.pack(side="left")
        self.auth_tip = ctk.CTkLabel(acard, text=self._auth_tip(),
                                     text_color=self.MUTED,
                                     font=ctk.CTkFont(size=12))
        self.auth_tip.pack(anchor="w", padx=18, pady=(0, 16))

        ncard = self._card(root, "🏷  Nome do arquivo e velocidade")
        nrow = ctk.CTkFrame(ncard, fg_color="transparent")
        nrow.pack(fill="x", padx=18, pady=(14, 16))
        ctk.CTkOptionMenu(
            nrow, values=NAME_TEMPLATES, variable=self.name_template,
            command=self._persist, height=44, width=240, corner_radius=16,
            fg_color=self.CARD2, button_color=self.CARD2,
            button_hover_color="#27324A", text_color=self.TEXT,
            font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 14))
        ctk.CTkLabel(nrow, text="Limite MB/s (vazio = sem limite):",
                     text_color=self.MUTED, font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 8))
        ctk.CTkEntry(nrow, textvariable=self.speed_limit, width=80, height=44,
                     corner_radius=16, fg_color=self.CARD2,
                     text_color=self.TEXT).pack(side="left")

        ocard = self._card(root, "🎛  Comportamento")
        self._switch(ocard, "Se o link for playlist, baixar todos os vídeos", self.opt_playlist)
        self._switch(ocard, "Pular vídeos já baixados antes (histórico)", self.opt_skip)
        self._switch(ocard, "Apitar quando terminar", self.opt_beep)
        ctk.CTkFrame(ocard, fg_color="transparent", height=8).pack()

        mcard = self._card(root, "🛠  Motor de download",
                           "Se o YouTube mudar algo e parar de baixar, atualize o motor. "
                           "É o conserto de 90% dos problemas.")
        self.footer = ctk.CTkLabel(mcard, text="", text_color=self.MUTED,
                                   font=ctk.CTkFont(size=12))
        self.footer.pack(anchor="w", padx=18, pady=(12, 10))
        self._btn(mcard, "🔄  Atualizar motor (yt-dlp)", self._update_engine,
                  color=self.VIOLET, hover="#6D28D9", height=48,
                  font_size=14).pack(fill="x", padx=18, pady=(0, 16))

    # ---------- Aba Histórico ----------
    def _build_history_tab(self, tab):
        root = self._scroll(tab)
        card = self._card(root, "🕘  Histórico de downloads",
                          "Tudo que já foi baixado, cancelado ou falhou neste app.")
        self.history_box = ctk.CTkTextbox(card, height=520, corner_radius=16,
                                          fg_color=self.CARD2, text_color=self.TEXT,
                                          font=ctk.CTkFont(size=12))
        self.history_box.pack(fill="both", expand=True, padx=18, pady=(14, 10))
        self.history_box.configure(state="disabled")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))
        self._btn(row, "🔄  Atualizar lista", self._refresh_history,
                  outline=True).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._btn(row, "📂  Abrir pasta de destino", self._open_folder,
                  outline=True).pack(side="left", fill="x", expand=True)
        self._refresh_history()

    def _refresh_history(self):
        text = ""
        if os.path.exists(LOG_PATH):
            try:
                with open(LOG_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                text = "".join(lines[-300:])
            except Exception:
                text = ""
        self.history_box.configure(state="normal")
        self.history_box.delete("1.0", "end")
        self.history_box.insert(
            "1.0", text or "Nada por aqui ainda. Baixe um vídeo e ele aparece nesta lista.")
        self.history_box.see("end")
        self.history_box.configure(state="disabled")


    # -- pequenas ações -----------------------------------------------------
    def _paste(self):
        try:
            content = self.clipboard_get().strip()
        except Exception:
            return
        if not content:
            return
        current = self.url_box.get("1.0", "end").strip()
        self.url_box.delete("1.0", "end")
        self.url_box.insert("1.0", (current + "\n" + content).strip() if current else content)

    def _set_folder(self, path):
        self.download_folder.set(path)
        self._persist()
        self._log(f"Pasta de destino: {path}")

    def _browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.download_folder.get() or None)
        if folder:
            self._set_folder(folder)

    def _toggle_cut(self):
        self.cut_entry.configure(state="normal" if self.enable_cut.get() else "disabled")

    def _auth_tip(self):
        choice = self.auth_method.get()
        if choice == AUTH_METHODS[2]:
            p = self.cookie_file_path.get()
            if p and os.path.exists(p):
                return f"Cookies selecionados: {os.path.basename(p)}"
            return "Selecione um cookies.txt exportado com você logado no YouTube."
        if choice == AUTH_METHODS[1]:
            return "Usa o login do Firefox (feche o Firefox antes de baixar)."
        return "Modo padrão: direto, sem cookies. Funciona para a maioria dos vídeos."

    def _on_auth_change(self, _choice=None):
        if self.auth_method.get() == AUTH_METHODS[2]:
            self.cookie_btn.pack(side="left")
        else:
            self.cookie_btn.pack_forget()
        self.auth_tip.configure(text=self._auth_tip())
        self._persist()

    def _browse_cookie(self):
        f = filedialog.askopenfilename(
            title="Selecione o cookies.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if f:
            self.cookie_file_path.set(f)
            self.auth_tip.configure(text=self._auth_tip())
            self._persist()

    def _open_folder(self):
        folder = self.download_folder.get()
        if os.path.isdir(folder):
            os.startfile(folder)
        else:
            messagebox.showwarning("Aviso", "A pasta de destino ainda não existe.")

    def _open_last(self):
        if self.last_file and os.path.exists(self.last_file):
            os.startfile(self.last_file)
        else:
            messagebox.showinfo("Nada ainda", "Nenhum arquivo baixado nesta sessão.")

    def _copy_last(self):
        if self.last_file:
            self.clipboard_clear()
            self.clipboard_append(self.last_file)
            self._log(f"Caminho copiado: {self.last_file}")
        else:
            messagebox.showinfo("Nada ainda", "Nenhum arquivo baixado nesta sessão.")

    def _refresh_footer(self):
        ff = ffmpeg_path()
        ff_txt = "FFmpeg OK" if ff else "FFmpeg NÃO encontrado no PATH (4K precisa dele)"
        try:
            ver = yt_dlp.version.__version__
        except Exception:
            ver = "?"
        self.footer.configure(text=f"Motor yt-dlp {ver}  •  {ff_txt}")
        if not ff:
            self._log("ATENÇÃO: FFmpeg não encontrado. Sem ele, vídeo+áudio em 4K não junta.")

    def _update_engine(self):
        if FROZEN:
            messagebox.showinfo(
                "Versão instalada",
                "Nesta versão o motor (yt-dlp) já vai embutido no programa. "
                "Para atualizar, instale a versão mais nova do "
                "YouTube 4K Downloader PRO por cima — suas configurações "
                "e histórico são mantidos.")
            return
        if self.is_working:
            messagebox.showinfo("Aguarde", "Termine ou cancele o download antes de atualizar.")
            return
        if not messagebox.askyesno(
                "Atualizar motor",
                "Vou abrir uma janela que atualiza o yt-dlp para a versão mais nova. "
                "Feche este app enquanto atualiza e abra de novo depois. Continuar?"):
            return
        try:
            if os.name == "nt":
                subprocess.Popen(
                    ["cmd", "/c",
                     "title Atualizando motor... && timeout /t 2 >nul && "
                     "uv run --upgrade app.py --check && echo. && "
                     "echo Pronto. Pode fechar esta janela e abrir o app de novo. && pause"],
                    cwd=APP_DIR,
                    creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen(["uv", "run", "--upgrade", "app.py", "--check"],
                                 cwd=APP_DIR)
            self._log("Atualização do motor aberta em outra janela. Feche o app e abra de novo depois.")
        except Exception as e:
            messagebox.showerror("Erro", f"Não consegui abrir a atualização:\n{e}")

    def _log(self, text):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{stamp}] {text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_status(self, text, color="gray85", details="", fraction=None):
        self.status_label.configure(text=text, text_color=color)
        self.details_label.configure(text=details)
        if fraction is not None:
            self.progress_bar.set(max(0.0, min(1.0, fraction)))

    # -- transcrição --------------------------------------------------------
    def _tr_paste(self):
        try:
            content = self.clipboard_get().strip()
        except Exception:
            return
        if content:
            self.tr_url.delete(0, "end")
            self.tr_url.insert(0, parse_urls(content)[0] if parse_urls(content) else content)

    def _tr_use_download_link(self):
        urls = parse_urls(self.url_box.get("1.0", "end"))
        if urls:
            self.tr_url.delete(0, "end")
            self.tr_url.insert(0, urls[0])
        else:
            messagebox.showinfo("Sem link", "Cole um link na aba Baixar primeiro.")

    def _start_transcript(self):
        if self.is_working:
            return
        urls = parse_urls(self.tr_url.get())
        if not urls:
            # tenta o primeiro link da aba Baixar
            urls = parse_urls(self.url_box.get("1.0", "end"))
        if not urls:
            messagebox.showwarning("Sem link", "Cole o link do vídeo para transcrever.")
            return
        self._persist()
        self._begin_work("Buscando a transcrição...")
        self.tr_stats.configure(text="Consultando o YouTube...")
        threading.Thread(target=self._run_transcript, args=(urls[0],),
                         daemon=True).start()

    def _run_transcript(self, url):
        try:
            opts = self._base_opts()
            opts["skip_download"] = True
            opts["noplaylist"] = True
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if self.cancel_event.is_set():
                raise DownloadCancelled("cancelado")
            result = fetch_transcript(info, self.tr_lang.get())
            content, ext = render_transcript(result, self.tr_format.get())
            folder = self.download_folder.get().strip() or os.path.expanduser("~")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(
                folder, f"{safe_filename(result['title'])} [transcrição].{ext}")
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self._transcript = {"result": result, "content": content, "path": path}
            words = len(content.split())
            stats = (f"✅ {result['title']}  •  {len(result['cues'])} falas  •  "
                     f"{words:,} palavras  •  legenda {result['source']} "
                     f"({result['lang']})\nSalvo em: {path}")
            self.after(0, self._show_transcript, content, stats)
            self.after(0, self._log, f"Transcrição salva: {path}")
            log_history(f"TRANSCRIÇÃO {result['title']} -> {path}")
            self.after(0, self._set_status, "Transcrição pronta! 📝",
                       "#2ECC71", path, 1.0)
            if self.opt_beep.get():
                self.after(0, self._beep)
        except DownloadCancelled:
            self.after(0, self.tr_stats.configure, {"text": "Cancelado."})
        except Exception as e:
            msg = friendly_error(re.sub(r"\x1b\[[0-9;]*m", "", str(e))) \
                if not isinstance(e, ValueError) else str(e)
            self.after(0, self.tr_stats.configure, {"text": f"❌ {msg}"})
            self.after(0, self._log, f"Transcrição falhou: {msg}")
        finally:
            self.after(0, self._end_work)

    def _show_transcript(self, content, stats):
        self.tr_stats.configure(text=stats)
        self.tr_box.configure(state="normal")
        self.tr_box.delete("1.0", "end")
        self.tr_box.insert("1.0", content[:120000])
        self.tr_box.configure(state="disabled")

    def _tr_copy(self):
        if not self._transcript:
            messagebox.showinfo("Nada ainda", "Baixe uma transcrição primeiro.")
            return
        self.clipboard_clear()
        self.clipboard_append(self._transcript["content"])
        self.tr_stats.configure(text="📋 Transcrição copiada. É só colar onde quiser.")

    def _tr_save_as(self):
        if not self._transcript:
            messagebox.showinfo("Nada ainda", "Baixe uma transcrição primeiro.")
            return
        _content, ext = render_transcript(self._transcript["result"],
                                          self.tr_format.get())
        path = filedialog.asksaveasfilename(
            title="Salvar transcrição como",
            initialdir=self.download_folder.get() or None,
            initialfile=os.path.basename(self._transcript["path"]),
            defaultextension=f".{ext}")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(_content)
            self.tr_stats.configure(text=f"💾 Salvo em: {path}")

    def _save_transcript_with_video(self, info, folder):
        """Baixa a transcrição junto com o vídeo (extra da aba Baixar)."""
        lines = []
        entries = info.get("entries") if info else None
        items = [e for e in entries if e] if entries else ([info] if info else [])
        for item in items:
            try:
                result = fetch_transcript(item, self.tr_lang.get())
                content, ext = render_transcript(result, "TXT com tempos")
                path = os.path.join(
                    folder, f"{safe_filename(result['title'])} [transcrição].{ext}")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                lines.append(f"📝 Transcrição ({len(result['cues'])} falas): {path}")
                log_history(f"TRANSCRIÇÃO {result['title']} -> {path}")
            except Exception as e:
                lines.append(f"📝 Transcrição não veio: {e}")
        return lines

    def _show_preview_card(self, info):
        if not info or info.get("entries") is not None:
            return
        self._preview_info = info
        self.preview_title.configure(text=info.get("title", "?"))
        heights = sorted({f.get("height") for f in (info.get("formats") or [])
                          if f.get("height")}, reverse=True)
        max_h = f"{heights[0]}p" if heights else "?"
        est = 0
        for f in info.get("formats") or []:
            size = f.get("filesize") or f.get("filesize_approx") or 0
            if f.get("height") and heights and f["height"] == heights[0]:
                est = max(est, size)
        date = info.get("upload_date") or ""
        date_txt = f"{date[6:8]}/{date[4:6]}/{date[0:4]}" if len(date) == 8 else "?"
        has_tr = pick_caption_track(info, "Automático")[0] is not None
        meta = (f"Canal: {info.get('uploader') or info.get('channel') or '?'}\n"
                f"Duração: {format_duration(info.get('duration'))}   •   "
                f"Publicado: {date_txt}\n"
                f"Resolução máxima: {max_h}"
                + (f"   •   Vídeo no máximo ≈ {format_bytes(est)}" if est else "")
                + f"\nTranscrição: {'disponível ✅' if has_tr else 'não encontrada'}"
                + (f"   •   Capítulos: {len(info.get('chapters') or [])}"
                   if info.get("chapters") else ""))
        self.preview_meta.configure(text=meta)
        thumb_url = info.get("thumbnail")
        if thumb_url:
            threading.Thread(target=self._load_thumb, args=(thumb_url,),
                             daemon=True).start()


    def _download_cover(self):
        info = getattr(self, "_preview_info", None)
        if not info or not info.get("thumbnail"):
            messagebox.showinfo("Sem capa", "Consulte a prévia de um vídeo primeiro.")
            return
        folder = self.download_folder.get().strip() or os.path.expanduser("~")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{safe_filename(info.get('title'))} [capa].jpg")
        def work():
            try:
                req = urllib.request.Request(
                    info["thumbnail"], headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                with open(path, "wb") as f:
                    f.write(data)
                self.after(0, self._log, f"Capa salva: {path}")
                self.after(0, self._set_status, "Capa baixada! 🖼", "#2ECC71", path, None)
            except Exception as e:
                self.after(0, self._log, f"Capa falhou: {e}")
        threading.Thread(target=work, daemon=True).start()

    def _copy_preview_title(self):
        info = getattr(self, "_preview_info", None)
        if not info:
            messagebox.showinfo("Sem vídeo", "Consulte a prévia de um vídeo primeiro.")
            return
        self.clipboard_clear()
        self.clipboard_append(info.get("title", ""))
        self._log("Título copiado.")

    def _copy_chapters(self):
        info = getattr(self, "_preview_info", None)
        chapters = (info or {}).get("chapters") or []
        if not chapters:
            messagebox.showinfo("Sem capítulos",
                                "Esse vídeo não tem capítulos marcados.")
            return
        lines = [f"[{_stamp(c.get('start_time') or 0)}] {c.get('title', '')}"
                 for c in chapters]
        self.clipboard_clear()
        self.clipboard_append("\n".join(lines))
        self._log(f"{len(lines)} capítulos copiados.")

    def _transcribe_preview(self):
        info = getattr(self, "_preview_info", None)
        url = (info or {}).get("webpage_url") or ""
        if not url:
            urls = parse_urls(self.url_box.get("1.0", "end"))
            url = urls[0] if urls else ""
        if not url:
            messagebox.showinfo("Sem vídeo", "Consulte a prévia de um vídeo primeiro.")
            return
        self.tr_url.delete(0, "end")
        self.tr_url.insert(0, url)
        try:
            self.tabs.set("  📝  Transcrição  ")
        except Exception:
            pass
        self._start_transcript()

    def _tr_search(self):
        term = self.tr_search_entry.get().strip()
        box = getattr(self.tr_box, "_textbox", self.tr_box)
        try:
            box.tag_remove("busca", "1.0", "end")
        except Exception:
            pass
        if not term:
            self.tr_search_label.configure(text="")
            return
        content = self.tr_box.get("1.0", "end")
        count = content.lower().count(term.lower())
        if not count:
            self.tr_search_label.configure(
                text=f"“{term}” não aparece na transcrição.")
            return
        try:
            box.tag_config("busca", background="#FF2E4D", foreground="white")
            start = "1.0"
            while True:
                idx = box.search(term, start, stopindex="end", nocase=True)
                if not idx:
                    break
                end = f"{idx}+{len(term)}c"
                box.tag_add("busca", idx, end)
                start = end
            first = box.search(term, "1.0", stopindex="end", nocase=True)
            if first:
                box.see(first)
        except Exception:
            pass
        self.tr_search_label.configure(
            text=f"{count} ocorrência(s) de “{term}” — destacadas em vermelho.")

    def _load_thumb(self, url):
        try:
            import io
            from PIL import Image
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            img = Image.open(io.BytesIO(data)).convert("RGB")
            img = img.resize((240, 135))
            photo = ctk.CTkImage(light_image=img, dark_image=img, size=(240, 135))
            self._thumb_image = photo
            self.after(0, lambda: self.thumb_label.configure(
                image=photo, text=""))
        except Exception:
            pass


    # -- atualizador automático ---------------------------------------------
    def _check_updates(self, silent=False):
        repo = self.update_repo.get().strip()
        self._persist()
        if not repo:
            if not silent:
                messagebox.showinfo(
                    "Falta o repositório",
                    "Informe o repositório do GitHub (usuario/repositorio) "
                    "em Ajustes > Atualizações. É de lá que o app baixa "
                    "as versões novas.")
            return
        if hasattr(self, "update_status"):
            self.update_status.configure(text="Verificando se tem versão nova...")
        threading.Thread(target=self._run_check_updates, args=(repo, silent),
                         daemon=True).start()

    def _run_check_updates(self, repo, silent):
        try:
            release = fetch_latest_release(repo)
        except ValueError as e:
            if not silent:
                self.after(0, lambda: self.update_status.configure(
                    text=f"❌ {e}"))
            return
        if not is_newer(release["version"], APP_VERSION):
            self.after(0, lambda: self.update_status.configure(
                text=f"✅ Você já está na versão mais nova (v{APP_VERSION})."))
            return
        self.after(0, self._offer_update, release)

    def _offer_update(self, release):
        notes = release["notes"][:500]
        self.update_status.configure(
            text=f"🚀 Versão nova disponível: v{release['version']} "
                 f"(você está na v{APP_VERSION}).")
        self._log(f"Atualização disponível: v{release['version']}")
        if not release["setup_url"]:
            messagebox.showinfo(
                "Versão nova",
                f"Saiu a v{release['version']}, mas a Release não tem o "
                "instalador (Setup.exe) anexado.")
            return
        msg = (f"Saiu a versão v{release['version']} do {APP_NAME}!\n\n"
               + (f"O que mudou:\n{notes}\n\n" if notes else "")
               + "Quer baixar e atualizar agora? O programa fecha, "
                 "instala por cima e reabre já atualizado. Suas "
                 "configurações e histórico são mantidos.")
        if messagebox.askyesno("Atualização disponível", msg):
            threading.Thread(target=self._download_and_install_update,
                             args=(release,), daemon=True).start()

    def _download_and_install_update(self, release):
        import tempfile
        try:
            self.after(0, lambda: self.update_status.configure(
                text=f"Baixando a v{release['version']}..."))
            dest = os.path.join(tempfile.gettempdir(),
                                release["setup_name"] or "Setup.exe")
            req = urllib.request.Request(
                release["setup_url"], headers={"User-Agent": "YouTube4KDownloaderPro"})
            with urllib.request.urlopen(req, timeout=60) as resp, \
                    open(dest, "wb") as f:
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if total:
                        pct = done * 100 // total
                        self.after(0, lambda p=pct: self.update_status.configure(
                            text=f"Baixando a v{release['version']}... {p}%"))
            self.after(0, lambda: self.update_status.configure(
                text="Instalando a versão nova... o programa vai reabrir sozinho."))
            self.after(0, self._log, f"Atualizando para v{release['version']}")
            log_history(f"ATUALIZAÇÃO v{APP_VERSION} -> v{release['version']}")
            if os.name == "nt":
                exe = sys.executable if FROZEN else ""
                # instala em silêncio e reabre o app atualizado
                cmd = f'"{dest}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
                if exe:
                    cmd += f' && start "" "{exe}"'
                subprocess.Popen(["cmd", "/c", "timeout /t 2 >nul && " + cmd],
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen([dest])
            self.after(500, self.destroy)
        except Exception as e:
            self.after(0, lambda: self.update_status.configure(
                text=f"❌ Falha ao atualizar: {e}"))

    # -- opções do yt-dlp ---------------------------------------------------
    def _base_opts(self):
        opts = {
            "quiet": True,
            "no_warnings": True,
            "nocheckcertificate": True,
            "ignoreerrors": False,
            "retries": 10,
            "fragment_retries": 10,
            "continuedl": True,
            "concurrent_fragment_downloads": 4,
            "socket_timeout": 30,
            "windowsfilenames": True,
            "trim_file_name": 180,
            "noplaylist": not self.opt_playlist.get(),
        }
        ff = ffmpeg_path()
        if ff:
            opts["ffmpeg_location"] = ff
        auth = self.auth_method.get()
        if auth == AUTH_METHODS[2]:
            p = self.cookie_file_path.get()
            if (not p or not os.path.exists(p)) and os.path.exists(
                    os.path.join(DATA_DIR, "cookies.txt")):
                p = os.path.join(DATA_DIR, "cookies.txt")
            if p and os.path.exists(p):
                opts["cookiefile"] = p
        elif auth == AUTH_METHODS[1]:
            opts["cookiesfrombrowser"] = ("firefox",)
        return opts

    def _download_opts(self, folder, ranges):
        fmt, extra = build_format(self.selected_quality.get(), self.codec_pref.get())
        postprocessors = list(extra.pop("postprocessors", []))
        if self.opt_chapters.get() and "Áudio" not in self.selected_quality.get():
            postprocessors.append({"key": "FFmpegMetadata", "add_chapters": True})
        if self.opt_subtitles.get():
            postprocessors.append({"key": "FFmpegSubtitlesConvertor", "format": "srt"})
        opts = self._base_opts()
        opts.update(extra)
        opts.update({
            "format": fmt,
            "outtmpl": os.path.join(
                folder, name_template_for(self.name_template.get(), ranges)),
            "progress_hooks": [self._progress_hook],
            "postprocessor_hooks": [self._pp_hook],
            "nooverwrites": True,
            "writesubtitles": self.opt_subtitles.get(),
            "writeautomaticsub": self.opt_subtitles.get(),
            "subtitleslangs": ["pt.*", "en.*"],
            "subtitlesformat": "srt/best",
            "writethumbnail": self.opt_thumbnail.get(),
            "writedescription": self.opt_description.get(),
            "writeinfojson": self.opt_description.get(),
            "postprocessors": postprocessors,
        })
        if ranges:
            opts["download_ranges"] = download_range_func(None, ranges)
            opts["force_keyframes_at_cuts"] = True
        if self.opt_skip.get():
            opts["download_archive"] = ARCHIVE_PATH
        limit = self.speed_limit.get().strip().replace(",", ".")
        if limit:
            try:
                mbps = float(limit)
                if mbps > 0:
                    opts["ratelimit"] = int(mbps * 1024 * 1024)
            except ValueError:
                pass
        return opts

    # -- prévia -------------------------------------------------------------
    def _collect_urls(self):
        urls = parse_urls(self.url_box.get("1.0", "end"))
        if not urls:
            messagebox.showwarning("Sem link", "Cole pelo menos um link de vídeo.")
        return urls

    def _start_preview(self):
        if self.is_working:
            return
        urls = self._collect_urls()
        if not urls:
            return
        self._begin_work("Buscando prévia...")
        threading.Thread(target=self._run_preview, args=(urls,), daemon=True).start()

    def _run_preview(self, urls):
        try:
            for i, url in enumerate(urls, 1):
                if self.cancel_event.is_set():
                    self.after(0, self._log, "Prévia cancelada.")
                    break
                self.after(0, self._set_status,
                           f"Prévia {i}/{len(urls)}: consultando o YouTube...",
                           "#3B8ED0", url, (i - 1) / len(urls))
                try:
                    opts = self._base_opts()
                    opts["skip_download"] = True
                    if self.opt_playlist.get():
                        opts["extract_flat"] = "in_playlist"
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(url, download=False)
                    self.after(0, self._log, self._describe_info(info))
                    self.after(0, self._show_preview_card, info)
                except DownloadCancelled:
                    break
                except Exception as e:
                    self.after(0, self._log, f"Erro na prévia: {friendly_error(str(e))}")
            self.after(0, self._set_status, "Prévia pronta. Confira o registro abaixo.",
                       "#2ECC71", "", 1.0)
        finally:
            self.after(0, self._end_work)

    @staticmethod
    def _describe_info(info):
        if not info:
            return "Sem informações para esse link."
        if info.get("_type") == "playlist" or info.get("entries") is not None:
            entries = [e for e in (info.get("entries") or []) if e]
            total = info.get("playlist_count") or len(entries)
            first = entries[0].get("title", "?") if entries else "?"
            return (f"PLAYLIST: {info.get('title', '?')} — {total} vídeo(s). "
                    f"Primeiro: {first}")
        heights = sorted({f.get("height") for f in (info.get("formats") or [])
                          if f.get("height")}, reverse=True)
        max_h = f"{heights[0]}p" if heights else "?"
        # Estimativa grosseira: maior formato de vídeo + melhor áudio
        est = 0
        for f in info.get("formats") or []:
            size = f.get("filesize") or f.get("filesize_approx") or 0
            if f.get("height") and heights and f["height"] == heights[0]:
                est = max(est, size)
        date = info.get("upload_date") or ""
        date_txt = f"{date[6:8]}/{date[4:6]}/{date[0:4]}" if len(date) == 8 else "?"
        return (
            f"{info.get('title', '?')}\n"
            f"    Canal: {info.get('uploader') or info.get('channel') or '?'}  •  "
            f"Duração: {format_duration(info.get('duration'))}  •  "
            f"Publicado: {date_txt}  •  Máximo: {max_h}"
            + (f"  •  Vídeo no máximo ≈ {format_bytes(est)} (sem o áudio)" if est else "")
        )

    # -- download -----------------------------------------------------------
    def _start_download(self):
        if self.is_working:
            return
        urls = self._collect_urls()
        if not urls:
            return

        ranges = None
        if self.enable_cut.get():
            try:
                ranges = parse_ranges(self.cut_entry.get())
            except ValueError as e:
                messagebox.showerror("Trecho inválido", str(e))
                return

        folder = self.download_folder.get().strip()
        if not folder:
            messagebox.showwarning("Sem pasta", "Escolha a pasta de destino.")
            return
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Pasta inválida", f"Não consegui criar a pasta:\n{e}")
            return

        try:
            free = shutil.disk_usage(folder).free
            if free < 2 * 1024 ** 3:
                if not messagebox.askyesno(
                        "Pouco espaço",
                        f"Só restam {format_bytes(free)} livres nessa pasta/disco. "
                        "Um episódio em 4K pode passar disso. Continuar mesmo assim?"):
                    return
        except Exception:
            pass

        if self.auth_method.get() == AUTH_METHODS[2]:
            p = self.cookie_file_path.get()
            if (not p or not os.path.exists(p)) and not os.path.exists(
                    os.path.join(DATA_DIR, "cookies.txt")):
                messagebox.showwarning(
                    "Cookies não encontrados",
                    "Você escolheu 'Arquivo cookies.txt', mas nenhum arquivo válido "
                    "foi selecionado. Selecione o arquivo ou troque a autenticação.")
                return

        if not ffmpeg_path() and "Áudio original" not in self.selected_quality.get():
            if not messagebox.askyesno(
                    "FFmpeg não encontrado",
                    "Sem FFmpeg, vídeo e áudio em 4K não se juntam e o download "
                    "pode falhar ou sair sem áudio. Continuar mesmo assim?"):
                return

        self._persist()
        self._queue_total = len(urls)
        self._queue_done = 0
        self._begin_work(f"Baixando {len(urls)} link(s)...")
        threading.Thread(target=self._run_queue, args=(urls, folder, ranges),
                         daemon=True).start()

    def _run_queue(self, urls, folder, ranges):
        ok, failed, cancelled = 0, 0, False
        started = time.time()
        try:
            for i, url in enumerate(urls, 1):
                if self.cancel_event.is_set():
                    cancelled = True
                    break
                self._queue_done = i - 1
                self.after(0, self._set_status,
                           f"[{i}/{len(urls)}] Conectando...",
                           "#3B8ED0", url, (i - 1) / len(urls))
                self.after(0, self._log, f"[{i}/{len(urls)}] {url}")
                try:
                    opts = self._download_opts(folder, ranges)
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(url, download=True)
                    titles = self._summarize_result(info, folder)
                    if self.opt_transcript.get():
                        titles += self._save_transcript_with_video(info, folder)
                    ok += 1
                    for line in titles:
                        self.after(0, self._log, line)
                        log_history(line)
                except DownloadCancelled:
                    cancelled = True
                    self.after(0, self._log, "Cancelado. O parcial fica para retomar depois.")
                    log_history(f"CANCELADO {url}")
                    break
                except Exception as e:
                    failed += 1
                    msg = friendly_error(re.sub(r"\x1b\[[0-9;]*m", "", str(e)))
                    self.after(0, self._log, f"FALHOU: {msg}")
                    log_history(f"FALHOU {url} :: {msg}")
            self._queue_done = len(urls)
            elapsed = format_seconds(time.time() - started)
            if cancelled:
                summary = f"Cancelado. {ok} concluído(s), {failed} falha(s), em {elapsed}."
                color = "#FFCC00"
            elif failed:
                summary = (f"Fim da fila: {ok} ok, {failed} falha(s), em {elapsed}. "
                           "Veja o registro para o motivo.")
                color = "#FFCC00"
            else:
                summary = f"Tudo baixado: {ok} vídeo(s) em {elapsed}. 🎉"
                color = "#2ECC71"
            self.after(0, self._set_status, summary, color,
                       f"Pasta: {folder}", 1.0)
            self.after(0, self._log, summary)
            if self.opt_beep.get():
                self.after(0, self._beep)
        finally:
            self.after(0, self._end_work)

    def _summarize_result(self, info, folder):
        lines = []
        if not info:
            return ["Concluído (sem detalhes retornados)."]
        entries = info.get("entries")
        items = [e for e in entries if e] if entries else [info]
        for item in items:
            title = item.get("title", "Vídeo")
            downloads = item.get("requested_downloads") or []
            path = None
            for d in downloads:
                path = d.get("filepath") or d.get("_filename") or path
            if path and os.path.exists(path):
                self.last_file = path
                size = format_bytes(os.path.getsize(path))
                res = ""
                if item.get("height"):
                    res = f" • {item['width']}x{item['height']}" if item.get("width") else f" • {item['height']}p"
                codec = item.get("vcodec") or ""
                codec_txt = f" • {codec.split('.')[0]}" if codec and codec != "none" else ""
                lines.append(f"OK: {title}{res}{codec_txt} • {size}\n    {path}")
            elif self.opt_skip.get():
                lines.append(f"PULADO (já baixado antes): {title}")
            else:
                lines.append(f"OK: {title} (arquivo em {folder})")
        return lines

    # -- progresso / cancelamento ------------------------------------------
    def _progress_hook(self, d):
        if self.cancel_event.is_set():
            raise DownloadCancelled("Cancelado pelo usuário")
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            frac = (done / total) if total else 0
            overall = frac
            if self._queue_total > 1:
                overall = (self._queue_done + frac) / self._queue_total
            speed = re.sub(r"\x1b\[[0-9;]*m", "", d.get("_speed_str", "")).strip()
            eta = re.sub(r"\x1b\[[0-9;]*m", "", d.get("_eta_str", "")).strip()
            name = os.path.basename(d.get("filename", "") or "")
            details = f"{format_bytes(done)} de {format_bytes(total)}"
            if speed:
                details += f"  •  {speed}"
            if eta:
                details += f"  •  faltam {eta}"
            self.after(0, self._set_status,
                       f"Baixando... {frac * 100:.1f}%  {name[:70]}",
                       "#3B8ED0", details, overall)
        elif d.get("status") == "finished":
            self.after(0, self._set_status,
                       "Juntando vídeo + áudio e finalizando (FFmpeg)...",
                       "#FFCC00", "Não feche o app nesta etapa.", None)

    def _pp_hook(self, d):
        if self.cancel_event.is_set():
            raise DownloadCancelled("Cancelado pelo usuário")

    def _cancel(self):
        if self.is_working:
            self.cancel_event.set()
            self.cancel_btn.configure(state="disabled", text="Cancelando...")
            self._set_status("Cancelando...", "#FFCC00",
                             "O arquivo parcial fica na pasta para retomar depois.")

    def _begin_work(self, text):
        self.is_working = True
        self.cancel_event.clear()
        self.download_btn.configure(state="disabled", text="Trabalhando...")
        if hasattr(self, "quick_download_btn"):
            self.quick_download_btn.configure(state="disabled", text="...")
        self.preview_btn.configure(state="disabled")
        if hasattr(self, "tr_btn"):
            self.tr_btn.configure(state="disabled", text="Trabalhando...")
        self.cancel_btn.configure(state="normal", text="✕  Cancelar")
        self._set_status(text, "#3B8ED0", "", 0)

    def _end_work(self):
        self.is_working = False
        self.download_btn.configure(state="normal", text="⬇   BAIXAR AGORA")
        if hasattr(self, "quick_download_btn"):
            self.quick_download_btn.configure(state="normal", text="⬇  Baixar")
        self.preview_btn.configure(state="normal")
        if hasattr(self, "tr_btn"):
            self.tr_btn.configure(state="normal", text="📝   BAIXAR TRANSCRIÇÃO")
        if hasattr(self, "history_box"):
            self._refresh_history()
        self.cancel_btn.configure(state="disabled", text="✕  Cancelar")

    @staticmethod
    def _beep():
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass


def main():
    if "--check" in sys.argv:
        print(f"{APP_NAME} {APP_VERSION}")
        print(f"yt-dlp {yt_dlp.version.__version__}")
        print(f"FFmpeg: {ffmpeg_path() or 'NAO ENCONTRADO'}")
        print(f"Python {sys.version.split()[0]}")
        return
    app = DownloaderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
