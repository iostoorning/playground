async function loadOffers() {
  const res = await fetch('/offers');
  if (!res.ok) { document.getElementById('offers').innerText = 'Failed to load offers'; return; }
  const offers = await res.json();
  const cont = document.getElementById('offers');
  cont.innerHTML = '';
  offers.forEach(o => {
    const el = document.createElement('div');
    el.className = 'offer';
    el.innerHTML = `<strong>Offer ${o.offer_id}</strong> — Tour: ${o.tour_name} (id ${o.tour_id})<br/>Price: ${o.price} ₽ — Driver: ${o.driver_username || o.driver_id} (rating: ${o.driver_rating || 'N/A'})<br/>Meeting: ${o.meeting_time} at ${o.meeting_place}<br/>Seats: ${o.seats}`;
    cont.appendChild(el);
  });
}

document.getElementById('btn-book').onclick = async () => {
  const offer_id = document.getElementById('book-offer-id').value;
  const customer_id = document.getElementById('book-customer-id').value;
  if (!offer_id || !customer_id) { document.getElementById('book-msg').innerText = 'Enter offer_id and customer_id'; return; }
  const res = await fetch(`/offers/${encodeURIComponent(offer_id)}/book`, { method: 'POST', body: new URLSearchParams({ customer_id }) });
  if (!res.ok) { document.getElementById('book-msg').innerText = 'Booking failed: ' + await res.text(); return; }
  document.getElementById('book-msg').innerText = 'Booked';
};

loadOffers();
