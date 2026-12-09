# Amigo invisible en Python

Esta carpeta es la raíz del proyecto. La aplicación se ejecuta con Uvicorn y la integración de correo usa Outlook clásico para Windows.

## Instalar y arrancar

Con Python instalado, abre PowerShell en `python-app` y ejecuta:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn servidor:app --host 127.0.0.1 --port 8787
```

Si tu instalación de Python usa el comando `python`, úsalo en lugar de `py -3` para crear el entorno virtual. Detén cualquier instancia anterior que use el puerto 8787. Abre [la aplicación](http://127.0.0.1:8787) y pulsa **Cargar ejemplo**. El sorteo se guarda en memoria durante la sesión. Usa un único proceso de Uvicorn.

## Configurar Outlook

Abre Outlook clásico con el perfil que contiene la cuenta remitente. Edita el archivo local `.env`:

```dotenv
ENVIAR_CORREOS=1
OUTLOOK_CUENTA=tu-correo@ejemplo.com
LOG_LEVEL=INFO
```

Reinicia Uvicorn después de cada cambio en `.env`. Introduce los participantes reales y pulsa **Enviar correos**. Si Outlook muestra un aviso de seguridad, revísalo en Outlook. Para volver al modo de prueba, pon `ENVIAR_CORREOS=0` y reinicia. El ejemplo ficticio queda bloqueado también con el envío activado.

## Consultar los logs

Los eventos aparecen en la consola y en [logs/amigo-invisible.log](logs/amigo-invisible.log), que se crea al arrancar y rota automáticamente. Se registran el modo, la generación del sorteo, el acceso a Outlook, la búsqueda de la cuenta y el resultado por código anónimo. Si falla una operación COM, el log indica la etapa y, cuando Outlook los proporciona, el HRESULT y el código de excepción. Los logs de la aplicación omiten las direcciones, los nombres y el contenido de los correos.

Cuando Outlook acepta un mensaje, comprueba su estado en la Bandeja de salida y en Elementos enviados. Si aparece como pendiente, revisa esas carpetas y el log antes de volver a intentarlo. Durante ese sorteo, la aplicación omite los mensajes que Outlook ya aceptó.

## Editar la plantilla

Edita [plantilla-correo.html](plantilla-correo.html). Conserva los marcadores `{{saludo}}`, `{{destinatario}}` y `{{fecha}}` donde deba aparecer el texto personalizado. Vuelve a generar el sorteo para ver los cambios. El asunto está en la constante `SUBJECT` de [sorteo.py](sorteo.py).
