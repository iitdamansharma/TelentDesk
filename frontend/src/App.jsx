import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowDownRight, ArrowRight, BriefcaseBusiness, CalendarCheck, CalendarDays, ChevronRight, CircleHelp,
  LayoutDashboard, ListFilter, LockKeyhole, LogOut, Moon, Plus, Search,
  ShieldCheck, Sparkles, Sun, UploadCloud, UsersRound, UserRoundSearch,
} from 'lucide-react'
import { api } from './api.js'
import Assistant from './Assistant.jsx'
import Leave from './Leave.jsx'
import { Attendance, Employees, PeopleDashboard } from './People.jsx'
import { JobForm, UploadForm } from './Forms.jsx'
import Review from './Review.jsx'
import { Brand, dateLabel, initials, Notice, Spinner, Status, STATUSES } from './ui.jsx'

const PEOPLE = [
  ['overview', 'Overview', LayoutDashboard],
  ['employees', 'Employees', UsersRound],
  ['attendance', 'Attendance', CalendarCheck],
  ['leave', 'Leave', CalendarDays],
]
const RECRUITING = [
  ['candidates', 'Candidates', UserRoundSearch],
  ['jobs', 'Job descriptions', BriefcaseBusiness],
]
const PAGES = [...PEOPLE, ...RECRUITING]

function ThemeButton({ theme, onToggle }) {
  const Icon = theme === 'dark' ? Sun : Moon
  const label = `Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`
  return <button className="icon-button theme-button" type="button" title={label} aria-label={label} onClick={onToggle}><Icon size={19} /></button>
}

function SignIn({ onSignIn, theme, onToggle }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    const payload = Object.fromEntries(new FormData(event.currentTarget))
    setPending(true); setError('')
    try {
      onSignIn(await api('/auth/login', { method: 'POST', body: payload }))
    } catch (err) {
      setError(err.message)
    } finally {
      setPending(false)
    }
  }

  return <main className="login-layout">
    <aside className="login-story"><Brand /><div className="login-copy">
      <span className="kicker kicker-dark"><span /> PEOPLE OPERATIONS</span>
      <h1>People at <br />a glance.</h1><p>Manage employee records, attendance, leave, and recruiting in one workspace.</p>
      <div className="login-feature"><span><CalendarCheck size={20} /></span><div><strong>Attendance and leave</strong><small>Daily sheets, leave balances and approvals</small></div></div>
      <div className="login-feature"><span><Sparkles size={20} /></span><div><strong>AI HR Assistant</strong><small>Get answers from the company’s demo policy</small></div></div>
    </div><small className="login-caption">TALENTDESK / LOCAL HRMS</small></aside>
    <section className="login-form-pane"><div className="login-theme"><ThemeButton theme={theme} onToggle={onToggle} /></div><div className="login-card">
      <span className="login-lock"><LockKeyhole size={23} /></span><p className="eyebrow mt-5">WORKSPACE ACCESS</p><h2>Sign in to TalentDesk</h2><p className="login-intro">Use your HR or employee account to access the workspace.</p>
      <form className="form-stack" onSubmit={submit}>
        <label className="field">Work email<input name="email" type="email" autoComplete="username" placeholder="hr@example.com" maxLength={254} required /></label>
        <label className="field">Password<input name="password" type="password" autoComplete="current-password" placeholder="Enter your password" maxLength={128} required /></label>
        {error && <Notice>{error}</Notice>}
        <button className="button button-primary login-submit" disabled={pending}>{pending ? <Spinner /> : <ArrowRight size={17} />} {pending ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <div className="login-help"><CircleHelp size={16} /> Ask your HR administrator if you need sign-in access.</div>
    </div></section>
  </main>
}

