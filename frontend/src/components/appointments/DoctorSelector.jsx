export default function DoctorSelector({ doctors, selected, onSelect }) {
  if (!doctors.length) {
    return (
      <p className="notice">
        No active doctors match this branch and speciality.
      </p>
    )
  }

  return (
    <div className="doctors">
      {doctors.map((doctor) => (
        <button
          type="button"
          className="doctor"
          key={doctor.doctor_id}
          aria-pressed={selected?.doctor_id === doctor.doctor_id}
          onClick={() => onSelect(doctor)}
        >
          <span className="doctor-label">AVAILABLE DOCTOR</span>

          <strong>{doctor.doctor_full_name}</strong>

          <span>{doctor.speciality}</span>
          <span>{doctor.qualification}</span>
          <span>{doctor.experience_years} years of experience</span>
          <span>{doctor.branch_name}</span>

          <b>{'\u20B9'}{doctor.consultation_fee_inr}</b>

          <span className="select-doctor">
            {selected?.doctor_id === doctor.doctor_id
              ? 'Selected'
              : 'Select doctor'}
          </span>
        </button>
      ))}
    </div>
  )
}