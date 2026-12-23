import { useState } from 'react'
import { CalendarDays, Check, ChevronLeft, ChevronRight, CircleHelp, ClipboardList, Clock3, Pencil, Plus, X } from 'lucide-react'
import { CATEGORIES, dateKey, localDate, LoadState, monthTitle, PanelTitle, PeopleBadge, shortDate, useRemote } from './people-ui.jsx'
import { Modal, Notice, Spinner } from './ui.jsx'

function shifted(month, n) {
  const day = localDate(`${month}-01`)
  day.setMonth(day.getMonth() + n)
  return dateKey(day).slice(0, 7)
}

function Calendar({ month, holidays, requests, onSelect, onMonth }) {
  const first = localDate(`${month}-01`)
  const offset = (first.getDay() + 6) % 7
  const length = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()
  const holidayMap = Object.fromEntries(holidays.map(holiday => [holiday.date, holiday.name]))
  const visible = requests.filter(item => ['Pending', 'Approved'].includes(item.status))
  const today = dateKey()
  const week = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

  return <section className="panel leave-calendar" aria-label="Leave calendar"><PanelTitle title={monthTitle(month)} subtitle="Select a future working day to start a request."><div className="people-actions"><button className="button button-secondary month-today" onClick={() => onMonth(today.slice(0, 7))}>This month</button><button className="icon-button" aria-label="Previous month" onClick={() => onMonth(shifted(month, -1))}><ChevronLeft size={18} /></button><button className="icon-button" aria-label="Next month" onClick={() => onMonth(shifted(month, 1))}><ChevronRight size={18} /></button></div></PanelTitle>
    <div className="calendar-week">{week.map(day => <span key={day}>{day}</span>)}</div>
    <div className="calendar-grid">{Array.from({ length: Math.ceil((length + offset) / 7) * 7 }, (_, i) => {
      const n = i - offset + 1
      if (n < 1 || n > length) return <span key={`space-${i}`} className="calendar-blank" aria-hidden="true" />
      const day = `${month}-${String(n).padStart(2, '0')}`
      const weekend = i % 7 >= 5
      const holiday = holidayMap[day]
      const matches = !weekend && !holiday ? visible.filter(item => item.start_date <= day && day <= item.end_date) : []
      return <button key={day} type="button" className={`calendar-day${day === today ? ' calendar-today' : ''}${weekend || holiday ? ' calendar-rest' : ''}`} aria-label={`${shortDate(day)}${holiday ? `, ${holiday}` : ''}${matches.length ? `, ${matches.length} leave requests` : ''}`} disabled={weekend || Boolean(holiday) || day < today} onClick={() => onSelect(day)}><strong>{n}</strong>{holiday && <span className="calendar-event event-holiday" title={holiday}>{holiday}</span>}{matches.slice(0, 2).map(item => <span key={item.id} className={`calendar-event ${item.status === 'Approved' ? 'event-approved' : 'event-pending'}`} title={`${item.employee_name}: ${item.category}`}>{item.employee_name}</span>)}{matches.length > 2 && <small>+{matches.length - 2} more</small>}</button>
    })}</div>
    <footer className="calendar-legend"><span><i className="event-approved" /> Approved</span><span><i className="event-pending" /> Pending</span><span><i className="event-holiday" /> Company holiday</span></footer>
  </section>
}

