'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { usersApi } from '@/lib/api';
import { AttendanceDay } from '@/types';

// GitHub-style calendar of the runs a user attended: one square per day,
// one column per week (Sunday on top), one calendar year at a time.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DAY_MS = 24 * 60 * 60 * 1000;

// Run dates are date-only strings; build everything in UTC so the browser's
// timezone can never shift a run onto the neighbouring day.
const isoDate = (d: Date) => d.toISOString().slice(0, 10);

const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  });

type Cell = { iso: string; month: number; day: number } | null;

function buildWeeks(year: number): Cell[][] {
  const first = new Date(Date.UTC(year, 0, 1));
  const last = new Date(Date.UTC(year, 11, 31));
  const start = new Date(first.getTime() - first.getUTCDay() * DAY_MS);
  const weeks: Cell[][] = [];
  for (let t = start.getTime(); t <= last.getTime(); t += 7 * DAY_MS) {
    const week: Cell[] = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(t + i * DAY_MS);
      week.push(
        d.getUTCFullYear() === year
          ? { iso: isoDate(d), month: d.getUTCMonth(), day: d.getUTCDate() }
          : null
      );
    }
    weeks.push(week);
  }
  return weeks;
}

// One run per day at most, so a square is either attended or not
const ATTENDED = 'bg-ember-500';
const EMPTY = 'bg-court-700';

