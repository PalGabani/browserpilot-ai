import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type TaskStep = {
  title: string
  status: 'pending' | 'running' | 'completed' | 'failed'
}

type Task = {
  id: string
  instruction: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
  progress: number
  created_at: string
  steps: TaskStep[]
  logs: string[]
  result: {
    summary: string
    sources: string[]
    data: { url: string; title: string; description: string; headings: string[]; excerpt: string }[]
  } | null
}

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const examples = [
  { label: 'Inspect a documentation page', value: 'Summarize the key sections on https://fastapi.tiangolo.com/' },
  { label: 'Compare two landing pages', value: 'Compare these public pages: https://example.com/ and https://www.iana.org/domains/reserved' },
]

function App() {
  const [instruction, setInstruction] = useState('')
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [apiOnline, setApiOnline] = useState<boolean | null>(null)
  const [cancelling, setCancelling] = useState(false)

  const selected = tasks.find((task) => task.id === selectedId) ?? tasks[0]

  const loadTasks = async () => {
    try {
      const response = await fetch(`${API_URL}/api/tasks`)
      if (!response.ok) throw new Error('The task service returned an error.')
      setTasks(await response.json())
      setApiOnline(true)
    } catch {
      setApiOnline(false)
    }
  }

  useEffect(() => {
    const initialLoad = window.setTimeout(() => void loadTasks(), 0)
    const interval = window.setInterval(() => void loadTasks(), 2500)
    return () => {
      window.clearTimeout(initialLoad)
      window.clearInterval(interval)
    }
  }, [])

  const runTask = async (event: FormEvent) => {
    event.preventDefault()
    if (instruction.trim().length < 5) return
    setSubmitting(true)
    setError('')
    try {
      const response = await fetch(`${API_URL}/api/tasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instruction: instruction.trim() }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail ?? 'Could not start this task.')
      const task = body as Task
      setSelectedId(task.id)
      setInstruction('')
      await loadTasks()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not reach the task service.')
    } finally {
      setSubmitting(false)
    }
  }

  const cancelTask = async () => {
    if (!selected) return
    setCancelling(true)
    setError('')
    try {
      const response = await fetch(`${API_URL}/api/tasks/${selected.id}/cancel`, { method: 'POST' })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail ?? 'Could not cancel this task.')
      await loadTasks()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not reach the task service.')
    } finally {
      setCancelling(false)
    }
  }

  const completed = tasks.filter((task) => task.status === 'completed').length
  const active = tasks.filter((task) => ['queued', 'planning', 'running'].includes(task.status)).length
  const failed = tasks.filter((task) => task.status === 'failed').length

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">BP</div>
          <span>BrowserPilot</span>
          <span className="ai-pill">AI</span>
        </div>
        <nav>
          <a className="nav-item active" href="#dashboard"><span>⌂</span> Dashboard</a>
          <a className="nav-item" href="#task-list"><span>✓</span> My Tasks</a>
          <a className="nav-item" href="#task-monitor"><span>◉</span> Task monitor</a>
          <a className="nav-item" href="#task-results"><span>▦</span> Results</a>
        </nav>
        <div className="sidebar-footer">
          <div className="profile"><div className="avatar">BP</div><div><strong>Demo workspace</strong><small>Local portfolio build</small></div></div>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">BROWSERPILOT · READ-ONLY RESEARCH</p><h1 id="dashboard">Dashboard</h1></div>
          <span className={`service-status ${apiOnline ? 'online' : ''}`}><i />{apiOnline ? 'API connected' : apiOnline === false ? 'API unavailable' : 'Connecting'}</span>
        </header>

        <div className="content">
          <section className="assistant-card">
            <div className="assistant-heading">
              <div className="spark">✦</div>
              <div><p className="eyebrow">BROWSER RESEARCH</p><h2>Give BrowserPilot public pages to inspect</h2></div>
            </div>
            <form onSubmit={runTask}>
              <textarea
                value={instruction}
                onChange={(event) => setInstruction(event.target.value)}
                placeholder="Describe what to look for and include one or more public URLs (up to 3)."
                aria-label="Research task instructions and URLs"
                rows={3}
              />
              <div className="form-footer">
                <button className="run-button" disabled={submitting} type="submit">
                  {submitting ? 'Starting...' : 'Inspect pages'} <span>→</span>
                </button>
              </div>
            </form>
            <div className="example-prompts">
              <span>Try an example</span>
              {examples.map((example) => (
                <button key={example.label} type="button" onClick={() => setInstruction(example.value)}>{example.label}</button>
              ))}
            </div>
            {error && <p className="error-message" role="alert">{error}</p>}
            <p className="privacy-note">Read-only public pages only. Login, form submission, purchases, and private network URLs are blocked.</p>
          </section>

          <section className="stats-grid">
            <article><div className="stat-icon violet">✓</div><div><p>Total tasks</p><strong>{tasks.length}</strong></div></article>
            <article><div className="stat-icon green">↗</div><div><p>Completed</p><strong>{completed}</strong></div></article>
            <article><div className="stat-icon blue">◷</div><div><p>Active</p><strong>{active}</strong></div></article>
            <article><div className="stat-icon rose">×</div><div><p>Failed</p><strong>{failed}</strong></div></article>
          </section>

          <section className="lower-grid">
            <article className="panel task-panel" id="task-list">
              <div className="panel-heading"><div><p className="eyebrow">ACTIVITY</p><h2>Recent tasks</h2></div><button>View all</button></div>
              <div className="task-list">
                {tasks.length === 0 && <div className="empty-state">No tasks yet. Start with a browser task above.</div>}
                {tasks.slice(0, 5).map((task) => (
                  <button
                    key={task.id}
                    className={`task-row ${selected?.id === task.id ? 'selected' : ''}`}
                    onClick={() => setSelectedId(task.id)}
                  >
                    <div className={`status-dot ${task.status}`} />
                    <div className="task-copy"><strong>{task.instruction}</strong><small>{task.status} · {task.progress}%</small></div>
                    <span>›</span>
                  </button>
                ))}
              </div>
            </article>

            <article className="panel detail-panel" id="task-monitor">
              <div className="panel-heading"><div><p className="eyebrow">EXECUTION</p><h2>{selected ? 'Task details' : 'Live monitor'}</h2></div>{selected && <div className="task-actions"><span className={`status-badge ${selected.status}`}>{selected.status}</span>{['queued', 'running'].includes(selected.status) && <button className="cancel-button" onClick={() => void cancelTask()} disabled={cancelling}>{cancelling ? 'Canceling' : 'Cancel'}</button>}</div>}</div>
              {selected ? (
                <div className="details">
                  <div className="progress-track"><div style={{ width: `${selected.progress}%` }} /></div>
                  <div className="steps">
                    {selected.steps.map((step, index) => (
                      <div className="step" key={step.title}><span className={step.status}>{step.status === 'completed' ? '✓' : index + 1}</span><p>{step.title}</p></div>
                    ))}
                  </div>
                  <div className="console">{selected.logs.slice(-4).map((log, index) => <p key={index}><span>›</span> {log}</p>)}</div>
                  {selected.result && (
                    <section className="results" id="task-results">
                      <h3>{selected.result.summary}</h3>
                      {selected.result.data.map((page) => (
                        <article className="result-page" key={page.url}>
                          <a href={page.url} target="_blank" rel="noreferrer">{page.title || page.url} ↗</a>
                          {page.description && <p>{page.description}</p>}
                          {page.headings.length > 0 && <p className="result-headings">{page.headings.slice(0, 5).join(' · ')}</p>}
                          <p className="result-excerpt">{page.excerpt}</p>
                        </article>
                      ))}
                    </section>
                  )}
                </div>
              ) : <div className="empty-monitor"><div>◉</div><p>Select a task to monitor its browser execution.</p></div>}
            </article>
          </section>
        </div>
      </section>
    </main>
  )
}

export default App
