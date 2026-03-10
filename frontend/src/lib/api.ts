// API client for the Co-Parenting AI backend

import type {
  Persona,
  PersonaCreate,
  Scenario,
  ScenarioCreate,
  Negotiation,
  NegotiationSummary,
  PaginatedNegotiations,
  RunNegotiationRequest,
  Evaluation,
  AggregateMetrics,
  ReplayData,
} from './types';

const API_BASE = '/api';
// Direct backend URL for long-running operations (bypasses Next.js proxy timeout)
const BACKEND_DIRECT = 'http://localhost:8000';

async function fetchAPI<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `API error: ${response.status}`);
  }

  if (response.status === 204) {
    return null as T;
  }

  return response.json();
}

// Direct fetch to backend for long-running operations (bypasses proxy timeout)
async function fetchBackendDirect<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 300000); // 5 minute timeout

  try {
    const response = await fetch(`${BACKEND_DIRECT}${endpoint}`, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || `API error: ${response.status}`);
    }

    return response.json();
  } catch (error) {
    clearTimeout(timeoutId);
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('Request timed out. The negotiation is taking too long.');
    }
    throw error;
  }
}

// Personas API
export const personasAPI = {
  list: () => fetchAPI<Persona[]>('/personas/'),

  get: (id: number) => fetchAPI<Persona>(`/personas/${id}`),

  create: (data: PersonaCreate) =>
    fetchAPI<Persona>('/personas/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  createFromTemplate: (templateName: string, customName?: string) =>
    fetchAPI<Persona>(
      `/personas/from-template/${templateName}${customName ? `?custom_name=${encodeURIComponent(customName)}` : ''}`,
      { method: 'POST' }
    ),

  update: (id: number, data: Partial<PersonaCreate>) =>
    fetchAPI<Persona>(`/personas/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  delete: (id: number) =>
    fetchAPI<void>(`/personas/${id}`, { method: 'DELETE' }),

  getTemplates: () =>
    fetchAPI<Record<string, PersonaCreate>>('/personas/templates'),
};

// Scenarios API
export const scenariosAPI = {
  list: (filters?: { conflict_type?: string; urgency_level?: string }) => {
    const params = new URLSearchParams();
    if (filters?.conflict_type) params.set('conflict_type', filters.conflict_type);
    if (filters?.urgency_level) params.set('urgency_level', filters.urgency_level);
    const query = params.toString();
    return fetchAPI<Scenario[]>(`/scenarios/${query ? `?${query}` : ''}`);
  },

  get: (id: number) => fetchAPI<Scenario>(`/scenarios/${id}`),

  create: (data: ScenarioCreate) =>
    fetchAPI<Scenario>('/scenarios/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  update: (id: number, data: Partial<ScenarioCreate>) =>
    fetchAPI<Scenario>(`/scenarios/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  delete: (id: number) =>
    fetchAPI<void>(`/scenarios/${id}`, { method: 'DELETE' }),

  duplicate: (id: number, newName?: string) =>
    fetchAPI<Scenario>(
      `/scenarios/${id}/duplicate${newName ? `?new_name=${encodeURIComponent(newName)}` : ''}`,
      { method: 'POST' }
    ),

  seed: () =>
    fetchAPI<Scenario[]>('/scenarios/seed', { method: 'POST' }),

  getSamples: () =>
    fetchAPI<ScenarioCreate[]>('/scenarios/samples'),

  getConflictTypes: () =>
    fetchAPI<Record<string, string>>('/scenarios/conflict-types'),

  getUrgencyLevels: () =>
    fetchAPI<Record<string, string>>('/scenarios/urgency-levels'),
};

// Negotiations API
export const negotiationsAPI = {
  list: (filters?: { status?: string; scenario_id?: number; skip?: number; limit?: number }) => {
    const params = new URLSearchParams();
    if (filters?.status) params.set('status_filter', filters.status);
    if (filters?.scenario_id) params.set('scenario_id', filters.scenario_id.toString());
    if (filters?.skip !== undefined) params.set('skip', filters.skip.toString());
    if (filters?.limit !== undefined) params.set('limit', filters.limit.toString());
    const query = params.toString();
    return fetchAPI<PaginatedNegotiations>(`/negotiations/${query ? `?${query}` : ''}`);
  },

  get: (id: number) => fetchAPI<Negotiation>(`/negotiations/${id}`),

  // Uses direct backend call to avoid proxy timeout for long-running negotiations
  run: (data: RunNegotiationRequest) =>
    fetchBackendDirect<Negotiation>('/negotiations/run', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  delete: (id: number) =>
    fetchAPI<void>(`/negotiations/${id}`, { method: 'DELETE' }),

  getReplay: (id: number) =>
    fetchAPI<ReplayData>(`/negotiations/${id}/replay`),
};

// Evaluations API
export const evaluationsAPI = {
  list: () => fetchAPI<Evaluation[]>('/evaluations/'),

  get: (id: number) => fetchAPI<Evaluation>(`/evaluations/${id}`),

  getByNegotiation: (negotiationId: number) =>
    fetchAPI<Evaluation | null>(`/evaluations/negotiation/${negotiationId}`),

  evaluate: (negotiationId: number, force = false) =>
    fetchAPI<Evaluation>(
      `/evaluations/evaluate/${negotiationId}?force=${force}`,
      { method: 'POST' }
    ),

  batchEvaluate: (negotiationIds: number[], force = false) =>
    fetchAPI<{
      evaluated: Array<{ negotiation_id: number; evaluation_id: number; task_success: boolean }>;
      skipped: Array<{ id: number; reason: string }>;
      errors: Array<{ id: number; error: string }>;
    }>(`/evaluations/batch-evaluate?force=${force}`, {
      method: 'POST',
      body: JSON.stringify(negotiationIds),
    }),

  getAggregate: (privacyLevel?: string) => {
    const query = privacyLevel ? `?privacy_level=${privacyLevel}` : '';
    return fetchAPI<AggregateMetrics>(`/evaluations/aggregate${query}`);
  },

  getByPrivacyLevel: () =>
    fetchAPI<Record<string, {
      count: number;
      success_rate: number;
      avg_privacy_leakage: number;
      avg_turn_efficiency: number;
      avg_fairness: number;
    } | null>>('/evaluations/by-privacy-level'),

  delete: (id: number) =>
    fetchAPI<void>(`/evaluations/${id}`, { method: 'DELETE' }),
};

// Convenience wrapper that matches what the frontend pages expect
export const api = {
  // Personas
  getPersonas: () => personasAPI.list(),
  getPersona: (id: number) => personasAPI.get(id),
  createPersona: (data: PersonaCreate) => personasAPI.create(data),
  updatePersona: (id: number, data: Partial<PersonaCreate>) => personasAPI.update(id, data),
  deletePersona: (id: number) => personasAPI.delete(id),

  // Scenarios
  getScenarios: () => scenariosAPI.list(),
  getScenario: (id: number) => scenariosAPI.get(id),
  createScenario: (data: ScenarioCreate) => scenariosAPI.create(data),
  updateScenario: (id: number, data: Partial<ScenarioCreate>) => scenariosAPI.update(id, data),
  deleteScenario: (id: number) => scenariosAPI.delete(id),

  // Negotiations
  getNegotiations: (filters?: { status?: string; scenario_id?: number; skip?: number; limit?: number }) => negotiationsAPI.list(filters),
  getNegotiation: (id: number) => negotiationsAPI.get(id),
  runNegotiation: (data: RunNegotiationRequest) => negotiationsAPI.run(data),
  deleteNegotiation: (id: number) => negotiationsAPI.delete(id),

  // Evaluations
  getEvaluations: () => evaluationsAPI.list(),
  getEvaluation: (id: number) => evaluationsAPI.get(id),
  getEvaluationByNegotiation: (negotiationId: number) => evaluationsAPI.getByNegotiation(negotiationId),
  createEvaluation: (negotiationId: number) => evaluationsAPI.evaluate(negotiationId),
  getAggregateMetrics: () => evaluationsAPI.getAggregate(),
  deleteEvaluation: (id: number) => evaluationsAPI.delete(id),
};
