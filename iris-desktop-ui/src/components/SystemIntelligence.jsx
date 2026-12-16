
import {
  Activity,
  Cpu,
  Database,
  HardDrive,
  WifiOff,
  Server,
} from 'lucide-react'

const SYSTEM_ITEMS = [
  {
    label: 'Processor',
    description: 'Awaiting Windows telemetry',
    icon: Cpu,
  },
  {
    label: 'Memory',
    description: 'Awaiting Windows telemetry',
    icon: Activity,
  },
  {
    label: 'Storage',
    description: 'Awaiting Windows telemetry',
    icon: HardDrive,
  },
]

const SERVICES = [
  {
    label: 'Python Runtime',
    description: 'Desktop bridge',
    icon: Server,
    status: 'Disconnected',
  },
  {
    label: 'Local Memory',
    description: 'SQLite database',
    icon: Database,
    status: 'Not verified',
  },
  {
    label: 'Internet',
    description: 'Network connection',
    icon: WifiOff,
    status: 'Not verified',
  },
]

function SystemIntelligence() {
  return (
    <section className="rounded-xl border border-white/[0.07] bg-[#0C1421] p-5">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <p className="font-mono text-[9px] tracking-[0.2em] text-cyan-400">
            HARDWARE OVERVIEW
          </p>

          <h2 className="mt-1 font-display text-base font-semibold text-white">
            System Intelligence
          </h2>
        </div>

        <Activity size={18} className="text-cyan-400" />
      </div>

      <div className="mb-5 rounded-lg border border-amber-400/15 bg-amber-400/[0.04] p-3">
        <p className="text-[10px] font-semibold tracking-wider text-amber-300">
          TELEMETRY UNAVAILABLE
        </p>

        <p className="mt-1 text-[10px] leading-5 text-slate-500">
          Live CPU, RAM and storage measurements will appear after connecting
          the Windows monitoring service.
        </p>
      </div>

      <div className="space-y-4">
        {SYSTEM_ITEMS.map((item) => {
          const Icon = item.icon

          return (
            <div key={item.label} className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/[0.04] text-slate-400">
                <Icon size={17} />
              </div>

              <div className="min-w-0">
                <p className="text-xs font-medium text-slate-300">
                  {item.label}
                </p>
                <p className="mt-1 text-[10px] text-slate-500">
                  {item.description}
                </p>
              </div>
            </div>
          )
        })}
      </div>

      <div className="my-5 border-t border-white/[0.07]" />

      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xs font-semibold text-slate-300">
          Runtime Services
        </h3>
        <span className="text-[9px] text-slate-600">
          CONNECTION CHECKS
        </span>
      </div>

      <div className="space-y-4">
        {SERVICES.map((service) => {
          const Icon = service.icon

          return (
            <div
              key={service.label}
              className="flex items-center gap-3"
            >
              <Icon size={16} className="shrink-0 text-slate-500" />

              <div className="min-w-0 flex-1">
                <p className="text-[11px] font-medium text-slate-300">
                  {service.label}
                </p>
                <p className="mt-0.5 text-[9px] text-slate-600">
                  {service.description}
                </p>
              </div>

              <span className="text-[9px] text-amber-400">
                {service.status}
              </span>
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default SystemIntelligence
