import { cn } from '@/lib/utils'
import { 
  MessageCircle, 
  Search, 
  Boxes, 
  Shield, 
  Code2, 
  Eye, 
  TestTube, 
  FileText, 
  Server,
  BarChart3,
  Loader2,
  CheckCircle2,
  Circle
} from 'lucide-react'

interface AgentPanelProps {
  statuses: Record<string, string>
  currentAgent: string | null
  phase: 'gathering' | 'ready' | 'running' | 'complete' | 'error'
}

const agents = [
  { id: 'chloe', name: 'Chloe', role: 'Requirements', icon: MessageCircle, color: 'violet' },
  { id: 'kurt', name: 'Kurt', role: 'Research', icon: Search, color: 'blue' },
  { id: 'matt', name: 'Matt', role: 'Architecture', icon: Boxes, color: 'indigo' },
  { id: 'tim', name: 'Tim', role: 'Security', icon: Shield, color: 'red' },
  { id: 'paul', name: 'Paul', role: 'Development', icon: Code2, color: 'green' },
  { id: 'roger', name: 'Roger', role: 'Code Review', icon: Eye, color: 'amber' },
  { id: 'jon', name: 'Jon', role: 'Testing', icon: TestTube, color: 'cyan' },
  { id: 'rick', name: 'Rick', role: 'Documentation', icon: FileText, color: 'pink' },
  { id: 'brad', name: 'Brad', role: 'Infrastructure', icon: Server, color: 'orange' },
  { id: 'warren', name: 'Warren', role: 'PM', icon: BarChart3, color: 'purple' },
]

const colorMap: Record<string, string> = {
  violet: 'from-violet-500 to-violet-600 shadow-violet-500/20',
  blue: 'from-blue-500 to-blue-600 shadow-blue-500/20',
  indigo: 'from-indigo-500 to-indigo-600 shadow-indigo-500/20',
  red: 'from-red-500 to-red-600 shadow-red-500/20',
  green: 'from-green-500 to-green-600 shadow-green-500/20',
  amber: 'from-amber-500 to-amber-600 shadow-amber-500/20',
  cyan: 'from-cyan-500 to-cyan-600 shadow-cyan-500/20',
  pink: 'from-pink-500 to-pink-600 shadow-pink-500/20',
  orange: 'from-orange-500 to-orange-600 shadow-orange-500/20',
  purple: 'from-purple-500 to-purple-600 shadow-purple-500/20',
}

const bgColorMap: Record<string, string> = {
  violet: 'bg-violet-100 dark:bg-violet-900/30 text-violet-600 dark:text-violet-400',
  blue: 'bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400',
  indigo: 'bg-indigo-100 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400',
  red: 'bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400',
  green: 'bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400',
  amber: 'bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400',
  cyan: 'bg-cyan-100 dark:bg-cyan-900/30 text-cyan-600 dark:text-cyan-400',
  pink: 'bg-pink-100 dark:bg-pink-900/30 text-pink-600 dark:text-pink-400',
  orange: 'bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400',
  purple: 'bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400',
}

export function AgentPanel({ statuses, currentAgent, phase }: AgentPanelProps) {
  const getStatusIcon = (status: string, agentId: string) => {
    if (currentAgent === agentId || status === 'working') {
      return <Loader2 className="w-4 h-4 animate-spin text-violet-500" />
    }
    if (status === 'complete') {
      return <CheckCircle2 className="w-4 h-4 text-green-500" />
    }
    return <Circle className="w-4 h-4 text-slate-300 dark:text-slate-600" />
  }

  const getPhaseText = () => {
    switch (phase) {
      case 'gathering':
        return 'Gathering Requirements'
      case 'ready':
        return 'Ready to Build'
      case 'running':
        return 'Building...'
      case 'complete':
        return 'Complete!'
      case 'error':
        return 'Error'
      default:
        return phase
    }
  }

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl shadow-xl border border-border/50 overflow-hidden">
      {/* Header */}
      <div className="px-6 py-4 border-b border-border/50">
        <h2 className="font-semibold text-foreground">Agent Team</h2>
        <p className="text-sm text-muted-foreground mt-1">
          {getPhaseText()}
        </p>
      </div>

      {/* Workflow Phases */}
      <div className="px-6 py-4 border-b border-border/50 bg-slate-50 dark:bg-slate-800/50">
        <div className="flex items-center gap-2">
          <div className={cn(
            "h-2 flex-1 rounded-full transition-all",
            phase === 'gathering' ? "bg-violet-500" : "bg-green-500"
          )} />
          <div className={cn(
            "h-2 flex-1 rounded-full transition-all",
            phase === 'ready' || phase === 'running' || phase === 'complete'
              ? "bg-green-500"
              : "bg-slate-200 dark:bg-slate-700"
          )} />
          <div className={cn(
            "h-2 flex-1 rounded-full transition-all",
            phase === 'running' || phase === 'complete'
              ? "bg-violet-500"
              : "bg-slate-200 dark:bg-slate-700",
            phase === 'running' && "animate-pulse"
          )} />
          <div className={cn(
            "h-2 flex-1 rounded-full transition-all",
            phase === 'complete'
              ? "bg-green-500"
              : "bg-slate-200 dark:bg-slate-700"
          )} />
        </div>
        <div className="flex justify-between mt-2 text-xs text-muted-foreground">
          <span>Requirements</span>
          <span>PDR</span>
          <span>Build</span>
          <span>Deploy</span>
        </div>
      </div>

      {/* Agent List */}
      <div className="divide-y divide-border/50">
        {agents.map((agent) => {
          const status = statuses[agent.id] || 'idle'
          const isActive = currentAgent === agent.id || status === 'working'
          const Icon = agent.icon

          return (
            <div
              key={agent.id}
              className={cn(
                "px-6 py-3 flex items-center gap-3 transition-all",
                isActive && "bg-violet-50 dark:bg-violet-950/30"
              )}
            >
              <div className={cn(
                "w-10 h-10 rounded-xl flex items-center justify-center transition-all",
                isActive
                  ? `bg-gradient-to-br ${colorMap[agent.color]} text-white shadow-lg`
                  : bgColorMap[agent.color]
              )}>
                <Icon className="w-5 h-5" />
              </div>
              
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{agent.name}</span>
                  {isActive && (
                    <span className="px-2 py-0.5 rounded-full bg-violet-100 dark:bg-violet-900 text-violet-600 dark:text-violet-400 text-xs font-medium">
                      Working
                    </span>
                  )}
                </div>
                <p className="text-xs text-muted-foreground truncate">
                  {agent.role}
                </p>
              </div>

              {getStatusIcon(status, agent.id)}
            </div>
          )
        })}
      </div>
    </div>
  )
}
