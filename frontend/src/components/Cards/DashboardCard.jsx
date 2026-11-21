import React from 'react';
import { formatRupees } from '../../utils/format';
import { TrendingUp, TrendingDown, PiggyBank, Target, AlertCircle, RefreshCw } from 'lucide-react';

export default function DashboardCard({ data, onAction }) {
  const { period, kpis, by_category = [], goals = [], generated_at } = data;

  return (
    <div className="glass-card p-4 animate-fade-in space-y-4 border-slate-700/60 max-w-lg w-full">
      <div className="flex items-center justify-between border-b border-white/10 pb-2">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></span>
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Financial Dashboard
          </span>
          <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-400">
            {period?.key ? period.key.replace('_', ' ') : 'Overview'}
          </span>
        </div>
        <button
          onClick={() => onAction('refresh_card', { tool: 'get_dashboard', arguments: { period: period?.key || 'this_month' } })}
          className="text-slate-400 hover:text-white transition-colors"
          title="Refresh metrics"
        >
          <RefreshCw size={13} />
        </button>
      </div>

      {kpis?.earmarked_warning && (
        <div className="flex items-center gap-2 p-2.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-200 text-xs">
          <AlertCircle size={15} className="shrink-0" />
          <span>Warning: Earmarked savings exceed total liquid balance.</span>
        </div>
      )}

      {/* Main KPI Grid */}
      <div className="grid grid-cols-2 gap-2.5">
        <div className="p-3 rounded-lg bg-slate-800/40 border border-white/5 space-y-1">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <TrendingUp size={13} className="text-emerald-400" />
            <span>Income</span>
          </div>
          <div className="text-base font-bold text-emerald-400">
            {formatRupees(kpis?.income_minor || 0)}
          </div>
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-white/5 space-y-1">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <TrendingDown size={13} className="text-rose-400" />
            <span>Spent</span>
          </div>
          <div className="text-base font-bold text-rose-400">
            {formatRupees(kpis?.expense_minor || 0)}
          </div>
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-white/5 space-y-1">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <PiggyBank size={13} className="text-cyan-400" />
            <span>Saved Month</span>
          </div>
          <div className="text-base font-bold text-cyan-400">
            {formatRupees(kpis?.saved_minor || 0)}
          </div>
          {kpis?.saved_week_minor != null && (
            <div className="text-[11px] text-slate-400">
              Week: {formatRupees(kpis.saved_week_minor)}
            </div>
          )}
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-white/5 space-y-1">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <Target size={13} className="text-amber-400" />
            <span>Budget Left</span>
          </div>
          <div className="text-base font-bold text-slate-200">
            {formatRupees(kpis?.budget_left_minor || 0)}
          </div>
          {kpis?.earmarked_minor > 0 && (
            <div className="text-[11px] text-slate-400">
              Earmarked: {formatRupees(kpis.earmarked_minor)}
            </div>
          )}
        </div>
      </div>

      {/* Category breakdown */}
      {by_category.length > 0 && (
        <div className="space-y-2 pt-1">
          <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Spending by Category
          </div>
          <div className="space-y-2">
            {by_category.slice(0, 5).map((cat, idx) => (
              <div key={idx} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-slate-300 font-medium">{cat.category}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-slate-200 font-semibold">{formatRupees(cat.spent_minor)}</span>
                    <span className="text-slate-500 text-[11px]">({cat.share_pct}%)</span>
                  </div>
                </div>
                <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 rounded-full"
                    style={{ width: `${Math.min(cat.share_pct || 0, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Goals strip */}
      {goals.length > 0 && (
        <div className="space-y-2 pt-1 border-t border-white/5">
          <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Active Goals
          </div>
          <div className="space-y-2">
            {goals.map((g, idx) => (
              <div key={idx} className="p-2.5 rounded-lg bg-slate-800/30 border border-white/5 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-slate-200">{g.name}</div>
                  <div className="text-slate-400 text-[11px]">
                    {formatRupees(g.saved_minor)} / {formatRupees(g.target_minor)}
                  </div>
                </div>
                <div className="text-right">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${g.on_track ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/20' : 'bg-amber-500/15 text-amber-400 border border-amber-500/20'}`}>
                    {g.on_track ? 'On Track' : 'Behind'} ({Math.round(g.progress_pct || 0)}%)
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

