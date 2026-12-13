
import { useState } from 'react'
import AppointmentBooking from './AppointmentBooking'
import BookingConfirmation from './BookingConfirmation'
import MyAppointments from './MyAppointments'
import '../../styles/appointments/appointments.css'

export default function AppointmentModule({ patient }) {
  const [page, setPage] = useState('book')
  const [booked, setBooked] = useState(null)

  return (
    <div className="appt">
      <nav>
        <strong>Hospital appointments</strong>

        <button
          type="button"
          aria-pressed={page === 'book'}
          onClick={() => setPage('book')}
        >
          Book
        </button>

        <button
          type="button"
          aria-pressed={page === 'mine'}
          onClick={() => setPage('mine')}
        >
          My appointments
        </button>
      </nav>

      <main>
        {page === 'book' && (
          <AppointmentBooking
            patient={patient}
            onBooked={(appointment) => {
              setBooked(appointment)
              setPage('done')
            }}
          />
        )}

        {page === 'done' && (
          <BookingConfirmation
            appointment={booked}
            onViewAll={() => setPage('mine')}
          />
        )}

        {page === 'mine' && <MyAppointments />}
      </main>
    </div>
  )
}
