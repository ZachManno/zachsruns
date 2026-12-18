export interface Location {
  id: string;
  name: string;
  address: string;
  description?: string;
  image_url?: string;
}

export interface User {
  id: string;
  username: string;
  email: string;
  first_name?: string;
  last_name?: string;
  badge?: 'regular' | 'plus_one' | null;
  referred_by?: string;
  referrer?: {
    id: string;
    username: string;
    first_name?: string;
    last_name?: string;
  };
  runs_attended_count?: number;
  attendance_rate?: number;
  // Current-year stats; only sent by the community, /auth/me and public profile endpoints
  stats_year?: number;
  year_runs_attended_count?: number;
  year_attendance_rate?: number | null;
  is_admin: boolean;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
  run_count?: number;
  private_group_count?: number;
  // Automatic badges (public runs only); sent by community, /auth/me and public profile endpoints
  achievements?: Achievements;
}

export interface Achievements {
  runs: number;
  current_streak: number;
  best_streak: number;
  top_milestone: number | null;
  streak_badge: number | null;
  earned: { milestones: number[]; streaks: number[] };
}

export interface Run {
  id: string;
  title: string;
  date: string;
  start_time: string;
  end_time: string;
  location_id: string;
  location_name?: string;
  location_address?: string;
  location_data?: Location;  // Full location object
  description?: string;
  capacity?: number;
  cost?: number;
  is_variable_cost?: boolean;
  total_cost?: number;
  created_by: string;
  created_at: string;
  is_historical: boolean;
  is_completed?: boolean;
  completed_at?: string;
  completed_by?: string;
  private_group_id?: string;
  private_group_name?: string;
  guest_attendees?: string[];
  participants?: {
    confirmed?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; attended?: boolean; no_show?: boolean; pending_drop_status?: 'interested' | 'out' | null; late_waitlist_add?: boolean}>;
    interested?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; attended?: boolean; no_show?: boolean}>;
    out?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; attended?: boolean; no_show?: boolean}>;
    waitlist?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; position: number}>;
    no_show?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; attended?: boolean; no_show?: boolean}>;
    attended?: Array<{username: string; first_name?: string; last_name?: string; badge?: string; top_milestone?: number | null; streak_badge?: number | null; attended?: boolean}>;
  };
  participant_counts?: {
    confirmed?: number;
    interested?: number;
    out?: number;
    waitlist?: number;
    no_show?: number;
    attended?: number;
  };
  user_status?: RsvpStatus;
  pending_drop_status?: 'interested' | 'out' | null;
  drop_locked?: boolean;
}

export type RsvpStatus = 'confirmed' | 'interested' | 'out' | 'waitlist';

export interface DropRequest {
  id: string;
  run_id: string;
  user_id: string;
  username: string;
  first_name?: string;
  last_name?: string;
  requested_status: 'interested' | 'out';
  status: 'pending' | 'approved' | 'denied' | 'cancelled';
  requested_at: string;
  resolved_at?: string | null;
  resolved_by?: string | null;
  run_title: string;
  run_date: string;
  run_start_time: string;
  run_end_time: string;
}

export interface PrivateGroup {
  id: string;
  name: string;
  description?: string;
  created_by: string;
  created_at: string;
  member_count?: number;
  members?: PrivateGroupMember[];
}

export interface PrivateGroupMember {
  id: string;
  group_id: string;
  user_id: string;
  username?: string;
  first_name?: string;
  last_name?: string;
  badge?: string;
  added_at: string;
}

export interface GroupCommunityMember {
  id: string;
  username: string;
  first_name?: string;
  last_name?: string;
  badge?: string;
  runs_attended_count: number;
  attendance_rate?: number;
  added_at?: string;
  achievements?: Achievements;
}

export interface Announcement {
  id: string;
  message: string;
  created_by: string;
  created_at: string;
  is_active: boolean;
}

export interface ApiError {
  error: string;
  code?: string;
}

// One day on the profile runs calendar (public completed runs the user attended)
export interface AttendanceDay {
  date: string; // YYYY-MM-DD
  count: number;
  titles: string[];
}
