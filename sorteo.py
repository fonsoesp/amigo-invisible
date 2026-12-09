import re
import secrets
from datetime import date
from html import escape
from pathlib import Path
from random import SystemRandom
from uuid import uuid4

RANDOM = SystemRandom()
TEMPLATE = Path(__file__).with_name("plantilla-correo.html")
SUBJECT = "Amigo invisible · Tu asignación"
EMAIL = re.compile(r'[^\s@<>,;:"\\]+@[^\s@<>,;:"\\]+\.[^\s@<>,;:"\\]+')
WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def shuffled(items):
    items = list(items)
    RANDOM.shuffle(items)
    return items


def assign(ids, partners):
    options = {
        giver: shuffled(other for other in ids if other not in (giver, partners.get(giver)))
        for giver in ids
    }
    owners = {}

    def find_recipient(giver, visited):
        for recipient in options[giver]:
            if recipient in visited:
                continue
            visited.add(recipient)
            if recipient not in owners or find_recipient(owners[recipient], visited):
                owners[recipient] = giver
                return True
        return False

    for giver in shuffled(ids):
        if not find_recipient(giver, set()):
            raise ValueError("No hay un reparto posible con estos participantes e incompatibilidades.")
    return [(giver, recipient) for recipient, giver in owners.items()]


def field(person, key):
    value = person.get(key)
    return value.strip() if isinstance(value, str) else ""


def validate(data):
    people, pairs, day = data.get("people"), data.get("pairs"), data.get("date")
    if not isinstance(people, list) or not 2 <= len(people) <= 200 or not isinstance(pairs, list):
        raise ValueError("Introduce entre 2 y 200 participantes y revisa las parejas.")
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Introduce una fecha de entrega válida.")
    try:
        delivery = date.fromisoformat(day)
    except ValueError:
        raise ValueError("La fecha de entrega no es válida.") from None

    participants = {}
    addresses = set()
    for person in people:
        if not isinstance(person, dict):
            raise ValueError("Revisa los datos de los participantes.")
        identifier = field(person, "id")
        first, last, email = (field(person, key) for key in ("first", "last", "email"))
        if (not re.fullmatch(r"[a-f0-9]{32}", identifier) or identifier in participants
                or not 1 <= len(first) <= 100 or not 1 <= len(last) <= 100
                or re.search(r"[\r\n]", first + last)
                or len(email) > 254 or not EMAIL.fullmatch(email)):
            raise ValueError("Completa el nombre, los apellidos y un correo válido de cada participante.")
        if email.casefold() in addresses:
            raise ValueError("Cada participante debe tener un correo distinto.")
        addresses.add(email.casefold())
        participants[identifier] = (first, last, email)

    partners = {}
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(item, str) for item in pair):
            raise ValueError("Revisa las parejas.")
        a, b = pair
        if a == b or a not in participants or b not in participants or a in partners or b in partners:
            raise ValueError("Selecciona dos personas distintas por pareja. Cada persona puede estar en una sola pareja.")
        partners.update({a: b, b: a})
    return participants, pairs, partners, delivery


def create_round(data):
    people, pairs, partners, day = validate(data)
    assignments = assign(people, partners)
    ids = set(people)
    valid = (len(assignments) == len(ids)
             and {giver for giver, _ in assignments} == ids
             and {recipient for _, recipient in assignments} == ids
             and all(recipient not in (giver, partners.get(giver)) for giver, recipient in assignments))

    codes = {}
    issued = set()
    for identifier in people:
        code = secrets.token_hex(4).upper()
        while code in issued:
            code = secrets.token_hex(4).upper()
        issued.add(code)
        codes[identifier] = code

    colors = {}
    for index, (a, b) in enumerate(shuffled(pairs)):
        colors[a] = colors[b] = (index * 137.508) % 360

    def badge(identifier):
        return {"code": codes[identifier], "hue": colors.get(identifier)}

    audit = [{"giver": badge(giver), "recipient": badge(recipient)}
             for giver, recipient in shuffled(assignments)]
    delivery = f"{WEEKDAYS[day.weekday()]}, {day.day} de {MONTHS[day.month - 1]} de {day.year}"
    template = TEMPLATE.read_text(encoding="utf-8-sig")

    def render(first, recipient):
        values = {"saludo": first, "destinatario": recipient, "fecha": delivery}
        return re.sub(r"\{\{(saludo|destinatario|fecha)\}\}",
                      lambda match: escape(values[match[1]]), template)

    emails = {codes[giver]: (people[giver][2], render(people[giver][0], " ".join(people[recipient][:2])))
              for giver, recipient in assignments}
    demo = data.get("demo") is True or any(
        re.search(r"(?:\.(?:test|example|invalid|localhost)|@example\.(?:com|net|org))$", person[2], re.I)
        for person in people.values()
    )
    return {
        "id": uuid4().hex,
        "audit": audit,
        "valid": valid,
        "subject": SUBJECT,
        "demo": demo,
        "preview": render("Lucía", "Álvaro Díaz"),
        "emails": emails,
        "sent": set(),
    }
