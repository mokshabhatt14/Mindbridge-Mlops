import { useEffect, useState } from 'react'
import {
  CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts'
import { api } from '../lib/api'

const COLORS = ['#6366f1', '#f59e0b', '#14b8a6', '#8b5cf6']

export default function StaffTrends() {
  const [trends, setTrends] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.getTrends()
      .then(setTrends)
      .catch(requestError => setError(requestError.message || 'Unable to load campus trends.'))
  }, [])

  if (error) {
    return <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-6">{error}</p>
  }
  if (!trends) {
    return <p className="text-sm text-calm-500 mb-6">Loading anonymized campus trends…</p>
  }

  return (
    <section className="mb-8">
      <div className="mb-4">
        <h2 className="text-lg font-semibold text-calm-900">Campus well-being trends</h2>
        <p className="text-sm text-calm-500">Aggregated insights only; no individual student information is shown.</p>
      </div>
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 mb-5">
        {[
          ['Total check-ins', trends.total_checkins],
          ['Active students', trends.active_users],
          ['Common concern', trends.common_concern],
          ['Support navigation', `${trends.support_navigation_rate}%`],
        ].map(([label, value]) => (
          <div key={label} className="card p-4">
            <p className="text-xl font-bold text-brand-700">{value}</p>
            <p className="text-xs text-calm-500 mt-1">{label}</p>
          </div>
        ))}
      </div>
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="card p-5">
          <h3 className="font-semibold text-calm-900 mb-1">Well-being over time</h3>
          <p className="text-xs text-calm-400 mb-3">Average score, scale 1–5</p>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={trends.weekly_wellbeing}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="week" tick={{ fontSize: 11 }} />
              <YAxis domain={[1, 5]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line type="monotone" dataKey="score" stroke="#6366f1" strokeWidth={2.5} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-5">
          <h3 className="font-semibold text-calm-900 mb-1">Common concerns</h3>
          <p className="text-xs text-calm-400 mb-3">Aggregated concern distribution</p>
          <ResponsiveContainer width="100%" height={220}>
            <PieChart>
              <Pie data={trends.concern_distribution} dataKey="percentage" nameKey="concern" cx="50%" cy="50%" outerRadius={78}>
                {trends.concern_distribution.map((entry, index) => (
                  <Cell key={entry.concern} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(value, name) => [`${value}%`, name]} />
            </PieChart>
          </ResponsiveContainer>
          <div className="space-y-2">
            {trends.concern_distribution.map((entry, index) => (
              <div key={entry.concern} className="flex items-center gap-2 text-xs">
                <span className="w-2.5 h-2.5 rounded-full" style={{ background: COLORS[index % COLORS.length] }} />
                <span className="flex-1 text-calm-600">{entry.concern}</span>
                <span className="font-semibold text-calm-700">{entry.percentage}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
