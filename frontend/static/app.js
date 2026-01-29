const apiBase = "/"

const LS = {
  token: 'token',
  remember: 'remember_account',
  lastType: 'last_user_type',
  lastIdentifier: 'last_identifier',
}

function el(id) { return document.getElementById(id) }

// Field error handling functions
function showFieldError(fieldId, message) {
  const field = el(fieldId)?.closest('.field')
  if (!field) return

  // Remove existing error
  clearFieldError(fieldId)

  // Add error class to field
  field.classList.add('error')

  // Create error message element
  const errorEl = document.createElement('div')
  errorEl.className = 'field-error'
  errorEl.textContent = message

  // Insert after the input/select
  const input = field.querySelector('input, select')
  if (input) {
    input.parentNode.insertBefore(errorEl, input.nextSibling)
  }
}

function clearFieldError(fieldId) {
  const field = el(fieldId)?.closest('.field')
  if (!field) return

  field.classList.remove('error')
  const errorEl = field.querySelector('.field-error')
  if (errorEl) {
    errorEl.remove()
  }
}

function clearFieldErrors() {
  // Clear all field errors
  document.querySelectorAll('.field.error').forEach(field => {
    field.classList.remove('error')
    const errorEl = field.querySelector('.field-error')
    if (errorEl) {
      errorEl.remove()
    }
  })
}

// Show message in the result area
function showMessage(text, type = '') {
  const resultEl = el('result')
  if (resultEl) {
    resultEl.innerHTML = `<div class="msg ${type}">${text}</div>`
  }
}

// Parse Pydantic validation errors
function parseValidationErrors(detail) {
  const errors = {}

  if (Array.isArray(detail)) {
    detail.forEach(err => {
      if (err.loc && err.loc.length > 1) {
        const field = err.loc[err.loc.length - 1] // Get the field name
        let message = err.msg || 'Invalid value'

        // Map field names to form field IDs
        const fieldMapping = {
          'username': 'reg-username',
          'password': 'reg-password',
          'phone_number': 'reg-phone',
          'identifier': 'login-identifier',
          'user_type': 'reg-type'
        }

        const fieldId = fieldMapping[field]
        if (fieldId) {
          // Customize error messages
          if (message.includes('Field required')) {
            if (field === 'username') message = 'Имя пользователя обязательно'
            else if (field === 'password') message = 'Пароль обязателен'
            else if (field === 'phone_number') message = 'Телефон обязателен для заказчика'
            else if (field === 'identifier') message = 'Идентификатор обязателен'
          } else if (message.includes('numeric')) {
            message = 'Имя пользователя должно быть числом для водителя'
          }

          errors[fieldId] = message
        }
      }
    })
  }

  return errors
}

function getRememberEnabled() {
  // default: true
  const v = localStorage.getItem(LS.remember)
  if (v === null) return true
  return v === 'true'
}

function setRememberEnabled(enabled) {
  localStorage.setItem(LS.remember, enabled ? 'true' : 'false')
  if (!enabled) {
    localStorage.removeItem(LS.lastType)
    localStorage.removeItem(LS.lastIdentifier)
  }
}

function rememberAccount(type, identifier) {
  if (!getRememberEnabled()) return
  localStorage.setItem(LS.lastType, type)
  localStorage.setItem(LS.lastIdentifier, identifier)
}

function restoreRememberedAccount() {
  const rememberEl = el('login-remember')
  if (rememberEl) rememberEl.checked = getRememberEnabled()

  const t = localStorage.getItem(LS.lastType)
  const ident = localStorage.getItem(LS.lastIdentifier)
  if (t && el('login-type')) el('login-type').value = t
  if (ident && el('login-identifier')) el('login-identifier').value = ident
}

el('reg-type').addEventListener('change', () => {
  el('label-phone').style.display = el('reg-type').value === 'customer' ? 'block' : 'none'
})

