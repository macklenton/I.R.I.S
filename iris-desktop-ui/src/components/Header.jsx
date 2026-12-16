
import { useEffect, useState } from 'react'
import {
  Clock3,
  Wifi,
  WifiOff,
  Settings2,
  LoaderCircle,
} from 'lucide-react'

function Header({ activePage, onNavigate, bridgeStatus = 'checking' }) {
  const [now, setNow] = useState(new Date())

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(new Date())
    }, 1000)

    return () => window.clearInterval(timer)
  }, [])

  const greeting =
    now.getHours() < 12
      ? 'GOOD MORNING'
      : now.getHours() < 18
        ? 'GOOD AFTERNOON'
        : 'GOOD EVENING'

  const formattedDate = new Intl.DateTimeFormat('en-KE', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  }).format(now)

  const formattedTime = new Intl.DateTimeFormat('en-KE', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  }).format(now)

  const pageTitle =
    activePage === 'assistant'
      ? 'Your personal intelligence system is ready.'
      : `IRIS ${activePage.charAt(0).toUpperCase() + activePage.slice(1)}`

  const connection = {
    checking: {
      label: 'CHECKING BRIDGE',
      icon: LoaderCircle,
      style: 'border-blue-400/20 bg-blue-400/[0.06] text-blue-300',
      iconStyle: 'animate-spin',
    },
    online: {
      label: 'BRIDGE ONLINE',
      icon: Wifi,
      style: 'border-cyan-400/20 bg-cyan-400/[0.06] text-cyan-300',
      iconStyle: '',
    },
    offline: {
      label: 'BRIDGE OFFLINE',
      icon: WifiOff,
      style: 'border-amber-400/20 bg-amber-400/[0.06] text-amber-300',
      iconStyle: '',
    },
  }

  const currentConnection = connection[bridgeStatus] || connection.offline
  const ConnectionIcon = currentConnection.icon

  return (
    <header className="flex min-h-[88px] items-center justify-between gap-4 border-b border-white/[0.07] bg-[#080E18]/80 px-8">
      <div>
        <p className="font-display text-xs font-semibold tracking-[0.2em] text-cyan-400">
          {greeting}, OPERATOR.
        </p>

        <h2 className="mt-1 text-sm text-slate-400">
          {pageTitle}
        </h2>
      </div>

      <div className="flex items-center gap-5">
        <div className="hidden text-right md:block">
          <div className="flex items-center justify-end gap-2 font-mono text-sm text-white">
            <Clock3 size={14} className="text-cyan-400" />
            {formattedTime}
          </div>

          <p className="mt-1 text-[10px] text-slate-500">
            {formattedDate}
          </p>
        </div>

        <div className="hidden h-9 w-px bg-white/[0.08] md:block" />

        <div className={`flex items-center gap-2 rounded-full border px-3 py-2 ${currentConnection.style}`}>
          <ConnectionIcon
            size={13}
            className={currentConnection.iconStyle}
          />

          <span className="text-[10px] font-semibold tracking-wider">
            {currentConnection.label}
          </span>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('settings')}
          aria-label="Open settings"
          title="Settings"
          className="rounded-lg border border-white/[0.08] bg-white/[0.03] p-2.5 text-slate-400 transition hover:border-cyan-400/30 hover:text-cyan-300"
        >
          <Settings2 size={18} />
        </button>
      </div>
    </header>
  )
}

export default Header
