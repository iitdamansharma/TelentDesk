import { useRef, useState } from 'react'
import { ArrowRight, FileText, Plus, UploadCloud } from 'lucide-react'
import { Modal, Notice, Spinner } from './ui.jsx'

export function JobForm({ request, onClose, onCreated }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const requirements = data.get('requirements').split(/\r?\n/).map(line => line.trim()).filter(Boolean)
    if (requirements.length < 1 || requirements.length > 20 || requirements.some(line => line.length > 500)) {
      setError('Add 1–20 requirements, one per line, with up to 500 characters each.')
      return
    }
    setError(''); setBusy(true)
    try {
      const job = await request('/jobs', { method: 'POST', body: { title: data.get('title'), requirements } })
      onCreated(job)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return <Modal title="Create job description" description="List the requirements you want to review against each resume." onClose={() => { if (!busy) onClose() }}>
    <form className="form-stack" onSubmit={submit}>
      <label className="field">Job title<input name="title" placeholder="e.g. Backend Engineer" maxLength={100} required autoFocus /></label>
      <label className="field">Job requirements <span className="field-help">One requirement per line. Up to 20.</span><textarea name="requirements" rows={6} maxLength={10020} placeholder={'Build APIs with Python and FastAPI\nWrite automated tests with pytest\nWork with a relational database'} required /></label>
      {error && <Notice>{error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-secondary" onClick={onClose} disabled={busy}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? <Spinner /> : <Plus size={17} />} Create job</button></div>
    </form>
  </Modal>
}

export function UploadForm({ jobs, initialJob, request, onClose, onCreated }) {
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const input = useRef(null)

  function choose(file) {
    setError('')
    if (!file) return setSelected(null)
    if (!/\.(pdf|docx)$/i.test(file.name) || file.size < 1 || file.size > 8 * 1024 * 1024) {
      input.current.value = ''
      setSelected(null)
      return setError('Choose a non-empty PDF or DOCX file up to 8 MB.')
    }
    setSelected(file)
  }

  async function submit(event) {
    event.preventDefault()
    if (!selected) return setError('Choose a resume to upload.')
    const data = new FormData(event.currentTarget)
    data.set('file', selected)
    setError(''); setBusy(true)
    try {
      const application = await request('/applications', { method: 'POST', body: data })
      onCreated(application)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <Modal title="Upload resume" description="Add a candidate to a job and extract the resume text." onClose={() => { if (!busy) onClose() }}>
    <form className="form-stack" onSubmit={submit}>
      <label className="field">Candidate name<input name="candidate_name" maxLength={120} placeholder="e.g. Alex Morgan" required autoFocus /></label>
      <label className="field">Candidate email <span className="field-help">Optional · for reference only</span><input name="candidate_email" type="email" maxLength={254} placeholder="alex@example.com" /></label>
      <label className="field">Job description<select name="job_id" defaultValue={initialJob || ''} required><option value="" disabled>Select a job</option>{jobs.map(job => <option key={job.id} value={job.id}>{job.title}</option>)}</select></label>
      <div className="field">Resume file
        <div className="upload-box" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); if (!busy) choose(event.dataTransfer.files[0]) }}>
          <input ref={input} type="file" className="sr-only" id="resume-file" tabIndex={-1} accept=".pdf,.docx" onChange={event => choose(event.target.files[0])} />
          {selected ? <FileText size={23} /> : <UploadCloud size={23} />}
          <div><button className="upload-trigger" type="button" onClick={() => input.current.click()} disabled={busy}>{selected ? selected.name : 'Choose a file'}</button><p>{selected ? `${Math.max(1, Math.ceil(selected.size / 1024))} KB · Click to replace` : 'or drag it here · PDF or DOCX, up to 8 MB'}</p></div>
        </div>
      </div>
      {error && <Notice>{error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-secondary" onClick={onClose} disabled={busy}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? <Spinner /> : <ArrowRight size={17} />} {busy ? 'Extracting…' : 'Upload and review'}</button></div>
    </form>
  </Modal>
}
