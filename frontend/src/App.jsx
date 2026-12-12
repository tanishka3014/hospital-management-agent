
import { useEffect, useState } from 'react'
import './App.css'

const API_URL = 'http://127.0.0.1:8000/doctors/'

function App() {
  const [doctors, setDoctors] = useState([])
  const [specialities, setSpecialities] = useState([])
  const [branches, setBranches] = useState([])

  const [search, setSearch] = useState('')
  const [speciality, setSpeciality] = useState('')
  const [branch, setBranch] = useState('')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Store the selected doctor's details
  const [selectedDoctor, setSelectedDoctor] = useState(null)

  // Fetch specialities and branches from PostgreSQL
  useEffect(() => {
    const fetchFilterOptions = async () => {
      try {
        const [specialityResponse, branchResponse] = await Promise.all([
          fetch(`${API_URL}specialities`),
          fetch(`${API_URL}branches`)
        ])

        if (!specialityResponse.ok || !branchResponse.ok) {
          throw new Error('Could not fetch filter options')
        }

        const specialityData = await specialityResponse.json()
        const branchData = await branchResponse.json()

        setSpecialities(specialityData)
        setBranches(branchData)
      } catch (err) {
        console.error('Filter options error:', err)
      }
    }

    fetchFilterOptions()
  }, [])

  // Fetch doctors whenever filters change
  useEffect(() => {
    const fetchDoctors = async () => {
      try {
        setLoading(true)
        setError('')

        const params = new URLSearchParams()

        if (search.trim()) {
          params.append('search', search.trim())
        }

        if (speciality) {
          params.append('speciality', speciality)
        }

        if (branch) {
          params.append('branch', branch)
        }

        const response = await fetch(`${API_URL}?${params.toString()}`)

        if (!response.ok) {
          throw new Error('Could not fetch doctors')
        }

        const data = await response.json()
        setDoctors(data)

      } catch (err) {
        setError('Unable to connect to the hospital server. Please try again.')
      } finally {
        setLoading(false)
      }
    }

    fetchDoctors()
  }, [search, speciality, branch])

  return (
    <div className="app">

      {/* Navigation bar */}
      <header className="navbar">
        <h2>🏥 Hospital Management</h2>
        <span>Doctor Directory</span>
      </header>

      <main className="container">

        {/* Hero section */}
        <section className="hero">
          <h1>Find Your Doctor</h1>
          <p>Choose the right specialist for your healthcare needs.</p>
        </section>

        {/* Search and filters */}
        <section className="filters">

          <input
            type="text"
            placeholder="Search doctor by name..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />

          <select
            value={speciality}
            onChange={e => setSpeciality(e.target.value)}
          >
            <option value="">All Specialities</option>

            {specialities.map(item => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <select
            value={branch}
            onChange={e => setBranch(e.target.value)}
          >
            <option value="">All Branches</option>

            {branches.map(item => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

        </section>

        {/* Results heading */}
        <div className="results-heading">
          <h2>Available Doctors</h2>
          <span>{doctors.length} doctors found</span>
        </div>

        {loading && (
          <p className="message">Loading doctors...</p>
        )}

        {error && (
          <p className="error">{error}</p>
        )}

        {!loading && !error && doctors.length === 0 && (
          <p className="message">
            No doctors found. Try different filters.
          </p>
        )}

        {/* Doctor cards */}
        <section className="doctor-grid">

          {doctors.map(doctor => (

            <article className="doctor-card" key={doctor.doctor_id}>

              <div className="doctor-icon">👨‍⚕️</div>

              <div className="doctor-info">

                <span className="doctor-id">
                  {doctor.doctor_id}
                </span>

                <h3>{doctor.full_name}</h3>

                <p className="speciality">
                  {doctor.speciality}
                </p>

                <p>
                  <strong>Qualification:</strong> {doctor.qualification}
                </p>

                <p>
                  <strong>Experience:</strong> {doctor.experience_years} years
                </p>

                <p>
                  <strong>Branch:</strong> {doctor.branch}
                </p>

                <p className="fee">
                  Consultation Fee: ₹{doctor.consultation_fee}
                </p>

                <span className="status">
                  {doctor.profile_status}
                </span>

                <button
                  className="view-details-btn"
                  onClick={() => setSelectedDoctor(doctor)}
                >
                  View Details
                </button>

              </div>
            </article>

          ))}

        </section>

      </main>

      {/* Doctor details popup */}
      {selectedDoctor && (

        <div
          className="modal-overlay"
          onClick={() => setSelectedDoctor(null)}
        >

          <div
            className="doctor-modal"
            onClick={e => e.stopPropagation()}
          >

            <button
              className="modal-close"
              onClick={() => setSelectedDoctor(null)}
              aria-label="Close doctor details"
            >
              ×
            </button>

            <div className="modal-icon">👨‍⚕️</div>

            <h2>{selectedDoctor.full_name}</h2>

            <p className="modal-speciality">
              {selectedDoctor.speciality}
            </p>

            <div className="modal-details">

              <p>
                <strong>Doctor ID:</strong>
                {selectedDoctor.doctor_id}
              </p>

              <p>
                <strong>Qualification:</strong>
                {selectedDoctor.qualification}
              </p>

              <p>
                <strong>Experience:</strong>
                {selectedDoctor.experience_years} years
              </p>

              <p>
                <strong>Hospital Branch:</strong>
                {selectedDoctor.branch}
              </p>

              <p>
                <strong>Consultation Fee:</strong>
                ₹{selectedDoctor.consultation_fee}
              </p>

              <p>
                <strong>Profile Status:</strong>
                {selectedDoctor.profile_status}
              </p>

            </div>

            <button
              className="modal-done-btn"
              onClick={() => setSelectedDoctor(null)}
            >
              Close
            </button>

          </div>

        </div>

      )}

    </div>
  )
}

export default App
