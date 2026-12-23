import { useCallback, useEffect, useState } from 'react'
import { Notice, Spinner } from './ui.jsx'

export const LEVELS = ['Employee', 'Manager', 'VP', 'HR', 'Labor category']
export const BANDS = ['B1', 'B2', 'B3', 'B4', 'B5']
export const CATEGORIES = ['Earned Leave', 'Casual Leave', 'Hospitality Leave']

export function dateKey(value = new Date()) {
  const parts = [value.getFullYear(), value.getMonth() + 1, value.getDate()]
  return parts.map((part, i) => String(part).padStart(i ? 2 : 4, '0')).join('-')
}
export const localDate = key => new Date(`${key}T12:00:00`)
export const shortDate = key => new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(localDate(key))
export const monthTitle = month => new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(localDate(`${month}-01`))

export function useRemote(request, path) {
  const [state, set] = useState({ path: '', data: null, error: '', pending: true })
  const [revision, bump] = useState(0)
  const refresh = useCallback(() => bump(value => value + 1), [])
  useEffect(() => {
    if (!path) return
    let active = true
    set(previous => ({ path, data: previous.path === path ? previous.data : null, error: '', pending: true }))
    request(path).then(data => { if (active) set({ path, data, error: '', pending: false }) }, error => {
      if (active) set(previous => ({ ...previous, path, pending: false, error: error.message }))
    })
    return () => { active = false }
  }, [request, path, revision])
  return { ...(state.path === path ? state : { data: null, pending: Boolean(path), error: '' }), refresh }
}

export function LoadState({ state, name }) {
  if (state.error) return <Notice>{state.error} <button className="text-link" onClick={state.refresh}>Try again</button></Notice>
  return state.pending && !state.data ? <p className="loading-inline" role="status"><Spinner /> Loading {name}…</p> : null
}

export function PeopleBadge({ value }) {
  const tone = { Present: 'positive', Active: 'positive', Approved: 'positive', Absent: 'negative', Rejected: 'negative', Pending: 'waiting', Cancelled: 'neutral', Unmarked: 'neutral', Archived: 'neutral' }[value] || 'neutral'
  return <span className={`people-badge tone-${tone}`}><i />{value}</span>
}

export function PanelTitle({ title, subtitle, children }) {
  return <header className="panel-heading people-panel-title"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{children}</header>
}