export default function RunCalendar({ userId }: { userId: string }) {
  const [days, setDays] = useState<AttendanceDay[] | null>(null);
  const [currentYear, setCurrentYear] = useState(new Date().getFullYear());
  const [year, setYear] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  // Popup over an attended square: run title(s) and date, placed in viewport coordinates
  const [tip, setTip] = useState<{ iso: string; title: string; x: number; y: number } | null>(null);

  // Close the popup when the page or the grid scrolls, or on a tap elsewhere
  useEffect(() => {
    if (!tip) return;
    const close = () => setTip(null);
    const el = scrollRef.current;
    window.addEventListener('scroll', close, true);
    document.addEventListener('pointerdown', close);
    el?.addEventListener('scroll', close);
    return () => {
      window.removeEventListener('scroll', close, true);
      document.removeEventListener('pointerdown', close);
      el?.removeEventListener('scroll', close);
    };
  }, [tip]);

  useEffect(() => {
    let cancelled = false;
    setDays(null);
    setFailed(false);
    usersApi
      .getUserAttendance(userId)
      .then((data) => {
        if (cancelled) return;
        setDays(data.days);
        setCurrentYear(data.current_year);
        setYear(data.current_year);
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const byDate = useMemo(() => {
    const map = new Map<string, AttendanceDay>();
    days?.forEach((d) => map.set(d.date, d));
    return map;
  }, [days]);

  // Every year from the first attended run up to the current year, newest first
  const years = useMemo(() => {
    const firstYear = days?.length ? Number(days[0].date.slice(0, 4)) : currentYear;
    const list: number[] = [];
    for (let y = currentYear; y >= Math.min(firstYear, currentYear); y--) list.push(y);
    return list;
  }, [days, currentYear]);

  const shownYear = year ?? currentYear;
  const weeks = useMemo(() => buildWeeks(shownYear), [shownYear]);
  const totalRuns = useMemo(
    () => (days ?? []).filter((d) => d.date.startsWith(`${shownYear}-`)).reduce((n, d) => n + d.count, 0),
    [days, shownYear]
  );

  // Only when the year doesn't fit (phones): open the current year centered on
  // the current month, so scrolling left goes back in time. Past years open at January.
  useEffect(() => {
    const el = scrollRef.current;
    if (!el || el.scrollWidth <= el.clientWidth) return;
    const monthCol = el.querySelector<HTMLElement>('[data-current-month]');
    if (shownYear === currentYear && monthCol) {
      // Column position measured inside the scroll area, independent of page layout
      const colLeft = monthCol.getBoundingClientRect().left - el.getBoundingClientRect().left + el.scrollLeft;
      const target = colLeft + monthCol.offsetWidth / 2 - el.clientWidth / 2;
      el.scrollLeft = Math.max(0, Math.min(target, el.scrollWidth - el.clientWidth));
    } else {
      el.scrollLeft = 0;
    }
  }, [shownYear, currentYear, days]);

  if (failed) return null;

  const now = new Date();
  const todayIso = isoDate(new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())));
  // The week holding the 15th is the middle of the current month (used to center on phones)
  const midMonthIso = isoDate(new Date(Date.UTC(now.getFullYear(), now.getMonth(), 15)));

  return (
    <div className="mt-6 border-t border-court-800 pt-6">
      <h2 className="heading-3 mb-3">Runs Calendar</h2>

      {days === null ? (
        <p className="text-sm text-zinc-500">Loading...</p>
      ) : (
        <>
          <div className="mb-3 flex items-center gap-1.5 text-sm text-zinc-400">
            <span>
              <span className="font-semibold text-ink">{totalRuns}</span>{' '}
              {totalRuns === 1 ? 'run' : 'runs'} in
            </span>
            {years.length > 1 ? (
              <select
                value={shownYear}
                onChange={(e) => setYear(Number(e.target.value))}
                aria-label="Choose year"
                className="field-select !inline-block !w-auto !rounded-lg !py-1 !pl-2.5 !pr-8 font-semibold"
              >
                {years.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            ) : (
              <span>{shownYear}</span>
            )}
          </div>

          <div ref={scrollRef} className="overflow-x-auto pb-1">
            <div className="inline-flex gap-[2px]">
              {/* Day-of-week labels */}
              <div className="mr-1 flex flex-col gap-[2px] pt-[17px] text-[10px] leading-[11px] text-zinc-500">
                {['', 'Mon', '', 'Wed', '', 'Fri', ''].map((label, i) => (
                  <span key={i} className="h-[11px]">{label}</span>
                ))}
              </div>

              {weeks.map((week, w) => {
                // Label a column with the month that starts in it
                const firstOfMonth = week.find((c) => c && c.day === 1);
                const label = w === 0 ? MONTHS[0] : firstOfMonth ? MONTHS[firstOfMonth.month] : '';
                return (
                  <div
                    key={w}
                    className="flex w-[11px] flex-col gap-[2px]"
                    data-current-month={week.some((c) => c?.iso === midMonthIso) || undefined}
                  >
                    {/* Fixed-width column; the month name spills over the next weeks like GitHub's */}
                    <span className="h-[15px] overflow-visible whitespace-nowrap text-[10px] leading-[15px] text-zinc-500">
                      {label}
                    </span>
                    {week.map((cell, d) => {
                      if (!cell) return <span key={d} className="h-[11px] w-[11px]" />;
                      const entry = byDate.get(cell.iso);
                      const label = entry
                        ? `${longDate(cell.iso)}: ${entry.titles.join(', ')}`
                        : `${longDate(cell.iso)}: no runs`;
                      const ring = cell.iso === todayIso ? 'ring-1 ring-zinc-400' : '';
                      if (!entry) {
                        return (
                          <span
                            key={d}
                            title={label}
                            aria-label={label}
                            className={`h-[11px] w-[11px] rounded-[2px] ${EMPTY} ${ring}`}
                          />
                        );
                      }
                      // Attended day: show the run title on hover (desktop) or tap (phone)
                      const show = (target: HTMLElement) => {
                        const r = target.getBoundingClientRect();
                        setTip({ iso: cell.iso, title: entry.titles.join(', '), x: r.left + r.width / 2, y: r.top });
                      };
                      return (
                        <span
                          key={d}
                          role="button"
                          tabIndex={0}
                          aria-label={label}
                          onMouseEnter={(e) => show(e.currentTarget)}
                          onMouseLeave={() => setTip(null)}
                          onFocus={(e) => show(e.currentTarget)}
                          onBlur={() => setTip(null)}
                          onPointerDown={(e) => {
                            e.stopPropagation();
                            if (tip?.iso === cell.iso) setTip(null);
                            else show(e.currentTarget);
                          }}
                          className={`h-[11px] w-[11px] cursor-pointer rounded-[2px] ${ATTENDED} ${ring} hover:ring-1 hover:ring-ember-300 focus:outline-none focus-visible:ring-1 focus-visible:ring-ember-300`}
                        />
                      );
                    })}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Rendered into <body> so no transformed parent can shift its fixed position */}
          {tip &&
            createPortal(
              <div
                role="tooltip"
                className="pointer-events-none fixed z-50 -translate-x-1/2 -translate-y-full"
                style={{ left: tip.x, top: tip.y - 8 }}
              >
                <div
                  className="relative max-w-[240px] rounded-lg border-2 border-ember-300 bg-ember-500 px-3 py-1.5 text-center text-xs text-white shadow-lg shadow-ember-500/30"
                  style={{
                    // Keep the bubble on screen; the arrow stays over the square
                    transform: `translateX(${Math.min(0, window.innerWidth - 128 - tip.x) + Math.max(0, 128 - tip.x)}px)`,
                  }}
                >
                  <div className="font-semibold">{tip.title}</div>
                  <div className="mt-0.5 text-[10px] text-white/85">{longDate(tip.iso)}</div>
                </div>
                <div className="mx-auto -mt-[5px] h-2.5 w-2.5 rotate-45 border-b-2 border-r-2 border-ember-300 bg-ember-500" />
              </div>,
              document.body
            )}

          <div className="mt-2 flex items-center justify-end gap-1.5 text-[10px] text-zinc-500">
            <span>No run</span>
            <span className={`h-[11px] w-[11px] rounded-[2px] ${EMPTY}`} />
            <span className={`h-[11px] w-[11px] rounded-[2px] ${ATTENDED}`} />
            <span>Attended</span>
          </div>
        </>
      )}
    </div>
  );
}
