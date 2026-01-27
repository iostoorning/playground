const apiBase = "/"

function el(id) { return document.getElementById(id) }

el('reg-type').addEventListener('change', () => {
  el('label-phone').style.display = el('reg-type').value === 'customer' ? 'block' : 'none'
})

el('btn-register').addEventListener('click', async () => {
  const type = el('reg-type').value
  const username = el('reg-username').value
  const password = el('reg-password').value
  const phone = el('reg-phone').value

  const form = new FormData()
  form.append('user_type', type)
  form.append('username', username)
  form.append('password', password)
  if (phone) form.append('phone_number', phone)

  const res = await fetch(apiBase + 'auth/register', { method: 'POST', body: form })
  const data = await res.json()
  el('result').textContent = JSON.stringify(data)
  if (data.access_token) {
    // store token and redirect based on user type
    localStorage.setItem('token', data.access_token)
    if (data.user_type === 'driver') {
      window.location.href = '/static/driver/index.html'
    }
    return
  }
  // if server did not return token on register, try to login immediately
  try {
    const loginForm = new FormData()
    loginForm.append('user_type', type)
    // identifier: for drivers use username, for customers use phone
    loginForm.append('identifier', type === 'driver' ? username : phone)
    loginForm.append('password', password)
    const loginRes = await fetch(apiBase + 'auth/login', { method: 'POST', body: loginForm })
    if (loginRes.ok) {
      const loginData = await loginRes.json()
      if (loginData.access_token) {
        localStorage.setItem('token', loginData.access_token)
        if (type === 'driver') window.location.href = '/static/driver/index.html'
      }
    }
  } catch (e) {
    // ignore
  }
})

el('btn-login').addEventListener('click', async () => {
  const type = el('login-type').value
  const identifier = el('login-identifier').value
  const password = el('login-password').value

  const form = new FormData()
  form.append('user_type', type)
  form.append('identifier', identifier)
  form.append('password', password)

  const res = await fetch(apiBase + 'auth/login', { method: 'POST', body: form })
  const data = await res.json()
  el('result').textContent = JSON.stringify(data)
  if (data.access_token) {
    localStorage.setItem('token', data.access_token)
    if (type === 'driver') {
      window.location.href = '/static/driver/index.html'
    }
  }
})
