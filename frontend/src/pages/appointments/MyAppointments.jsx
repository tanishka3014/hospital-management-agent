import { useEffect, useState } from 'react'
import { api, showDate, showTime } from '../../services/appointmentService'
import BookingSummary from '../../components/appointments/BookingSummary'
import DateTimePicker from '../../components/appointments/DateTimePicker'

const groupOf = (appointment) => {
  if (appointment.appointment_status === 'Cancelled') return 'Cancelled'
  if (appointment.can_modify) return 'Upcoming'
  return 'Past'
}

export default function MyAppointments() {
  const [list, setList] = useState(null)
  const [tab, setTab] = useState('Upcoming')
  const [action, setAction] = useState(null)
  const [slot, setSlot] = useState({})
  const [message, setMessage] = useState({})
  const [busy, setBusy] = useState(false)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let active = true

    api.mine()
      .then((data) => {
        if (active) {
          setList(data)
          setMessage({})
        }
      })
      .catch((error) => {
        if (active) {
          setList([])
          setMessage({ error: error.message })
        }
      })

    return () => {
      active = false
    }
  }, [refresh])

  function openAction(type, appointment) {
    setAction({ type, item: appointment })
    setSlot({})
    setMessage({})
  }

  async function submitAction() {
    if (!action) return

    setBusy(true)
    setMessage({})

    try {
      const { type, item } = action

      if (type === 'cancel') {
        await api.cancel(item.appointment_id)
        setMessage({ ok: 'Your appointment has been cancelled.' })
      } else {
        if (!slot.appointment_date || !slot.appointment_time) {
          setMessage({ error: 'Please select a new date and time.' })
          setBusy(false)
          return
        }

        await api.reschedule(item.appointment_id, slot)
        setMessage({ ok: 'Your appointment has been rescheduled.' })
      }

      setAction(null)
      setRefresh((previous) => previous + 1)
    } catch (error) {
      setMessage({ error: error.message })
    } finally {
      setBusy(false)
    }
  }

  const shown = list?.filter(
    (appointment) => groupOf(appointment) === tab
  )

  return (
    <section className="appointments-page">
      <div className="page-heading">
        <p className="eyebrow">YOUR BOOKINGS</p>
        <h1>My appointments</h1>
        <p>View and manage your hospital appointments.</p>
      </div>

      <div className="tabs">
        {['Upcoming', 'Past', 'Cancelled'].map((item) => (
          <button
            type="button"
            key={item}
            aria-pressed={tab === item}
            onClick={() => {
              setTab(item)
              setAction(null)
              setMessage({})
            }}
          >
            {item}
          </button>
        ))}
      </div>

      {message.ok && (
        <p className="success" role="status">{message.ok}</p>
      )}

      {message.error && !action && (
        <p className="error" role="alert">{message.error}</p>
      )}

      {!list && (
        <p role="status">Loading your appointments...</p>
      )}

      {shown?.length === 0 && (
        <div className="empty-state">
          <h3>No {tab.toLowerCase()} appointments</h3>
          <p>Your appointments will appear here.</p>
        </div>
      )}

      {shown?.map((appointment) => (
        <article className="appointment-card" key={appointment.appointment_id}>
          <div className="appointment-info">
            <div className="appointment-title">
              <strong>{appointment.doctor_full_name}</strong>
              <span className={`status ${appointment.appointment_status}`}>
                {appointment.appointment_status}
              </span>
            </div>

            <p>{appointment.speciality}</p>
            <p>
              {showDate(appointment.appointment_date)}
              {' at '}
              {showTime(appointment.appointment_time)}
            </p>
            <p>{appointment.branch_name}</p>

            <small>Booking ID: {appointment.appointment_id}</small>
          </div>

          <div className="actions">
            <button
              type="button"
              onClick={() => openAction('view', appointment)}
            >
              Details
            </button>

            {appointment.can_modify && (
              <>
                <button
                  type="button"
                  onClick={() => openAction('move', appointment)}
                >
                  Reschedule
                </button>

                <button
                  type="button"
                  className="danger-button"
                  onClick={() => openAction('cancel', appointment)}
                >
                  Cancel
                </button>
              </>
            )}
          </div>
        </article>
      ))}

      {action && (
        <div className="overlay">
          <div
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Appointment details and actions"
          >
            <div className="dialog-heading">
              <h2>
                {action.type === 'view'
                  ? 'Appointment details'
                  : action.type === 'cancel'
                    ? 'Cancel appointment'
                    : 'Reschedule appointment'}
              </h2>

              <button
                type="button"
                aria-label="Close dialog"
                onClick={() => {
                  setAction(null)
                  setMessage({})
                }}
              >
                {'\u00D7'}
              </button>
            </div>

            {action.type === 'view' && (
              <BookingSummary details={action.item} />
            )}

            {action.type === 'cancel' && (
              <div className="cancel-confirmation">
                <p>
                  Are you sure you want to cancel this appointment?
                </p>

                <p>
                  <strong>{action.item.doctor_full_name}</strong>
                </p>

                <p>
                  {showDate(action.item.appointment_date)}
                  {' at '}
                  {showTime(action.item.appointment_time)}
                </p>

                <p className="hint">
                  The appointment slot will become available for other patients.
                </p>
              </div>
            )}

            {action.type === 'move' && (
              <>
                <p>
                  Select a new date and time for your appointment with{' '}
                  <strong>{action.item.doctor_full_name}</strong>.
                </p>

                <DateTimePicker
                  key={action.item.doctor_id}
                  doctorId={action.item.doctor_id}
                  value={slot}
                  onChange={setSlot}
                />
              </>
            )}

            {message.error && (
              <p className="error" role="alert">{message.error}</p>
            )}

            <div className="actions dialog-actions">
              <button
                type="button"
                onClick={() => {
                  setAction(null)
                  setMessage({})
                }}
              >
                Close
              </button>

              {action.type !== 'view' && (
                <button
                  type="button"
                  className={action.type === 'cancel' ? 'danger-button' : 'primary'}
                  disabled={
                    busy ||
                    (action.type === 'move' &&
                      (!slot.appointment_date || !slot.appointment_time))
                  }
                  onClick={submitAction}
                >
                  {busy
                    ? 'Please wait...'
                    : action.type === 'cancel'
                      ? 'Confirm cancellation'
                      : 'Save new appointment'}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}