import { useEffect, useState } from 'react'
import { api, demoPatient } from '../../services/appointmentService'
import DoctorSelector from '../../components/appointments/DoctorSelector'
import DateTimePicker from '../../components/appointments/DateTimePicker'
import BookingSummary from '../../components/appointments/BookingSummary'

export default function AppointmentBooking({ onBooked }) {
  const [branches, setBranches] = useState(null)
  const [specialities, setSpecialities] = useState([])
  const [doctors, setDoctors] = useState(null)

  const [branch, setBranch] = useState('')
  const [speciality, setSpeciality] = useState('')
  const [doctor, setDoctor] = useState(null)
  const [slot, setSlot] = useState({})

  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadingSpecialities, setLoadingSpecialities] = useState(false)
  const [loadingDoctors, setLoadingDoctors] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true

    api.branches()
      .then((data) => {
        if (active) setBranches(data)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })

    return () => {
      active = false
    }
  }, [])

  async function chooseBranch(id) {
    setBranch(id)
    setSpeciality('')
    setSpecialities([])
    setDoctors(null)
    setDoctor(null)
    setSlot({})
    setError('')

    if (!id) return

    setLoadingSpecialities(true)

    try {
      setSpecialities(await api.specialities(id))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoadingSpecialities(false)
    }
  }

  async function chooseSpeciality(name) {
    setSpeciality(name)
    setDoctors(null)
    setDoctor(null)
    setSlot({})
    setError('')

    if (!name) return

    setLoadingDoctors(true)

    try {
      setDoctors(await api.doctors(branch, name))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoadingDoctors(false)
    }
  }

  async function confirmBooking() {
    if (!branch || !doctor || !slot.appointment_date || !slot.appointment_time) {
      setError('Please select a branch, doctor, date and time.')
      return
    }

    setBusy(true)
    setError('')

    try {
      const appointment = await api.book({
        branch_id: branch,
        doctor_id: doctor.doctor_id,
        appointment_date: slot.appointment_date,
        appointment_time: slot.appointment_time,
      })

      onBooked(appointment)
    } catch (e) {
      setError(e.message)
      setSlot({})
      setVersion((previous) => previous + 1)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="booking-page">
      <div className="page-heading">
        <p className="eyebrow">HOSPITAL APPOINTMENTS</p>
        <h1>Book an appointment</h1>
        <p>Select your hospital branch, doctor and a suitable time slot.</p>
      </div>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <div className="filters">
        <label>
          Hospital branch
          <select
            value={branch}
            onChange={(e) => chooseBranch(e.target.value)}
          >
            <option value="">Select a branch</option>
            {branches?.map((item) => (
              <option key={item.branch_id} value={item.branch_id}>
                {item.branch_name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Medical speciality
          <select
            value={speciality}
            disabled={!branch || loadingSpecialities}
            onChange={(e) => chooseSpeciality(e.target.value)}
          >
            <option value="">
              {loadingSpecialities ? 'Loading specialities...' : 'Select a speciality'}
            </option>
            {specialities.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      </div>

      {!branches && !error && (
        <p role="status">Loading hospital branches...</p>
      )}

      {branch && !loadingSpecialities && specialities.length === 0 && (
        <p className="hint">No specialities found for this branch.</p>
      )}

      {speciality && loadingDoctors && (
        <p role="status">Loading doctors...</p>
      )}

      {speciality && doctors && !loadingDoctors && (
        <div className="section-block">
          <h2>Choose your doctor</h2>
          <p className="section-description">
            Select a doctor to view available appointment dates.
          </p>

          <DoctorSelector
            doctors={doctors}
            selected={doctor}
            onSelect={(selectedDoctor) => {
              setDoctor(selectedDoctor)
              setSlot({})
              setError('')
            }}
          />
        </div>
      )}

      {doctor && (
        <div className="section-block">
          <h2>Choose date and time</h2>
          <DateTimePicker
            key={`${doctor.doctor_id}-${version}`}
            doctorId={doctor.doctor_id}
            value={slot}
            onChange={setSlot}
          />
        </div>
      )}

      {slot.appointment_date && slot.appointment_time && doctor && (
        <div className="section-block">
          <h2>Review your appointment</h2>

          <BookingSummary
            details={{
              ...doctor,
              ...slot,
              patient_full_name: demoPatient.name,
            }}
          />

          <button
            type="button"
            className="primary confirm-button"
            disabled={busy}
            onClick={confirmBooking}
          >
            {busy ? 'Confirming booking...' : 'Confirm booking'}
          </button>
        </div>
      )}
    </section>
  )
}