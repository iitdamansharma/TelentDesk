import { useState } from 'react'
import { Archive, ArrowRight, BarChart3, Building2, CalendarDays, Check, ClipboardList, Clock3, Pencil, Plus, RotateCcw, Search, UserCheck, UserRoundPlus, UsersRound, UserX } from 'lucide-react'
import { BANDS, LEVELS, dateKey, localDate, LoadState, PanelTitle, PeopleBadge, shortDate, useRemote } from './people-ui.jsx'
import { initials, Modal, Notice, Spinner } from './ui.jsx'

export function PeopleDashboard({ request, onNavigate }) {
  const [day, setDay] = useState(dateKey)
  const state = useRemote(request, `/people/overview?day=${day}`)
  const data = state.data
  const stats = [
    ['Total employees', data?.employees, UsersRound, 'indigo', 'Active on this date'],
    ['Present', data?.present, UserCheck, 'green', 'Marked present'],
    ['Absent', data?.absent, UserX, 'rose', 'Marked absent'],
    ['Pending leave', data?.pending_leave, Clock3, 'amber', 'Awaiting an HR decision'],
  ]
  const maximum = Math.max(1, ...(data?.trend || []).map(entry => entry.present + entry.absent))
  return <>
    <div className="people-overview-toolbar"><label className="people-date"><CalendarDays size={17} /><span>Attendance date</span><input type="date" max={dateKey()} value={day} onChange={event => { if (event.target.value) setDay(event.target.value) }} /></label><button className="button button-secondary" onClick={() => onNavigate('attendance', day)}>Open attendance <ArrowRight size={16} /></button></div>
    <LoadState state={state} name="dashboard" />
    <div className="stats-grid people-stats" aria-label="People statistics">{stats.map(([label, value, Icon, tone, note]) => <article className="stat-card" key={label}><span className={`people-stat-icon tile-${tone}`}><Icon size={22} /></span><div className="stat-content"><p>{label}</p><strong>{value ?? '—'}</strong><small>{note}</small></div></article>)}</div>
    <div className="people-grid">
      <section className="panel chart-panel"><PanelTitle title="Attendance trend" subtitle="Recorded attendance over seven days"><span className="people-stat-icon tile-indigo"><BarChart3 size={19} /></span></PanelTitle>
        <div className="chart-legend"><span><i className="bar-present" /> Present</span><span><i className="bar-absent" /> Absent</span></div>
        {data ? <div className="bar-chart" role="list" aria-label="Daily attendance totals">{data.trend.map(item => <div className="day-bar" role="listitem" key={item.day} title={`${shortDate(item.day)}: ${item.present} present, ${item.absent} absent`} aria-label={`${shortDate(item.day)}: ${item.present} present, ${item.absent} absent`}>
          <div className="bar-track"><div className="bar-stack" style={{ height: `${(item.present + item.absent) / maximum * 100}%` }}><i className="bar-absent" style={{ flex: item.absent }} /><i className="bar-present" style={{ flex: item.present }} /></div></div>
          <span>{new Intl.DateTimeFormat(undefined, { weekday: 'short' }).format(localDate(item.day))}</span></div>)}</div> : <div className="mini-empty">Attendance appears after you mark the sheet.</div>}
        {data && <div className="chart-footer"><PeopleBadge value="Unmarked" /><span><strong>{data.unmarked}</strong> employees have no mark on {shortDate(day)}.</span></div>}
      </section>
      <section className="panel distribution"><PanelTitle title="Team breakdown" subtitle="Active staff by department"><span className="people-stat-icon tile-indigo"><Building2 size={19} /></span></PanelTitle>
        {data?.departments.length ? <ul>{data.departments.map((item, index) => <li key={item.name}><div><span>{item.name}</span><strong>{item.count}</strong></div><div className="distribution-track"><i style={{ width: `${item.count / data.employees * 100}%`, opacity: Math.max(.42, 1 - index * .12) }} /></div></li>)}</ul> : <div className="mini-empty">No employees to display for this date.</div>}
        <button className="people-text-action" onClick={() => onNavigate('employees')}>View employee directory <ArrowRight size={16} /></button>
      </section>
    </div>
  </>
}

