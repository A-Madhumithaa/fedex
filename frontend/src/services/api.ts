const TOKEN_KEY = 'nexora_access_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  // Health
  health: () => request<any>('/api/health'),

  // Auth
  login: (email: string, password: string) =>
    request<any>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  demoLogin: () => request<any>('/api/auth/demo-login', { method: 'POST' }),
  register: (name: string, email: string, password: string) =>
    request<any>('/api/auth/register', { method: 'POST', body: JSON.stringify({ name, email, password }) }),
  me: () => request<any>('/api/auth/me'),
  updatePreferences: (prefs: any) =>
    request<any>('/api/auth/preferences', { method: 'PUT', body: JSON.stringify(prefs) }),

  // Dashboard
  dashboard: (applicationId?: string, rangePoints = 36) =>
    request<any>(`/api/dashboard?${new URLSearchParams({ ...(applicationId ? { application_id: applicationId } : {}), range_points: String(rangePoints) })}`),

  // Applications
  listApps: () => request<{ applications: any[] }>('/api/applications'),
  getApp: (id: string) => request<{ application: any }>(`/api/applications/${id}`),
  verifyConnection: (payload: any) =>
    request<any>('/api/applications/verify-connection', { method: 'POST', body: JSON.stringify(payload) }),
  connectApp: (payload: any) =>
    request<any>('/api/applications/connect', { method: 'POST', body: JSON.stringify(payload) }),
  uploadZip: (formData: FormData) =>
    request<any>('/api/applications/upload-zip', { method: 'POST', body: formData }),
  scanApp: (id: string) =>
    request<any>(`/api/applications/${id}/scan`, { method: 'POST' }),
  appScans: (id: string) =>
    request<{ application_id: string; scans: any[] }>(`/api/applications/${id}/scans`),
  scannersStatus: () =>
    request<{ scanners: Record<string, boolean>; read_only: boolean }>('/api/applications/scanners/status'),
  disconnectApp: (id: string) =>
    request<any>(`/api/applications/${id}/disconnect`, { method: 'POST' }),
  reconnectApp: (id: string) =>
    request<any>(`/api/applications/${id}/reconnect`, { method: 'POST' }),
  testReadOnlyBlock: (id: string, action = 'modify_source_code') =>
    request<any>(`/api/applications/${id}/attempt-write?action=${encodeURIComponent(action)}`, { method: 'POST' }),

  // Incidents
  listIncidents: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    return request<{ incidents: any[]; total: number }>(`/api/incidents?${qs.toString()}`);
  },
  getIncident: (id: string) => request<any>(`/api/incidents/${id}`),
  createIncident: (payload: any) =>
    request<any>('/api/incidents', { method: 'POST', body: JSON.stringify(payload) }),
  updateIncidentStatus: (id: string, status: string, note = '') =>
    request<any>(`/api/incidents/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status, note }) }),
  investigateIncident: (id: string, focusNote = '') =>
    request<any>(`/api/incidents/${id}/investigate`, { method: 'POST', body: JSON.stringify({ focus_note: focusNote }) }),
  verifyIncident: (id: string) =>
    request<any>(`/api/incidents/${id}/verify`, { method: 'POST' }),
  decideApproval: (id: string, payload: { decision: 'approved' | 'rejected' | 'sent_back'; reviewer?: string; note?: string }) =>
    request<any>(`/api/incidents/${id}/approval`, { method: 'POST', body: JSON.stringify(payload) }),

  // Agents
  agentCatalog: () => request<{ agents: any[] }>('/api/agents/catalog'),
  orchestration: (incidentId?: string) =>
    request<any>(`/api/agents/orchestration${incidentId ? `?incident_id=${encodeURIComponent(incidentId)}` : ''}`),

  // Root Cause
  rootCause: (incidentId?: string) =>
    request<any>(`/api/root-cause${incidentId ? `?incident_id=${encodeURIComponent(incidentId)}` : ''}`),

  // Evidence
  evidence: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    return request<any>(`/api/evidence?${qs.toString()}`);
  },

  // Predictions
  predictions: (applicationId?: string) =>
    request<any>(`/api/predictions${applicationId ? `?application_id=${encodeURIComponent(applicationId)}` : ''}`),

  // History & Reports
  history: (applicationId?: string) =>
    request<any>(`/api/history${applicationId ? `?application_id=${encodeURIComponent(applicationId)}` : ''}`),
  replay: (sessionId: string) => request<any>(`/api/history/${sessionId}/replay`),
  listReports: (applicationId?: string) =>
    request<any>(`/api/reports${applicationId ? `?application_id=${encodeURIComponent(applicationId)}` : ''}`),
  generateReport: (incidentId: string) =>
    request<any>('/api/reports/generate', { method: 'POST', body: JSON.stringify({ incident_id: incidentId }) }),

  // Chat
  chatHistory: (applicationId?: string) =>
    request<any>(`/api/chat/history${applicationId ? `?application_id=${encodeURIComponent(applicationId)}` : ''}`),
  askNexora: (message: string, applicationId?: string, incidentId?: string) =>
    request<any>('/api/chat', { method: 'POST', body: JSON.stringify({ message, application_id: applicationId, incident_id: incidentId }) }),
  clearChat: () => request<any>('/api/chat/history', { method: 'DELETE' }),

  // Security
  securityOverview: () => request<any>('/api/security/overview'),
  addSecret: (payload: { name: string; provider: string; value: string }) =>
    request<any>('/api/security/secrets', { method: 'POST', body: JSON.stringify(payload) }),
  deleteSecret: (id: string) =>
    request<any>(`/api/security/secrets/${id}`, { method: 'DELETE' }),
};
