import { User } from '@/types';

const formatRate = (rate?: number | null) =>
  rate !== undefined && rate !== null ? `${rate}%` : '0%';

function StatPair({ label, count, rate }: { label: string; count?: number; rate?: number | null }) {
  return (
    <div>
      <p className="stat-label mb-2">{label}</p>
      <div className="grid grid-cols-2 gap-3 md:gap-4">
        <div className="stat-tile">
          <p className="stat-label">Runs Attended</p>
          <p className="stat-value mt-1 text-ember-400">{count || 0}</p>
        </div>
        <div className="stat-tile">
          <p className="stat-label">Attendance Rate</p>
          <p className="stat-value mt-1">{formatRate(rate)}</p>
        </div>
      </div>
    </div>
  );
}

// "Run Statistics" on profile pages: current year (when the API sends it), then all time
export default function RunStats({ user }: { user: User }) {
  if (user.runs_attended_count === undefined) return null;

  return (
    <div className="mt-6 border-t border-court-800 pt-6">
      <h2 className="heading-3 mb-3">Run Statistics</h2>
      <div className="space-y-4">
        {user.stats_year !== undefined && (
          <StatPair
            label={String(user.stats_year)}
            count={user.year_runs_attended_count}
            rate={user.year_attendance_rate}
          />
        )}
        <StatPair label="All time" count={user.runs_attended_count} rate={user.attendance_rate} />
      </div>
    </div>
  );
}
