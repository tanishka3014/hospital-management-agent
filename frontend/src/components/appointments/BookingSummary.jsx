import { showDate, showTime } from '../../services/appointmentService'

export default function BookingSummary({ details }) {
  const data = details || {}

  const rows = [
    ['Appointment ID', data.appointment_id],
    ['Patient', data.patient_full_name],
    ['Doctor', data.doctor_full_name],
    ['Speciality', data.speciality],
    ['Qualification', data.qualification],
    [
      'Experience',
      data.experience_years
        ? `${data.experience_years} years`
        : null,
    ],
    ['Hospital branch', data.branch_name],
    ['Appointment date', showDate(data.appointment_date)],
    ['Appointment time', showTime(data.appointment_time)],
    [
      'Consultation fee',
      data.consultation_fee_inr != null
        ? `${'\u20B9'}${data.consultation_fee_inr}`
        : null,
    ],
    ['Status', data.appointment_status],
  ]

  return (
    <dl className="summary">
      {rows
        .filter(([, value]) => value != null && value !== '')
        .map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
    </dl>
  )
}