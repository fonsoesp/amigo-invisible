# Amigo invisible en Python

La versión en Python conserva la misma interfaz. Usa la biblioteca estándar de Python 3.10 o posterior para el servidor y el sorteo. Para enviar, usa Outlook clásico mediante Windows PowerShell. La carpeta contiene el servidor, la interfaz y la plantilla del correo.

## Probar en Windows 11

Cierra la aplicación anterior si está abierta, porque ambas versiones usan el puerto 8787. Haz doble clic en **Abrir Amigo Invisible Python.cmd**. El lanzador puede usar el Python incluido en Codex o un Python instalado en Windows.

Mantén abierta la consola y visita [la aplicación](http://127.0.0.1:8787). Pulsa **Cargar ejemplo** para ver el sorteo, los códigos aleatorios, los colores de las parejas y la vista previa con nombres ficticios. Si tienes Python instalado, también puedes ejecutar `py -3 servidor.py` desde esta carpeta.

## Editar la plantilla

Edita [plantilla-correo.html](plantilla-correo.html) y conserva los marcadores `{{saludo}}`, `{{destinatario}}` y `{{fecha}}` donde deba aparecer el texto personalizado. Vuelve a generar el sorteo para ver los cambios. El asunto está en la constante `SUBJECT` de [sorteo.py](sorteo.py).

## Enviar con Outlook clásico

Abre Outlook clásico en Windows y comprueba que la cuenta que vas a usar ya está configurada en el perfil activo. Cierra la consola anterior de Amigo Invisible. Abre PowerShell en la carpeta `python-app` y ejecuta:

```powershell
$env:OUTLOOK_CUENTA = 'tu-correo@ejemplo.com'
$env:ENVIAR_CORREOS = '1'
.\'Abrir Amigo Invisible Python.cmd'
```

Usa en `OUTLOOK_CUENTA` la dirección exacta de la cuenta configurada en Outlook. Genera el sorteo con los datos reales y pulsa **Enviar correos**. Si Outlook muestra un aviso de seguridad, revísalo en Outlook.

La aplicación cuenta los mensajes que Outlook aceptó para envío. Puedes comprobar su estado en la Bandeja de salida y Elementos enviados. Si hay correos sin confirmación, revisa esas carpetas antes de reintentar. En el mismo sorteo se omiten los mensajes que Outlook ya aceptó.

El envío está desactivado por defecto. Para volver a probar, reinicia con `$env:ENVIAR_CORREOS = '0'`. El ejemplo ficticio queda bloqueado también con el envío activado.
