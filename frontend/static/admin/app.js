const el = (id) => document.getElementById(id)

function setMsg(id, text, kind) {
  const n = el(id)
  if (!n) return
  n.textContent = text || ''
  n.className = 'msg' + (kind ? ' ' + kind : '')
}

function getToken() {
  return localStorage.getItem('admin_token')
}

function setToken(t) {
  localStorage.setItem('admin_token', t)
}

function clearToken() {
  localStorage.removeItem('admin_token')
}

async function authFetch(url, opts = {}) {
  const token = getToken()
  const headers = Object.assign({}, opts.headers || {}, { Authorization: 'Bearer ' + token })
  return fetch(url, Object.assign({}, opts, { headers }))
}

async function login() {
  setMsg('login-msg', '', '')
  const user = el('admin-user').value
  const pass = el('admin-pass').value
  const fd = new FormData()
  fd.append('username', user)
  fd.append('password', pass)

  const res = await fetch('/admin/login', { method: 'POST', body: fd })
  if (!res.ok) {
    setMsg('login-msg', 'Login failed', 'err')
    return
  }
  const j = await res.json()
  setToken(j.access_token)
  await showPanel()
}

function logout() {
  clearToken()
  el('panel').style.display = 'none'
  el('login').style.display = 'block'
  el('btn-logout').style.display = 'none'
}

async function showPanel() {
  const token = getToken()
  if (!token) return

  el('login').style.display = 'none'
  el('panel').style.display = 'block'
  el('btn-logout').style.display = 'inline-block'

  await Promise.allSettled([loadStatus(), loadTables()])
}

function renderStatusCards(j) {
  const c = el('status-cards')
  c.innerHTML = ''

  const items = [
    { k: 'Время работы', v: formatUptime(j.uptime_seconds), icon: '⏱️', desc: 'секунд' },
    { k: 'Водители', v: j.drivers, icon: '🚗', desc: 'зарегистрировано' },
    { k: 'Клиенты', v: j.customers, icon: '👥', desc: 'активных' },
    { k: 'Активные туры', v: j.active_tours, icon: '🎯', desc: 'в процессе' },
    { k: 'Токены', v: j.tokens, icon: '🔑', desc: 'активных сессий' },
  ]

  items.forEach((it) => {
    const d = document.createElement('div')
    d.className = 'metric-card'
    d.innerHTML = `
      <div class="metric-icon">${it.icon}</div>
      <div class="metric-content">
        <div class="metric-value">${it.v ?? '—'}</div>
        <div class="metric-label">${it.k}</div>
        <div class="metric-desc">${it.desc}</div>
      </div>
    `
    c.appendChild(d)
  })
}

function formatUptime(seconds) {
  if (!seconds) return '0'

  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const secs = seconds % 60

  if (hours > 0) {
    return `${hours}ч ${minutes}м`
  } else if (minutes > 0) {
    return `${minutes}м ${secs}с`
  } else {
    return `${secs}с`
  }
}

async function loadStatus() {
  const res = await authFetch('/admin/status')
  if (!res.ok) {
    el('status').innerText = 'Error'
    el('status-cards').innerText = 'Error'
    return
  }
  const j = await res.json()
  renderStatusCards(j)
  el('status').innerText = JSON.stringify(j, null, 2)
}

async function loadTables() {
  const res = await authFetch('/admin/db/tables')
  const container = el('tables')
  if (!res.ok) {
    container.innerText = 'Error'
    return
  }
  const j = await res.json()
  container.innerHTML = ''
  j.forEach((t) => {
    const b = document.createElement('button')
    b.className = 'pill'
    b.innerText = t
    b.onclick = async () => {
      setMsg('create-tour-msg', '', '')
      const r = await authFetch('/admin/db/' + encodeURIComponent(t) + '?limit=50')
      const jr = await r.json()
      el('sql-res').innerText = JSON.stringify(jr, null, 2)
    }
    container.appendChild(b)
  })
}

async function runSql() {
  const sql = el('sql').value
  const res = await authFetch('/admin/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sql }),
  })
  const j = await res.json()
  el('sql-res').innerText = JSON.stringify(j, null, 2)
}

async function createTour() {
  setMsg('create-tour-msg', '', '')

  const name = el('tour-name').value
  const distance = el('tour-distance').value
  const desc = el('tour-desc').value

  const body = new URLSearchParams({
    name,
    path_distance: distance,
    description: desc,
  })

  const res = await authFetch('/admin/tours', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: body.toString(),
  })

  if (!res.ok) {
    setMsg('create-tour-msg', 'Create failed: ' + (await res.text()), 'err')
    return
  }

  const j = await res.json()
  setMsg('create-tour-msg', 'Создан тур id=' + j.tour_id, 'ok')
  await loadTables()
}

el('btn-login').onclick = login
el('btn-logout').onclick = logout
el('btn-run').onclick = runSql
el('btn-create-tour').onclick = createTour

showPanel()
