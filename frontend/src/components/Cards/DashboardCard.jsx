import React from 'react';
import { formatRupees } from '../../utils/format';
import { RotateCw, AlertTriangle, ArrowDownLeft, ArrowUpRight } from 'lucide-react';

export default function DashboardCard({ data, onAction }) {
  const { period, kpis = {}, by_category = [], income_by_category = [], goals = [] } = data;
  const spentMinor = kpis.expense_minor || 0;
  const incomeMinor = kpis.income_minor || 0;
  const salaryMinor = kpis.salary_minor || 0;
  const effectiveIncomeMinor = kpis.effective_income_minor != null
    ? kpis.effective_income_minor
    : (incomeMinor > 0 ? incomeMinor : salaryMinor);

  const savedMinor = kpis.saved_month_minor != null
    ? kpis.saved_month_minor
    : Math.max(0, (effectiveIncomeMinor || 0) - spentMinor);
  const weekSavedMinor = kpis.saved_week_minor != null
    ? kpis.saved_week_minor
    : Math.round(savedMinor / 4);
  const budgetLeftMinor = kpis.spending_budget_minor != null
    ? Math.max(0, kpis.spending_budget_minor - spentMinor)
    : (kpis.budget_left_minor != null ? kpis.budget_left_minor : 0);
  const periodLabel = period?.key ? period.key.replace('_', ' ') : 'This month';

  // Find max category for bar percentage
  const maxCategoryAmount = by_category.reduce((max, c) => Math.max(max, c.spent_minor || c.amount_minor || 0), 1);
  const maxIncomeAmount = income_by_category.reduce((max, c) => Math.max(max, c.spent_minor || c.amount_minor || 0), 1);

  return (
    <section
      aria-label="Dashboard card"
      className="bg-white border border-[#E7E1D6] rounded-[20px] p-4 flex flex-col gap-3.5 shadow-sm animate-fade-in text-[#1D2A24]"
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <div className="text-[16px] font-bold capitalize text-[#1D2A24]">{periodLabel} so far</div>
          <div className="text-[12px] text-[#5A6560]">Updated just now</div>
        </div>

        <button
          type="button"
          onClick={() =>
            onAction('send_text', { text: 'Show dashboard' })
          }
          className="w-10 h-10 rounded-full hover:bg-[#F4F0E6] flex items-center justify-center text-[#1D2A24] transition-colors"
          title="Refresh dashboard"
        >
          <RotateCw size={17} />
        </button>
      </div>

      {kpis.earmarked_warning && (
        <div className="bg-[#FBEFD5] rounded-xl p-3 flex items-center gap-2 text-xs text-[#7A4A00]">
          <AlertTriangle size={15} className="shrink-0" />
          <span>Earmarked savings exceed total liquid balance.</span>
        </div>
      )}

      {/* Responsive Stat Cards: 2 cols on mobile, 3 on tablet, 5 on desktop */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 sm:gap-3">
        {/* Income Card */}
        <div className="bg-[#EBF5FB] border border-[#D0E7F9] rounded-[14px] p-2.5 sm:p-3 flex flex-col gap-0.5">
          <div className="text-[12px] text-[#1B4F72] flex items-center gap-1 font-medium">
            <ArrowDownLeft size={13} className="text-[#1B4F72]" />
            Income
          </div>
          <div className="text-[19px] sm:text-[20px] font-bold text-[#154360]">
            {formatRupees(effectiveIncomeMinor)}
          </div>
          <div className="text-[11px] text-[#1B4F72] truncate">
            {incomeMinor > 0 && salaryMinor > 0
              ? `salary: ${formatRupees(salaryMinor)}`
              : incomeMinor > 0
              ? 'logged this month'
              : salaryMinor > 0
              ? 'monthly salary'
              : 'not set yet'}
          </div>
        </div>

        {/* Spent Card */}
        <div className={`rounded-[14px] p-2.5 sm:p-3 flex flex-col gap-0.5 ${
          kpis.spending_budget_minor && spentMinor > kpis.spending_budget_minor
            ? 'bg-[#FDE8E8] border border-[#F8B4B4]'
            : 'bg-[#F4F0E6]'
        }`}>
          <div className="text-[12px] text-[#5A6560] flex items-center gap-1">
            <ArrowUpRight size={13} className="text-[#5A6560]" />
            {kpis.spending_budget_minor && spentMinor > kpis.spending_budget_minor
              ? '⚠️ Over Limit'
              : 'Spent'}
          </div>
          <div className={`text-[19px] sm:text-[20px] font-bold ${
            kpis.spending_budget_minor && spentMinor > kpis.spending_budget_minor
              ? 'text-[#9B1C1C]'
              : 'text-[#1D2A24]'
          }`}>
            {formatRupees(spentMinor)}
          </div>
          <div className="text-[11px] text-[#5A6560] truncate">
            {kpis.spending_budget_minor
              ? `limit: ${formatRupees(kpis.spending_budget_minor)}`
              : kpis.salary_minor
              ? `salary: ${formatRupees(kpis.salary_minor)}`
              : incomeMinor > 0
              ? `of ${formatRupees(incomeMinor)}`
              : 'this month'}
          </div>
        </div>

        {/* Saved this month */}
        <div className="bg-[#E3F1EA] rounded-[14px] p-2.5 sm:p-3 flex flex-col gap-0.5">
          <div className="text-[12px] text-[#3F5249]">Saved this month</div>
          <div className="text-[19px] sm:text-[20px] font-bold text-[#14573F]">
            {formatRupees(savedMinor)}
          </div>
          <div className="text-[11px] text-[#3F5249] truncate">
            {effectiveIncomeMinor > 0
              ? `${Math.round((savedMinor / effectiveIncomeMinor) * 100)}% of income`
              : 'accumulated'}
          </div>
        </div>

        {/* Saved this week */}
        <div className="bg-[#EBF7F2] rounded-[14px] p-2.5 sm:p-3 flex flex-col gap-0.5">
          <div className="text-[12px] text-[#3F5249]">Saved this week</div>
          <div className="text-[19px] sm:text-[20px] font-bold text-[#14573F]">
            {formatRupees(weekSavedMinor)}
          </div>
          <div className="text-[11px] text-[#3F5249] truncate">
            {kpis.saved_week_basis === 'prorated_declared_income'
              ? 'on weekly track'
              : 'accumulated'}
          </div>
        </div>

        {/* Budget left */}
        <div className="bg-[#F4F0E6] rounded-[14px] p-2.5 sm:p-3 flex flex-col gap-0.5 col-span-2 sm:col-span-1">
          <div className="text-[12px] text-[#5A6560]">Budget left</div>
          <div className="text-[19px] sm:text-[20px] font-bold text-[#1D2A24]">
            {formatRupees(budgetLeftMinor)}
          </div>
          <div className="text-[11px] text-[#5A6560] truncate">
            available
          </div>
        </div>
      </div>

      {/* Income Section */}
      <div className="flex flex-col gap-1.5 pt-1 border-t border-[#E7E1D6]">
        <div className="flex items-center justify-between text-[13px] font-semibold text-[#1D2A24]">
          <span className="flex items-center gap-1.5">
            <ArrowDownLeft size={15} className="text-[#14573F]" />
            Income breakdown
          </span>
          <span className="text-[12px] text-[#5A6560] font-normal">
            Total: <strong className="font-semibold text-[#14573F]">{formatRupees(effectiveIncomeMinor)}</strong>
          </span>
        </div>

        {income_by_category && income_by_category.length > 0 ? (
          <div className="flex flex-col gap-2">
            {income_by_category.map((item) => {
              const amt = item.spent_minor != null ? item.spent_minor : (item.amount_minor || 0);
              const pct = Math.min(100, Math.round((amt / maxIncomeAmount) * 100));
              return (
                <div key={item.category} className="flex items-center gap-2.5 text-[13px]">
                  <div className="w-24 truncate text-[#1D2A24] font-medium">{item.category}</div>
                  <div className="flex-1 h-2 rounded-full bg-[#EFEAE0] overflow-hidden">
                    <div
                      className="h-full bg-[#14573F] rounded-full transition-all duration-500"
                      style={{ width: `${Math.max(5, pct)}%` }}
                    />
                  </div>
                  <div className="w-20 text-right font-semibold text-[#14573F]">
                    {formatRupees(amt)}
                  </div>
                </div>
              );
            })}
          </div>
        ) : salaryMinor > 0 ? (
          <div className="bg-[#F4F9F6] border border-[#D5EADF] rounded-[12px] p-2.5 flex items-center justify-between text-[13px]">
            <div className="flex flex-col">
              <span className="font-medium text-[#1D2A24]">Monthly Salary</span>
              <span className="text-[11px] text-[#5A6560]">Set in profile (Log payout: *“salary aaya {Math.round(salaryMinor / 100)}”*)</span>
            </div>
            <span className="font-bold text-[#14573F] text-[15px]">{formatRupees(salaryMinor)}</span>
          </div>
        ) : (
          <div className="bg-[#F8F9FA] border border-[#E9ECEF] rounded-[12px] p-2.5 flex items-center justify-between text-[12px] text-[#5A6560]">
            <span>Koi income logged nahi hai.</span>
            <button
              type="button"
              onClick={() => onAction('send_text', { text: 'salary aaya 50000' })}
              className="text-[#14573F] font-semibold hover:underline"
            >
              + Add Income
            </button>
          </div>
        )}
      </div>

      {/* Spent by category */}
      {by_category && by_category.length > 0 && (
        <div className="flex flex-col gap-1.5 pt-1 border-t border-[#E7E1D6]">
          <div className="flex items-center justify-between text-[13px] font-semibold text-[#1D2A24]">
            <span className="flex items-center gap-1.5">
              <ArrowUpRight size={15} className="text-[#5A6560]" />
              Spent by category
            </span>
            <span className="text-[12px] text-[#5A6560] font-normal">
              Total: <strong className="font-semibold text-[#1D2A24]">{formatRupees(spentMinor)}</strong>
            </span>
          </div>
          <div className="flex flex-col gap-2">
            {by_category.slice(0, 5).map((cat) => {
              const amt = cat.spent_minor != null ? cat.spent_minor : (cat.amount_minor || 0);
              const pct = Math.min(100, Math.round((amt / maxCategoryAmount) * 100));
              return (
                <div key={cat.category} className="flex items-center gap-2.5 text-[13px]">
                  <div className="w-24 truncate text-[#1D2A24] font-medium">{cat.category}</div>
                  <div className="flex-1 h-2 rounded-full bg-[#EFEAE0] overflow-hidden">
                    <div
                      className="h-full bg-[#1F6F54] rounded-full transition-all duration-500"
                      style={{ width: `${Math.max(5, pct)}%` }}
                    />
                  </div>
                  <div className="w-20 text-right font-semibold text-[#1D2A24]">
                    {formatRupees(amt)}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Goals preview in dashboard */}
      {goals && goals.length > 0 && (
        <div className="border-t border-[#E7E1D6] pt-3 flex flex-col gap-2.5">
          <div className="text-[13px] font-semibold text-[#1D2A24]">Savings goals</div>
          <div className="flex flex-col gap-3">
            {goals.slice(0, 4).map((goal) => {
              const saved = goal.saved_minor != null ? goal.saved_minor : (goal.current_amount_minor || 0);
              const target = goal.target_minor != null ? goal.target_minor : (goal.target_amount_minor || 1);
              const pct = goal.progress_pct != null ? Math.round(goal.progress_pct) : Math.min(100, Math.round((saved / target) * 100));
              const isOnTrack = goal.on_track !== false && goal.pace_status !== 'behind';

              return (
                <div key={goal.id || goal.name} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between text-[13px] font-medium">
                    <span className="text-[#1D2A24]">{goal.name}</span>
                    <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                      isOnTrack ? 'text-[#14573F] bg-[#E3F1EA]' : 'text-[#9B1C1C] bg-[#FDE8E8]'
                    }`}>
                      {isOnTrack ? 'On track' : 'Behind pace'}
                    </span>
                  </div>

                  <div className="h-2 rounded-full bg-[#EFEAE0] overflow-hidden">
                    <div
                      className="h-full bg-[#1F6F54] rounded-full transition-all duration-500"
                      style={{ width: `${Math.max(2, Math.min(100, pct))}%` }}
                    />
                  </div>

                  <div className="text-[11px] text-[#5A6560]">
                    {formatRupees(saved)} of {formatRupees(target)} · {pct}%
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
