
import { useState } from 'react'
import PatientAuth from './components/patient/PatientAuth'
import AppointmentModule from './pages/appointments/AppointmentModule'

function App() {
  const [patient, setPatient] = useState(null)

  return (
    <>
      <PatientAuth
        onLogin={setPatient}
        onLogout={() => setPatient(null)}
      />

      {patient && (
        <AppointmentModule patient={patient} />
      )}
    </>
  )
}

export default App
