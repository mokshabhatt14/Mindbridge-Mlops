import { useCallback, useEffect, useState } from 'react'
import { CalendarDays, Plus, RefreshCw, Users } from 'lucide-react'
import StaffTrends from '../components/StaffTrends'
import { api } from '../lib/api'

const today = new Date().toISOString().slice(0, 10)
const emptyEvent = {
  title: '',
  organizer: '',
  category: 'Wellness',
  event_date: '',
  event_time: '',
  venue: '',
  description: '',
}

export default function Clubs() {
  const [events, setEvents] = useState([])
  const [form, setForm] = useState(emptyEvent)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [updatingId, setUpdatingId] = useState(null)

  const loadEvents = useCallback(async () => {
    setLoading(true)
    try {
      const result = await api.getEvents()
      setEvents(result.events)
      setError('')
    } catch (requestError) {
      setError(requestError.message || 'Unable to load events.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadEvents()
  }, [loadEvents])

  const submit = async event => {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await api.createEvent(form)
      setForm(emptyEvent)
      setNotice('Event published. Student registrations are open.')
      await loadEvents()
    } catch (requestError) {
      setError(requestError.message || 'Unable to publish this event.')
    } finally {
      setSaving(false)
    }
  }

  const toggleRegistration = async event => {
    setUpdatingId(event.id)
    setError('')
    try {
      await api.setEventRegistration(event.id, !event.registration_open)
      await loadEvents()
    } catch (requestError) {
      setError(requestError.message || 'Unable to update registration status.')
    } finally {
      setUpdatingId(null)
    }
  }

  return (
    <div className="page-container">
      <div className="mb-7">
        <div className="inline-flex items-center gap-2 rounded-full bg-purple-50 border border-purple-100 px-3 py-1.5 text-xs font-medium text-purple-800 mb-3">
          <CalendarDays size={14} /> Clubs workspace
        </div>
        <h1 className="section-title mb-1">Campus clubs dashboard</h1>
        <p className="text-sm text-calm-500">Use aggregated well-being trends to plan inclusive campus events and keep sign-ups open.</p>
      </div>

      <StaffTrends />

      <section className="grid lg:grid-cols-[0.85fr_1.15fr] gap-6 items-start">
        <form onSubmit={submit} className="card p-5 sm:p-6 space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-calm-900">Plan an event</h2>
            <p className="text-sm text-calm-500 mt-1">New events are published with student registration open.</p>
          </div>
          <label className="block text-sm font-medium text-calm-700">
            Event name
            <input className="input-field mt-1.5" required minLength={3} maxLength={120} value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} />
          </label>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="block text-sm font-medium text-calm-700">
              Club / organiser
              <input className="input-field mt-1.5" required minLength={2} maxLength={120} value={form.organizer} onChange={e => setForm({ ...form, organizer: e.target.value })} />
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Category
              <select className="input-field mt-1.5" value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}>
                {['Wellness', 'Technical', 'Cultural', 'Sports', 'Arts', 'Volunteering', 'Social', 'Other'].map(category => <option key={category}>{category}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Date
              <input className="input-field mt-1.5" type="date" min={today} required value={form.event_date} onChange={e => setForm({ ...form, event_date: e.target.value })} />
            </label>
            <label className="block text-sm font-medium text-calm-700">
              Time
              <input className="input-field mt-1.5" type="time" required value={form.event_time} onChange={e => setForm({ ...form, event_time: e.target.value })} />
            </label>
          </div>
          <label className="block text-sm font-medium text-calm-700">
            Venue
            <input className="input-field mt-1.5" required minLength={2} maxLength={160} value={form.venue} onChange={e => setForm({ ...form, venue: e.target.value })} />
          </label>
          <label className="block text-sm font-medium text-calm-700">
            Description
            <textarea className="input-field mt-1.5 min-h-24 resize-y" maxLength={2000} value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} />
          </label>
          {error && <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2.5">{error}</p>}
          {notice && <p role="status" className="text-sm text-green-800 bg-green-50 border border-green-200 rounded-xl px-3 py-2.5">{notice}</p>}
          <button className="btn-primary justify-center w-full" disabled={saving}>
            <Plus size={16} /> {saving ? 'Publishing…' : 'Publish event · registrations open'}
          </button>
        </form>

        <section className="card p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
            <div>
              <h2 className="text-lg font-semibold text-calm-900">Planned events</h2>
              <p className="text-sm text-calm-500 mt-1">Registration counts update as students sign up.</p>
            </div>
            <button onClick={loadEvents} disabled={loading} className="btn-secondary text-xs py-2 px-3">
              <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
            </button>
          </div>
          {loading ? (
            <p className="text-sm text-calm-500 py-5">Loading events…</p>
          ) : events.length === 0 ? (
            <p className="text-sm text-calm-500 py-5">No club events yet. Publish one to open student registration.</p>
          ) : (
            <div className="space-y-3">
              {events.map(event => (
                <article key={event.id} className="border border-calm-100 rounded-xl p-4">
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-calm-900">{event.title}</h3>
                      <p className="text-sm text-calm-500">{event.organizer} · {event.category}</p>
                      <p className="text-sm text-calm-600 mt-2">{event.event_date} · {event.event_time} · {event.venue}</p>
                      {event.description && <p className="text-sm text-calm-500 mt-2">{event.description}</p>}
                    </div>
                    <div className="flex items-center gap-2 text-sm text-calm-600 shrink-0">
                      <Users size={15} /> {event.registration_count} registered
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-3 mt-4 pt-3 border-t border-calm-100">
                    <span className={`badge ${event.registration_open ? 'bg-green-50 text-green-700' : 'bg-calm-100 text-calm-600'}`}>
                      Registration {event.registration_open ? 'open' : 'closed'}
                    </span>
                    <button onClick={() => toggleRegistration(event)} disabled={updatingId === event.id} className="btn-secondary text-xs py-2 px-3">
                      {event.registration_open ? 'Close sign-ups' : 'Reopen sign-ups'}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </section>
    </div>
  )
}
