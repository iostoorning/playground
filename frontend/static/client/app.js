const LS = {
  token: 'token',
  customerId: 'customer_id',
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

function getCustomerId() {
  return el('customer-id').value.trim()
}

function setCustomerId(id) {
  if (!id) return
  el('customer-id').value = String(id)
  localStorage.setItem(LS.customerId, String(id))
}

async function loadMe() {
  const token = localStorage.getItem(LS.token)
  if (!token) return
  try {
    const r = await fetch('/me', { headers: { Authorization: 'Bearer ' + token } })
    if (!r.ok) return
    const j = await r.json()
    if (j.user_type === 'customer' && j.user_ref_id != null) {
      setCustomerId(j.user_ref_id)
    }
  } catch {
    // ignore
  }
}

let ALL = []

function matchesQuery(o, q) {
  if (!q) return true
  const hay = [o.tour_name, o.meeting_place, o.driver_username, o.driver_id, o.offer_id, o.tour_id]
    .map((x) => safeText(x).toLowerCase())
    .join(' | ')
  return hay.includes(q)
}

function groupOffers(offers) {
  const m = new Map()
  offers.forEach((o) => {
    const key = String(o.tour_id)
    if (!m.has(key)) {
      m.set(key, {
        tour_id: o.tour_id,
        tour_name: o.tour_name || ('Tour #' + o.tour_id),
        offers: [],
      })
    }
    m.get(key).offers.push(o)
  })
  return Array.from(m.values())
}

function applyFilterSortTours(tours) {
  const q = el('filter').value.trim().toLowerCase()

  let out = tours
  if (q) {
    out = out
      .map((t) => {
        const offers = t.offers.filter((o) => matchesQuery(o, q))
        const tourMatches = safeText(t.tour_name).toLowerCase().includes(q)
        return tourMatches ? t : { ...t, offers }
      })
      .filter((t) => safeText(t.tour_name).toLowerCase().includes(q) || t.offers.length)
  }

  const sort = el('sort').value
  out = [...out]

  const minPrice = (t) => Math.min(...t.offers.map((o) => Number(o.price) || 0))
  const maxOfferId = (t) => Math.max(...t.offers.map((o) => Number(o.offer_id) || 0))

  if (sort === 'newest') out.sort((a, b) => maxOfferId(b) - maxOfferId(a))
  if (sort === 'price_asc') out.sort((a, b) => minPrice(a) - minPrice(b))
  if (sort === 'price_desc') out.sort((a, b) => minPrice(b) - minPrice(a))

  return out
}

async function bookOffer(offer_id, customer_id) {
  setMsg('', '')
  try {
    const res = await fetch(`/offers/${encodeURIComponent(offer_id)}/book`, {
      method: 'POST',
      body: new URLSearchParams({ customer_id: String(customer_id) }),
    })
    if (!res.ok) {
      setMsg('Booking failed: ' + (await res.text()), 'err')
      return
    }
    setMsg('Забронировано. Offer #' + offer_id, 'ok')
  } catch (e) {
    setMsg('Booking failed: ' + String(e), 'err')
  }
}

function render() {
  const cont = el('offers')
  const empty = el('empty')

  const tours = applyFilterSortTours(groupOffers(ALL))
  if (!tours.length) {
    cont.innerHTML = ''
    empty.style.display = 'block'
    return
  }
  empty.style.display = 'none'

  cont.innerHTML = ''

  tours.forEach((t, idx) => {
    const details = document.createElement('details')
    details.className = 'tour-card card tour-details'
    details.open = idx === 0

    const offersSorted = [...t.offers].sort((a, b) => Number(a.offer_id) - Number(b.offer_id))
    const prices = offersSorted.map((o) => Number(o.price) || 0)
    const minP = prices.length ? Math.min(...prices) : 0
    const maxP = prices.length ? Math.max(...prices) : 0

    details.innerHTML = `
      <summary class="tour-header">
        <div class="tour-info">
          <div class="tour-title">${safeText(t.tour_name)}</div>
          <div class="tour-meta">
            <span class="tour-id">ID: ${safeText(t.tour_id)}</span>
            <span class="offers-count">${offersSorted.length} оффер${offersSorted.length === 1 ? '' : offersSorted.length < 5 ? 'а' : 'ов'}</span>
          </div>
        </div>
        <div class="price-range">
          <div class="price-min">${formatPrice(minP)} ₽</div>
          <div class="price-max">${formatPrice(maxP)} ₽</div>
        </div>
      </summary>
      <div class="offer-list"></div>
    `

    const list = details.querySelector('.offer-list')

    offersSorted.forEach((o) => {
      const row = document.createElement('div')
      row.className = 'offer-row'

      const driverLabel = o.driver_username || o.driver_id
      const rating = (o.driver_rating == null || o.driver_rating === '') ? 'N/A' : o.driver_rating

      row.innerHTML = `
        <div class="offer-header">
          <div class="offer-id">Оффер #${safeText(o.offer_id)}</div>
          <div class="offer-price">${formatPrice(o.price)} ₽</div>
        </div>
        <div class="offer-details">
          <div class="meeting-info">
            <span class="meeting-time">${safeText(o.meeting_time)}</span>
            <span class="meeting-place">${safeText(o.meeting_place)}</span>
          </div>
          <div class="driver-info">
            <span class="driver-name">${safeText(driverLabel)}</span>
            <span class="driver-rating">★ ${safeText(rating)}</span>
            <span class="seats-available">${safeText(o.seats)} мест</span>
          </div>
        </div>
        <div class="offer-actions">
          <button class="btn primary book-btn" type="button" data-book="${safeText(o.offer_id)}">Забронировать</button>
        </div>
      `

      row.querySelector('[data-book]').addEventListener('click', async () => {
        const customer_id = getCustomerId()
        if (!customer_id) {
          setMsg('Введите ID заказчика, чтобы забронировать.', 'err')
          el('customer-id').focus()
          return
        }
        await bookOffer(o.offer_id, customer_id)
      })

      list.appendChild(row)
    })

    cont.appendChild(details)
  })
}

async function loadOffers() {
  setMsg('', '')
  const cont = el('offers')
  cont.textContent = 'Loading...'

  const res = await fetch('/offers')
  if (!res.ok) {
    cont.textContent = ''
    setMsg('Не удалось загрузить предложения: ' + (await res.text()), 'err')
    ALL = []
    render()
    return
  }
  ALL = await res.json()
  render()
}

// UI wiring
el('btn-refresh').onclick = loadOffers
el('filter').addEventListener('input', () => render())
el('sort').addEventListener('change', () => render())
el('customer-id').addEventListener('change', () => {
  const v = el('customer-id').value.trim()
  if (v) localStorage.setItem(LS.customerId, v)
})

el('btn-logout').onclick = () => {
  localStorage.removeItem(LS.token)
  window.location.href = '/static/index.html'
}

// init
try {
  const saved = localStorage.getItem(LS.customerId)
  if (saved) el('customer-id').value = saved
} catch {
  // ignore
}

loadMe().finally(loadOffers)
