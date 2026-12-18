import { getToken, removeToken } from './auth';
import { User, Run, Announcement, ApiError, Location, PrivateGroup, GroupCommunityMember, DropRequest, AttendanceDay } from '@/types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';

async function fetchApi<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (response.status === 401) {
    // Unauthorized - clear token and redirect to login
    removeToken();
    if (typeof window !== 'undefined') {
      window.location.href = '/login';
    }
    throw new Error('Unauthorized');
  }

  const data = await parseJsonResponse(response);

  if (!response.ok) {
    const apiError = data as ApiError;
    const error = new Error(apiError.error || 'An error occurred') as Error & { code?: string };
    error.code = apiError.code;
    throw error;
  }

  return data as T;
}

/**
 * Read the response body as JSON. A non-JSON body (e.g. a Vercel timeout page) would otherwise
 * surface as a cryptic parse error — Safari's "The string did not match the expected pattern."
 */
async function parseJsonResponse(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    if (response.ok) return {};
    throw new Error(`Request failed (${response.status}). Please try again.`);
  }
  try {
    return JSON.parse(text);
  } catch {
    if (response.status === 504) {
      throw new Error(
        'The server took too long to respond. Your change may have been saved anyway — refresh to check before trying again.'
      );
    }
    throw new Error(`Unexpected response from the server (${response.status}). Refresh to check whether your change was saved.`);
  }
}

// Auth endpoints
export const authApi = {
  signup: async (username: string, email: string, password: string, first_name: string, last_name: string) => {
    return fetchApi<{ message: string; token: string; user: User }>(
      '/api/auth/signup',
      {
        method: 'POST',
        body: JSON.stringify({ username, email, password, first_name, last_name }),
      }
    );
  },

  login: async (username: string, password: string) => {
    return fetchApi<{ message: string; token: string; user: User }>(
      '/api/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      }
    );
  },

  getMe: async () => {
    return fetchApi<{ user: User }>('/api/auth/me');
  },

  forgotPassword: async (email: string) => {
    return fetchApi<{ message: string }>(
      '/api/auth/forgot-password',
      {
        method: 'POST',
        body: JSON.stringify({ email }),
      }
    );
  },

  resetPassword: async (token: string, password: string) => {
    return fetchApi<{ message: string }>(
      '/api/auth/reset-password',
      {
        method: 'POST',
        body: JSON.stringify({ token, password }),
      }
    );
  },
};

// Runs endpoints
export const runsApi = {
  getAll: async () => {
    return fetchApi<{ upcoming: Run[]; past: Run[] }>('/api/runs');
  },

  getById: async (id: string) => {
    return fetchApi<{ run: Run }>(`/api/runs/${id}`);
  },

  create: async (runData: Partial<Run>) => {
    return fetchApi<{ message: string; run: Run }>('/api/runs', {
      method: 'POST',
      body: JSON.stringify(runData),
    });
  },

  update: async (id: string, runData: Partial<Run>) => {
    return fetchApi<{ message: string; run: Run }>(`/api/runs/${id}`, {
      method: 'PUT',
      body: JSON.stringify(runData),
    });
  },

  delete: async (id: string) => {
    return fetchApi<{ message: string }>(`/api/runs/${id}`, {
      method: 'DELETE',
    });
  },

  updateRsvp: async (
    runId: string,
    status: 'confirmed' | 'interested' | 'out' | 'waitlist',
    confirmLateDrop = false
  ) => {
    return fetchApi<{ message: string; run: Run; pending_drop?: boolean }>(`/api/runs/${runId}/rsvp`, {
      method: 'POST',
      body: JSON.stringify({ status, confirm_late_drop: confirmLateDrop }),
    });
  },
};

