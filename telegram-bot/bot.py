"""Bot de Telegram: te envia la pagina del libro que le pidas por su numero.

Mandas "45" y te responde con pagina_045.jpg (la pagina 45 impresa).

Variables de entorno:
  TELEGRAM_BOT_TOKEN  token que te da @BotFather (obligatorio)
  TELEGRAM_CHAT_ID    tu chat_id. Si no esta puesto, el bot solo te responde tu chat_id.
  PAGES_DIR           carpeta con pagina_001.jpg ... (opcional)
  PAGE_OFFSET         archivo menos numero impreso (niveau 2 = 14; 0 si ya estan renumerados)
  PAGE_LAST           ultima pagina impresa a servir (niveau 2 = 307; 0 = todas)

Usa solo la libreria estandar de Python 3.
"""

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# Carga la configuracion local sin dependencias externas. Las variables del
# entorno tienen prioridad sobre el archivo .env.
ENV_FILE = Path(__file__).with_name(".env")
if ENV_FILE.is_file():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'").strip())

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
ALLOWED_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
PAGES_DIR = Path(
    os.environ.get(
        "PAGES_DIR",
        str(Path(__file__).resolve().parent.parent / "public" / "paginas"),
    )
)
if not PAGES_DIR.is_absolute():
    PAGES_DIR = (Path(__file__).parent / PAGES_DIR).resolve()

PHOTO_LIMIT = 10 * 1024 * 1024  # Telegram acepta fotos de hasta 10 MB; si pesa mas, va como archivo
PAGE_RE = re.compile(r"^pagina_(\d{3})\.jpg$")


def available_pages():
    """Numeros de pagina que existen como pagina_NNN.jpg, ordenados."""
    if not PAGES_DIR.is_dir():
        return []
    found = []
    for p in PAGES_DIR.iterdir():
        m = PAGE_RE.match(p.name)
        if m:
            found.append(int(m.group(1)))
    return sorted(found)


PAGES = available_pages()
# Numero impreso = numero de archivo - PAGE_OFFSET (niveau 2 = 14; niveau 3 = 0).
PAGE_OFFSET = int(os.environ.get("PAGE_OFFSET") or "14")
# Ultima pagina impresa que se sirve (niveau 2 = 307; 0 = todas las que tengan archivo).
PAGE_LAST = int(os.environ.get("PAGE_LAST") or "307")
PRINTED = sorted(
    f - PAGE_OFFSET
    for f in PAGES
    if f - PAGE_OFFSET >= 1 and (PAGE_LAST == 0 or f - PAGE_OFFSET <= PAGE_LAST)
)
API = f"https://api.telegram.org/bot{TOKEN}"


def page_path(n):
    return PAGES_DIR / f"pagina_{n:03d}.jpg"


def encode_multipart(fields, files):
    boundary = uuid.uuid4().hex
    chunks = []
    for name, value in fields.items():
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8")
        )
    for name, (filename, content, mime) in files.items():
        chunks.append(
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; "
                f"filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(content)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def call(method, params=None, files=None, timeout=60):
    """Llama a la API de Telegram y devuelve el campo 'result'."""
    params = params or {}
    if files:
        body, ctype = encode_multipart(params, files)
        req = urllib.request.Request(f"{API}/{method}", data=body, headers={"Content-Type": ctype})
    else:
        body = urllib.parse.urlencode(params).encode("utf-8")
        req = urllib.request.Request(f"{API}/{method}", data=body)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram respondio error: {payload}")
    return payload["result"]


def send_text(chat_id, text):
    call("sendMessage", {"chat_id": chat_id, "text": text})


def send_page(chat_id, file_n, printed_n):
    path = page_path(file_n)
    data = path.read_bytes()
    caption = f"Página {printed_n}"
    if len(data) <= PHOTO_LIMIT:
        call("sendPhoto", {"chat_id": chat_id, "caption": caption},
             files={"photo": (path.name, data, "image/jpeg")})
    else:
        call("sendDocument", {"chat_id": chat_id, "caption": caption},
             files={"document": (path.name, data, "image/jpeg")})


def handle(update):
    msg = update.get("message")
    if not msg:
        return
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()

    if not ALLOWED_CHAT_ID:
        # Modo configuracion: solo te dice tu chat_id para que lo pongas en TELEGRAM_CHAT_ID.
        send_text(chat_id, f"Tu chat_id es {chat_id}. Ponlo en TELEGRAM_CHAT_ID y reinicia el bot.")
        return
    if str(chat_id) != ALLOWED_CHAT_ID:
        return  # a nadie mas le reparte paginas

    m = re.search(r"\d+", text)
    if text.startswith("/start") or text.startswith("/help") or not m:
        send_text(chat_id, f"Mándame el número de página (de 1 a {PRINTED[-1]}) y te envío la hoja.")
        return
    n = int(m.group())
    if n not in PRINTED:
        send_text(chat_id, f"No tengo la página {n}. Tengo de la 1 a la {PRINTED[-1]}.")
        return
    send_page(chat_id, n + PAGE_OFFSET, n)


def main():
    if not TOKEN:
        sys.exit("Falta la variable de entorno TELEGRAM_BOT_TOKEN.")
    if not PRINTED:
        sys.exit(f"No encontré páginas en {PAGES_DIR} (revisa PAGE_OFFSET y PAGE_LAST).")
    print(f"Bot listo. Páginas impresas: {PRINTED[0]} a {PRINTED[-1]} ({len(PRINTED)} páginas).", flush=True)

    offset = None
    while True:
        try:
            params = {"timeout": 30, "allowed_updates": json.dumps(["message"])}
            if offset is not None:
                params["offset"] = offset
            updates = call("getUpdates", params, timeout=40)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error consultando Telegram: {e}", flush=True)
            time.sleep(5)
            continue

        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle(update)
            except Exception as e:
                print(f"Error atendiendo un mensaje: {e}", flush=True)


if __name__ == "__main__":
    main()
