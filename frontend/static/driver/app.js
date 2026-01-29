const LS = {
  token: 'token',
}

const el = (id) => document.getElementById(id)

function setMsg(text, kind) {
  const msg = el('msg')
  msg.textContent = text || ''
  msg.className = 'msg' + (kind ? ' ' + kind : '')
}

function safeText(v) {
  return v == null ? '' : String(v)
}

function formatPrice(v) {
  const n = Number(v)
  if (!Number.isFinite(n)) return String(v)
  return n.toFixed(0)
}

let TOURS = []
let ALL_OFFERS = []

function getDriverId() {
  return el('driverId').value.trim()
}

function setDriverId(id, lock) {
  if (!id) return
  el('driverId').value = String(id)
  if (lock) el('driverId').disabled = true
}

async function loadMe() {
  const token = localStorage.getItem(LS.token)
  if (!token) return
  try {
    const m = await fetch('/me', { headers: { Authorization: 'Bearer ' + token } })
    if (!m.ok) return
    const j = await m.json()
    if (j.user_type === 'driver' && j.user_ref_id != null) {
      setDriverId(j.user_ref_id, true)
    }
  } catch {
    // ignore
  }
}

function renderTourInfo() {
  const tourId = Number(el('tourSelect').value)
  const t = TOURS.find((x) => Number(x.tour_id) === tourId)
  if (!t) {
    el('tourInfo').textContent = ''
    return
  }
  const parts = []
  if (t.path_distance != null && t.path_distance !== '') parts.push(`Дистанция: ${t.path_distance} км`)
  if (t.description) parts.push(String(t.description))
  el('tourInfo').textContent = parts.join(' • ')
}

async function fetchTours() {
  const sel = el('tourSelect')
  sel.innerHTML = '<option>Загрузка...</option>'
  try {
    const r = await fetch('/tours')
    if (!r.ok) throw new Error(await r.text())
    TOURS = await r.json()
    if (!Array.isArray(TOURS)) TOURS = []

    sel.innerHTML = ''
    TOURS.forEach((t) => {
      const o = document.createElement('option')
      o.value = t.tour_id
      const distance = t.path_distance != null && t.path_distance !== '' ? ` • ${t.path_distance}км` : ''
      o.textContent = `${t.tour_id} — ${t.name || 'Tour'}${distance}`
      sel.appendChild(o)
    })

    renderTourInfo()
  } catch (e) {
    sel.innerHTML = '<option>Ошибка загрузки</option>'
    setMsg('Не удалось загрузить туры: ' + String(e), 'err')
  }
}

async function loadOffers() {
  try {
    const r = await fetch('/offers')
    if (!r.ok) throw new Error(await r.text())
    ALL_OFFERS = await r.json()
    if (!Array.isArray(ALL_OFFERS)) ALL_OFFERS = []
  } catch (e) {
    ALL_OFFERS = []
    setMsg('Не удалось загрузить офферы: ' + String(e), 'err')
  }
}

function renderMyOffers() {
  const cont = el('myOffers')
  const driverId = Number(getDriverId())
  if (!driverId) {
    cont.textContent = 'Введите ID водителя, чтобы увидеть свои офферы.'
    return
  }

  const mine = ALL_OFFERS.filter((o) => Number(o.driver_id) === driverId)
  if (!mine.length) {
    cont.textContent = 'Пока нет офферов. Создайте первый выше.'
    return
  }

  cont.innerHTML = ''
  mine
    .sort((a, b) => Number(b.offer_id) - Number(a.offer_id))
    .forEach((o) => {
      const card = document.createElement('div')
      card.className = 'offer-card'

      card.innerHTML = `
        <div class="offer-header">
          <div class="offer-id">Оффер #${safeText(o.offer_id)}</div>
          <div class="offer-price">${formatPrice(o.price)} ₽</div>
        </div>
        <div class="offer-details">
          <div class="tour-info">
            <div class="tour-name">${safeText(o.tour_name || 'Тур #' + o.tour_id)}</div>
            <div class="tour-id">ID: ${safeText(o.tour_id)}</div>
          </div>
          <div class="meeting-info">
            <div class="meeting-time">🕐 ${safeText(o.meeting_time)}</div>
            <div class="meeting-place">📍 ${safeText(o.meeting_place)}</div>
          </div>
          <div class="offer-meta">
            <span class="chip seats">👥 ${safeText(o.seats)} мест</span>
          </div>
        </div>
      `

      cont.appendChild(card)
    })
}

async function createOffer() {
  setMsg('', '')

  let driverId = getDriverId()
  if (!driverId) {
    setMsg('Введите ID водителя.', 'err')
    el('driverId').focus()
    return
  }

  const tourId = el('tourSelect').value
  const meetingTime = el('meetingTime').value || '12:00'
  const meetingPlace = el('meetingPlace').value || 'Station'
  const price = el('price').value || '0.00'
  const seats = el('seats').value || '1'

  const form = new URLSearchParams()
  form.append('tour_id', tourId)
  form.append('meeting_time', meetingTime)
  form.append('meeting_place', meetingPlace)
  form.append('price', price)
  form.append('seats', seats)

  try {
    const headers = { 'Content-Type': 'application/x-www-form-urlencoded' }
    const token = localStorage.getItem(LS.token)
    if (token) headers['Authorization'] = 'Bearer ' + token

    const r = await fetch(`/drivers/${encodeURIComponent(driverId)}/offers`, {
      method: 'POST',
      headers,
      body: form.toString(),
    })

    const text = await r.text()
    let data
    try { data = JSON.parse(text) } catch { data = text }

    if (!r.ok) throw new Error(typeof data === 'string' ? data : JSON.stringify(data))

    setMsg('Оффер создан: #' + safeText(data.offer_id), 'ok')
    await refreshData()
  } catch (e) {
    setMsg('Не удалось создать оффер: ' + String(e), 'err')
  }
}

async function refreshData() {
  await Promise.allSettled([fetchTours(), loadOffers()])
  renderTourInfo()
  renderMyOffers()
}

el('btn-logout').onclick = () => {
  localStorage.removeItem(LS.token)
  window.location.href = '/static/index.html'
}

el('btn-refresh').onclick = refreshData
el('createBtn').onclick = createOffer
el('tourSelect').addEventListener('change', renderTourInfo)
el('driverId').addEventListener('change', renderMyOffers)

;(async function init() {
  await loadMe()
  await refreshData()
})()
