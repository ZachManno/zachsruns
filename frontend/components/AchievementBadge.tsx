'use client';

import { useId } from 'react';
import { BadgeKind, badgeLabel, badgeTier } from '@/lib/achievements';

interface AchievementBadgeProps {
  kind: BadgeKind;
  n: number;
  size?: number;
  locked?: boolean;
  className?: string;
}

// Streak badges are flame-shaped so they read as a streak at any size
const FLAME =
  'M60 4C66 22 84 32 94 52C104 72 100 94 84 107C74 115 66 118 60 118C54 118 46 115 36 107C20 94 16 72 26 52C32 40 40 34 44 22C47 33 51 39 56 42C53 29 55 16 60 4Z';
const FLAME_INNER_TRANSFORM = 'translate(60 80) scale(0.8) translate(-60 -80)';
// The flame's round body sits low, so it is raised to put its number level with the medal's
// number; its tip pokes above the box (the svg allows overflow) rather than shrinking it.
const FLAME_LIFT = 'translate(60 41) scale(1.05) translate(-60 -60)';
// Grows the outline from its tip, so the bottom gets fuller and reaches lower; the number stays put
const FLAME_GROW = 'translate(60 4) scale(1.08) translate(-60 -4)';
const NUMBER_FONT = { fontFamily: 'var(--font-outfit), var(--font-inter), sans-serif' };
const INNER_FILL = '#17120E';

// Milestone medal (kind 'runs') or streak flame (kind 'streak'). At 20px and below the
// medal drops its detail and the number is enlarged.
export default function AchievementBadge({ kind, n, size = 56, locked = false, className = '' }: AchievementBadgeProps) {
  const gradientId = `ach-${useId().replace(/:/g, '')}`;
  const tier = badgeTier(kind, n);
  if (!tier) return null;

  const label = badgeLabel(kind, n) + (locked ? ' (locked)' : '');
  const small = size <= 20;
  const fill = small ? tier.mid : `url(#${gradientId})`;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      role="img"
      aria-label={label}
      className={`shrink-0 ${className}`}
      style={{
        ...(kind === 'streak' ? { overflow: 'visible' } : {}),
        ...(locked ? { opacity: 0.28, filter: 'grayscale(1)' } : {}),
      }}
    >
      <title>{label}</title>
      {!small && (
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2={kind === 'runs' ? 1 : 0.6} y2="1">
            <stop offset="0" stopColor={tier.hi} />
            <stop offset="0.55" stopColor={tier.mid} />
            <stop offset="1" stopColor={tier.lo} />
          </linearGradient>
        </defs>
      )}

      {kind === 'runs' ? (
        <>
          <circle cx="60" cy="60" r="57" fill={fill} />
          {!small && (
            <circle cx="60" cy="60" r="51" fill="none" stroke={tier.lo} strokeWidth="2" strokeDasharray="1.6 4" opacity="0.7" />
          )}
          <circle
            cx="60"
            cy="60"
            r="45"
            fill={INNER_FILL}
            stroke={small ? undefined : tier.hi}
            strokeOpacity="0.45"
            strokeWidth="1.5"
          />
          {small ? (
            <text x="60" y="76" textAnchor="middle" fontWeight="800" fontSize={n >= 100 ? 40 : 48} fill={tier.hi} style={NUMBER_FONT}>
              {n}
            </text>
          ) : (
            <>
              <path
                d="M15 60H105M60 15V105M30 26C44 36 44 84 30 94M90 26C76 36 76 84 90 94"
                fill="none"
                stroke={tier.mid}
                strokeWidth="1.4"
                opacity="0.28"
              />
              <text x="60" y="70" textAnchor="middle" fontWeight="800" fontSize="38" fill={tier.hi} style={NUMBER_FONT}>
                {n}
              </text>
              <text
                x="60"
                y="87"
                textAnchor="middle"
                fontWeight="600"
                fontSize="9"
                letterSpacing="2"
                fill={n >= 100 ? tier.hi : tier.mid}
                style={{ fontFamily: 'var(--font-inter), sans-serif' }}
              >
                RUNS
              </text>
            </>
          )}
        </>
      ) : (
        <g transform={FLAME_LIFT}>
          <g transform={FLAME_GROW}>
            <path d={FLAME} fill={fill} />
            <path
              d={FLAME}
              transform={FLAME_INNER_TRANSFORM}
              fill={INNER_FILL}
              stroke={small ? undefined : tier.hi}
              strokeOpacity="0.45"
              strokeWidth="2"
            />
          </g>
          <text
            x="60"
            y={n >= 10 ? 96 : 98}
            textAnchor="middle"
            fontWeight="800"
            fontSize={n >= 10 ? 37 : 44}
            fill={tier.hi}
            style={NUMBER_FONT}
          >
            {n}
          </text>
        </g>
      )}
    </svg>
  );
}

// The two roster icons: top milestone medal and live streak shield, each only when earned.
export function RosterAchievements({
  topMilestone,
  streakBadge,
  size = 16,
}: {
  topMilestone?: number | null;
  streakBadge?: number | null;
  size?: number;
}) {
  if (!topMilestone && !streakBadge) return null;
  return (
    <span className="inline-flex items-center gap-0.5">
      {topMilestone ? <AchievementBadge kind="runs" n={topMilestone} size={size} /> : null}
      {streakBadge ? <AchievementBadge kind="streak" n={streakBadge} size={size} /> : null}
    </span>
  );
}
