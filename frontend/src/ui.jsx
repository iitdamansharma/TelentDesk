import { useEffect, useId, useRef } from 'react'
import { AlertCircle, CheckCircle2, ContactRound, LoaderCircle, X } from 'lucide-react'

export const STATUSES = ['New', 'Under Review', 'Shortlisted', 'Rejected']
const statusStyles = { New: 'new', 'Under Review': 'review', Shortlisted: 'shortlist', Rejected: 'rejected', Supported: 'shortlist', 'Partially supported': 'review', 'Not evidenced': 'neutral' }

export function Status({ value }) {
  return <span className={`badge badge-${statusStyles[value] || 'neutral'}`}><span className="badge-dot" />{value}</span>
}

export function Notice({ children, type = 'error' }) {
  const Icon = type === 'success' ? CheckCircle2 : AlertCircle
  return <div className={`notice notice-${type}`} role={type === 'error' ? 'alert' : 'status'}><Icon size={17} className="shrink-0" /><div>{children}</div></div>
}

export function Spinner({ size = 16 }) {
  return <LoaderCircle aria-hidden="true" size={size} className="shrink-0 animate-spin" />
}

export function Brand() {
  return <div className="brand"><span className="brand-mark"><ContactRound size={21} strokeWidth={2} /></span><span>Talent<span className="brand-accent">Desk</span><small>HR WORKSPACE</small></span></div>
}

export function initials(name) {
  return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]?.toUpperCase()).join('') || '?'
}

export function dateLabel(value, includeTime = false) {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric', ...(includeTime ? { hour: 'numeric', minute: '2-digit' } : {}) }).format(new Date(value))
}

export function Modal({ title, description, onClose, children, wide = false }) {
  const id = useId()
  const descriptionId = useId()
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    const opener = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus()
    }
  }, [])
  return <dialog ref={ref} className={`dialog ${wide ? 'dialog-wide' : ''}`} aria-labelledby={id} aria-describedby={description ? descriptionId : undefined} onCancel={event => { event.preventDefault(); onClose() }}>
    <div className="dialog-frame">
      <header className="dialog-header"><div><h2 id={id}>{title}</h2>{description && <p id={descriptionId}>{description}</p>}</div><button type="button" className="icon-button" aria-label="Close dialog" onClick={onClose}><X size={22} /></button></header>
      <div className="dialog-body">{children}</div>
    </div>
  </dialog>
}
