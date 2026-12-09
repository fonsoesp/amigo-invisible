import logging

logger = logging.getLogger("amigo_invisible.outlook")


class OutlookError(Exception):
    """Outlook is unavailable or the selected account cannot be used."""


def log_failure(stage, exc, code=None):
    info = getattr(exc, "excepinfo", None)
    logger.error(
        "Outlook: etapa=%s codigo=%s tipo=%s hresult=%s codigo_com=%s",
        stage, code or "-", type(exc).__name__, getattr(exc, "hresult", None),
        info[5] if isinstance(info, tuple) and len(info) > 5 else None,
    )


def set_sender(mail, account, address, pythoncom):
    try:
        mail.SendUsingAccount = account
    except (AttributeError, pythoncom.com_error):
        # SendUsingAccount is an object reference in Outlook's COM interface.
        dispatch = mail._oleobj_
        property_id = dispatch.GetIDsOfNames(0, "SendUsingAccount")
        dispatch.Invoke(property_id, 0, pythoncom.DISPATCH_PROPERTYPUTREF, False, account._oleobj_)
    selected = mail.SendUsingAccount
    if selected is None or str(selected.SmtpAddress).strip().casefold() != address:
        raise OutlookError("Outlook no confirmó la cuenta remitente.")


def send_batch(account_address, subject, emails, accepted):
    try:
        import pythoncom
        from win32com.client import Dispatch
    except ImportError as exc:
        log_failure("cargar_pywin32", exc)
        raise OutlookError("No se pudo cargar pywin32. Instala las dependencias en Windows.") from exc

    stage = "inicializar_com"
    initialized = False
    outlook = accounts = account = candidate = mail = None
    address = account_address.casefold()
    try:
        pythoncom.CoInitialize()
        initialized = True
        stage = "conectar"
        logger.info("Conectando con Outlook clásico")
        outlook = Dispatch("Outlook.Application")
        stage = "buscar_cuenta"
        accounts = outlook.Session.Accounts
        logger.info("Cuentas disponibles en el perfil: %d", accounts.Count)
        for index in range(1, accounts.Count + 1):
            candidate = accounts.Item(index)
            if str(candidate.SmtpAddress).strip().casefold() == address:
                account = candidate
                break
        if account is None:
            raise OutlookError("Outlook clásico no encontró la cuenta configurada en OUTLOOK_CUENTA.")
        logger.info("Cuenta de Outlook validada")

        for code, (recipient, html) in emails.items():
            stage = "crear_mensaje"
            try:
                mail = outlook.CreateItem(0)
                stage = "seleccionar_remitente"
                set_sender(mail, account, address, pythoncom)
                stage = "preparar_mensaje"
                mail.Recipients.Add(recipient)
                mail.Subject = subject
                mail.HTMLBody = html
                stage = "enviar"
                logger.info("Entregando mensaje a Outlook: codigo=%s", code)
                mail.Send()
                accepted.add(code)
                logger.info("Outlook aceptó el mensaje: codigo=%s", code)
            except (pythoncom.com_error, AttributeError, OutlookError) as exc:
                log_failure(stage, exc, code)
            finally:
                mail = None
    except (pythoncom.com_error, AttributeError, OutlookError) as exc:
        log_failure(stage, exc)
        if isinstance(exc, OutlookError):
            raise
        raise OutlookError("No se pudo acceder al perfil de Outlook clásico. Consulta los logs.") from exc
    finally:
        mail = candidate = account = accounts = outlook = None
        if initialized:
            pythoncom.CoUninitialize()
