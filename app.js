const get = id => document.getElementById(id);
const form = get('form');
const rows = get('people');
const pairs = get('pairs');
const status = get('status');
const send = get('send');
let nextPair = 0;
let enabled = false;
let result;
let busy = false;

function el(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function invalidate() {
  result = undefined;
  get('result').hidden = true;
  get('email').removeAttribute('src');
  status.textContent = '';
}

function addPerson(values = []) {
  const id = crypto.randomUUID().replaceAll('-', '');
  const row = el('div');
  row.className = 'person';
  row.dataset.id = id;
  for (const [i, title] of ['Nombre', 'Apellidos', 'Correo electrónico'].entries()) {
    const label = el('label', title);
    const input = el('input');
    input.type = i === 2 ? 'email' : 'text';
    input.maxLength = i === 2 ? 254 : 100;
    input.required = true;
    input.value = values[i] ?? '';
    label.append(input);
    row.append(label);
  }
  const remove = el('button', 'Quitar');
  remove.type = 'button';
  remove.className = 'secondary';
  remove.setAttribute('aria-label', 'Quitar participante');
  remove.onclick = () => { row.remove(); refreshPairs(); invalidate(); };
  row.append(remove);
  rows.append(row);
  return row;
}

function people() {
  return [...rows.children].map(row => {
    const [first, last, email] = [...row.querySelectorAll('input')].map(input => input.value.trim());
    return { id: row.dataset.id, first, last, email };
  });
}

function refreshPairs() {
  const participants = people();
  for (const select of pairs.querySelectorAll('select')) {
    const previous = select.value;
    select.replaceChildren(new Option('Selecciona una persona', ''));
    for (const person of participants) select.add(new Option(person.first + ' ' + person.last + ' · ' + person.email, person.id));
    if (participants.some(person => person.id === previous)) select.value = previous;
  }
}

function addPair(values = []) {
  const row = el('div');
  row.className = 'pair';
  const title = el('strong', 'Pareja ' + (++nextPair));
  row.append(title);
  for (const labelText of ['Primera persona', 'Segunda persona']) {
    const label = el('label', labelText);
    const select = el('select');
    select.required = true;
    label.append(select);
    row.append(label);
  }
  const remove = el('button', 'Quitar');
  remove.type = 'button';
  remove.className = 'secondary';
  remove.setAttribute('aria-label', 'Quitar ' + title.textContent);
  remove.onclick = () => { row.remove(); invalidate(); };
  row.append(remove);
  pairs.append(row);
  refreshPairs();
  values.forEach((value, i) => { row.querySelectorAll('select')[i].value = value; });
}

function paint(node, hue) {
  if (typeof hue === 'number') node.style.backgroundColor = 'hsl(' + hue + ' 64% 85%)';
}

function step(second) {
  get('participants').hidden = second;
  get('settings').hidden = !second;
}

async function api(path, data) {
  const response = await fetch('/api/' + path, data === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  });
  const reply = await response.json();
  if (!response.ok) throw new Error(reply.error);
  return reply;
}

function display() {
  const table = get('assignments');
  table.replaceChildren();
  for (const { giver, recipient } of result.audit) {
    const row = table.insertRow();
    for (const { code, hue } of [giver, recipient]) {
      const badge = el('span', code);
      badge.className = 'identifier';
      paint(badge, hue);
      row.insertCell().append(badge);
    }
  }
  get('audit').textContent = result.valid
    ? result.audit.length + ' personas. Cada una regala y recibe una vez. No hay autorregalos ni cruces entre parejas.'
    : 'El reparto no pasó la comprobación.';
  get('mail-info').textContent = 'Asunto: ' + result.subject;
  get('email').src = '/vista-previa/' + result.id;
  send.hidden = !enabled || result.demo || !result.valid;
  send.textContent = 'Enviar correos';
  get('result').hidden = false;
}

get('add').onclick = () => { addPerson().querySelector('input').focus(); invalidate(); };
get('pair').onclick = () => { addPair(); invalidate(); pairs.lastElementChild.querySelector('select').focus(); };
get('next').onclick = () => {
  if (rows.children.length < 2) { status.textContent = 'Añade al menos dos participantes.'; return; }
  for (const input of rows.querySelectorAll('input')) if (!input.reportValidity()) return;
  refreshPairs();
  status.textContent = '';
  step(true);
  get('date').focus();
};
get('back').onclick = () => { step(false); get('next').focus(); };
form.addEventListener('input', invalidate);
get('demo').onclick = () => {
  if (people().some(person => person.first || person.last || person.email) &&
      !confirm('¿Sustituir los participantes y las parejas por el ejemplo?')) return;
  invalidate();
  rows.replaceChildren();
  pairs.replaceChildren();
  nextPair = 0;
  const ids = [
    ['Lucía', 'Martín', 'lucia@example.test'],
    ['Diego', 'Ruiz', 'diego@example.test'],
    ['Nora', 'Vega', 'nora@example.test'],
    ['Álvaro', 'Díaz', 'alvaro@example.test']
  ].map(values => addPerson(values).dataset.id);
  addPair(ids.slice(0, 2));
  addPair(ids.slice(2));
  const today = new Date();
  get('date').value = (today.getFullYear() + Number(today.getMonth() === 11 && today.getDate() > 25)) + '-12-25';
  step(true);
  form.requestSubmit();
};
form.onsubmit = async event => {
  event.preventDefault();
  if (busy || get('settings').hidden) return;
  invalidate();
  busy = true;
  form.inert = true;
  try {
    result = await api('draw', {
      people: people(), date: get('date').value,
      pairs: [...pairs.children].map(row => [...row.querySelectorAll('select')].map(select => select.value))
    });
    display();
    status.textContent = !enabled || result.demo ? 'Sorteo de prueba generado. No se ha enviado ningún correo.' : 'Sorteo generado. Revisa los correos antes de enviarlos.';
  } catch (error) { status.textContent = error.message; }
  finally { busy = false; form.inert = false; }
};
send.onclick = async () => {
  if (busy || !result || !confirm('¿Enviar los correos pendientes del sorteo mostrado?')) return;
  busy = true;
  form.inert = true;
  send.disabled = true;
  status.textContent = 'Enviando mediante Outlook… Si aparece un aviso, revísalo en Outlook.';
  try {
    const { sent, pending } = await api('send', { id: result.id });
    status.textContent = pending.length
      ? 'Confirmados: ' + sent + '. Sin confirmación: ' + pending.join(', ') + '. Revisa la Bandeja de salida y Elementos enviados de Outlook antes de reintentar.'
      : 'Outlook recibió los ' + sent + ' correos.';
    send.hidden = pending.length === 0;
    send.textContent = 'Reintentar pendientes';
  } catch (error) { status.textContent = error.message; }
  finally { busy = false; form.inert = false; send.disabled = false; }
};

addPerson();
addPerson();
api('config').then(config => {
  enabled = config.enabled;
  get('mode').textContent = enabled ? 'Envío habilitado' : 'Modo de prueba';
  if (result) display();
}).catch(error => { get('mode').textContent = 'Configuración no disponible'; status.textContent = error.message; });