function EmployeeForm({ record, request, onClose, onSaved }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    data.active = !record || record.active || data.active === 'on'
    data.password ||= null
    setBusy(true); setError('')
    try {
      await request(record ? `/people/employees/${record.id}` : '/people/employees', { method: record ? 'PATCH' : 'POST', body: data })
      onSaved(record ? 'Employee profile updated.' : 'Employee added.')
    } catch (error) { setError(error.message) } finally { setBusy(false) }
  }
  return <Modal title={record ? 'Edit employee' : 'Add employee'} description="Manage directory details and optional self-service sign-in." onClose={() => { if (!busy) onClose() }}>
    <form className="form-stack" onSubmit={submit}>
      <label className="field">Full name<input name="name" required maxLength={100} defaultValue={record?.name} placeholder="Maya Chen" autoFocus /></label>
      <label className="field">Work email<input name="email" type="email" required maxLength={254} defaultValue={record?.email} placeholder="maya@example.com" /></label>
      <div className="form-grid"><label className="field">Department<input name="department" required maxLength={100} defaultValue={record?.department} placeholder="Engineering" /></label><label className="field">Job title<input name="title" required maxLength={100} defaultValue={record?.title} placeholder="Software Engineer" /></label></div>
      <div className="form-grid"><label className="field">Level<select name="level" defaultValue={record?.level || 'Employee'}>{LEVELS.map(level => <option key={level}>{level}</option>)}</select></label><label className="field">Band<select name="band" defaultValue={record?.band || 'B1'}>{BANDS.map(band => <option key={band}>{band}</option>)}</select></label></div>
      <label className="field">Start date<input name="joined_on" type="date" required max={dateKey()} min="1900-01-01" defaultValue={record?.joined_on || dateKey()} /></label>
      <label className="field">{record?.has_login ? 'Reset sign-in password' : 'Create sign-in password'} <span className="field-help">Optional · 12 characters minimum{record?.has_login ? '. Leave blank to keep it.' : '. Enables employee self-service.'}</span><input name="password" autoComplete="new-password" type="password" minLength={12} maxLength={128} /></label>
      {record && !record.active && <label className="inline-check"><input name="active" type="checkbox" /> Restore this employee to the active directory</label>}
      {error && <Notice>{error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-secondary" onClick={onClose} disabled={busy}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? <Spinner /> : <Check size={17} />} {record ? 'Save employee' : 'Add employee'}</button></div>
    </form>
  </Modal>
}

export function Employees({ request }) {
  const state = useRemote(request, '/people/employees?include_archived=true')
  const [query, setQuery] = useState('')
  const [showArchive, setShowArchive] = useState(false)
  const [form, setForm] = useState(null)
  const [archive, setArchive] = useState(null)
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState(null)
  const [archiveError, setArchiveError] = useState('')
  const items = (state.data || []).filter(item => (showArchive || item.active) && [item.name, item.email, item.department, item.title].some(value => value.toLowerCase().includes(query.trim().toLowerCase())))
  function changed(text) { state.refresh(); setNotice(text); setForm(null); setArchive(null) }
  async function confirmArchive() {
    setPending(true); setArchiveError('')
    try { await request(`/people/employees/${archive.id}`, { method: 'DELETE' }); changed('Employee archived. Historical records were kept.') }
    catch (error) { setArchiveError(error.message) } finally { setPending(false) }
  }
  return <>
    {notice && <Notice type="success">{notice}</Notice>}
    <LoadState state={state} name="employees" />
    <section className="panel"><PanelTitle title="Employee directory" subtitle="Manage employees, role levels, bands and self-service access."><button className="button button-primary" onClick={() => setForm({})}><UserRoundPlus size={17} /> Add employee</button></PanelTitle>
      <div className="toolbar"><label className="search-box"><Search size={17} /><input aria-label="Search employees" placeholder="Search the directory…" value={query} onChange={event => setQuery(event.target.value)} /></label><label className="inline-check"><input type="checkbox" checked={showArchive} onChange={event => setShowArchive(event.target.checked)} /> Show archived</label></div>
      <div className="table-scroll"><table><thead><tr><th>Employee</th><th>Department</th><th>Level / band</th><th>Account</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>{items.map((item, index) => <tr key={item.id}><td><div className="people-name"><span className={`avatar avatar-${index % 4}`}>{initials(item.name)}</span><span><strong>{item.name}</strong><small>{item.email}</small></span></div></td><td><strong>{item.department}</strong><div className="people-dim">{item.title}</div></td><td>{item.level} <span className="band-chip">{item.band}</span></td><td>{item.has_login ? 'Sign-in enabled' : 'No login'}</td><td><PeopleBadge value={item.active ? 'Active' : 'Archived'} /></td><td><div className="people-actions"><button className="icon-button" aria-label={`Edit ${item.name}`} title="Edit employee" onClick={() => setForm({ record: item })}>{item.active ? <Pencil size={17} /> : <RotateCcw size={17} />}</button>{item.active && <button className="icon-button" aria-label={`Archive ${item.name}`} title="Archive employee" onClick={() => { setArchiveError(''); setArchive(item) }}><Archive size={17} /></button>}</div></td></tr>)}</tbody></table></div>
      {!items.length && !state.pending && <div className="empty-state"><UsersRound size={27} /><h3>No employees found</h3><p>{query ? 'Try a different search.' : 'Add an employee to begin recording attendance.'}</p></div>}
    </section>
    {form && <EmployeeForm record={form.record} request={request} onClose={() => setForm(null)} onSaved={changed} />}
    {archive && <Modal title={`Archive ${archive.name}?`} description="Archived employees cannot sign in. Attendance and leave history are preserved." onClose={() => { if (!pending) setArchive(null) }}><div className="form-stack">{archiveError && <Notice>{archiveError}</Notice>}<div className="dialog-actions"><button className="button button-secondary" disabled={pending} onClick={() => setArchive(null)}>Keep employee</button><button className="button button-danger" disabled={pending} onClick={confirmArchive}>{pending ? <Spinner /> : <Archive size={17} />} Archive employee</button></div></div></Modal>}
  </>
}

export function Attendance({ request, initialDay }) {
  const [day, setDay] = useState(initialDay || dateKey())
  const state = useRemote(request, `/people/attendance?day=${day}`)
  const [edits, setEdits] = useState({})
  const [saved, setSaved] = useState(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const data = saved?.day === day ? saved : state.data
  const entries = data?.entries || []
  const effective = row => Object.hasOwn(edits, row.employee_id) ? edits[row.employee_id] : row.status
  const pendingChanges = entries.filter(row => effective(row) !== row.status)
  const marked = entries.filter(row => effective(row) !== null).length
  async function save() {
    setPending(true); setError(''); setNotice('')
    try {
      const result = await request(`/people/attendance/${day}`, { method: 'PUT', body: { entries: pendingChanges.map(row => ({ employee_id: row.employee_id, status: effective(row) })) } })
      setSaved(result); setEdits({}); setNotice(`Saved attendance for ${shortDate(day)}.`); state.refresh()
    } catch (error) { setError(error.message) } finally { setPending(false) }
  }
  function changeDate(value) {
    if (!value || (pendingChanges.length && !window.confirm('Discard unsaved changes to this attendance sheet?'))) return
    setDay(value); setEdits({}); setSaved(null); setError(''); setNotice('')
  }
  return <>
    <LoadState state={state} name="attendance sheet" />{error && <Notice>{error}</Notice>}{notice && <Notice type="success">{notice}</Notice>}
    <section className="panel"><PanelTitle title="Daily attendance sheet" subtitle="Mark Present or Absent. Unmarked employees are not counted as absent."><button className="button button-primary" onClick={save} disabled={pending || !pendingChanges.length}>{pending ? <Spinner /> : <Check size={17} />} Save attendance</button></PanelTitle>
      <div className="toolbar"><label className="people-date"><CalendarDays size={17} /> Date <input type="date" aria-label="Attendance date" min="1900-01-01" max={dateKey()} value={day} disabled={pending} onChange={event => changeDate(event.target.value)} /></label><div className="people-actions"><span className="count-label">{marked} / {entries.length} marked</span><button className="button button-secondary" disabled={!entries.length || pending} onClick={() => { setEdits(Object.fromEntries(entries.map(row => [row.employee_id, 'Present']))); setNotice('') }}><ClipboardList size={16} /> Mark all present</button></div></div>
      <div className="table-scroll"><table><thead><tr><th>Employee</th><th>Department</th><th>Status</th><th>Mark attendance</th></tr></thead><tbody>{entries.map(row => <tr key={row.employee_id}><td><div className="people-name"><span className="avatar avatar-1">{initials(row.name)}</span><span><strong>{row.name}</strong><small>{row.title}</small></span></div></td><td>{row.department}</td><td><PeopleBadge value={effective(row) || 'Unmarked'} /></td><td><select className="control" aria-label={`Attendance for ${row.name}`} value={effective(row) || ''} disabled={pending} onChange={event => { setEdits({ ...edits, [row.employee_id]: event.target.value || null }); setNotice('') }}><option value="">Unmarked</option><option>Present</option><option>Absent</option></select></td></tr>)}</tbody></table></div>
      {!entries.length && !state.pending && <div className="empty-state"><UsersRound size={27} /><h3>No employees on this sheet</h3><p>Add employees or choose another date.</p></div>}
    </section>
  </>
}
