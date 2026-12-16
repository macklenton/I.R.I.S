
import { Activity, Clock3 } from 'lucide-react'

function RecentActivity({ activities = [] }) {
  return (
    <section className="rounded-xl border border-white/[0.07] bg-[#0C1421] p-5">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <p className="font-mono text-[9px] tracking-[0.2em] text-cyan-400">
            EVENT HISTORY
          </p>

          <h2 className="mt-1 font-display text-base font-semibold text-white">
            Recent Activity
          </h2>
        </div>

        <Activity size={18} className="text-cyan-400" />
      </div>

      {activities.length === 0 ? (
        <div className="flex min-h-[125px] flex-col items-center justify-center text-center">
          <Clock3 size={22} className="text-slate-600" />

          <p className="mt-3 text-xs text-slate-400">
            No activity recorded yet
          </p>

          <p className="mt-1 text-[10px] text-slate-600">
            Dashboard interactions will appear here.
          </p>
        </div>
      ) : (
        <div className="max-h-[300px] space-y-4 overflow-y-auto pr-1">
          {activities.map((activity) => (
            <div key={activity.id} className="flex gap-3">
              <div className="mt-1 flex shrink-0 flex-col items-center">
                <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_8px_rgba(0,217,255,0.5)]" />
                <span className="mt-1 h-full min-h-[24px] w-px bg-white/[0.07]" />
              </div>

              <div className="min-w-0 flex-1 pb-1">
                <p className="text-xs font-medium text-slate-300">
                  {activity.title}
                </p>

                <p className="mt-1 break-words text-[10px] leading-5 text-slate-500">
                  {activity.description}
                </p>

                <p className="mt-1 font-mono text-[9px] text-slate-600">
                  {activity.time}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

export default RecentActivity
