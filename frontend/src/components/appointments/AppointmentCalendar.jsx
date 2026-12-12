import { useState } from 'react'

const dateKey = (year, month, day) =>
  `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`

export default function AppointmentCalendar({ dates = [], value, onChange }) {
  const [month, setMonth] = useState(() => {
    const initial = value || dates[0]

    return initial
      ? new Date(`${initial.slice(0, 7)}-01T00:00:00`)
      : new Date()
  })

  if (!dates.length) {
    return <p>No available appointment dates.</p>
  }

  const year = month.getFullYear()
  const monthIndex = month.getMonth()
  const monthKey = dateKey(year, monthIndex, 1).slice(0, 7)

  const firstMonth = dates[0].slice(0, 7)
  const lastMonth = dates[dates.length - 1].slice(0, 7)

  const blankDays = (month.getDay() + 6) % 7
  const numberOfDays = new Date(year, monthIndex + 1, 0).getDate()

  const today = dateKey(
    new Date().getFullYear(),
    new Date().getMonth(),
    new Date().getDate()
  )

  return (
    <div className="calendar">
      <div className="calendar-title">
        <h3>Select appointment date</h3>
        <p>Choose one of the available dates.</p>
      </div>

      <div className="calendar-head">
        <button
          type="button"
          aria-label="Previous month"
          disabled={monthKey <= firstMonth}
          onClick={() => setMonth(new Date(year, monthIndex - 1, 1))}
        >
          {'\u2039'}
        </button>

        <strong>
          {month.toLocaleDateString('en-IN', {
            month: 'long',
            year: 'numeric',
          })}
        </strong>

        <button
          type="button"
          aria-label="Next month"
          disabled={monthKey >= lastMonth}
          onClick={() => setMonth(new Date(year, monthIndex + 1, 1))}
        >
          {'\u203A'}
        </button>
      </div>

      <div className="days">
        {['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'].map((day) => (
          <small key={day}>{day}</small>
        ))}

        {Array.from({ length: blankDays }, (_, index) => (
          <span key={`blank-${index}`} />
        ))}

        {Array.from({ length: numberOfDays }, (_, index) => {
          const day = dateKey(year, monthIndex, index + 1)
          const available = dates.includes(day)

          return (
            <button
              type="button"
              key={day}
              className={[
                available ? 'available' : 'unavailable',
                day === value ? 'selected' : '',
                day === today ? 'today' : '',
              ].join(' ')}
              aria-pressed={day === value}
              disabled={!available}
              onClick={() => onChange(day)}
            >
              {index + 1}
            </button>
          )
        })}
      </div>

      <div className="calendar-legend">
        <span><i className="legend-available" /> Available</span>
        <span><i className="legend-selected" /> Selected</span>
        <span><i className="legend-unavailable" /> Unavailable</span>
      </div>
    </div>
  )
}