import { useCallback, useEffect, useState } from 'react'
import { Check, ClipboardList, X } from 'lucide-react'
import StaffTrends from '../components/StaffTrends'
import { api } from '../lib/api'

export default function Counsellor() {
  const [appointments, setAppointments] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [updatingId, setUpdatingId] = useState(null)

  const loadAppointments = useCallback(async () => {
    setError('')
    try {
      const result = await api.getAppointments()
      setAppointments(result.appointments)
    } catch (requestError) {
      setError(requestError.message || 'Unable to load appointment requests.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadAppointments()
  }, [loadAppointments])

  const decide = async (appointment, status) => {
    setUpdatingId(appointment.id)
    setError('')
    try {
      await api.decideAppointment(appointment.id, status)
      await loadAppointments()
    } catch (requestError) {
      setError(requestError.message || 'Unable to update this request.')
    } finally {
      setUpdatingId(null)
    }
  }

  const pendingCount = appointments.filter(item => item.status === 'pending').length

  return (
    <div className="page-container">
      <div className="mb-7">
        <div className="inline-flex items-center gap-2 rounded-full bg-teal-50 border border-teal-100 px-3 py-1.5 text-xs font-medium text-teal-800 mb-3">
          <ClipboardList size={14} /> Counsellor workspace
        </div>
        <h1 className="section-title mb-1">Counselling dashboard</h1>
        <p className="text-sm text-calm-500">Review appointment requests and follow campus well-being trends.</p>
      </div>

      <StaffTrends />

      <section className="card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
          <div>
            <h2 className="text-lg font-semibold text-calm-900">Appointment requests</h2>
            <p className="text-sm text-calm-500 mt-1">Accept or reject pending student requests.</p>
          </div>
          <span className="badge bg-amber-50 text-amber-700">{pendingCount} pending</span>
        </div>

        {error && <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">{error}</p>}
        {loading ? (
          <p className="text-sm text-calm-500 py-5">Loading requests…</p>
        ) : appointments.length === 0 ? (
          <p className="text-sm text-calm-500 py-5">There are no appointment requests yet.</p>
        ) : (
          <div className="space-y-3">
            {appointments.map(item => (
              <article key={item.id} className="rounded-xl border border-calm-100 p-4">
                <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-3">
                  <div>
                    <p className="font-semibold text-calm-900">{item.student_name}</p>
                    <p className="text-sm text-calm-500">{item.student_email}</p>
                    <p className="text-sm text-calm-700 mt-2">{item.counselor}</p>
                    {item.message && <p className="text-sm text-calm-600 mt-2 whitespace-pre-wrap">{item.message}</p>}
                  </div>
                  <div className="md:text-right shrink-0">
                    <p className="text-sm font-medium text-calm-800">{item.preferred_date}</p>
                    <p className="text-sm text-calm-500">{item.preferred_time}</p>
                    <span className={`badge mt-2 ${item.status === 'accepted' ? 'bg-green-50 text-green-700' : item.status === 'rejected' ? 'bg-red-50 text-red-700' : 'bg-amber-50 text-amber-700'}`}>
                      {item.status}
                    </span>
                  </div>
                </div>
                {item.status === 'pending' && (
                  <div className="flex gap-2 mt-4 pt-3 border-t border-calm-100">
                    <button onClick={() => decide(item, 'accepted')} disabled={updatingId === item.id} className="btn-primary text-sm py-2 px-3">
                      <Check size={15} /> Accept
                    </button>
                    <button onClick={() => decide(item, 'rejected')} disabled={updatingId === item.id} className="btn-secondary text-sm py-2 px-3">
                      <X size={15} /> Reject
                    </button>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
