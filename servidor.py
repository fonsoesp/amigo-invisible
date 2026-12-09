import json
import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import dotenv_values
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route

from outlook import OutlookError, send_batch
from sorteo import create_round

ROOT = Path(__file__).resolve().parent
logger = logging.getLogger("amigo_invisible")
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
PREVIEW_POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"
MAX_BODY = 256_000


@asynccontextmanager
async def lifespan(app):
    config = dotenv_values(ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    app.state.enabled = config.get("ENVIAR_CORREOS") == "1"
    app.state.account = (config.get("OUTLOOK_CUENTA") or "").strip()
    app.state.round = None
    app.state.sending = False

    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    file_handler = RotatingFileHandler(log_dir / "amigo-invisible.log", maxBytes=1_000_000,
                                       backupCount=3, encoding="utf-8")
    console_handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    level = (config.get("LOG_LEVEL") or "INFO").strip().upper()
    logger.setLevel(level if level in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"} else "INFO")
    logger.propagate = False
    for handler in (file_handler, console_handler):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.info("Servidor iniciado: modo=%s cuenta_configurada=%s",
                "envío" if app.state.enabled else "prueba", bool(app.state.account))
    if not (ROOT / ".env").exists():
        logger.warning("Falta .env. Se utiliza el modo de prueba.")
    if app.state.enabled and not app.state.account:
        logger.warning("Falta OUTLOOK_CUENTA en .env.")
    try:
        yield
    finally:
        logger.info("Servidor detenido")
        for handler in (file_handler, console_handler):
            logger.removeHandler(handler)
            handler.close()


def error(status, text):
    return JSONResponse({"error": text}, status_code=status)


async def controls(request, call_next):
    host = request.headers.get("host", "")
    hostname = request.url.hostname
    if hostname not in {"127.0.0.1", "localhost"} or not host:
        response = error(403, "Abre la aplicación desde la dirección local indicada en la consola.")
    elif request.method == "POST" and (
        request.headers.get("origin") != f"http://{host}"
        or request.headers.get("content-type") != "application/json"
    ):
        logger.warning("Solicitud POST rechazada por origen o tipo de contenido")
        response = error(403, "Solicitud rechazada.")
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


async def get_file(request):
    name, media = FILES[request.url.path]
    return FileResponse(ROOT / name, media_type=media)


async def get_config(request):
    return JSONResponse({"enabled": request.app.state.enabled})


async def get_preview(request):
    draw = request.app.state.round
    if not draw or request.path_params["draw_id"] != draw["id"]:
        return error(404, "La vista previa pertenece a otro sorteo.")
    return HTMLResponse(draw["preview"], headers={"Content-Security-Policy": PREVIEW_POLICY})


async def read_json(request):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise ValueError("La solicitud supera el tamaño permitido.")
        body.extend(chunk)
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        raise ValueError("Solicitud JSON no válida.") from None
    if not isinstance(data, dict):
        raise ValueError("Solicitud JSON no válida.")
    return data


async def draw_round(request):
    state = request.app.state
    try:
        data = await read_json(request)
        if state.sending:
            return error(409, "Hay un envío en curso.")
        draw = create_round(data)
    except ValueError as exc:
        logger.warning("Sorteo rechazado: %s", exc)
        return error(400, str(exc))
    except OSError:
        logger.exception("No se pudo leer la plantilla")
        return error(500, "No se pudo leer la plantilla de correo.")
    state.round = draw
    logger.info("Sorteo generado: id=%s participantes=%d parejas=%d ejemplo=%s válido=%s",
                draw["id"], len(draw["audit"]), len(data["pairs"]), draw["demo"], draw["valid"])
    return JSONResponse({key: draw[key] for key in ("id", "audit", "valid", "subject", "demo")})


async def send_round(request):
    state = request.app.state
    if not state.enabled:
        logger.info("Envío bloqueado: modo de prueba")
        return error(403, "El envío está desactivado.")
    try:
        data = await read_json(request)
    except ValueError as exc:
        return error(400, str(exc))
    if state.sending:
        return error(409, "Hay un envío en curso.")
    draw = state.round
    if not draw or data.get("id") != draw["id"] or draw["demo"] or not draw["valid"]:
        logger.warning("Envío rechazado: sorteo inexistente, obsoleto, ficticio o no válido")
        return error(409, "Genera un sorteo real en esta sesión.")
    if not state.account:
        logger.warning("Envío rechazado: falta OUTLOOK_CUENTA en .env")
        return error(400, "Define OUTLOOK_CUENTA en .env y reinicia Uvicorn.")

    emails = {code: email for code, email in draw["emails"].items() if code not in draw["sent"]}
    state.sending = True
    logger.info("Inicio de envío: id=%s pendientes=%d", draw["id"], len(emails))
    try:
        if emails:
            await run_in_threadpool(send_batch, state.account, draw["subject"], emails, draw["sent"])
        pending = [code for code in emails if code not in draw["sent"]]
        logger.log(logging.WARNING if pending else logging.INFO,
                   "Fin de envío: id=%s aceptados=%d sin_confirmar=%d",
                   draw["id"], len(draw["sent"]), len(pending))
        return JSONResponse({"sent": len(draw["sent"]), "pending": pending})
    except OutlookError as exc:
        logger.warning("Envío interrumpido: id=%s motivo=%s", draw["id"], exc)
        return error(503, str(exc))
    finally:
        state.sending = False


async def http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, "Ruta desconocida." if exc.status_code == 404 else "Solicitud no permitida.")


app = Starlette(
    routes=[
        *(Route(path, get_file) for path in FILES),
        Route("/api/config", get_config),
        Route("/vista-previa/{draw_id}", get_preview),
        Route("/api/draw", draw_round, methods=["POST"]),
        Route("/api/send", send_round, methods=["POST"]),
    ],
    lifespan=lifespan,
    exception_handlers={HTTPException: http_error},
)
app.add_middleware(BaseHTTPMiddleware, dispatch=controls)

