import { env } from './env';
import { supabase } from './supabase';
import type {
  Analysis, AnalysisPage, ChatMessage, Conversation, DashboardData, ModelCard, ModuleInfo, ModuleKey, Notification, Profile, ReviewStatus,
} from './types';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function authHeader(): Promise<Record<string, string>> {
  const { data } = (await supabase?.auth.getSession()) ?? { data: { session: null } };
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function raw(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  Object.entries(await authHeader()).forEach(([k, v]) => headers.set(k, v));
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  let response: Response;
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, 'Cannot reach the MedVision server. Check your connection and that the API is running.');
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status}).`;
    try {
      const body = await response.json();
      if (typeof body?.detail === 'string') detail = body.detail;
    } catch { /* non-JSON error body */ }
    if (response.status === 401) window.dispatchEvent(new CustomEvent('medvision:unauthorized'));
    throw new ApiError(response.status, detail);
  }
  return response;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await raw(path, init);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

async function download(path: string, fallbackName: string): Promise<void> {
  const response = await raw(path);
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const name = /filename="?([^"]+)"?/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export interface StreamHandlers {
  onDelta: (text: string) => void;
  onDone: (info: { messageId: string; title: string | null }) => void;
  onError: (message: string) => void;
}

export const api = {
  health: () => json<{ status: string }>('/api/health'),
  me: () => json<Profile>('/api/me'),
  updateMe: (body: Partial<Pick<Profile, 'fullName' | 'role' | 'institution' | 'preferences'>>) =>
    json<Profile>('/api/me', { method: 'PATCH', body: JSON.stringify(body) }),

  modules: () => json<ModuleInfo[]>('/api/modules'),
  modelCard: (key: ModuleKey) => json<ModelCard>(`/api/modules/${key}/model-card`),

  dashboard: () => json<DashboardData>('/api/dashboard'),

  createAnalysis: (module: ModuleKey, file: File, notes?: string) => {
    const form = new FormData();
    form.append('module', module);
    form.append('file', file, file.name);
    if (notes?.trim()) form.append('notes', notes.trim());
    return json<Analysis>('/api/analyses', { method: 'POST', body: form });
  },
  analyses: (params: { q?: string; module?: string; label?: string; reviewStatus?: string; limit?: number; offset?: number }) => {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && v !== '' && search.set(k, String(v)));
    return json<AnalysisPage>(`/api/analyses?${search}`);
  },
  analysis: (id: string) => json<Analysis>(`/api/analyses/${encodeURIComponent(id)}`),
  updateAnalysis: (id: string, body: { reviewStatus?: ReviewStatus; reviewerComment?: string | null; notes?: string | null }) =>
    json<Analysis>(`/api/analyses/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteAnalysis: (id: string) => json<void>(`/api/analyses/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  downloadReport: (id: string, reference: string) => download(`/api/analyses/${encodeURIComponent(id)}/report.pdf`, `${reference}.pdf`),
  exportCsv: () => download('/api/analyses/export.csv', 'medvision-analyses.csv'),

  notifications: () => json<{ items: Notification[]; unread: number }>('/api/notifications'),
  markRead: (ids?: string[]) => json<void>('/api/notifications/read', { method: 'POST', body: JSON.stringify({ ids: ids ?? null }) }),

  assistantStatus: () => json<{ enabled: boolean; model: string | null }>('/api/assistant/status'),
  conversations: () => json<Conversation[]>('/api/assistant/conversations'),
  createConversation: (analysisId?: string | null) =>
    json<Conversation>('/api/assistant/conversations', { method: 'POST', body: JSON.stringify({ analysisId: analysisId ?? null }) }),
  deleteConversation: (id: string) => json<void>(`/api/assistant/conversations/${id}`, { method: 'DELETE' }),
  messages: (id: string) => json<ChatMessage[]>(`/api/assistant/conversations/${id}/messages`),

  async streamMessage(conversationId: string, content: string, handlers: StreamHandlers, signal?: AbortSignal): Promise<void> {
    const response = await raw(`/api/assistant/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ content }),
      signal,
    });
    const reader = response.body?.getReader();
    if (!reader) throw new ApiError(0, 'Streaming is not supported in this browser.');
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let index: number;
      while ((index = buffer.indexOf('\n\n')) !== -1) {
        const block = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        const line = block.split('\n').find((l) => l.startsWith('data: '));
        if (!line) continue;
        const event = JSON.parse(line.slice(6));
        if (event.type === 'delta') handlers.onDelta(event.text);
        else if (event.type === 'done') handlers.onDone({ messageId: event.messageId, title: event.title ?? null });
        else if (event.type === 'error') handlers.onError(event.message);
      }
    }
  },
};
