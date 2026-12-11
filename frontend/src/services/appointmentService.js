const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api').replace(/\/$/, '')

// Temporary identity until the Patient module connects Firebase authentication.
export const demoPatient = {
  id: 'DEMO-001',
  name: 'Demo Patient',
}

async function call(path, method = 'GET', body) {
  let response

  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-Demo-Patient-Id': demoPatient.id,
        'X-Demo-Patient-Name': encodeURIComponent(demoPatient.name),
      },
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Cannot reach the server. Make sure FastAPI is running.')
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const detail = data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((item) => item.msg).filter(Boolean).join(', ')
          : 'Something went wrong. Please try again.'

    throw new Error(message)
  }

  return data
}

function queryString(values) {
  const params = new URLSearchParams()

  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, value)
    }
  })

  const query = params.toString()
  return query ? `?${query}` : ''
}

export const api = {
  branches: () => call('/branches'),

  specialities: (branchId = '') =>
    call(`/specialities${queryString({ branch_id: branchId })}`),

  doctors: (branchId = '', speciality = '') =>
    call(`/doctors${queryString({ branch_id: branchId, speciality })}`),

  doctor: (id) => call(`/doctors/${encodeURIComponent(id)}`),

  schedule: (id) => call(`/doctors/${encodeURIComponent(id)}/schedule`),

  dates: (id) =>
    call(`/doctors/${encodeURIComponent(id)}/available-dates`),

  slots: (id, day) =>
    call(`/doctors/${encodeURIComponent(id)}/slots${queryString({ day })}`),

  book: (body) => call('/appointments', 'POST', body),

  mine: () => call('/appointments'),

  appointment: (id) =>
    call(`/appointments/${encodeURIComponent(id)}`),

  cancel: (id) =>
    call(`/appointments/${encodeURIComponent(id)}/cancel`, 'PATCH'),

  reschedule: (id, body) =>
    call(`/appointments/${encodeURIComponent(id)}/reschedule`, 'PATCH', body),
}

export const showTime = (value) => {
  if (!value) return '—'

  const text = String(value)

  if (/AM|PM/i.test(text)) return text

  const [hoursText, minutesText] = text.split(':')
  const hours = Number(hoursText)
  const minutes = minutesText || '00'

  if (!Number.isInteger(hours) || hours < 0 || hours > 23) {
    return text
  }

  return `${hours % 12 || 12}:${minutes} ${hours < 12 ? 'AM' : 'PM'}`
}

export const showDate = (value) => {
  if (!value) return '—'

  const [year, month, day] = String(value).slice(0, 10).split('-')
  const date = new Date(Number(year), Number(month) - 1, Number(day))

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleDateString('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}