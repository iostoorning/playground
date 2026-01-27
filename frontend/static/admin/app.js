const login = async () => {
  const user = document.getElementById('admin-user').value;
  const pass = document.getElementById('admin-pass').value;
  const fd = new FormData();
  fd.append('username', user);
  fd.append('password', pass);
  const res = await fetch('/admin/login', { method: 'POST', body: fd });
  if (!res.ok) {
    document.getElementById('login-msg').innerText = 'Login failed';
    return;
  }
  const j = await res.json();
  localStorage.setItem('admin_token', j.access_token);
  showPanel();
};

const showPanel = async () => {
  const token = localStorage.getItem('admin_token');
  if (!token) return;
  document.getElementById('login').style.display = 'none';
  document.getElementById('panel').style.display = 'block';
  await loadStatus();
  await loadTables();
};

const logout = () => {
  localStorage.removeItem('admin_token');
  document.getElementById('panel').style.display = 'none';
  document.getElementById('login').style.display = 'block';
};

const authFetch = (url, opts={}) => {
  const token = localStorage.getItem('admin_token');
  opts.headers = Object.assign(opts.headers || {}, { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' });
  return fetch(url, opts);
};

const loadStatus = async () => {
  const res = await authFetch('/admin/status');
  if (!res.ok) { document.getElementById('status').innerText = 'Error'; return; }
  const j = await res.json();
  document.getElementById('status').innerText = JSON.stringify(j, null, 2);
};

const loadTables = async () => {
  const res = await authFetch('/admin/db/tables');
  if (!res.ok) { document.getElementById('tables').innerText = 'Error'; return; }
  const j = await res.json();
  const container = document.getElementById('tables');
  container.innerHTML = '';
  j.forEach(t => {
    const b = document.createElement('button');
    b.innerText = t;
    b.onclick = async () => {
      const r = await authFetch('/admin/db/' + encodeURIComponent(t) + '?limit=50');
      const jr = await r.json();
      document.getElementById('sql-res').innerText = JSON.stringify(jr, null, 2);
    };
    container.appendChild(b);
  });
};

const runSql = async () => {
  const sql = document.getElementById('sql').value;
  const res = await authFetch('/admin/query', { method: 'POST', body: JSON.stringify({ sql }) });
  const j = await res.json();
  document.getElementById('sql-res').innerText = JSON.stringify(j, null, 2);
};

document.getElementById('btn-login').onclick = login;
document.getElementById('btn-logout').onclick = logout;
document.getElementById('btn-run').onclick = runSql;

const createTour = async () => {
  const name = document.getElementById('tour-name').value;
  const distance = document.getElementById('tour-distance').value;
  const desc = document.getElementById('tour-desc').value;
  const res = await authFetch('/admin/tours', { method: 'POST', body: new URLSearchParams({ name, path_distance: distance, description: desc }) });
  if (!res.ok) {
    document.getElementById('create-tour-msg').innerText = 'Create failed';
    return;
  }
  const j = await res.json();
  document.getElementById('create-tour-msg').innerText = 'Created tour id=' + j.tour_id;
  await loadTables();
};

document.getElementById('btn-create-tour').onclick = createTour;

showPanel();