function LeaveForm({ form, request, employees, isHr, filter, onClose, onSaved }) {
  const entry = form.entry
  const initial = form.day || dateKey()
  const [start, setStart] = useState(entry?.start_date || initial)
  const [end, setEnd] = useState(entry?.end_date || initial)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (body.employee_id) body.employee_id = Number(body.employee_id)
    setPending(true); setError('')
    try {
      const result = await request(entry ? `/people/leave/${entry.id}` : '/people/leave', { method: entry ? 'PATCH' : 'POST', body })
      onSaved(result, entry ? 'Leave request updated.' : 'Leave submitted for HR approval.')
    } catch (error) { setError(error.message) } finally { setPending(false) }
  }
  return <Modal title={entry ? 'Edit leave request' : 'Apply for leave'} description="Only working days count toward your balance. Pending requests reserve days." onClose={() => { if (!pending) onClose() }}>
    <form className="form-stack" onSubmit={submit}>
      {isHr && !entry && <label className="field">Employee<select name="employee_id" required defaultValue={filter || ''}><option value="" disabled>Select an employee</option>{employees.map(employee => <option key={employee.id} value={employee.id}>{employee.name}</option>)}</select></label>}
      <label className="field">Leave category<select name="category" defaultValue={entry?.category || CATEGORIES[0]}>{CATEGORIES.map(category => <option key={category}>{category}</option>)}</select></label>
      <div className="form-grid"><label className="field">Start date<input required name="start_date" type="date" min={dateKey()} value={start} onChange={event => { setStart(event.target.value); if (event.target.value > end) setEnd(event.target.value) }} /></label><label className="field">End date<input required name="end_date" type="date" min={start || dateKey()} value={end} onChange={event => setEnd(event.target.value)} /></label></div>
      <label className="field">Note <span className="field-help">Optional · visible to HR</span><textarea name="note" rows={3} maxLength={1000} defaultValue={entry?.note} placeholder="Add a short note if needed." /></label>
      {error && <Notice>{error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-secondary" disabled={pending} onClick={onClose}>Close</button><button className="button button-primary" disabled={pending}>{pending ? <Spinner /> : <Check size={17} />} {entry ? 'Save request' : 'Submit request'}</button></div>
    </form>
  </Modal>
}

export default function Leave({ request, isHr }) {
  const [month, setMonth] = useState(() => dateKey().slice(0, 7))
  const [filter, setFilter] = useState('')
  const [form, setForm] = useState(null)
  const [decision, setDecision] = useState(null)
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const directory = useRemote(request, isHr ? '/people/employees' : '')
  const roster = isHr ? directory.data || [] : []
  const state = useRemote(request, `/people/leave?month=${month}${filter ? `&employee_id=${filter}` : ''}`)
  const result = state.data
  function saved(item, text) {
    const nextMonth = item.start_date.slice(0, 7)
    if (nextMonth !== month) setMonth(nextMonth)
    if (isHr && filter && item.employee_id !== Number(filter)) setFilter(String(item.employee_id))
    setNotice(text); setForm(null); state.refresh()
  }
  async function confirmDecision() {
    setPending(true); setError('')
    try {
      const updated = await request(`/people/leave/${decision.item.id}/decision`, { method: 'POST', body: { action: decision.action } })
      setDecision(null); setNotice(`Leave request ${updated.status.toLowerCase()}.`); state.refresh()
    } catch (error) { setError(error.message) } finally { setPending(false) }
  }
  function decide(item, action) { setError(''); setDecision({ item, action }) }
  return <>
    <div className="people-overview-toolbar"><div className="flex flex-wrap items-center gap-3">{isHr && <label className="people-date"><ClipboardList size={17} /> Employee <select aria-label="Filter leave by employee" value={filter} onChange={event => setFilter(event.target.value)}><option value="">All employees</option>{roster.map(employee => <option key={employee.id} value={employee.id}>{employee.name}</option>)}</select></label>}</div><button className="button button-primary" disabled={isHr && !roster.length} onClick={() => setForm({})}><Plus size={17} /> Apply for leave</button></div>
    {notice && <Notice type="success">{notice}</Notice>}<LoadState state={state} name="leave calendar" />{isHr && <LoadState state={directory} name="employee list" />}
    {Boolean(result?.balances.length) && <div className="leave-balances">{result.balances.map(balance => <article className="stat-card" key={balance.category}><span className="people-stat-icon tile-indigo"><CalendarDays size={20} /></span><div className="stat-content"><p>{balance.category}</p><strong>{balance.available}<span className="people-dim"> days</span></strong><small>{balance.reserved} reserved of {balance.allowance} · {balance.category === 'Earned Leave' ? 'accrued to date' : balance.category === 'Casual Leave' ? monthTitle(month) : month.slice(0, 4)}</small></div></article>)}</div>}
    <Calendar month={month} requests={result?.requests || []} holidays={result?.holidays || []} onMonth={setMonth} onSelect={day => { if (!isHr || roster.length) setForm({ day }) }} />
    <section className="panel"><PanelTitle title={isHr ? 'Leave requests' : 'My requests'} subtitle={`Requests touching ${monthTitle(month)}. Company holidays are separate from leave balances.`}><span className="count-label">{result?.requests.length || 0} requests</span></PanelTitle>
      {result?.requests.length ? <div className="table-scroll"><table><thead><tr>{isHr && <th>Employee</th>}<th>Category</th><th>Dates</th><th>Working days</th><th>Status</th><th>Actions</th></tr></thead><tbody>{result.requests.map(item => <tr key={item.id}>{isHr && <td><strong>{item.employee_name}</strong><div className="people-dim">{item.department}</div></td>}<td><strong>{item.category}</strong>{item.note && <div className="people-dim request-note">{item.note}</div>}</td><td className="whitespace-nowrap">{shortDate(item.start_date)}{item.start_date !== item.end_date && ` – ${shortDate(item.end_date)}`}</td><td>{item.working_days}</td><td><PeopleBadge value={item.status} /></td><td><div className="people-actions">
        {item.status === 'Pending' && <button className="icon-button" title="Edit request" aria-label={`Edit leave request for ${item.employee_name}`} onClick={() => setForm({ entry: item })}><Pencil size={16} /></button>}
        {isHr && item.status === 'Pending' && <><button className="button button-secondary compact" onClick={() => decide(item, 'approve')}><Check size={15} /> Approve</button><button className="button button-secondary compact" onClick={() => decide(item, 'reject')}><X size={15} /> Reject</button></>}
        {(item.status === 'Pending' || isHr && item.status === 'Approved') && <button className="button button-secondary compact" onClick={() => decide(item, 'cancel')}>Cancel</button>}
      </div></td></tr>)}</tbody></table></div> : !state.pending && <div className="empty-state"><Clock3 size={26} /><h3>No requests this month</h3><p>Use the calendar or the application button to get started.</p></div>}
    </section>
    <div className="leave-footnote"><CircleHelp size={17} /> <span>Earned Leave accrues twice monthly. Casual Leave resets monthly; Hospitality Leave resets annually. Ask the AI HR Assistant about the demo policy.</span></div>
    {form && <LeaveForm form={form} request={request} employees={roster} isHr={isHr} filter={filter} onClose={() => setForm(null)} onSaved={saved} />}
    {decision && <Modal title={`${decision.action[0].toUpperCase()}${decision.action.slice(1)} this request?`} description={`${decision.item.employee_name} · ${decision.item.category} · ${decision.item.working_days} working day(s)`} onClose={() => { if (!pending) setDecision(null) }}><div className="form-stack">{error && <Notice>{error}</Notice>}<div className="dialog-actions"><button className="button button-secondary" disabled={pending} onClick={() => setDecision(null)}>Go back</button><button className={`button ${decision.action === 'approve' ? 'button-primary' : 'button-danger'}`} disabled={pending} onClick={confirmDecision}>{pending && <Spinner />} Confirm {decision.action === 'cancel' ? 'cancellation' : decision.action === 'reject' ? 'rejection' : 'approval'}</button></div></div></Modal>}
  </>
}
