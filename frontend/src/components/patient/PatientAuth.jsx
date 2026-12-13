
import './PatientAuth.css'

import { useEffect, useState } from 'react'
import { GoogleLogin } from '@react-oauth/google'

const API = 'http://127.0.0.1:8002'

export default function PatientAuth({ onLogin, onLogout }) {
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [authMode, setAuthMode] = useState('login')
  const [registerForm, setRegisterForm] = useState({
    name: '',
    email: '',
    phone: '',
    date_of_birth: '',
    password: '',
    confirmPassword: ''
  })
  const [success, setSuccess] = useState('')
  const [patient, setPatient] = useState(null)
  const [appointments, setAppointments] = useState([])
  const [error, setError] = useState('')
  const [appointmentError, setAppointmentError] = useState('')
  const [loading, setLoading] = useState(false)
  const [appointmentLoading, setAppointmentLoading] = useState(false)

  async function loadProfile(token) {
    const res = await fetch(`${API}/api/me`, {
      headers: { Authorization: `Bearer ${token}` }
    })

    if (!res.ok) throw new Error('Session expired. Please log in again.')

    const data = await res.json()
    setPatient(data)
    return data
  }

  async function loadAppointments(token) {
    setAppointmentLoading(true)
    setAppointmentError('')

    try {
      const res = await fetch(`${API}/api/appointments/me`, {
        headers: { Authorization: `Bearer ${token}` }
      })

      const data = await res.json()

      if (!res.ok) throw new Error(data.detail || 'Could not load appointments')

      setAppointments(data.appointments || [])
      if (data.message && !data.count) setAppointmentError(data.message)
    } catch (err) {
      setAppointmentError(err.message || 'Unable to load appointments.')
    } finally {
      setAppointmentLoading(false)
    }
  }

  useEffect(() => {
    const token = localStorage.getItem('patient_token')

    if (token) {
      loadProfile(token)
        .then((profile) => {
          onLogin(profile)
          return loadAppointments(token)
        })
        .catch(() => {
          localStorage.removeItem('patient_token')
          setPatient(null)
        })
    }
  }, [])

  async function handleLogin(e) {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const res = await fetch(`${API}/api/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identifier, password })
      })

      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Unable to log in')

      localStorage.setItem('patient_token', data.access_token)
      setPatient(data.patient)
      onLogin(data.patient)
    } catch (err) {
      setError(err.message === 'Failed to fetch'
        ? 'Cannot reach the server. Make sure the backend is running.'
        : err.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleRegister(e) {
    e.preventDefault()
    setError('')
    setSuccess('')

    if (!registerForm.name.trim()) {
      setError('Please enter your full name.')
      return
    }

    if (registerForm.password !== registerForm.confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    if (registerForm.password.length < 8) {
      setError('Password must contain at least 8 characters.')
      return
    }

    setLoading(true)

    try {
      const res = await fetch(`${API}/api/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: registerForm.name.trim(),
          email: registerForm.email,
          phone: registerForm.phone,
          date_of_birth: registerForm.date_of_birth,
          password: registerForm.password
        })
      })

      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Unable to register')

      setIdentifier(registerForm.email)
      setPassword('')
      setRegisterForm({
        name: '',
        email: '',
        phone: '',
        date_of_birth: '',
        password: '',
        confirmPassword: ''
      })
      setAuthMode('login')
      setSuccess(`Registration successful! Your Patient ID is ${data.patient_id}. Please log in.`)
    } catch (err) {
      setError(err.message === 'Failed to fetch'
        ? 'Cannot reach the server. Make sure the backend is running.'
        : err.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleGoogleSuccess(response) {
    setError('')
    setLoading(true)

    try {
      const res = await fetch(`${API}/api/google-login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ credential: response.credential })
      })

      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Google login failed')

      localStorage.setItem('patient_token', data.access_token)
      setPatient(data.patient)
      onLogin(data.patient)
    } catch (err) {
      setError(err.message === 'Failed to fetch'
        ? 'Cannot reach the server. Make sure the backend is running.'
        : err.message)
    } finally {
      setLoading(false)
    }
  }

  function logout() {
    localStorage.removeItem('patient_token')
    setPatient(null)
    setAppointments([])
    setPassword('')
    setIdentifier('')
    setError('')
    onLogout()
  }

  function refreshAppointments() {
    const token = localStorage.getItem('patient_token')
    if (token) loadAppointments(token)
  }

  function formatDate(date) {
    if (!date) return 'Not available'

    return new Date(`${date}T00:00:00`).toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric'
    })
  }

  if (patient) {
    return (
      <main className="page">
        <header className="top">
          <div className="brand"><span className="logo">✚</span> CareConnect</div>
          <button className="outline" onClick={logout}>Log out</button>
        </header>

        <section className="dashboard patient-dashboard">
          <div className="eyebrow">PATIENT PORTAL</div>
          <h1>Welcome, {patient.name.split(' ')[0]}!</h1>
          <p className="muted">Your personal healthcare dashboard.</p>

          <div className="profile">
            <div className="avatar">
              {patient.name.split(' ').map(x => x[0]).join('')}
            </div>
            <div>
              <h2>{patient.name}</h2>
              <span className="muted">Patient profile</span>
            </div>
          </div>

          <div className="details">
            <div><small>Patient ID</small><strong>{patient.patient_id}</strong></div>
            <div><small>Email address</small><strong>{patient.email}</strong></div>
            <div><small>Phone number</small><strong>{patient.phone || 'Not available'}</strong></div>
          </div>

          <div className="appointments-heading">
            <div>
              <div className="eyebrow">YOUR VISITS</div>
              <h2>My Appointments</h2>
            </div>
            <button className="outline" onClick={refreshAppointments} disabled={appointmentLoading}>
              {appointmentLoading ? 'Loading...' : '↻ Refresh'}
            </button>
          </div>

          {appointmentLoading && appointments.length === 0 && (
            <p className="muted">Loading your appointments...</p>
          )}

          {appointmentError && appointments.length === 0 && (
            <div className="notice">{appointmentError}</div>
          )}

          {!appointmentLoading && appointments.length === 0 && !appointmentError && (
            <div className="empty-appointments">
              <div className="empty-icon">♡</div>
              <h3>No appointments found</h3>
              <p className="muted">Your upcoming appointments will appear here.</p>
            </div>
          )}

          {appointments.map((a) => (
            <article className="appointment-card" key={a.appointment_id}>
              <div className="appointment-top">
                <div>
                  <small>BOOKING ID</small>
                  <strong>{a.appointment_id}</strong>
                </div>
                <span className={`status ${String(a.appointment_status).toLowerCase()}`}>
                  {a.appointment_status}
                </span>
              </div>

              <h3>{a.doctor_name}</h3>
              <p className="speciality">{a.speciality} · {a.doctor_qualification}</p>

              <div className="appointment-info">
                <div><small>DATE</small><strong>{formatDate(a.appointment_date)}</strong></div>
                <div><small>TIME</small><strong>{a.appointment_time}</strong></div>
                <div><small>HOSPITAL BRANCH</small><strong>{a.branch_name}</strong></div>
              </div>
            </article>
          ))}

          {appointmentError && appointments.length > 0 && (
            <p className="error">{appointmentError}</p>
          )}

          <div className="notice">
            CareConnect demonstration prototype. Appointment records shown here use synthetic sample data.
          </div>
        </section>

        <footer>CareConnect · Patient Portal Prototype</footer>
      </main>
    )
  }

  return (
    <main className="page">
      <header className="top">
        <div className="brand"><span className="logo">✚</span> CareConnect</div>
        <span className="secure">🔒 Secure patient access</span>
      </header>

      <section className="hero">
        <div className="left">
          <div className="eyebrow">YOUR HEALTH, CONNECTED</div>
          <h1>Healthcare that<br /><em>puts you first.</em></h1>
          <p className="muted">
            Sign in to access your patient portal and manage your hospital visits in one place.
          </p>
          <div className="features">
            <div>✓ Access your patient profile</div>
            <div>✓ Find doctors and specialists</div>
            <div>✓ Manage appointments</div>
          </div>
        </div>

        <form className="login" onSubmit={authMode === 'login' ? handleLogin : handleRegister}>
          <div className="eyebrow">{authMode === 'login' ? 'WELCOME BACK' : 'PATIENT REGISTRATION'}</div>
          <h2>{authMode === 'login' ? 'Patient login' : 'Create your account'}</h2>
          <p className="muted">
            {authMode === 'login'
              ? 'Enter your registered details to continue.'
              : 'Enter your details to create your patient account.'}
          </p>

          {authMode === 'login' ? (
            <>
              <label>Patient ID or email</label>
              <input
                value={identifier}
                onChange={e => setIdentifier(e.target.value)}
                placeholder="Enter Patient ID or email"
                required
              />

              <label>Password</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="Enter your password"
                required
              />

              {success && <div className="success-message">{success}</div>}
              {error && <div className="error">{error}</div>}

              <button className="primary" disabled={loading}>
                {loading ? 'Signing in...' : 'Sign in'} <span>→</span>
              </button>

              <div className="auth-switch">
                New to CareConnect?{' '}
                <button type="button" onClick={() => { setAuthMode('register'); setError(''); setSuccess('') }}>
                  Create an account
                </button>
              </div>

              <div className="auth-divider"><span />OR<span /></div>

              <div className="google-login-wrap">
                <GoogleLogin
                  onSuccess={handleGoogleSuccess}
                  onError={() => setError('Google Sign-In failed. Please try again.')}
                  onNonOAuthError={() => setError('Google sign-in popup failed. Please try again.')}
                  theme="outline"
                  size="large"
                  text="continue_with"
                  shape="rectangular"
                  width="300"
                />
              </div>
            </>
          ) : (
            <>
              <label>Full name</label>
              <input
                type="text"
                value={registerForm.name}
                onChange={e => setRegisterForm({ ...registerForm, name: e.target.value })}
                placeholder="Enter your full name"
                autoComplete="name"
                required
              />

              <label>Email address</label>
              <input
                type="email"
                value={registerForm.email}
                onChange={e => setRegisterForm({ ...registerForm, email: e.target.value })}
                placeholder="Enter your email address"
                autoComplete="email"
                required
              />

              <label>Phone number</label>
              <input
                type="tel"
                value={registerForm.phone}
                onChange={e => setRegisterForm({ ...registerForm, phone: e.target.value })}
                placeholder="Enter your phone number"
                autoComplete="tel"
                required
              />

              <label>Date of birth</label>
              <input
                type="date"
                value={registerForm.date_of_birth}
                onChange={e => setRegisterForm({ ...registerForm, date_of_birth: e.target.value })}
                required
              />

              <label>Create password (minimum 8 characters)</label>
              <input
                type="password"
                value={registerForm.password}
                onChange={e => setRegisterForm({ ...registerForm, password: e.target.value })}
                placeholder="Create a password"
                minLength={8}
                autoComplete="new-password"
                required
              />

              <label>Confirm password</label>
              <input
                type="password"
                value={registerForm.confirmPassword}
                onChange={e => setRegisterForm({ ...registerForm, confirmPassword: e.target.value })}
                placeholder="Re-enter your password"
                minLength={8}
                autoComplete="new-password"
                required
              />

              {error && <div className="error">{error}</div>}

              <button className="primary" disabled={loading}>
                {loading ? 'Creating account...' : 'Register'} <span>→</span>
              </button>

              <div className="auth-switch">
                Already registered?{' '}
                <button type="button" onClick={() => { setAuthMode('login'); setError('') }}>
                  Back to login
                </button>
              </div>

              <p className="registration-note">
                Enter accurate personal details. Your Patient ID will be assigned during registration.
              </p>
            </>
          )}
        </form>
      </section>

      <footer>CareConnect · Patient Portal Prototype</footer>
    </main>
  )
}
