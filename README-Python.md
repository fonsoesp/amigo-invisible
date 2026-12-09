# Amigo invisible en Python

La versión en Python conserva la misma interfaz. Usa la biblioteca estándar de Python 3.10 o posterior para el servidor, el sorteo y el correo SMTP. La carpeta contiene el servidor, la interfaz y la plantilla del correo.

## Probar en Windows 11

Cierra la aplicación anterior si está abierta, porque ambas versiones usan el puerto 8787. Haz doble clic en **Abrir Amigo Invisible Python.cmd**. El lanzador puede usar el Python incluido en Codex o un Python instalado en Windows.

Mantén abierta la consola y visita [la aplicación](http://127.0.0.1:8787). Pulsa **Cargar ejemplo** para ver el sorteo, los códigos aleatorios, los colores de las parejas y la vista previa con nombres ficticios. Si tienes Python instalado, también puedes ejecutar `py -3 servidor.py` desde esta carpeta.

## Editar la plantilla

Edita [plantilla-correo.html](plantilla-correo.html) y conserva los marcadores `{{saludo}}`, `{{destinatario}}` y `{{fecha}}` donde deba aparecer el texto personalizado. Vuelve a generar el sorteo para ver los cambios. El asunto está en la constante `SUBJECT` de [sorteo.py](sorteo.py).

## Activar el envío

Abre PowerShell en la carpeta `python-app` y configura los datos de tu proveedor. El servidor de correo debe admitir STARTTLS, normalmente en el puerto 587. Si tu proveedor exige una contraseña de aplicación, introdúcela cuando se te pida.

```powershell
$env:SMTP_HOST = 'smtp.tu-proveedor.example'
$env:SMTP_PORT = '587'
$env:SMTP_FROM = 'amigoinvisible@tu-dominio.example'
$env:SMTP_USER = $env:SMTP_FROM
$env:SMTP_PASSWORD = Read-Host 'Contraseña SMTP' -MaskInput
$env:ENVIAR_CORREOS = '1'
.\'Abrir Amigo Invisible Python.cmd'
```

Genera el sorteo con los datos reales y pulsa **Enviar correos**. El ejemplo ficticio queda bloqueado también con el envío activado. Si falta confirmación de algún correo, consulta el registro de tu proveedor antes de reintentar. El registro de correos aceptados se conserva solo durante ese sorteo, en memoria.