// Users endpoints
export const usersApi = {
  getProfile: async () => {
    return fetchApi<{ user: User }>('/api/users/me');
  },

  updateProfile: async (data: Partial<User>) => {
    return fetchApi<{ message: string; user: User }>('/api/users/me', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  getMyRuns: async () => {
    return fetchApi<{ upcoming: Run[]; history: Run[] }>('/api/users/me/runs');
  },

  getCommunity: async () => {
    return fetchApi<{
      users: {
        regular: User[];
        plus_one: User[];
        none: User[];
        unverified: User[];
      };
    }>('/api/users/community');
  },

  getUserProfile: async (userId: string) => {
    return fetchApi<{ user: User }>(`/api/users/${userId}/profile`);
  },

  getUserAttendance: async (userId: string) => {
    return fetchApi<{ current_year: number; days: AttendanceDay[] }>(
      `/api/users/${userId}/attendance`
    );
  },
};

// Locations endpoints
export const locationsApi = {
  getAll: async () => {
    return fetchApi<Location[]>('/api/runs/locations');
  },
};

// Private Groups endpoints
export const privateGroupsApi = {
  getMyGroups: async () => {
    return fetchApi<{ groups: PrivateGroup[] }>('/api/private-groups');
  },

  getGroup: async (id: string) => {
    return fetchApi<{ group: PrivateGroup }>(`/api/private-groups/${id}`);
  },

  getGroupRuns: async (id: string) => {
    return fetchApi<{ group: PrivateGroup; upcoming: Run[]; past: Run[] }>(
      `/api/private-groups/${id}/runs`
    );
  },

  getGroupCommunity: async (id: string) => {
    return fetchApi<{
      group: PrivateGroup;
      members: GroupCommunityMember[];
      total_completed_runs: number;
    }>(`/api/private-groups/${id}/community`);
  },

  getAllGroups: async () => {
    return fetchApi<{ groups: PrivateGroup[] }>('/api/private-groups/all');
  },

  createGroup: async (data: { name: string; description?: string }) => {
    return fetchApi<{ message: string; group: PrivateGroup }>(
      '/api/private-groups',
      { method: 'POST', body: JSON.stringify(data) }
    );
  },

  updateGroup: async (id: string, data: { name?: string; description?: string }) => {
    return fetchApi<{ message: string; group: PrivateGroup }>(
      `/api/private-groups/${id}`,
      { method: 'PUT', body: JSON.stringify(data) }
    );
  },

  deleteGroup: async (id: string) => {
    return fetchApi<{ message: string }>(`/api/private-groups/${id}`, {
      method: 'DELETE',
    });
  },

  addMember: async (groupId: string, userId: string) => {
    return fetchApi<{ message: string; group: PrivateGroup }>(
      `/api/private-groups/${groupId}/members`,
      { method: 'POST', body: JSON.stringify({ user_id: userId }) }
    );
  },

  addMembers: async (groupId: string, userIds: string[]) => {
    return fetchApi<{ message: string; group: PrivateGroup }>(
      `/api/private-groups/${groupId}/members`,
      { method: 'POST', body: JSON.stringify({ user_ids: userIds }) }
    );
  },

  removeMember: async (groupId: string, userId: string) => {
    return fetchApi<{ message: string; group: PrivateGroup }>(
      `/api/private-groups/${groupId}/members/${userId}`,
      { method: 'DELETE' }
    );
  },
};

// Admin endpoints
export const adminApi = {
  getUsers: async () => {
    return fetchApi<{ users: User[] }>('/api/admin/users');
  },

  verifyUser: async (userId: string, isVerified: boolean) => {
    return fetchApi<{ message: string; user: User }>(
      `/api/admin/users/${userId}/verify`,
      {
        method: 'PUT',
        body: JSON.stringify({ is_verified: isVerified }),
      }
    );
  },

  setUserActive: async (userId: string, isActive: boolean) => {
    return fetchApi<{ message: string; user: User }>(
      `/api/admin/users/${userId}/active`,
      {
        method: 'PUT',
        body: JSON.stringify({ is_active: isActive }),
      }
    );
  },

  getAnnouncement: async () => {
    return fetchApi<{ announcement: Announcement | null }>(
      '/api/admin/announcements'
    );
  },

  createAnnouncement: async (message: string) => {
    return fetchApi<{ message: string; announcement: Announcement }>(
      '/api/admin/announcements',
      {
        method: 'POST',
        body: JSON.stringify({ message }),
      }
    );
  },

  clearAnnouncement: async () => {
    return fetchApi<{ message: string }>('/api/admin/announcements', {
      method: 'DELETE',
    });
  },

  importRuns: async (runsData: any) => {
    return fetchApi<{
      message: string;
      imported_count: number;
      errors: string[];
    }>('/api/admin/runs/import', {
      method: 'POST',
      body: JSON.stringify(runsData),
    });
  },

  assignBadge: async (userId: string, badge: 'regular' | 'plus_one' | null, referredBy?: string) => {
    return fetchApi<{ message: string; user: User }>(
      `/api/admin/users/${userId}/badge`,
      {
        method: 'PUT',
        body: JSON.stringify({ badge, referred_by: referredBy }),
      }
    );
  },

  getAllRuns: async () => {
    return fetchApi<{ runs: Run[] }>('/api/admin/runs');
  },

  completeRun: async (
    runId: string,
    attendedUserIds: string[],
    noShowUserIds: string[],
    extraAttendees: string[] = [],
    guestAttendees: string[] = []
  ) => {
    return fetchApi<{ message: string; run: Run }>(
      `/api/admin/runs/${runId}/complete`,
      {
        method: 'POST',
        body: JSON.stringify({
          attended_user_ids: attendedUserIds,
          no_show_user_ids: noShowUserIds,
          extra_attendees: extraAttendees,
          guest_attendees: guestAttendees,
        }),
      }
    );
  },

  sendRunReminder: async (runId: string, reminderMessage: string) => {
    return fetchApi<{ message: string; recipient_count: number }>(
      `/api/admin/runs/${runId}/remind`,
      {
        method: 'POST',
        body: JSON.stringify({
          reminder_message: reminderMessage,
        }),
      }
    );
  },

  getRunRsvps: async (runId: string) => {
    return fetchApi<{
      run_id: string;
      participants: {
        confirmed: Array<{ id: string; username: string; first_name?: string; last_name?: string; badge?: string; status: string }>;
        interested: Array<{ id: string; username: string; first_name?: string; last_name?: string; badge?: string; status: string }>;
        out: Array<{ id: string; username: string; first_name?: string; last_name?: string; badge?: string; status: string }>;
        waitlist: Array<{ id: string; username: string; first_name?: string; last_name?: string; badge?: string; status: string; position: number }>;
      };
      available_users: Array<{ id: string; username: string; first_name?: string; last_name?: string; badge?: string }>;
      capacity: number | null;
    }>(`/api/admin/runs/${runId}/rsvps`);
  },

  getDropRequests: async () => {
    return fetchApi<{ drop_requests: DropRequest[] }>('/api/admin/drop-requests');
  },

  approveDropRequest: async (requestId: string) => {
    return fetchApi<{ message: string }>(`/api/admin/drop-requests/${requestId}/approve`, {
      method: 'POST',
      body: JSON.stringify({}),
    });
  },

  denyDropRequest: async (requestId: string) => {
    return fetchApi<{ message: string }>(`/api/admin/drop-requests/${requestId}/deny`, {
      method: 'POST',
      body: JSON.stringify({}),
    });
  },

  setUserRsvp: async (
    runId: string,
    userId: string,
    status: 'confirmed' | 'interested' | 'out' | 'waitlist' | null
  ) => {
    return fetchApi<{ message: string; run: Run }>(
      `/api/admin/runs/${runId}/rsvp/${userId}`,
      {
        method: 'PUT',
        body: JSON.stringify({ status }),
      }
    );
  },

  moveWaitlist: async (runId: string, userId: string, direction: 'up' | 'down') => {
    return fetchApi<{ message: string }>(`/api/admin/runs/${runId}/waitlist/${userId}/move`, {
      method: 'POST',
      body: JSON.stringify({ direction }),
    });
  },
};

