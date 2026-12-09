import argparse
import json
import os
import smtplib
import ssl
import webbrowser
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from sorteo import create_round

ROOT = Path(__file__).resolve().parent
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
PREVIEW_POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"


def smtp_config():
    host = os.environ.get("SMTP_HOST")
    sender = os.environ.get("SMTP_FROM")
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError:
        port = 0
    if not host or not sender or bool(user) != bool(password) or not 1 <= port <= 65535:
        raise ValueError("Revisa la configuración SMTP antes de enviar.")
    return host, port, sender, user, password


def send_email(config, address, subject, html):
    host, port, sender, user, password = config
    message = EmailMessage()
    message["From"] = sender
    message["To"] = address
    message["Subject"] = subject
    message.set_content(html, subtype="html")
    smtp = smtplib.SMTP(host, port, timeout=20)
    try:
        smtp.starttls(context=ssl.create_default_context())
        if user:
            smtp.login(user, password)
        smtp.send_message(message, from_addr=sender, to_addrs=[address])
    finally:
        smtp.close()


class AppServer(ThreadingHTTPServer):
    def __init__(self, port, enabled):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.enabled = enabled
        self.round = None
        self.sending = False
        self.lock = Lock()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, format, *args):
        pass

    def reply(self, status, content, media_type, policy=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if policy:
            self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, value):
        self.reply(status, json.dumps(value, ensure_ascii=False).encode(), "application/json")

    def error(self, status, message):
        self.json(status, {"error": message})

    def check_host(self):
        if self.headers.get("Host") == self.server.host:
            return True
        self.error(403, "Abre la dirección local indicada en la consola.")
        return False

    def do_GET(self):
        if not self.check_host():
            return
        if self.path in FILES:
            file, media = FILES[self.path]
            try:
                content = (ROOT / file).read_bytes()
            except OSError:
                self.error(500, "No se pudo abrir la aplicación.")
                return
            self.reply(200, content, media)
            return
        if self.path == "/api/config":
            self.json(200, {"enabled": self.server.enabled})
            return
        draw = self.server.round
        if draw and self.path == "/vista-previa/" + draw["id"]:
            self.reply(200, draw["preview"].encode(), "text/html", PREVIEW_POLICY)
            return
        self.error(404, "Ruta desconocida.")

    def do_POST(self):
        if not self.check_host():
            return
        if self.path not in ("/api/draw", "/api/send"):
            self.error(404, "Ruta desconocida.")
            return
        if (self.headers.get("Origin") != self.server.origin
                or self.headers.get("Content-Type") != "application/json"):
            self.error(403, "Solicitud rechazada.")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 0 < length <= 256000:
            self.error(400, "El tamaño de la solicitud no es válido.")
            return
        try:
            data = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            self.error(400, "Solicitud JSON no válida.")
            return
        if not isinstance(data, dict):
            self.error(400, "Solicitud JSON no válida.")
            return

        with self.server.lock:
            if self.server.sending:
                self.error(409, "Hay un envío en curso.")
                return
            try:
                if self.path == "/api/draw":
                    draw = create_round(data)
                    self.server.round = draw
                    self.json(200, {key: draw[key] for key in ("id", "audit", "valid", "subject", "demo")})
                    return
                if not self.server.enabled:
                    self.error(403, "El envío está desactivado.")
                    return
                draw = self.server.round
                if not draw or data.get("id") != draw["id"] or draw["demo"] or not draw["valid"]:
                    self.error(409, "Genera un sorteo real en esta sesión.")
                    return
                config = smtp_config()
            except ValueError as exc:
                self.error(400, str(exc))
                return
            except OSError:
                self.error(500, "No se pudo leer la plantilla de correo.")
                return
            self.server.sending = True

        pending = []
        try:
            for code, (address, html) in draw["emails"].items():
                if code in draw["sent"]:
                    continue
                try:
                    send_email(config, address, draw["subject"], html)
                except (OSError, ValueError):
                    pending.append(code)
                else:
                    draw["sent"].add(code)
            self.json(200, {"sent": len(draw["sent"]), "pending": pending})
        finally:
            with self.server.lock:
                self.server.sending = False


def main():
    parser = argparse.ArgumentParser(description="Aplicación local de Amigo invisible")
    parser.add_argument("--abrir", action="store_true", help="Abrir el navegador al iniciar")
    parser.add_argument("--puerto", type=int, default=os.environ.get("PORT", "8787"))
    args = parser.parse_args()
    enabled = os.environ.get("ENVIAR_CORREOS") == "1"
    try:
        server = AppServer(args.puerto, enabled)
    except (OSError, OverflowError) as exc:
        parser.exit(1, f"No se pudo iniciar el servidor en el puerto {args.puerto}. {exc}\n")
    with server:
        mode = "activados" if enabled else "desactivados (modo de prueba)"
        print(f"{server.origin} | Envíos {mode}", flush=True)
        if args.abrir:
            webbrowser.open(server.origin)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