function CandidateTable({ records, jobs, filters, setFilters, onOpen, onUpload, pending }) {
  const { query, job, status } = filters
  const results = useMemo(() => records.filter(application =>
    (!job || String(application.job_id) === job) && (!status || application.status === status) &&
    (!query.trim() || [application.candidate_name, application.candidate_email, application.job_title].some(value => value.toLowerCase().includes(query.trim().toLowerCase())))), [records, query, job, status])
  const hasFilter = Boolean(query || job || status)
  return <section className="panel candidate-panel" aria-label="Candidate applications">
    <header className="panel-heading"><div><h2>Candidate applications</h2><p>Find a candidate and open their review.</p></div><span className="count-label">{results.length} {results.length === 1 ? 'application' : 'applications'}</span></header>
    <div className="toolbar">
      <label className="search-box"><Search size={17} /><input type="search" aria-label="Search candidates" placeholder="Search candidates…" value={query} onChange={event => setFilters({ ...filters, query: event.target.value })} /></label>
      <div className="filter-group"><ListFilter size={17} /><select aria-label="Filter by job" value={job} onChange={event => setFilters({ ...filters, job: event.target.value })}><option value="">All jobs</option>{jobs.map(j => <option key={j.id} value={j.id}>{j.title}</option>)}</select>
      <select aria-label="Filter by status" value={status} onChange={event => setFilters({ ...filters, status: event.target.value })}><option value="">All statuses</option>{STATUSES.map(s => <option key={s}>{s}</option>)}</select></div>
    </div>
    {pending && records.length === 0 ? <div className="empty-state"><Spinner size={24} /><p>Loading candidates…</p></div> : results.length ? <div className="table-scroll"><table><thead><tr><th>Candidate</th><th>Job description</th><th>Status</th><th>AI review</th><th>Added</th><th><span className="sr-only">Review</span></th></tr></thead>
      <tbody>{results.map((app, index) => <tr key={app.id}><td><button className="candidate-name" onClick={() => onOpen(app.id)}><span className={`avatar avatar-${index % 4}`}>{initials(app.candidate_name)}</span><span><strong>{app.candidate_name}</strong><small>{app.candidate_email || app.filename}</small></span></button></td><td>{app.job_title}</td><td><Status value={app.status} /></td><td>{app.has_ai_review ? <span className="ai-available"><Sparkles size={15} /> Available</span> : <span className="table-muted">Not run</span>}</td><td className="table-muted whitespace-nowrap">{dateLabel(app.created_at)}</td><td><button className="icon-button" aria-label={`Review ${app.candidate_name}`} onClick={() => onOpen(app.id)}><ChevronRight size={19} /></button></td></tr>)}</tbody>
    </table></div> : <div className="empty-state"><span className="empty-icon"><UsersRound size={26} /></span><h3>{hasFilter ? 'No matching applications' : 'No candidates yet'}</h3><p>{hasFilter ? 'Try a different search or clear the filters.' : 'Upload a resume to start the first candidate review.'}</p>{hasFilter ? <button className="button button-secondary" onClick={() => setFilters({ query: '', job: '', status: '' })}>Clear filters</button> : <button className="button button-primary" onClick={() => onUpload()}><UploadCloud size={17} /> Upload resume</button>}</div>}
  </section>
}

