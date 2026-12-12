import BookingSummary from '../../components/appointments/BookingSummary'

export default function BookingConfirmation({ appointment, onViewAll }) {
  return (
    <section>
      <h1>Appointment booked</h1>
      <p className="success" role="status">Your booking is confirmed. Keep ID {appointment.appointment_id} for reference.</p>
      <BookingSummary details={appointment} />
      <button type="button" className="primary" onClick={onViewAll}>View my appointments</button>
    </section>
  )
}
