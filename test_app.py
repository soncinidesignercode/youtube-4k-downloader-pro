"""Testes das funções puras do app (sem abrir janela)."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app


def check(name, got, want):
    status = "OK " if got == want else "FALHOU"
    print(f"{status} {name}: {got!r}" + ("" if got == want else f" != {want!r}"))
    assert got == want, name


# parse_urls: vários links, texto em volta, repetidos, pontuação final
check("urls fila",
      app.parse_urls("olha esse https://youtu.be/abc123 e esse\n"
                     "https://www.youtube.com/watch?v=xyz&t=34s.\n"
                     "https://youtu.be/abc123"),
      ["https://youtu.be/abc123", "https://www.youtube.com/watch?v=xyz&t=34s"])
check("urls vazio", app.parse_urls("sem link aqui"), [])

# timestamps
check("ts mm:ss", app.parse_timestamp("34:08"), 2048.0)
check("ts hh:mm:ss", app.parse_timestamp("1:02:00"), 3720.0)
check("ts segundos", app.parse_timestamp("90"), 90.0)
check("ts fim", app.parse_timestamp("fim"), math.inf)
check("ts inválido", app.parse_timestamp("abc"), None)

# trechos múltiplos (o caso real do Gêmeos #126)
check("trecho único", app.parse_ranges("34:08-45:00"), [(2048.0, 2700.0)])
check("trechos múltiplos",
      app.parse_ranges("34:08-45:00; 1:02:00-1:10:30"),
      [(2048.0, 2700.0), (3720.0, 4230.0)])
check("trecho até o fim", app.parse_ranges("2:00:00-"), [(7200.0, math.inf)])
for bad in ["45:00-34:08", "abc-def", "34:08"]:
    try:
        app.parse_ranges(bad)
        raise AssertionError(f"deveria falhar: {bad}")
    except ValueError as e:
        print(f"OK  trecho inválido '{bad}' -> {e}")

# formatos
fmt, extra = app.build_format("4K (até 2160p)", "Qualidade máxima (VP9/AV1)")
check("fmt 4k", fmt, "bv*[height<=2160]+ba/b[height<=2160]/best")
check("fmt 4k merge", extra, {"merge_output_format": "mp4"})
fmt, _ = app.build_format("1080p (Full HD)", "Preferir H.264 + AAC (leve no CapCut)")
assert "avc1" in fmt and "mp4a" in fmt, fmt
print(f"OK  fmt h264: {fmt}")
fmt, extra = app.build_format("Áudio MP3 320 kbps", app.CODEC_PREFS[0])
check("fmt mp3", extra["postprocessors"][0]["preferredquality"], "320")
fmt, extra = app.build_format("Áudio original (sem converter)", app.CODEC_PREFS[0])
check("fmt áudio original", (fmt, extra), ("bestaudio/best", {}))

# nome de arquivo com trechos
check("nome com trecho",
      app.name_template_for("Título", [(2048.0, 2700.0)]),
      "%(title)s [34m08s a 45m00s].%(ext)s")

# erros amigáveis
assert "anti-robô" in app.friendly_error("Sign in to confirm you're not a bot")
assert "restrição de idade" in app.friendly_error("Sign in to confirm your age")
assert "privado" in app.friendly_error("Private video")
print("OK  erros amigáveis")

# migração da config antiga do Rodrigo
import json, tempfile
old = {"download_folder": r"C:\Users\rodri\Downloads",
       "selected_quality": "4K (Até 2160p MP4)",
       "auth_method": "Padrão (Direto sem cookies)",
       "cookie_file_path": "C:/Users/rodri/OneDrive/Documents/cookies.txt"}
with tempfile.TemporaryDirectory() as td:
    app.CONFIG_PATH = os.path.join(td, "config.json")
    with open(app.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(old, f)
    cfg = app.load_config()
    check("migração qualidade", cfg["selected_quality"], "4K (até 2160p)")
    check("migração auth", cfg["auth_method"], "Padrão (direto, sem cookies)")
    check("migração pasta", cfg["download_folder"], r"C:\Users\rodri\Downloads")

print("\nTodos os testes passaram.")
