import { useState } from 'react'
import { BriefcaseBusiness, Check, FileText, History, ListChecks, LockKeyhole, Sparkles } from 'lucide-react'
import { dateLabel, Modal, Notice, Spinner, Status, STATUSES } from './ui.jsx'

export default function Review({ application, request, onChange, onClose, aiReady, onListChange }) {
  const [tab, setTab] = useState('comparison')
  const [status, setStatus] = useState(application.status)
  const [notes, setNotes] = useState(application.notes)
  const [busy, setBusy] = useState('')
  const [reviewError, setReviewError] = useState('')
  const [saveError, setSaveError] = useState('')
  const [saved, setSaved] = useState(false)
  const review = application.ai_review
  const changed = status !== application.status || notes.trim() !== application.notes

  async function runReview() {
    setBusy('ai')
    setReviewError('')
    try {
      const result = await request(`/applications/${application.id}/ai-review`, { method: 'POST' })
      onChange({ ...application, ai_review: result, has_ai_review: true })
      onListChange()
    } catch (error) {
      setReviewError(error.message)
    } finally {
      setBusy('')
    }
  }

  async function save(event) {
    event.preventDefault()
    setBusy('save')
    setSaveError('')
    setSaved(false)
    try {
      const updated = await request(`/applications/${application.id}`, { method: 'PATCH', body: { status, notes, review_version: application.review_version } })
      setNotes(updated.notes)
      onChange(updated)
      onListChange()
      setSaved(true)
    } catch (error) {
      setSaveError(error.message)
    } finally {
      setBusy('')
    }
  }

  function close() {
    if (busy) return
    if (changed && !window.confirm('Discard your unsaved status and notes?')) return
    onClose()
  }

  return <Modal wide title={application.candidate_name} description={`Candidate review · ${application.job_title}`} onClose={close}>
    <div className="review-meta"><Status value={application.status} /><span><FileText size={15} />{application.filename}</span>{application.candidate_email && <span>{application.candidate_email}</span>}</div>
    <div className="review-columns">
      <div className="min-w-0">
        <nav className="review-tabs" aria-label="Candidate review sections">
          {[['comparison', 'AI comparison', Sparkles], ['resume', 'Resume text', FileText], ['history', 'Status history', History]].map(([key, text, Icon]) => <button type="button" key={key} className={tab === key ? 'tab-active' : ''} aria-pressed={tab === key} onClick={() => setTab(key)}><Icon size={15} />{text}</button>)}
        </nav>
        {tab === 'comparison' && <div className="space-y-4">
          <section className="ai-card">
            <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex items-center gap-3"><span className="ai-icon"><Sparkles size={20} /></span><div><h3>AI evidence brief</h3><p>Gemini · human verification required</p></div></div>
              <button type="button" className="button button-ai" disabled={!aiReady || Boolean(busy)} onClick={runReview}>{busy === 'ai' ? <Spinner /> : <Sparkles size={16} />}{busy === 'ai' ? 'Comparing…' : review ? 'Run again' : 'Run AI review'}</button></div>
            <p className="mt-3">Running a review sends job requirements and resume text to Gemini. Common contact details are masked; use synthetic resumes for demos.</p>
            {!aiReady && <p className="ai-setup"><LockKeyhole size={15} /> Gemini isn’t configured. You can still review the resume and update its status manually.</p>}
          </section>
          {reviewError && <Notice>{reviewError}</Notice>}
          {review ? <>
            <section className="summary-card"><div className="eyebrow">AI-drafted summary</div><p>{review.summary}</p><small>{review.model} · {dateLabel(review.created_at, true)}. Check the summary and quotes against the resume before deciding.</small></section>
            <section className="evidence-list"><h3><ListChecks size={18} /> Requirement evidence</h3>
              {review.matches.map(match => <article key={match.requirement_id} className="evidence-row">
                <div className="flex flex-wrap items-start justify-between gap-2"><h4>{match.requirement_id}. {match.requirement}</h4><Status value={match.assessment} /></div>
                {match.quote ? <blockquote>“{match.quote}” <footer>{match.page ? `PDF page ${match.page}` : 'Resume text'} · quote verified in extraction</footer></blockquote> : <p className="evidence-muted">{match.evidence_warning || 'No supporting quote found in this resume.'}</p>}
              </article>)}
            </section>
          </> : <section className="evidence-list"><h3><ListChecks size={18} /> Job requirements</h3><ol className="numbered-list">{application.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ol></section>}
        </div>}
        {tab === 'resume' && <section className="resume-preview"><h3>Extracted resume text</h3><p>Formatting may differ from the original document.</p>{application.resume_segments.map(({ page, text }, index) => <div className="resume-segment" key={page ?? index}>{page && <h4>PDF page {page}</h4>}<pre>{text}</pre></div>)}</section>}
        {tab === 'history' && <section className="history-panel"><h3>Status history</h3><ol>{application.history.map(event => <li key={event.id}><div><Status value={event.to_status} />{event.from_status && <span className="text-sm text-[var(--muted)]"> from {event.from_status}</span>}</div><p>{event.actor} · {dateLabel(event.created_at, true)}</p></li>)}</ol></section>}
      </div>
      <form className="decision-card" onSubmit={save}>
        <div className="eyebrow"><BriefcaseBusiness size={16} /> HR decision</div><h3>Update candidate</h3><p>Only HR can change the status. No email is sent.</p>
        <label className="field">Candidate status<select disabled={Boolean(busy)} value={status} onChange={event => { setStatus(event.target.value); setSaved(false) }}>{STATUSES.map(value => <option key={value}>{value}</option>)}</select></label>
        <label className="field">Internal notes<textarea rows={5} maxLength={3000} value={notes} onChange={event => { setNotes(event.target.value); setSaved(false) }} disabled={Boolean(busy)} placeholder="Add your observations…" /></label>
        {saveError && <Notice>{saveError}</Notice>}{saved && <Notice type="success">Candidate review saved.</Notice>}
        <button className="button button-primary w-full" disabled={Boolean(busy) || !changed}>{busy === 'save' ? <Spinner /> : <Check size={17} />} Save review</button>
      </form>
    </div>
  </Modal>
}
