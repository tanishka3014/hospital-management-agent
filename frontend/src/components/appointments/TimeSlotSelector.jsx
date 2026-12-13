import { showTime } from '../../services/appointmentService'

export default function TimeSlotSelector({ slots, value, onChange }) {
  if (!slots) {
    return <p role="status">Loading time slots...</p>
  }

  if (!slots.length || !slots.some((slot) => slot.available)) {
    return <p>No free slots on this day. Please select another date.</p>
  }

  return (
    <div className="slots">
      {slots.map((slot) => (
        <button
          type="button"
          key={slot.time}
          className={slot.time === value ? 'selected' : ''}
          disabled={!slot.available}
          aria-pressed={slot.time === value}
          onClick={() => onChange(slot.time)}
        >
          {showTime(slot.time)}
        </button>
      ))}

      <p className="hint">
        Unavailable slots are disabled.
      </p>
    </div>
  )
}