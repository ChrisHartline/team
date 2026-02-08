import { useState, useEffect } from 'react'
import { ChatInterface } from './components/ChatInterface'
import { AgentPanel } from './components/AgentPanel'
import { Header } from './components/Header'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
}

interface Session {
  id: string
  messages: Message[]
  phase: 'gathering' | 'ready' | 'running' | 'complete' | 'error'
  requirements: any | null
}

function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(false)
  const [currentAgent, setCurrentAgent] = useState<string | null>(null)
  const [agentStatuses, setAgentStatuses] = useState<Record<string, string>>({})

  // Create session on mount
  useEffect(() => {
    createSession()
  }, [])

  const createSession = async () => {
    try {
      const res = await fetch('/api/sessions', { method: 'POST' })
      const data = await res.json()
      setSession({
        id: data.session_id,
        messages: [],
        phase: 'gathering',
        requirements: null,
      })
      
      // Initialize agent statuses
      setAgentStatuses({
        chloe: 'idle',
        kurt: 'idle',
        matt: 'idle',
        tim: 'idle',
        paul: 'idle',
        roger: 'idle',
        jon: 'idle',
        rick: 'idle',
        brad: 'idle',
        warren: 'idle',
      })
    } catch (err) {
      console.error('Failed to create session:', err)
    }
  }

  const sendMessage = async (content: string) => {
    if (!session) return

    // Add user message optimistically
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
    }

    setSession(prev => prev ? {
      ...prev,
      messages: [...prev.messages, userMessage],
    } : null)

    setLoading(true)
    setCurrentAgent('chloe')
    setAgentStatuses(prev => ({ ...prev, chloe: 'working' }))

    try {
      const res = await fetch(`/api/sessions/${session.id}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ description: content }),
      })

      const data = await res.json()

      // Add assistant message
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: data.message,
        timestamp: new Date().toISOString(),
      }

      setSession(prev => prev ? {
        ...prev,
        messages: [...prev.messages, assistantMessage],
        phase: data.requirements_complete ? 'ready' : 'gathering',
        requirements: data.extracted_requirements,
      } : null)

      setAgentStatuses(prev => ({ ...prev, chloe: 'complete' }))
    } catch (err) {
      console.error('Failed to send message:', err)
    } finally {
      setLoading(false)
      setCurrentAgent(null)
    }
  }

  const runWorkflow = async () => {
    if (!session || session.phase !== 'ready') return

    setSession(prev => prev ? { ...prev, phase: 'running' } : null)
    
    // Simulate agent progression
    const agents = ['chloe', 'kurt', 'matt', 'tim', 'paul', 'roger', 'jon', 'rick', 'brad', 'warren']
    
    try {
      const res = await fetch(`/api/sessions/${session.id}/run`, {
        method: 'POST',
      })

      const reader = res.body?.getReader()
      if (!reader) return

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const text = new TextDecoder().decode(value)
        const lines = text.split('\n').filter(line => line.startsWith('data: '))
        
        for (const line of lines) {
          try {
            const data = JSON.parse(line.slice(6))
            if (data.type === 'complete') {
              setSession(prev => prev ? { ...prev, phase: 'complete' } : null)
              // Set all agents to complete
              setAgentStatuses(
                Object.fromEntries(agents.map(a => [a, 'complete']))
              )
            }
          } catch {}
        }
      }
    } catch (err) {
      console.error('Workflow failed:', err)
      setSession(prev => prev ? { ...prev, phase: 'error' } : null)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-950 dark:to-slate-900">
      <Header />
      
      <main className="container mx-auto px-4 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Chat Panel - 2 columns */}
          <div className="lg:col-span-2">
            <ChatInterface
              messages={session?.messages || []}
              onSendMessage={sendMessage}
              loading={loading}
              phase={session?.phase || 'gathering'}
              onRunWorkflow={runWorkflow}
            />
          </div>

          {/* Agent Status Panel - 1 column */}
          <div className="lg:col-span-1">
            <AgentPanel
              statuses={agentStatuses}
              currentAgent={currentAgent}
              phase={session?.phase || 'gathering'}
            />
          </div>
        </div>
      </main>
    </div>
  )
}

export default App
