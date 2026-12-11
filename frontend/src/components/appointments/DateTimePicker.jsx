import { useEffect, useState } from 'react'
import { api } from '../../services/appointmentService'
import AppointmentCalendar from './AppointmentCalendar'
import TimeSlotSelector from './TimeSlotSelector'

export default function DateTimePicker({ doctorId, value, onChange }) {
  const [dates, setDates] = useState(null)
  const [loaded, setLoaded] = useState({ day: '', slots: null })
  const [error, setError] = useState('')
  const [loadingSlots, setLoadingSlots] = useState(false)

  const day = value.appointment_date

  useEffect(() => {
    let active = true

    setDates(null)
    setError('')
    setLoaded({ day: '', slots: null })

    api.dates(doctorId)
      .then((data) => {
        if (active) setDates(data)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })

    return () => {
      active = false
    }
  }, [doctorId])

  useEffect(() => {
    if (!day) {
      setLoaded({ day: '', slots: null })
      return
    }

    let active = true

    setLoadingSlots(true)
    setError('')
    setLoaded({ day: '', slots: null })

    api.slots(doctorId, day)
      .then((data) => {
        if (active) setLoaded({ day, slots: data })
      })
      .catch((e) => {
        if (active) setError(e.message)
      })
      .finally(() => {
        if (active) setLoadingSlots(false)
      })

    return () => {
      active = false
    }
  }, [doctorId, day])

  if (error) {
    return <p className="error" role="alert">{error}</p>
  }

  if (!dates) {
    return <p role="status">Loading available dates...</p>
  }

  if (!dates.length) {
    return (
      <p className="notice">
        This doctor has no open appointment dates. Please select another doctor.
      </p>
    )
  }

  return (
    <div className="picker">
      <AppointmentCalendar
        dates={dates}
        value={day}
        onChange={(selectedDay) =>
          onChange({
            appointment_date: selectedDay,
            appointment_time: '',
          })
        }
      />

      <div className="slot-panel">
        <h3>Available time slots</h3>

        {!day && <p>Select a date to view available times.</p>}

        {day && loadingSlots && (
          <p role="status">Loading time slots...</p>
        )}

        {day && !loadingSlots && loaded.day === day && (
          <TimeSlotSelector
            slots={loaded.slots}
            value={value.appointment_time}
            onChange={(time) =>
              onChange({
                appointment_date: day,
                appointment_time: time,
              })
            }
          />
        )}
      </div>

      <p className="notice">
        Note: These are sample doctor schedules for project demonstration.
        They are not confirmed real hospital timings.
      </p>
    </div>
  )
}