el('btn-register').addEventListener('click', async () => {
  const type = el('reg-type').value
  const username = el('reg-username').value
  const password = el('reg-password').value
  const phone = el('reg-phone').value

  // Clear previous error messages
  clearFieldErrors()

  const form = new FormData()
  form.append('user_type', type)
  form.append('username', username)
  form.append('password', password)
  if (phone) form.append('phone_number', phone)

  try {
    const res = await fetch(apiBase + 'auth/register', { method: 'POST', body: form })
    const data = await res.json()

    if (res.ok && data.access_token) {
      // store token and redirect based on user type
      localStorage.setItem(LS.token, data.access_token)

      const rememberEl = el('login-remember')
      if (rememberEl) setRememberEnabled(rememberEl.checked)
      rememberAccount(type, type === 'driver' ? username : phone)

      showMessage('Регистрация успешна! Перенаправление...', 'ok')
      setTimeout(() => {
        const target = (data.user_type === 'driver')
          ? '/static/driver/index.html'
          : '/static/client/index.html'
        window.location.href = target
      }, 1000)
      return
    } else {
      // Show error message
      showMessage('Ошибка регистрации: ' + (data.detail || 'Неизвестная ошибка'), 'err')

      // Show field-specific errors
      if (data.detail) {
        // Handle FastAPI validation errors (array format)
        if (Array.isArray(data.detail)) {
          data.detail.forEach(err => {
            if (err.loc && err.loc.length > 1) {
              const field = err.loc[err.loc.length - 1]  // Get the field name from location
              let message = err.msg || 'Обязательное поле'

              // Map to field IDs and customize messages
              const fieldMapping = {
                'username': 'reg-username',
                'password': 'reg-password',
                'phone_number': 'reg-phone'
              }

              const fieldId = fieldMapping[field]
              if (fieldId) {
                if (message.includes('Field required')) {
                  if (field === 'username') message = 'Имя пользователя обязательно'
                  else if (field === 'password') message = 'Пароль обязателен'
                  else if (field === 'phone_number') message = 'Телефон обязателен для заказчика'
                }
                showFieldError(fieldId, message)
              }
            }
          })
        } else {
          // Handle string error messages (fallback)
          const errorText = JSON.stringify(data.detail)
          if (errorText.includes('username') || errorText.includes('numeric')) {
            showFieldError('reg-username', 'Имя пользователя должно быть числом для водителя')
          }
          if (errorText.includes('phone') || errorText.includes('required')) {
            showFieldError('reg-phone', 'Телефон обязателен для заказчика')
          }
          if (errorText.includes('password')) {
            showFieldError('reg-password', 'Пароль слишком короткий или слабый')
          }
        }
      }
    }
  } catch (e) {
    showMessage('Ошибка сети: ' + e.message, 'err')
  }
})

el('btn-login').addEventListener('click', async () => {
  const type = el('login-type').value
  const identifier = el('login-identifier').value
  const password = el('login-password').value

  // Clear previous error messages
  clearFieldErrors()

  setRememberEnabled(!!el('login-remember')?.checked)
  rememberAccount(type, identifier)

  const form = new FormData()
  form.append('user_type', type)
  form.append('identifier', identifier)
  form.append('password', password)

  try {
    const res = await fetch(apiBase + 'auth/login', { method: 'POST', body: form })
    const data = await res.json()

    if (res.ok && data.access_token) {
      localStorage.setItem(LS.token, data.access_token)
      showMessage('Вход выполнен успешно! Перенаправление...', 'ok')
      setTimeout(() => {
        const target = (type === 'driver')
          ? '/static/driver/index.html'
          : '/static/client/index.html'
        window.location.href = target
      }, 1000)
    } else {
      // Show error message
      showMessage('Ошибка входа: ' + (data.detail || 'Неверные учетные данные'), 'err')

      // Show field-specific errors
      if (data.detail) {
        if (data.detail.includes('identifier') || data.detail.includes('not found') || data.detail.includes('Invalid')) {
          showFieldError('login-identifier', 'Неверный идентификатор (ID или телефон/имя)')
        }
        if (data.detail.includes('password') || data.detail.includes('credentials') || data.detail.includes('Invalid')) {
          showFieldError('login-password', 'Неверный пароль')
        }
      }
    }
  } catch (e) {
    showMessage('Ошибка сети: ' + e.message, 'err')
  }
})

// init remembered login fields
try {
  restoreRememberedAccount()
} catch (e) {
  // ignore
}
