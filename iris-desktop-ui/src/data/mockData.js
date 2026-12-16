
import {
  Activity,
  Bot,
  Database,
  FolderOpen,
  Grid2X2,
  MessageSquare,
  Search,
  Settings,
  Zap,
  Monitor,
  Code2,
  Brain,
} from 'lucide-react'

export const NAV_ITEMS = [
  { id: 'assistant', label: 'Assistant', icon: Bot },
  { id: 'conversations', label: 'Conversations', icon: MessageSquare },
  { id: 'memory', label: 'Memory', icon: Database },
  { id: 'files', label: 'File Explorer', icon: FolderOpen },
  { id: 'applications', label: 'Applications', icon: Grid2X2 },
  { id: 'automation', label: 'Automation', icon: Zap },
  { id: 'system', label: 'System Monitor', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
]

export const OPERATOR_PROFILE = {
  initials: 'OP',
  name: 'Local Operator',
  host: 'Windows Desktop',
  version: 'IRIS v0.1.0',
}

export const QUICK_ACTIONS = [
  {
    id: 'find-files',
    title: 'Find Files',
    description: 'Search your local workspace',
    icon: Search,
    command: 'scout find',
  },
  {
    id: 'open-app',
    title: 'Open Application',
    description: 'Launch a Windows application',
    icon: Grid2X2,
    command: 'open application',
  },
  {
    id: 'remember',
    title: 'Memory Assistant',
    description: 'Manage remembered information',
    icon: Brain,
    command: 'memory',
  },
  {
    id: 'research',
    title: 'Research Online',
    description: 'Search the internet with Scout',
    icon: Search,
    command: 'scout web',
  },
  {
    id: 'projects',
    title: 'Programming Research',
    description: 'Explore programming topics',
    icon: Code2,
    command: 'scout code',
  },
  {
    id: 'diagnostics',
    title: 'System Diagnostics',
    description: 'Inspect system information',
    icon: Monitor,
    command: 'system diagnostics',
  },
]
