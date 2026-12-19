// Connects the prototype pages to the backend and adds the AI assistant.
(() => {
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const val = id => $('#' + id)?.value.trim() ?? '';
const page = location.pathname.split('/').pop() || 'index.html';
const go = p => location.href = p;

async function api(url, method = 'GET', body) {
  const r = await fetch('/api/' + url, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body && JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || 'Something went wrong');
  return d;
}
const safe = fn => async (...a) => { try { await fn(...a); } catch (e) { alert(e.message); } };

// Form handlers run in the capture phase, so they replace the demo handlers in each page
const dash = role => go(role + '-dashboard.html');
const signIn = (role, p) => async () => { await api('login', 'POST', { role, email: val(p + 'Email'), password: val(p + 'Password') }); dash(role); };
const bookIt = async doctor_id => {
  await api('appointments', 'POST', { doctor_id, date: val('aptDate'), time: val('aptTime'), reason: val('aptReason') });
  alert('Appointment requested. It is pending until the doctor confirms.'); dash('patient');
};
let chosen = null;
const forms = {
  patientRegForm: async () => {
    if (val('pRegPassword') !== val('pRegConfirm')) throw new Error('Passwords do not match');
    await api('register', 'POST', { role: 'patient', name: val('pRegName'), email: val('pRegEmail'), password: val('pRegPassword') }); dash('patient');
  },
  doctorRegForm: async () => {
    await api('register', 'POST', { role: 'doctor', name: val('dRegName'), email: val('dRegEmail'), password: val('dRegPassword'),
      specialization: val('dRegSpec'), license: val('dRegLicense'), phone: val('dRegContact') }); dash('doctor');
  },
  patientLoginForm: signIn('patient', 'pLogin'),
  doctorLoginForm: signIn('doctor', 'dLogin'),
  appointmentForm: () => bookIt(page === 'index.html' ? val('aptDoctor') : chosen),
  profileForm: async () => { await api('me', 'PUT', { name: val('profName'), phone: val('profPhone'), address: val('profAddress'), dob: val('profDob') }); alert('Profile updated'); },
  doctorProfileForm: async () => { await api('me', 'PUT', { name: val('docName'), phone: val('docContact'), experience: val('docExp') }); alert('Profile updated'); },
  availabilityForm: async () => { await api('slots', 'POST', { time: val('slotTime'), duration: val('slotDuration') }); $('#availabilityForm').reset(); await showSlots(); }
};
document.addEventListener('submit', e => {
  const fn = forms[e.target.id];
  if (fn) { e.preventDefault(); e.stopImmediatePropagation(); safe(fn)(); }
}, true);
document.addEventListener('click', e => {
  if (e.target.closest(`button[onclick*="'index.html'"], a.dropdown-item[href="index.html"]`)) {
    e.preventDefault(); e.stopImmediatePropagation(); safe(async () => { await api('logout', 'POST', {}); go('index.html'); })();
  }
}, true);

const badge = s => `<span class="badge bg-${{ Confirmed: 'success', Pending: 'warning text-dark', Completed: 'secondary', Cancelled: 'danger' }[s]}">${s}</span>`;
const btn = (label, call) => `<button class="btn btn-sm btn-outline-primary me-1" onclick="${call}">${label}</button>`;
const open = a => a.status === 'Pending' || a.status === 'Confirmed';
const stats = list => $$('.card h3.card-title').forEach((h, i) => { if (list[i]) { h.textContent = list[i][0]; h.nextElementSibling.textContent = list[i][1]; } });
let me, apts = [];

window.setStatus = safe(async (id, status) => {
  if (status === 'Cancelled' && !confirm('Cancel this appointment?')) return;
  await api('appointments/' + id, 'PATCH', { status }); await load();
});
window.reschedule = safe(async id => {
  const date = prompt('New date (YYYY-MM-DD):'); if (!date) return;
  const time = prompt('New time (HH:MM, 24-hour):'); if (!time) return;
  await api('appointments/' + id, 'PATCH', { date, time }); await load();
});
window.prescribe = safe(async id => {
  const text = prompt('Prescription (medicine, dose, duration):'); if (!text) return;
  await api('prescriptions', 'POST', { appointment_id: id, text }); await load();
});
window.download = safe(async id => {
  const p = (await api('prescriptions')).find(x => x.id === id);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([`Prescription #${p.id}\nPatient: ${p.patient}\nDoctor: ${p.doctor}\nDate: ${p.created}\n\n${p.text}\n`]));
  a.download = `prescription-${p.id}.txt`; a.click();
});
window.removeSlot = safe(async id => { if (confirm('Remove this slot?')) { await api('slots/' + id, 'DELETE'); await showSlots(); } });

async function showSlots() {
  const list = await api('slots');
  $('#availability .row.mt-3').innerHTML = list.map(s => `<div class="col-md-6"><div class="card"><div class="card-body">
    <h5>${esc(s.time)}</h5><p>${s.duration} minutes</p>${btn('Remove', `removeSlot(${s.id})`)}</div></div></div>`).join('')
    || '<p class="text-muted">No slots set, so patients can book any time from 08:00 to 17:00.</p>';
}

async function load() {
  apts = await api('appointments');
  const scripts = await api('prescriptions');
  const patient = me.role === 'patient';
  $('.navbar .dropdown-toggle').innerHTML = `<i class="fas fa-user me-2"></i> ${esc(me.name)}`;
  $('#profile h5').textContent = me.name;
  $('#profile small').textContent = patient ? me.email : me.specialization;
  $('#appointments tbody').innerHTML = apts.map(a => {
    const chat = btn('Chat', `location.href='telemedicine.html?id=${a.id}'`);
    let actions = '';
    if (open(a)) actions = chat + (patient ? btn('Reschedule', `reschedule(${a.id})`)
      : a.status === 'Pending' ? btn('Confirm', `setStatus(${a.id},'Confirmed')`)
      : btn('Complete', `setStatus(${a.id},'Completed')`)) + btn('Cancel', `setStatus(${a.id},'Cancelled')`);
    if (!patient && ['Confirmed', 'Completed'].includes(a.status)) actions += btn('Prescribe', `prescribe(${a.id})`);
    return `<tr><td title="${esc(a.reason)}">${esc(a.other)}</td><td>${esc(a.date)}</td><td>${esc(a.time)}</td>
      ${patient ? '' : '<td>Video Call</td>'}<td>${badge(a.status)}</td><td>${actions}</td></tr>`;
  }).join('') || '<tr><td colspan="6">No appointments yet.</td></tr>';
  const count = s => apts.filter(a => a.status === s).length;
  if (patient) {
    stats([[apts.filter(open).length, 'Upcoming'], [count('Completed'), 'Completed'], [count('Pending'), 'Awaiting Confirmation']]);
    $('#prescriptions .row:last-child').innerHTML = scripts.map(p => `<div class="col-md-6"><div class="card"><div class="card-body">
      <h5>Prescription #${p.id}</h5><p>${esc(p.text)}</p><p>${esc(p.doctor)} on ${p.created}</p>${btn('Download', `download(${p.id})`)}</div></div></div>`).join('')
      || '<p class="text-muted">No prescriptions yet.</p>';
  } else {
    stats([[new Set(apts.filter(open).map(a => a.patient_id)).size, 'Active Patients'], [count('Completed'), 'Consultations'],
      [(await api('slots')).length, 'Availability Slots'], [count('Pending'), 'Pending Requests']]);
    $('#consultations .list-group').innerHTML = apts.filter(a => a.status === 'Completed').map(a =>
      `<div class="list-group-item"><h6>Patient: ${esc(a.other)}</h6><p class="mb-0">${esc(a.date)}: ${esc(a.reason)}</p></div>`).join('');
    $('#consultations > .row:last-child .col-12').innerHTML = '<h5>Recent Prescriptions</h5>' +
      scripts.slice(0, 5).map(p => `<p>${esc(p.patient)}: ${esc(p.text)}</p>`).join('');
  }
}

async function initDashboard() {
  me = await api('me');
  const fields = me.role === 'patient' ? { profName: 'name', profDob: 'dob', profPhone: 'phone', profAddress: 'address' }
    : { docName: 'name', docSpec: 'specialization', docLicense: 'license', docContact: 'phone', docEmail: 'email', docExp: 'experience' };
  for (const [id, key] of Object.entries(fields)) $('#' + id).value = me[key];
  ['docSpec', 'docLicense', 'docEmail'].forEach(id => $('#' + id)?.setAttribute('disabled', ''));
  if (me.role === 'doctor') await showSlots();
  await load();
}

async function initBooking() {
  const docs = await api('doctors');
  if ($('#aptDoctor')) $('#aptDoctor').innerHTML = '<option value="">Choose a doctor</option>' +
    docs.map(d => `<option value="${d.id}">${esc(d.name)} - ${esc(d.specialization)} (RM ${d.fee})</option>`).join('');
  if ($('#doctorList')) $('#doctorList').innerHTML = docs.map(d => `<div class="col-md-6 col-lg-4 doctor-item" data-id="${d.id}"
    data-name="${esc(d.name)}" data-specialty="${esc(d.specialization)}" data-fee="RM ${d.fee}"><div class="doctor-card" onclick="selectDoctor(this)">
    <div class="card h-100"><div class="card-body"><h5>${esc(d.name)}</h5><small class="text-muted">${esc(d.specialization)}</small>
    <p class="text-primary fw-bold mb-0">RM ${d.fee}</p></div></div></div></div>`).join('');
  const original = window.selectDoctor;
  if (original) window.selectDoctor = card => { chosen = card.closest('.doctor-item').dataset.id; original(card); };
}

async function initConsult() {
  me = await api('me');
  apts = await api('appointments');
  const id = +new URLSearchParams(location.search).get('id');
  const a = apts.find(x => x.id === id) || apts.find(open);
  const box = $('#chatMessages');
  $('#history .list-group').innerHTML = apts.filter(x => x.status === 'Completed').map(x =>
    `<div class="list-group-item"><h6>${esc(x.other)}: ${esc(x.date)}</h6><p class="mb-0">${esc(x.reason)}</p></div>`).join('');
  const names = $$('#consult .card h6');
  const patient = me.role === 'patient';
  names[0].textContent = patient ? me.name : a?.other ?? '-';
  names[1].textContent = patient ? a?.other ?? '-' : me.name;
  $$('#consult .card small').forEach((s, i) => s.textContent = i ? '' : a ? `Appointment: ${a.date} ${a.time}` : 'No open appointment');
  $$('#consult .card .badge').forEach(b => b.remove());
  $('#videoContainer small').textContent = 'Video is not connected yet. Use the chat below.';
  $('#videoContainer .spinner-border')?.remove(); $('.video-overlay')?.remove();
  const draw = list => box.innerHTML = list.map(m => `<div class="list-group-item ${m.sender_id === me.id ? 'bg-primary text-white' : ''}">
    <small>${esc(m.name)} (${m.created}):</small> ${esc(m.text)}</div>`).join('');
  const url = a && `appointments/${a.id}/messages`;
  window.sendMessage = safe(async () => {
    const text = val('chatInput'); if (!a) throw new Error('Book an appointment first'); if (!text) return;
    draw(await api(url, 'POST', { text })); $('#chatInput').value = ''; box.scrollTop = box.scrollHeight;
  });
  window.endCall = () => dash(me.role);
  draw(a ? await api(url) : []);
  if (a) setInterval(async () => draw(await api(url)), 4000);
}

function initAssistant() {
  document.body.insertAdjacentHTML('beforeend', `
  <button id="aiOpen" class="btn btn-dark rounded-pill shadow" style="position:fixed;right:20px;bottom:20px;z-index:2000">
    <i class="fas fa-robot me-2"></i>Ask AI</button>
  <div id="aiBox" class="card shadow" hidden style="position:fixed;right:20px;bottom:70px;width:min(360px,calc(100vw - 40px));z-index:2000">
    <div class="card-header bg-dark text-white">TeleMed Assistant <small class="d-block">Not medical advice. Messages may be processed by an AI service.</small></div>
    <div id="aiLog" class="card-body overflow-auto" style="height:min(320px,50vh)"></div>
    <div class="input-group p-2"><input id="aiIn" class="form-control" maxlength="1000" placeholder="How do I book?"><button id="aiSend" class="btn btn-dark">Send</button></div>
  </div>`);
  const history = [], log = $('#aiLog');
  const say = (role, text) => {
    const html = esc(text).replace(/\b(index|book-appointment|patient-dashboard|doctor-dashboard|telemedicine)\.html\b/g, '<a href="$&">$&</a>');
    log.insertAdjacentHTML('beforeend', `<div class="p-2 mb-2 rounded ${role === 'user' ? 'bg-primary text-white ms-4' : 'bg-light text-dark me-4'}" style="white-space:pre-wrap">${html}</div>`);
    log.scrollTop = log.scrollHeight;
  };
  say('assistant', 'Hi! I can help you book, find the right specialist or use your dashboard.');
  let busy = false;
  const send = async () => {
    const text = val('aiIn'); if (!text || busy) return;
    busy = true; $('#aiIn').value = ''; say('user', text); history.push({ role: 'user', content: text });
    try {
      const { reply } = await api('assistant', 'POST', { messages: history.slice(-9) });
      say('assistant', reply); history.push({ role: 'assistant', content: reply });
    } catch (e) { say('assistant', e.message); history.pop(); }
    busy = false;
  };
  $('#aiOpen').onclick = () => { $('#aiBox').hidden = !$('#aiBox').hidden; $('#aiIn').focus(); };
  $('#aiSend').onclick = send;
  $('#aiIn').onkeydown = e => { if (e.key === 'Enter') send(); };
}

initAssistant();
if (page.endsWith('dashboard.html')) safe(initDashboard)();
else if (page === 'telemedicine.html') initConsult().catch(e => { alert(e.message); go('index.html'); });
else safe(initBooking)();
})();
