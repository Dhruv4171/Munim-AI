import React, { useState, useEffect, useMemo } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Calendar as CalendarIcon,
  TrendingDown,
  TrendingUp,
  Target,
  Wallet,
  ArrowDownLeft,
  ArrowUpRight,
  RefreshCw,
  PiggyBank,
  CheckCircle2,
  AlertCircle,
  Clock,
  Tag,
} from 'lucide-react';
import { formatRupees, formatDate } from '../utils/format';

export default function CalendarView({ user }) {
  // Current view date (year & month)
  const [currentDate, setCurrentDate] = useState(() => new Date(2026, 10, 1)); // Default to Nov 2026 or today
  const [calendarData, setCalendarData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDate, setSelectedDate] = useState(null);

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth() + 1; // 1-indexed (1-12)
  const monthStr = `${year}-${String(month).padStart(2, '0')}`;

  const fetchCalendar = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/api/v1/insights/calendar?month=${monthStr}`);
      if (!res.ok) {
        throw new Error(`Failed to load calendar: ${res.statusText}`);
      }
      const data = await res.json();
      setCalendarData(data);

      // Auto-select today or latest date with activity
      const todayIso = data.today || new Date().toISOString().slice(0, 10);
      if (data.days && data.days[todayIso]) {
        setSelectedDate(todayIso);
      } else {
        // Pick first day with items, or first day of month
        const activeDay = Object.keys(data.days || {}).find(
          (d) => data.days[d].items && data.days[d].items.length > 0
        );
        setSelectedDate(activeDay || `${monthStr}-01`);
      }
    } catch (err) {
      console.error('Error fetching calendar:', err);
      setError(err.message || 'Failed to load calendar');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCalendar();
  }, [monthStr]);

  const prevMonth = () => {
    setCurrentDate((d) => new Date(d.getFullYear(), d.getMonth() - 1, 1));
  };

  const nextMonth = () => {
    setCurrentDate((d) => new Date(d.getFullYear(), d.getMonth() + 1, 1));
  };

  const goToday = () => {
    if (calendarData?.today) {
      const [y, m] = calendarData.today.split('-');
      setCurrentDate(new Date(parseInt(y, 10), parseInt(m, 10) - 1, 1));
      setSelectedDate(calendarData.today);
    } else {
      const now = new Date();
      setCurrentDate(new Date(now.getFullYear(), now.getMonth(), 1));
    }
  };

  // Build grid days
  const gridDays = useMemo(() => {
    const firstDayIndex = new Date(year, month - 1, 1).getDay(); // 0 = Sun, 1 = Mon ...
    const daysInCurrentMonth = new Date(year, month, 0).getDate();
    const daysInPrevMonth = new Date(year, month - 1, 0).getDate();

    const days = [];

    // Leading days from previous month
    for (let i = firstDayIndex - 1; i >= 0; i--) {
      const dNum = daysInPrevMonth - i;
      const prevDate = new Date(year, month - 2, dNum);
      const iso = `${prevDate.getFullYear()}-${String(prevDate.getMonth() + 1).padStart(2, '0')}-${String(dNum).padStart(2, '0')}`;
      days.push({
        date: iso,
        dayNumber: dNum,
        isCurrentMonth: false,
        data: null,
      });
    }

    // Days in current month
    for (let i = 1; i <= daysInCurrentMonth; i++) {
      const iso = `${year}-${String(month).padStart(2, '0')}-${String(i).padStart(2, '0')}`;
      const dayData = calendarData?.days?.[iso] || {
        date: iso,
        day: i,
        spent_minor: 0,
        income_minor: 0,
        saved_minor: 0,
        goals_minor: 0,
        items: [],
      };
      days.push({
        date: iso,
        dayNumber: i,
        isCurrentMonth: true,
        data: dayData,
      });
    }

    // Trailing days to fill the final week
    const remaining = (7 - (days.length % 7)) % 7;
    for (let i = 1; i <= remaining; i++) {
      const nextDate = new Date(year, month, i);
      const iso = `${nextDate.getFullYear()}-${String(nextDate.getMonth() + 1).padStart(2, '0')}-${String(i).padStart(2, '0')}`;
      days.push({
        date: iso,
        dayNumber: i,
        isCurrentMonth: false,
        data: null,
      });
    }

    return days;
  }, [year, month, calendarData]);

  const summary = calendarData?.summary || {
    spent_minor: 0,
    income_minor: 0,
    saved_minor: 0,
    goals_saved_minor: 0,
    salary_minor: 0,
    spending_budget_minor: null,
    budget_left_minor: null,
  };

  const selectedDayData = useMemo(() => {
    if (!selectedDate || !calendarData?.days) return null;
    return calendarData.days[selectedDate] || null;
  }, [selectedDate, calendarData]);

  const monthLabel = useMemo(() => {
    const d = new Date(year, month - 1, 1);
    return d.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
  }, [year, month]);

  const isTodayDate = (dateStr) => {
    const today = calendarData?.today || new Date().toISOString().slice(0, 10);
    return dateStr === today;
  };

  const formatSelectedHeading = (dateStr) => {
    if (!dateStr) return '';
    try {
      const [y, m, d] = dateStr.split('-');
      const dt = new Date(parseInt(y), parseInt(m) - 1, parseInt(d));
      return dt.toLocaleDateString('en-IN', {
        weekday: 'long',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full overflow-y-auto bg-[#F8F9FA] px-3 py-4 sm:px-6 sm:py-6">
      <div className="max-w-6xl mx-auto w-full flex flex-col gap-5">
        
        {/* Top Control Bar: Month Switcher & Quick Actions */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 sm:p-4 rounded-2xl border border-[#E5E9EE] shadow-xs">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E8F3EE] text-[#14573F] flex items-center justify-center flex-none">
              <CalendarIcon size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-[19px] sm:text-[21px] font-bold text-[#1D2A24] leading-tight">
                  {monthLabel}
                </h1>
                {loading && <RefreshCw size={14} className="animate-spin text-[#14573F]" />}
              </div>
              <p className="text-[12px] text-[#606D76]">
                Track daily spending, income & savings streak
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 self-end sm:self-auto">
            <button
              type="button"
              onClick={goToday}
              className="px-3 py-1.5 text-xs font-semibold rounded-xl border border-[#DCE3E8] bg-white text-[#2C3E50] hover:bg-[#F1F4F7] transition-colors cursor-pointer"
            >
              Today
            </button>
            <div className="flex items-center bg-[#F1F4F7] rounded-xl p-0.5 border border-[#E2E7EC]">
              <button
                type="button"
                onClick={prevMonth}
                className="p-1.5 rounded-lg text-[#2C3E50] hover:bg-white hover:shadow-xs transition-all cursor-pointer"
                title="Previous Month"
              >
                <ChevronLeft size={18} />
              </button>
              <button
                type="button"
                onClick={nextMonth}
                className="p-1.5 rounded-lg text-[#2C3E50] hover:bg-white hover:shadow-xs transition-all cursor-pointer"
                title="Next Month"
              >
                <ChevronRight size={18} />
              </button>
            </div>
            <button
              type="button"
              onClick={fetchCalendar}
              disabled={loading}
              className="p-2 rounded-xl text-[#5A6560] hover:bg-[#F1F4F7] transition-colors cursor-pointer"
              title="Refresh Data"
            >
              <RefreshCw size={17} className={loading ? 'animate-spin' : ''} />
            </button>
          </div>
        </div>

        {/* Month Summary KPI Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
          
          {/* Total Spent */}
          <div className="bg-white rounded-2xl p-3.5 sm:p-4 border border-[#F3E2E2] shadow-xs flex flex-col gap-1">
            <div className="flex items-center justify-between text-[#8A3838]">
              <span className="text-[12px] font-medium">Spent in {monthLabel.split(' ')[0]}</span>
              <div className="w-6 h-6 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center">
                <TrendingDown size={14} />
              </div>
            </div>
            <div className="text-[20px] sm:text-[23px] font-bold text-[#8A1F1F]">
              {formatRupees(summary.spent_minor)}
            </div>
            <div className="text-[11px] text-[#7A6B6B] truncate">
              {summary.spending_budget_minor
                ? `Limit: ${formatRupees(summary.spending_budget_minor)}`
                : 'All expenses'}
            </div>
          </div>

          {/* Total Saved */}
          <div className="bg-white rounded-2xl p-3.5 sm:p-4 border border-[#D5EFE3] shadow-xs flex flex-col gap-1">
            <div className="flex items-center justify-between text-[#14573F]">
              <span className="text-[12px] font-medium">Saved this Month</span>
              <div className="w-6 h-6 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                <Wallet size={14} />
              </div>
            </div>
            <div className="text-[20px] sm:text-[23px] font-bold text-[#14573F]">
              {formatRupees(summary.saved_minor)}
            </div>
            <div className="text-[11px] text-[#4F685D] truncate">
              {summary.salary_minor && !summary.income_minor
                ? 'From monthly salary'
                : 'Net savings (Inflow - Spent)'}
            </div>
          </div>

          {/* Total Income */}
          <div className="bg-white rounded-2xl p-3.5 sm:p-4 border border-[#E2EAF8] shadow-xs flex flex-col gap-1">
            <div className="flex items-center justify-between text-[#1E4D8C]">
              <span className="text-[12px] font-medium">Monthly Inflow</span>
              <div className="w-6 h-6 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                <TrendingUp size={14} />
              </div>
            </div>
            <div className="text-[20px] sm:text-[23px] font-bold text-[#1E3A8A]">
              {formatRupees(
                summary.effective_income_minor != null
                  ? summary.effective_income_minor
                  : (summary.income_minor > 0 ? summary.income_minor : summary.salary_minor)
              )}
            </div>
            <div className="text-[11px] text-[#556987] truncate">
              {summary.income_minor > 0
                ? 'Logged this month'
                : summary.salary_minor > 0
                ? 'Declared monthly salary'
                : 'No income logged'}
            </div>
          </div>

          {/* Goal Contributions */}
          <div className="bg-white rounded-2xl p-3.5 sm:p-4 border border-[#E6DEF7] shadow-xs flex flex-col gap-1">
            <div className="flex items-center justify-between text-[#5E2B97]">
              <span className="text-[12px] font-medium">Goals Saved</span>
              <div className="w-6 h-6 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
                <Target size={14} />
              </div>
            </div>
            <div className="text-[20px] sm:text-[23px] font-bold text-[#4B1E82]">
              {formatRupees(summary.goals_saved_minor)}
            </div>
            <div className="text-[11px] text-[#695580] truncate">
              Earmarked for active goals
            </div>
          </div>

        </div>

        {/* Main Grid + Day Detail Section */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          
          {/* Monthly Calendar Grid (7 columns) */}
          <div className="lg:col-span-8 bg-white rounded-2xl border border-[#E5E9EE] shadow-xs overflow-hidden flex flex-col">
            
            {/* Weekday Header */}
            <div className="grid grid-cols-7 border-b border-[#EAEFF4] bg-[#F9FAFC] text-center text-[12px] font-semibold text-[#687787] py-2.5">
              <span>Sun</span>
              <span>Mon</span>
              <span>Tue</span>
              <span>Wed</span>
              <span>Thu</span>
              <span>Fri</span>
              <span>Sat</span>
            </div>

            {/* Days Grid */}
            <div className="grid grid-cols-7 auto-rows-fr divide-x divide-y divide-[#F0F3F6] border-b border-[#F0F3F6]">
              {gridDays.map((cell, idx) => {
                const isSelected = selectedDate === cell.date;
                const isToday = isTodayDate(cell.date);
                const hasActivity =
                  cell.data &&
                  (cell.data.spent_minor > 0 ||
                    cell.data.income_minor > 0 ||
                    cell.data.goals_minor > 0);

                if (!cell.isCurrentMonth) {
                  return (
                    <div
                      key={`empty-${idx}`}
                      className="min-h-[75px] sm:min-h-[96px] p-1.5 sm:p-2 bg-[#FAFBFD]/50 text-[#BAC3CC] flex flex-col justify-start select-none"
                    >
                      <span className="text-[12px] font-medium">{cell.dayNumber}</span>
                    </div>
                  );
                }

                return (
                  <div
                    key={cell.date}
                    onClick={() => setSelectedDate(cell.date)}
                    className={`min-h-[75px] sm:min-h-[96px] p-1.5 sm:p-2 flex flex-col justify-between transition-all cursor-pointer relative group ${
                      isSelected
                        ? 'bg-[#EEF6F2] ring-2 ring-inset ring-[#14573F] z-10'
                        : hasActivity
                        ? 'bg-white hover:bg-[#F8FAF9]'
                        : 'bg-white hover:bg-[#F9FAFB]'
                    }`}
                  >
                    {/* Top row: Day Number & Today indicator */}
                    <div className="flex items-center justify-between">
                      <span
                        className={`text-[12px] sm:text-[13px] font-semibold flex items-center justify-center rounded-full w-6 h-6 ${
                          isToday
                            ? 'bg-[#14573F] text-white shadow-xs'
                            : isSelected
                            ? 'text-[#14573F] font-bold'
                            : 'text-[#2C3E50]'
                        }`}
                      >
                        {cell.dayNumber}
                      </span>

                      {/* Small Activity Indicator Dot */}
                      {hasActivity && !isSelected && (
                        <span className="w-1.5 h-1.5 rounded-full bg-[#14573F]" />
                      )}
                    </div>

                    {/* Day Amount Badges */}
                    <div className="flex flex-col gap-1 mt-1">
                      {cell.data?.spent_minor > 0 && (
                        <div
                          className="text-[10px] sm:text-[11px] font-semibold text-rose-700 bg-rose-50 border border-rose-200/70 rounded px-1 py-0.5 flex items-center justify-between leading-none"
                          title={`Spent: ${formatRupees(cell.data.spent_minor)}`}
                        >
                          <span className="truncate hidden sm:inline">Spent</span>
                          <span className="font-bold truncate">-{formatRupees(cell.data.spent_minor)}</span>
                        </div>
                      )}

                      {cell.data?.income_minor > 0 && (
                        <div
                          className="text-[10px] sm:text-[11px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200/70 rounded px-1 py-0.5 flex items-center justify-between leading-none"
                          title={`Income: ${formatRupees(cell.data.income_minor)}`}
                        >
                          <span className="truncate hidden sm:inline">Inflow</span>
                          <span className="font-bold truncate">+{formatRupees(cell.data.income_minor)}</span>
                        </div>
                      )}

                      {cell.data?.goals_minor > 0 && (
                        <div
                          className="text-[10px] sm:text-[11px] font-semibold text-purple-700 bg-purple-50 border border-purple-200/70 rounded px-1 py-0.5 flex items-center justify-between leading-none"
                          title={`Goal savings: ${formatRupees(cell.data.goals_minor)}`}
                        >
                          <span className="truncate hidden sm:inline">🎯 Goal</span>
                          <span className="font-bold truncate">+{formatRupees(cell.data.goals_minor)}</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Bottom Legend */}
            <div className="p-3 bg-[#FAFBFD] flex flex-wrap items-center justify-center gap-4 text-[12px] text-[#55697A] border-t border-[#EDF1F5]">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                <span>Expenses</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                <span>Income / Salary</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-purple-500" />
                <span>Goal Savings</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full ring-2 ring-[#14573F] bg-white" />
                <span>Selected Day</span>
              </div>
            </div>

          </div>

          {/* Right Column: Day Detail Inspector */}
          <div className="lg:col-span-4 flex flex-col gap-3">
            <div className="bg-white rounded-2xl border border-[#E5E9EE] shadow-xs p-4 sm:p-5 flex flex-col gap-4">
              
              {/* Day Header */}
              <div className="border-b border-[#EEF2F6] pb-3 flex flex-col gap-1">
                <div className="flex items-center justify-between">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-[#14573F]">
                    Day Breakdown
                  </div>
                  {isTodayDate(selectedDate) && (
                    <span className="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-[#E8F3EE] text-[#14573F]">
                      Today
                    </span>
                  )}
                </div>
                <div className="text-[17px] font-bold text-[#1D2A24]">
                  {formatSelectedHeading(selectedDate)}
                </div>
              </div>

              {/* Day Metrics Mini-Bar */}
              {selectedDayData && (
                <div className="grid grid-cols-2 gap-2 bg-[#F8FAFC] p-2.5 rounded-xl border border-[#EAEFF4]">
                  <div>
                    <div className="text-[11px] text-[#697A8D]">Day Spent</div>
                    <div className="text-[14px] font-bold text-rose-700">
                      {formatRupees(selectedDayData.spent_minor)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[#697A8D]">Day Income</div>
                    <div className="text-[14px] font-bold text-emerald-700">
                      {formatRupees(selectedDayData.income_minor)}
                    </div>
                  </div>
                  {selectedDayData.goals_minor > 0 && (
                    <div className="col-span-2 pt-1 border-t border-[#EAEFF4]">
                      <div className="text-[11px] text-[#697A8D]">Saved for Goals</div>
                      <div className="text-[14px] font-bold text-purple-700">
                        {formatRupees(selectedDayData.goals_minor)}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Itemized Transactions & Goals */}
              <div className="flex flex-col gap-2.5">
                <div className="text-[13px] font-semibold text-[#1D2A24] flex items-center justify-between">
                  <span>Transactions & Savings</span>
                  <span className="text-[11px] font-normal text-[#6C7B8A]">
                    {selectedDayData?.items?.length || 0} item{selectedDayData?.items?.length === 1 ? '' : 's'}
                  </span>
                </div>

                {!selectedDayData || !selectedDayData.items || selectedDayData.items.length === 0 ? (
                  <div className="py-8 px-4 text-center rounded-xl bg-[#FAFBFD] border border-dashed border-[#E3E8ED] flex flex-col items-center justify-center gap-2">
                    <PiggyBank size={32} className="text-[#A2B0BD] stroke-[1.5]" />
                    <div className="text-[13px] font-medium text-[#495B6A]">No activity on this date</div>
                    <div className="text-[11px] text-[#7E8D9B]">
                      No expenses, income, or goal deposits were logged on this day.
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col gap-2 max-h-[380px] overflow-y-auto pr-1">
                    {selectedDayData.items.map((item, idx) => {
                      if (item.kind === 'transaction') {
                        const isIncome = item.type === 'income';
                        return (
                          <div
                            key={`tx-${item.id || idx}`}
                            className="p-2.5 rounded-xl border border-[#EDF1F5] hover:border-[#D6E0EA] bg-white transition-all flex items-start gap-2.5"
                          >
                            <div
                              className={`w-7 h-7 rounded-lg flex items-center justify-center flex-none mt-0.5 ${
                                isIncome
                                  ? 'bg-emerald-50 text-emerald-600'
                                  : 'bg-rose-50 text-rose-600'
                              }`}
                            >
                              {isIncome ? <ArrowUpRight size={15} /> : <ArrowDownLeft size={15} />}
                            </div>

                            <div className="flex-1 min-w-0">
                              <div className="flex items-center justify-between gap-1">
                                <span className="text-[13px] font-semibold text-[#1D2A24] truncate">
                                  {item.category}
                                </span>
                                <span
                                  className={`text-[13px] font-bold ${
                                    isIncome ? 'text-emerald-700' : 'text-rose-700'
                                  }`}
                                >
                                  {isIncome ? '+' : '-'}{formatRupees(item.amount_minor)}
                                </span>
                              </div>

                              <div className="text-[11px] text-[#55697A] truncate">
                                {item.note || item.payee || 'Logged in chat'}
                              </div>

                              {item.created_at && (
                                <div className="text-[10px] text-[#8898A6] mt-0.5 flex items-center gap-1">
                                  <Clock size={10} />
                                  <span>
                                    {new Date(item.created_at).toLocaleTimeString('en-IN', {
                                      hour: 'numeric',
                                      minute: '2-digit',
                                      hour12: true,
                                    })}
                                  </span>
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      }

                      if (item.kind === 'goal_contribution') {
                        return (
                          <div
                            key={`goal-${item.id || idx}`}
                            className="p-2.5 rounded-xl border border-[#E9E1F7] hover:border-[#D8C7F0] bg-[#FAF8FE] transition-all flex items-start gap-2.5"
                          >
                            <div className="w-7 h-7 rounded-lg bg-purple-100 text-purple-700 flex items-center justify-center flex-none mt-0.5">
                              <Target size={15} />
                            </div>

                            <div className="flex-1 min-w-0">
                              <div className="flex items-center justify-between gap-1">
                                <span className="text-[13px] font-semibold text-[#3B1569] truncate">
                                  {item.goal_name || 'Goal Savings'}
                                </span>
                                <span className="text-[13px] font-bold text-purple-800">
                                  +{formatRupees(item.amount_minor)}
                                </span>
                              </div>

                              <div className="text-[11px] text-[#695580] truncate">
                                Goal contribution deposited
                              </div>

                              {item.created_at && (
                                <div className="text-[10px] text-[#8D7B9F] mt-0.5 flex items-center gap-1">
                                  <Clock size={10} />
                                  <span>
                                    {new Date(item.created_at).toLocaleTimeString('en-IN', {
                                      hour: 'numeric',
                                      minute: '2-digit',
                                      hour12: true,
                                    })}
                                  </span>
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      }

                      return null;
                    })}
                  </div>
                )}
              </div>

            </div>
          </div>

        </div>

      </div>
    </div>
  );
}

