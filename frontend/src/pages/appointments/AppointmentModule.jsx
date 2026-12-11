import { useState } from 'react'
import AppointmentBooking from './AppointmentBooking'
import BookingConfirmation from './BookingConfirmation'
import MyAppointments from './MyAppointments'
import '../../styles/appointments/appointments.css'

// Simple navigation without a router library.
export default function AppointmentModule() {
  const [page, setPage] = useState('book')
  const [booked, setBooked] = useState(null)
  return (
    <div className="appt">
      <nav>
        <strong>Hospital appointments</strong>
        <button type="button" aria-pressed={page === 'book'} onClick={() => setPage('book')}>Book</button>
        <button type="button" aria-pressed={page === 'mine'} onClick={() => setPage('mine')}>My appointments</button>
      </nav>
      <main>
        {page === 'book' && <AppointmentBooking onBooked={(a) => { setBooked(a); setPage('done') }} />}
        {page === 'done' && <BookingConfirmation appointment={booked} onViewAll={() => setPage('mine')} />}
        {page === 'mine' && <MyAppointments />}
      </main>
    </div>
  )
}
