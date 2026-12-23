import { useEffect, useRef, useState } from 'react'
import { ArrowUp, Bot, ChevronDown, MessageCircle, ShieldCheck, Sparkles } from 'lucide-react'
import { BANDS, LEVELS } from './people-ui.jsx'
import { Notice, Spinner } from './ui.jsx'

const prompts = ['How do I earn leave?', 'How many company holidays?', 'Who approves leave?']

export default function Assistant({ request, user, aiReady }) {
  const [open, setOpen] = useState(false)
  const [level, setLevel] = useState(user.level || '')
  const [band, setBand] = useState(user.band || '')
  const [profile, setProfile] = useState(null)
  const [useGemini, setUseGemini] = useState(false)
  const [messages, setMessages] = useState([])
  const [threadId, setThreadId] = useState(null)
  const [memory, setMemory] = useState(null)
  const [question, setQuestion] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const bottom = useRef(null)
  const opener = useRef(null)
  const title = useRef(null)
  useEffect(() => { if (open) title.current?.focus() }, [open])
  useEffect(() => { if (open) bottom.current?.scrollIntoView({ block: 'nearest' }) }, [open, messages, pending])
  function close() { setOpen(false); opener.current?.focus() }
  function chooseProfile(event) {
    event.preventDefault()
    setProfile({ level, band }); setMessages([]); setThreadId(null); setMemory(null); setError('')
  }
  async function resetChat() {
    const oldThread = threadId
    setProfile(null); setThreadId(null); setMemory(null); setMessages([]); setQuestion(''); setError('')
    if (oldThread) { try { await request(`/people/assistant/${oldThread}`, { method: 'DELETE' }) } catch { /* Old metadata expires automatically. */ } }
  }
  async function ask(text) {
    const value = text.trim()
    if (!value || pending || !profile) return
    setQuestion(''); setPending(true); setError('')
    try {
      const response = await request('/people/assistant', { method: 'POST', body: { ...profile, question: value, thread_id: threadId, use_gemini: useGemini } })
      setThreadId(response.thread_id)
      setMemory(response.memory)
      setMessages(previous => {
        const compacted = response.memory.compacted
        const topics = response.memory.summary_topics
        const retained = compacted ? [{ text: topics.length ? `Earlier turns were compacted to policy topics: ${topics.join(', ')}.` : 'Earlier turns were compacted. No policy topics were retained.', summary: true }] : previous
        return [...retained, { text: value, own: true }, { text: response.answer, mode: response.mode, sources: response.sources }]
      })
    } catch (error) {
      if (error.status === 404) { setThreadId(null); setMemory(null); setMessages([]) }
      setError(error.message); setQuestion(value)
    } finally { setPending(false) }
  }
  return <>
    {open && <aside className="assistant-panel" id="hr-assistant" aria-labelledby="assistant-title" onKeyDown={event => { if (event.key === 'Escape') close() }}>
      <header className="assistant-header"><div className="assistant-logo"><Bot size={23} /></div><div><h2 id="assistant-title" ref={title} tabIndex={-1}>AI HR Assistant</h2><p>Leave, attendance and company policy</p></div><button className="assistant-close" type="button" onClick={close} aria-label="Minimize AI HR Assistant"><ChevronDown size={20} /></button></header>
      {!profile ? <form className="assistant-profile" onSubmit={chooseProfile}>
        <div className="assistant-greeting"><Sparkles size={19} /><div><strong>Let’s set up your policy profile</strong><p>Which role or labor category and band should I use for this chat? This won’t change your sign-in permissions.</p></div></div>
        <div className="form-grid"><label className="field">Role level<select value={level} required onChange={event => setLevel(event.target.value)}><option disabled value="">Select level</option>{LEVELS.map(value => <option key={value}>{value}</option>)}</select></label><label className="field">Band<select value={band} required onChange={event => setBand(event.target.value)}><option disabled value="">Select band</option>{BANDS.map(value => <option key={value}>{value}</option>)}</select></label></div>
        <button className="button button-primary" type="submit">Start chat</button>
      </form> : <>
        <div className="assistant-context"><span><ShieldCheck size={15} /> {profile.level} · {profile.band}</span><button className="people-text-action" onClick={resetChat} disabled={pending}>Reset chat / profile</button></div>
        <div className="assistant-messages" role="log" aria-label="Policy chat messages">
          <div className="assistant-bubble"><p>Ask me about leave balances, company holidays, attendance, or approvals. The demo policy applies the same allowances to all bands.</p></div>
          {messages.map((message, index) => <div className={`assistant-bubble${message.own ? ' assistant-own' : ''}${message.summary ? ' assistant-summary' : ''}`} key={index}><p>{message.text}</p>{Boolean(message.sources?.length) && <ul className="assistant-sources" aria-label="Policy citations">{message.sources.map(source => <li key={source.id}><strong>{source.id}</strong> · {source.title} <span>({source.version})</span></li>)}</ul>}{message.mode && <small>{message.mode}</small>}</div>)}
          {pending && <p className="loading-inline"><Spinner /> Looking up policy…</p>}
          {error && <Notice>{error}</Notice>}
          <div ref={bottom} />
        </div>
        {!messages.length && <div className="assistant-prompts">{prompts.map(prompt => <button key={prompt} onClick={() => ask(prompt)} disabled={pending}>{prompt}</button>)}</div>}
        <form className="assistant-composer" onSubmit={event => { event.preventDefault(); ask(question) }}><input aria-label="Ask a policy question" placeholder="Ask about an HR policy…" maxLength={400} value={question} onChange={event => setQuestion(event.target.value)} required /><button aria-label="Send question" disabled={pending || !question.trim()} className="button button-primary"><ArrowUp size={17} /></button></form>
        <div className="assistant-disclaimer">{memory && <p className="assistant-memory">Chat memory: {memory.estimated_percent}% · compacts above {memory.threshold_percent}%</p>}{aiReady && <label className="inline-check"><input type="checkbox" checked={useGemini} onChange={event => setUseGemini(event.target.checked)} /> Cross-check supported question topics with Gemini</label>}<small>{aiReady && useGemini ? 'Only the current eligible question may be sent. Do not include personal details.' : 'Answers use approved policy text. Raw chat history is not stored on the server.'}</small></div>
      </>}
    </aside>}
    <button ref={opener} className="assistant-fab" type="button" aria-label={open ? 'Close AI HR Assistant' : 'Open AI HR Assistant'} aria-expanded={open} aria-controls={open ? 'hr-assistant' : undefined} onClick={() => open ? close() : setOpen(true)}><MessageCircle size={24} /><span>AI HR Assistant</span></button>
  </>
}
