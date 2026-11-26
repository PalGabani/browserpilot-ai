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
  status: 'queued' | 'planning' | 'running' | 'paused' | 'completed' | 'failed'
  progress: number
  created_at: string
  steps: TaskStep[]
  logs: string[]
  result: { summary: string; data: Record<string, string>[] } | null
}

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

function App() {
  const [instruction, setInstruction] = useState('')
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const selected = tasks.find((task) => task.id === selectedId) ?? tasks[0]

  const loadTasks = async () => {
    try {
      const response = await fetch(`${API_URL}/api/tasks`)
      if (response.ok) setTasks(await response.json())
    } catch {
      // The backend may be starting; the polling loop will retry.
    }
  }

  useEffect(() => {
    void loadTasks()
    const interval = window.setInterval(() => void loadTasks(), 1500)
    return () => window.clearInterval(interval)
  }, [])

  const runTask = async (event: FormEvent) => {
    event.preventDefault()
    if (instruction.trim().length < 5) return
    setSubmitting(true)
    try {
      const response = await fetch(`${API_URL}/api/tasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instruction: instruction.trim() }),
      })
      if (response.ok) {
        const task = await response.json() as Task
        setSelectedId(task.id)
        setInstruction('')
        await loadTasks()
      }
    } finally {
      setSubmitting(false)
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
          <button className="nav-item active"><span>⌂</span> Dashboard</button>
          <button className="nav-item"><span>✦</span> AI Assistant</button>
          <button className="nav-item"><span>✓</span> My Tasks</button>
          <button className="nav-item"><span>◉</span> Live Browser</button>
          <button className="nav-item"><span>▦</span> Results</button>
          <button className="nav-item"><span>◇</span> Templates</button>
        </nav>
        <div className="sidebar-footer">
          <button className="nav-item"><span>⚙</span> Settings</button>
          <div className="profile"><div className="avatar">PG</div><div><strong>Pal Gabani</strong><small>Workspace owner</small></div></div>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">WORKSPACE</p><h1>Dashboard</h1></div>
          <button className="icon-button" aria-label="Notifications">♢</button>
        </header>

        <div className="content">
          <section className="assistant-card">
            <div className="assistant-heading">
              <div className="spark">✦</div>
              <div><p className="eyebrow">AI ASSISTANT</p><h2>What should we do today?</h2></div>
            </div>
            <form onSubmit={runTask}>
              <textarea
                value={instruction}
                onChange={(event) => setInstruction(event.target.value)}
                placeholder="Describe a browser task..."
                rows={3}
              />
              <div className="form-footer">
                <button type="button" className="attachment">＋ Attach</button>
                <button className="run-button" disabled={submitting} type="submit">
                  {submitting ? 'Starting...' : 'Run task'} <span>→</span>
                </button>
              </div>
            </form>
          </section>

          <section className="stats-grid">
            <article><div className="stat-icon violet">✓</div><div><p>Total tasks</p><strong>{tasks.length}</strong></div></article>
            <article><div className="stat-icon green">↗</div><div><p>Completed</p><strong>{completed}</strong></div></article>
            <article><div className="stat-icon blue">◷</div><div><p>Active</p><strong>{active}</strong></div></article>
            <article><div className="stat-icon rose">×</div><div><p>Failed</p><strong>{failed}</strong></div></article>
          </section>

          <section className="lower-grid">
            <article className="panel task-panel">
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

            <article className="panel detail-panel">
              <div className="panel-heading"><div><p className="eyebrow">EXECUTION</p><h2>{selected ? 'Task details' : 'Live monitor'}</h2></div>{selected && <span className={`status-badge ${selected.status}`}>{selected.status}</span>}</div>
              {selected ? (
                <div className="details">
                  <div className="progress-track"><div style={{ width: `${selected.progress}%` }} /></div>
                  <div className="steps">
                    {selected.steps.map((step, index) => (
                      <div className="step" key={step.title}><span className={step.status}>{step.status === 'completed' ? '✓' : index + 1}</span><p>{step.title}</p></div>
                    ))}
                  </div>
                  <div className="console">{selected.logs.slice(-4).map((log, index) => <p key={index}><span>›</span> {log}</p>)}</div>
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
