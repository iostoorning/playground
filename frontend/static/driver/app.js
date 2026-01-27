async function fetchTours() {
  const sel = document.getElementById('tourSelect');
  sel.innerHTML = '<option>Loading...</option>';
  try {
    const r = await fetch('/tours');
    if (!r.ok) throw new Error('Failed to load tours');
    const tours = await r.json();
    sel.innerHTML = '';
    tours.forEach(t => {
      const o = document.createElement('option');
      o.value = t.tour_id;
      o.textContent = `${t.tour_id} — ${t.name}`;
      sel.appendChild(o);
    });
  } catch (e) {
    sel.innerHTML = `<option>Error loading</option>`;
    showResult('Error loading tours: ' + e.message);
  }
}

function showResult(msg) {
  const out = document.getElementById('result');
  out.textContent = typeof msg === 'string' ? msg : JSON.stringify(msg, null, 2);
}

async function createOffer() {
  let driverId = document.getElementById('driverId').value.trim();
  // try to auto-fill from token if missing
  if (!driverId) {
    const token = localStorage.getItem('token');
    if (token) {
      try {
        const m = await fetch('/me', { headers: { 'Authorization': 'Bearer ' + token } });
        if (m.ok) {
          const j = await m.json();
          if (j.user_type === 'driver') {
            driverId = String(j.user_ref_id);
            document.getElementById('driverId').value = driverId;
            document.getElementById('driverId').disabled = true;
          }
        }
      } catch (e) {
        // ignore
      }
    }
  }
  if (!driverId) return showResult('Please enter your driver_id');
  const tourId = document.getElementById('tourSelect').value;
  const meetingTime = document.getElementById('meetingTime').value || '12:00';
  const meetingPlace = document.getElementById('meetingPlace').value || 'Station';
  const price = document.getElementById('price').value || '0.00';
  const seats = document.getElementById('seats').value || '1';

  const form = new URLSearchParams();
  form.append('tour_id', tourId);
  form.append('meeting_time', meetingTime);
  form.append('meeting_place', meetingPlace);
  form.append('price', price);
  form.append('seats', seats);

  try {
    const headers = { 'Content-Type': 'application/x-www-form-urlencoded' };
    const token = localStorage.getItem('token');
    if (token) headers['Authorization'] = 'Bearer ' + token;
    const r = await fetch(`/drivers/${encodeURIComponent(driverId)}/offers`, {
      method: 'POST',
      headers,
      body: form.toString()
    });
    const text = await r.text();
    let data;
    try { data = JSON.parse(text); } catch { data = text; }
    if (!r.ok) throw new Error(JSON.stringify(data));
    showResult(data);
  } catch (e) {
    showResult('Create offer failed: ' + e.message);
  }
}

document.getElementById && document.addEventListener('DOMContentLoaded', () => {
  fetchTours();
  document.getElementById('createBtn').addEventListener('click', createOffer);
  // try to auto-fill driver id on load
  (async function init() {
    const token = localStorage.getItem('token');
    if (!token) return;
    try {
      const m = await fetch('/me', { headers: { 'Authorization': 'Bearer ' + token } });
      if (!m.ok) return;
      const j = await m.json();
      if (j.user_type === 'driver') {
        document.getElementById('driverId').value = String(j.user_ref_id);
        document.getElementById('driverId').disabled = true;
      }
    } catch (e) {
      // ignore
    }
  })();
});
