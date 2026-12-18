'use client';

import { Achievements } from '@/types';
import AchievementBadge from './AchievementBadge';
import { MILESTONE_TIERS, STREAK_TIERS, badgeShortLabel } from '@/lib/achievements';

// "Badges" on profile pages: every milestone and streak badge, earned in colour, locked dimmed.
export default function BadgeCase({ achievements }: { achievements?: Achievements }) {
  if (!achievements) return null;

  const earnedMilestones = new Set(achievements.earned.milestones);
  const earnedStreaks = new Set(achievements.earned.streaks);
  const runItems = MILESTONE_TIERS.map((t) => ({ kind: 'runs' as const, n: t.n, earned: earnedMilestones.has(t.n) }));
  const streakItems = STREAK_TIERS.map((t) => ({ kind: 'streak' as const, n: t.n, earned: earnedStreaks.has(t.n) }));
  const total = runItems.length + streakItems.length;
  const earnedCount = [...runItems, ...streakItems].filter((i) => i.earned).length;

  const renderItem = (item: { kind: 'runs' | 'streak'; n: number; earned: boolean }) => (
    <div key={`${item.kind}-${item.n}`} className="flex flex-col items-center gap-1">
      <AchievementBadge kind={item.kind} n={item.n} size={52} locked={!item.earned} />
      <span className={`text-center text-[11px] leading-tight ${item.earned ? 'text-zinc-300' : 'text-zinc-500'}`}>
        {badgeShortLabel(item.kind, item.n)}
      </span>
    </div>
  );

  return (
    <div className="mt-6 border-t border-court-800 pt-6">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="heading-3">Badges</h2>
        <p className="text-sm text-zinc-400">
          Current streak: <span className="font-semibold text-ink">{achievements.current_streak}</span>
          <span className="mx-1.5 text-zinc-600">·</span>
          Best: <span className="font-semibold text-ink">{achievements.best_streak}</span>
          <span className="mx-1.5 text-zinc-600">·</span>
          {earnedCount} of {total} earned
        </p>
      </div>
      {/* Run medals and streak flames each get their own rows */}
      <div className="grid grid-cols-3 gap-x-2 gap-y-6 sm:grid-cols-6 md:grid-cols-10">
        {runItems.map(renderItem)}
      </div>
      <div className="mt-6 grid grid-cols-5 gap-x-2 gap-y-6 md:grid-cols-10">
        {streakItems.map(renderItem)}
      </div>
    </div>
  );
}
