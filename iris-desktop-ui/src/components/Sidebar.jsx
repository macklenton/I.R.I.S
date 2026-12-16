
import { CircleDot, Cpu, ShieldCheck } from 'lucide-react'
import { NAV_ITEMS, OPERATOR_PROFILE } from '../data/mockData'

const HIDDEN_NAV_ITEMS = [
  'conversations',
  'memory',
  'file-explorer',
  'applications',
]

function Sidebar({ activePage, onNavigate }) {
  const visibleNavItems = NAV_ITEMS.filter(
    (item) => !HIDDEN_NAV_ITEMS.includes(
      item.id.toLowerCase().replace(/\s+/g, '-')
    )
  )

  return (
    <aside className="flex h-screen w-[250px] shrink-0 flex-col border-r border-white/[0.07] bg-[#080E18]">
      {/* Brand */}
      <div className="flex h-[88px] items-center gap-3 border-b border-white/[0.07] px-6">
        <div className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/30 bg-cyan-400/10">
          <Cpu size={23} className="text-cyan-300" />
          <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full border-2 border-[#080E18] bg-cyan-400" />
        </div>

        <div>
          <h1 className="font-display text-xl font-bold tracking-[0.2em] text-white">
            IRIS
          </h1>
          <p className="text-[9px] font-medium tracking-[0.2em] text-cyan-400">
            INTELLIGENCE SYSTEM
          </p>
        </div>
      </div>

      {/* Navigation */}
      <div className="flex-1 overflow-y-auto px-4 py-7">
        <p className="mb-4 px-3 text-[10px] font-semibold tracking-[0.2em] text-slate-500">
          WORKSPACE
        </p>

        <nav className="space-y-1.5" aria-label="Main navigation">
          {visibleNavItems.map((item) => {
            const Icon = item.icon
            const isActive = activePage === item.id

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`group flex w-full items-center gap-3 rounded-lg border px-3 py-3 text-left text-sm transition-all ${
                  isActive
                    ? 'border-cyan-400/20 bg-cyan-400/[0.09] text-cyan-300'
                    : 'border-transparent text-slate-400 hover:bg-white/[0.04] hover:text-white'
                }`}
              >
                <Icon
                  size={18}
                  strokeWidth={1.8}
                  className={
                    isActive
                      ? 'text-cyan-300'
                      : 'text-slate-500 group-hover:text-cyan-300'
                  }
                />

                <span className="flex-1">{item.label}</span>

                {isActive && (
                  <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 shadow-[0_0_8px_#00D9FF]" />
                )}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Runtime status */}
      <div className="mx-4 mb-4 rounded-xl border border-white/[0.07] bg-white/[0.025] p-4">
        <div className="mb-3 flex items-center gap-2">
          <CircleDot size={14} className="text-amber-400" />
          <span className="text-[10px] font-semibold tracking-wider text-slate-300">
            RUNTIME STATUS
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-amber-400" />
          <span className="text-xs text-amber-300">
            Bridge disconnected
          </span>
        </div>

        <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
          Dashboard interface is running locally. Python runtime is not connected.
        </p>
      </div>

      {/* Operator profile */}
      <div className="border-t border-white/[0.07] p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full border border-cyan-400/20 bg-cyan-400/10 text-xs font-semibold text-cyan-300">
            {OPERATOR_PROFILE.initials}
          </div>

          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-white">
              {OPERATOR_PROFILE.name}
            </p>
            <p className="mt-1 text-[10px] text-slate-500">
              {OPERATOR_PROFILE.host}
            </p>
          </div>

          <ShieldCheck size={17} className="text-slate-500" />
        </div>

        <p className="mt-3 text-center font-mono text-[9px] tracking-wider text-slate-600">
          {OPERATOR_PROFILE.version}
        </p>
      </div>
    </aside>
  )
}

export default Sidebar
