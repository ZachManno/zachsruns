// Automatic badges: run milestones (round medals) and run streaks (hex shields).
// Thresholds match backend/utils/achievements.py. Colours come from the badge design
// canvas: hi = highlight / number, mid = body, lo = shadow.

export type BadgeKind = 'runs' | 'streak';

export interface BadgeTier {
  n: number;
  tier: string;
  hi: string;
  mid: string;
  lo: string;
}

export const MILESTONE_TIERS: BadgeTier[] = [
  { n: 5, tier: 'Bronze', hi: '#F4C9A0', mid: '#C0773A', lo: '#6B3A17' },
  { n: 10, tier: 'Silver', hi: '#F4F6F8', mid: '#A8B0B9', lo: '#555C64' },
  { n: 25, tier: 'Gold', hi: '#FFE08A', mid: '#E0A526', lo: '#7F520A' },
  { n: 50, tier: 'Ember', hi: '#FFC2A3', mid: '#FF6B35', lo: '#8F2A0A' },
  { n: 75, tier: 'Diamond', hi: '#E3FAFF', mid: '#78CFE3', lo: '#22627A' },
  { n: 100, tier: 'Legend', hi: '#FFE7A1', mid: '#45454F', lo: '#0E0E12' },
];

export const STREAK_TIERS: BadgeTier[] = [
  { n: 5, tier: 'Amber', hi: '#FFE2A0', mid: '#F59E0B', lo: '#7A4A05' },
  { n: 10, tier: 'Orange', hi: '#FFCFA3', mid: '#F97316', lo: '#7C2D12' },
  { n: 15, tier: 'Ember', hi: '#FFB394', mid: '#FF5A1F', lo: '#7A1E0A' },
  { n: 20, tier: 'Red', hi: '#FFA3A3', mid: '#EF4444', lo: '#7F1D1D' },
  { n: 25, tier: 'Crimson', hi: '#FF9EBB', mid: '#E11D48', lo: '#6B0F2A' },
  { n: 30, tier: 'Magenta', hi: '#F6B8FF', mid: '#C026D3', lo: '#5B0B66' },
  { n: 35, tier: 'Violet', hi: '#D4C6FF', mid: '#7C3AED', lo: '#2E1065' },
  { n: 40, tier: 'Blue', hi: '#B5D5FF', mid: '#2F6BF0', lo: '#172554' },
  { n: 45, tier: 'Cyan', hi: '#B8F5FD', mid: '#06B6D4', lo: '#083344' },
  { n: 50, tier: 'White-hot', hi: '#FFFFFF', mid: '#D6E0F0', lo: '#56657F' },
];

export function badgeTier(kind: BadgeKind, n: number): BadgeTier | undefined {
  return (kind === 'runs' ? MILESTONE_TIERS : STREAK_TIERS).find((t) => t.n === n);
}

export function badgeLabel(kind: BadgeKind, n: number): string {
  return kind === 'runs' ? `${n} runs completed` : `${n}-run streak`;
}

export function badgeShortLabel(kind: BadgeKind, n: number): string {
  return kind === 'runs' ? `${n} runs` : `${n} streak`;
}