function Jobs({ jobs, onNew, onUpload, onFilter, pending }) {
  return <section className="panel jobs-panel">
    <header className="panel-heading"><div><h2>Job descriptions</h2><p>Each job defines the requirements used for resume comparison.</p></div><span className="count-label">{jobs.length} {jobs.length === 1 ? 'job' : 'jobs'}</span></header>
    {pending && !jobs.length ? <div className="empty-state"><Spinner size={24} /><p>Loading jobs…</p></div> : jobs.length ? <div className="jobs-grid">{jobs.map(job => <article className="job-card" key={job.id}>
      <span className="stat-icon stat-blue"><BriefcaseBusiness size={21} /></span><h3>{job.title}</h3><p>{job.requirements.length} {job.requirements.length === 1 ? 'requirement' : 'requirements'} · {job.application_count} {job.application_count === 1 ? 'application' : 'applications'}</p>
      <details><summary>View requirements</summary><ol className="numbered-list">{job.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ol></details>
      <div className="job-actions"><button className="button button-secondary" onClick={() => onFilter(job.id)}>View candidates</button><button className="button button-primary" onClick={() => onUpload(job.id)} aria-label={`Upload resume for ${job.title}`}><UploadCloud size={15} /> Upload</button></div>
    </article>)}</div> : <div className="empty-state"><span className="empty-icon"><BriefcaseBusiness size={26} /></span><h3>No job descriptions yet</h3><p>Create a job and list its requirements before uploading a resume.</p><button className="button button-primary" onClick={onNew}><Plus size={17} /> Create a job</button></div>}
  </section>
}

function Workspace({ session, endSession, theme, onToggle }) {
  const isHr = session.user.role === 'hr'
  const [page, setPage] = useState(isHr ? 'overview' : 'leave')
  const [attendanceDay, setAttendanceDay] = useState(null)
  const [jobs, setJobs] = useState([])
  const [records, setRecords] = useState([])
  const [pending, setPending] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [filters, setFilters] = useState({ query: '', job: '', status: '' })
  const [dialog, setDialog] = useState(null)
  const [active, setActive] = useState(null)
  const [opening, setOpening] = useState(false)
  const displayPage = PAGES.find(([id]) => id === page)[1]

  const request = useCallback(async (path, options) => {
    try { return await api(path, options) } catch (error) {
      if (error.status === 401) endSession()
      throw error
    }
  }, [endSession])
  const refresh = useCallback(async () => {
    try {
      const [jobData, applicationData] = await Promise.all([request('/jobs'), request('/applications')])
      setJobs(jobData); setRecords(applicationData); setError('')
    } catch (error) { setError(error.message) }
    finally { setPending(false) }
  }, [request])
  const isRecruiting = RECRUITING.some(([id]) => id === page)
  useEffect(() => { if (isHr && isRecruiting) refresh() }, [refresh, isHr, isRecruiting])
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(''), 5500)
    return () => clearTimeout(timer)
  }, [toast])

  function upload(jobId) {
    setDialog(jobs.length ? { type: 'upload', jobId } : { type: 'job', thenUpload: true })
  }
  function jobCreated(job) {
    setJobs(previous => [job, ...previous])
    setDialog(dialog.thenUpload ? { type: 'upload', jobId: job.id } : null)
    setToast(`Job description created: ${job.title}`)
    refresh()
  }
  function resumeAdded(application) {
    setDialog(null)
    setActive(application)
    setToast('Resume uploaded and text extracted.')
    refresh()
  }
  async function open(appId) {
    if (opening) return
    setOpening(true); setError('')
    try { setActive(await request(`/applications/${appId}`)) } catch (error) { setError(error.message) }
    finally { setOpening(false) }
  }
  async function signOut() {
    try { await request('/auth/logout', { method: 'POST' }); endSession() } catch (error) { setError(error.message) }
  }

  function navigate(next, day = null) { if (next === 'attendance') setAttendanceDay(day); setPage(next) }
  const description = {
    overview: 'See today’s headcount, attendance, and pending leave in one place.',
    employees: 'Manage the employee directory and self-service access.',
    attendance: 'Record and update attendance by day.',
    leave: isHr ? 'See team time off and review pending requests.' : 'Check your balances and request time off.',
    candidates: 'Find candidate applications and track review decisions.',
    jobs: 'Define what you’re looking for before comparing resumes.',
  }
  function sidebarGroup(label, items) {
    return <div className="side-nav"><p>{label}</p><nav aria-label={label}>{items.map(([id, text, Icon]) => <button key={id} className={page === id ? 'side-active' : ''} aria-current={page === id ? 'page' : undefined} onClick={() => navigate(id)}><Icon size={19} />{text}{page === id && <ChevronRight size={15} className="side-chevron" />}</button>)}</nav></div>
  }

  return <div className="workspace">
    <aside className="sidebar"><Brand /><div className="sidebar-groups">{sidebarGroup('PEOPLE OPERATIONS', isHr ? PEOPLE : PEOPLE.filter(([id]) => id === 'leave'))}{isHr && sidebarGroup('RECRUITING', RECRUITING)}</div>
      <div className="sidebar-footer"><span><ShieldCheck size={16} /> {isHr ? 'HR administrator' : 'Employee portal'}</span><p>Local TalentDesk workspace</p></div></aside>
    <div className="content-area">
      <header className="topbar"><div className="crumb"><span>{isRecruiting ? 'Recruiting' : 'People operations'}</span><ChevronRight size={15} /><strong>{displayPage}</strong></div><div className="top-actions"><ThemeButton theme={theme} onToggle={onToggle} /><span className="top-avatar" title={session.user.email}>{initials(session.user.name || session.user.email.split('@')[0])}</span><button className="icon-button signout" onClick={signOut} aria-label="Sign out" title="Sign out"><LogOut size={19} /></button></div></header>
      <main className="dashboard">
        <div className="page-heading"><div><span className="kicker"><span /> {isRecruiting ? 'RECRUITING' : 'PEOPLE OPERATIONS'}</span><h1>{page === 'overview' ? 'People overview' : page === 'leave' ? (isHr ? 'Leave management' : 'My leave') : displayPage}</h1><p>{description[page]}</p></div><div className="page-actions">
          {page === 'jobs' && <button className="button button-primary" onClick={() => setDialog({ type: 'job' })}><Plus size={18} /> Create job</button>}
          {page === 'candidates' && <button className="button button-primary" onClick={() => upload()}><UploadCloud size={18} /> Upload resume</button>}
        </div></div>
        {error && <Notice>{error} <button className="text-link" onClick={refresh}>Refresh workspace</button></Notice>}
        {opening && <p className="loading-inline" role="status"><Spinner /> Opening candidate review…</p>}
        {page === 'overview' && <>
          <section className="assessment-card" aria-label="Core assessment recruiting workflow">
            <span className="people-stat-icon tile-indigo"><BriefcaseBusiness size={22} /></span>
            <div className="assessment-copy"><span className="eyebrow">CORE ASSESSMENT · RECRUITING</span><h2>Job descriptions</h2><p>Create a JD, upload a PDF or DOCX resume, then compare it against the requirements before making an HR decision.</p></div>
            <div className="page-actions"><button className="button button-secondary" onClick={() => navigate('jobs')}>View job descriptions <ArrowRight size={16} /></button><button className="button button-primary" onClick={() => { navigate('jobs'); setDialog({ type: 'job' }) }}><Plus size={17} /> Create job description</button></div>
          </section>
          <PeopleDashboard request={request} onNavigate={navigate} />
        </>}
        {page === 'employees' && <Employees request={request} />}
        {page === 'attendance' && <Attendance request={request} initialDay={attendanceDay} />}
        {page === 'leave' && <Leave request={request} isHr={isHr} />}
        {page === 'jobs' && <Jobs jobs={jobs} onNew={() => setDialog({ type: 'job' })} onUpload={upload} onFilter={jobId => { setFilters({ query: '', job: String(jobId), status: '' }); setPage('candidates') }} pending={pending} />}
        {page === 'candidates' && <CandidateTable records={records} jobs={jobs} filters={filters} setFilters={setFilters} onOpen={open} onUpload={upload} pending={pending} />}
        <footer className="workspace-footer"><span><span className="footer-dot" /> LOCAL WORKSPACE</span><span><ArrowDownRight size={14} /> People operations workspace</span></footer>
      </main>
    </div>
    <Assistant request={request} user={session.user} aiReady={session.ai_configured} />
    {toast && <div className="toast"><Notice type="success">{toast}</Notice></div>}
    {dialog?.type === 'job' && <JobForm request={request} onClose={() => setDialog(null)} onCreated={jobCreated} />}
    {dialog?.type === 'upload' && <UploadForm jobs={jobs} initialJob={dialog.jobId} request={request} onClose={() => setDialog(null)} onCreated={resumeAdded} />}
    {active && <Review key={active.id} application={active} request={request} onChange={setActive} onClose={() => setActive(null)} aiReady={session.ai_configured} onListChange={refresh} />}
  </div>
}

export default function App() {
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem('talentdesk.theme') === 'dark' ? 'dark' : 'light' } catch { return 'light' }
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('talentdesk.theme', theme) } catch { /* Storage may be disabled. */ }
  }, [theme])
  const onToggle = () => setTheme(previous => previous === 'dark' ? 'light' : 'dark')
  const [session, setSession] = useState(undefined)
  const [startupError, setStartupError] = useState('')
  const endSession = useCallback(() => setSession(null), [])
  const readSession = useCallback(async () => {
    setStartupError(''); setSession(undefined)
    try { setSession(await api('/auth/session')) } catch (error) {
      if (error.status !== 401) setStartupError(error.message)
      setSession(null)
    }
  }, [])
  useEffect(() => { readSession() }, [readSession])
  if (startupError) return <main className="startup"><Brand /><Notice>{startupError}</Notice><button className="button button-primary" onClick={readSession}>Try again</button></main>
  if (session === undefined) return <main className="startup"><Brand /><p className="loading-inline" role="status"><Spinner /> Opening your workspace…</p></main>
  return session ? <Workspace session={session} endSession={endSession} theme={theme} onToggle={onToggle} /> : <SignIn onSignIn={setSession} theme={theme} onToggle={onToggle} />
}
