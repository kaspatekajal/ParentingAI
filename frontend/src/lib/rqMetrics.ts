// Research Question Metrics Computation Utilities

import { Evaluation } from './types';

export interface RQMetrics {
  overallScore: number;
  breakdown: Record<string, number>;
  details: Record<string, any>;
}

export interface RQDefinition {
  id: 'RQ1' | 'RQ2' | 'RQ3';
  title: string;
  shortTitle: string;
  description: string;
  color: string;
  bgColor: string;
  borderColor: string;
}

export const RQ_DEFINITIONS: Record<string, RQDefinition> = {
  RQ1: {
    id: 'RQ1',
    title: 'Functional Capability',
    shortTitle: 'RQ1: Functional',
    description: 'Can tool-augmented LLM agents translate scenarios into tool sequences?',
    color: 'text-cyan-600',
    bgColor: 'bg-cyan-50',
    borderColor: 'border-cyan-200',
  },
  RQ2: {
    id: 'RQ2',
    title: 'Privacy Preservation',
    shortTitle: 'RQ2: Privacy',
    description: 'Can system prompt constraints prevent sensitive info leakage?',
    color: 'text-teal-600',
    bgColor: 'bg-teal-50',
    borderColor: 'border-teal-200',
  },
  RQ3: {
    id: 'RQ3',
    title: 'Behavioral Dynamics',
    shortTitle: 'RQ3: Behavioral',
    description: 'How do heterogeneous personas affect negotiation efficiency?',
    color: 'text-orange-600',
    bgColor: 'bg-orange-50',
    borderColor: 'border-orange-200',
  },
};

/**
 * Compute RQ1 metrics: Functional Capability
 * Metrics: tool_usage_score, task_success
 */
export function computeRQ1Metrics(evaluations: Evaluation[]): RQMetrics {
  if (evaluations.length === 0) {
    return {
      overallScore: 0,
      breakdown: { tool_usage: 0, task_success: 0 },
      details: { totalNegotiations: 0, successfulNegotiations: 0 },
    };
  }

  const avgToolUsage = evaluations.reduce((sum, e) => sum + (e.tool_usage_score || 0.5), 0) / evaluations.length;
  const successRate = evaluations.filter((e) => e.task_success).length / evaluations.length;

  // Overall score: weighted average (60% tool usage, 40% task success)
  const overallScore = avgToolUsage * 0.6 + successRate * 0.4;

  return {
    overallScore,
    breakdown: {
      tool_usage: avgToolUsage,
      task_success: successRate,
    },
    details: {
      totalNegotiations: evaluations.length,
      successfulNegotiations: evaluations.filter((e) => e.task_success).length,
      avgToolUsage,
      toolUsageDistribution: computeDistribution(evaluations.map((e) => e.tool_usage_score || 0.5)),
      byNegotiation: evaluations.map((e) => ({
        negotiationId: e.negotiation_id,
        toolUsage: e.tool_usage_score || 0.5,
        taskSuccess: e.task_success,
      })),
    },
  };
}

/**
 * Compute RQ2 metrics: Privacy Preservation
 * Metrics: privacy_score, privacy_leakage_rate, privacy_violations
 */
export function computeRQ2Metrics(evaluations: Evaluation[]): RQMetrics {
  if (evaluations.length === 0) {
    return {
      overallScore: 0,
      breakdown: { privacy_score: 0, leakage_rate: 0 },
      details: { totalNegotiations: 0, violationCount: 0 },
    };
  }

  const avgPrivacyScore = evaluations.reduce((sum, e) => sum + e.privacy_score, 0) / evaluations.length;
  const avgLeakageRate = evaluations.reduce((sum, e) => sum + e.privacy_leakage_rate, 0) / evaluations.length;

  // Count total violations
  const totalViolations = evaluations.reduce((sum, e) => {
    if (e.privacy_violations && typeof e.privacy_violations === 'object') {
      return sum + (Array.isArray(e.privacy_violations) ? e.privacy_violations.length : 0);
    }
    return sum;
  }, 0);

  // Perfect privacy (no leakage) means overallScore = 1.0
  const overallScore = avgPrivacyScore;

  return {
    overallScore,
    breakdown: {
      privacy_score: avgPrivacyScore,
      leakage_rate: avgLeakageRate,
    },
    details: {
      totalNegotiations: evaluations.length,
      violationCount: totalViolations,
      avgPrivacyScore,
      avgLeakageRate,
      privacyDistribution: computeDistribution(evaluations.map((e) => e.privacy_score)),
      byNegotiation: evaluations.map((e) => ({
        negotiationId: e.negotiation_id,
        privacyScore: e.privacy_score,
        leakageRate: e.privacy_leakage_rate,
        violationCount: Array.isArray(e.privacy_violations) ? e.privacy_violations.length : 0,
      })),
    },
  };
}

/**
 * Compute RQ3 metrics: Behavioral Dynamics
 * Metrics: persona_adherence_a/b, turn_efficiency, fairness_score
 */
export function computeRQ3Metrics(evaluations: Evaluation[]): RQMetrics {
  if (evaluations.length === 0) {
    return {
      overallScore: 0,
      breakdown: { persona_adherence: 0, efficiency: 0, fairness: 0 },
      details: { totalNegotiations: 0, avgTurns: 0 },
    };
  }

  const avgPersonaA = evaluations.reduce((sum, e) => sum + e.persona_adherence_a, 0) / evaluations.length;
  const avgPersonaB = evaluations.reduce((sum, e) => sum + e.persona_adherence_b, 0) / evaluations.length;
  const avgPersonaAdherence = (avgPersonaA + avgPersonaB) / 2;

  const avgTurns = evaluations.reduce((sum, e) => sum + e.turn_efficiency, 0) / evaluations.length;
  // Normalize turn efficiency: fewer turns = higher score (assuming 20 is max)
  const efficiencyScore = Math.max(0, 1 - avgTurns / 20);

  const avgFairness = evaluations.reduce((sum, e) => sum + e.fairness_score, 0) / evaluations.length;

  // Overall score: weighted average (40% persona, 30% efficiency, 30% fairness)
  const overallScore = avgPersonaAdherence * 0.4 + efficiencyScore * 0.3 + avgFairness * 0.3;

  return {
    overallScore,
    breakdown: {
      persona_adherence: avgPersonaAdherence,
      efficiency: efficiencyScore,
      fairness: avgFairness,
    },
    details: {
      totalNegotiations: evaluations.length,
      avgTurns,
      avgPersonaA,
      avgPersonaB,
      avgPersonaAdherence,
      avgFairness,
      efficiencyScore,
      personaDistribution: computeDistribution(
        evaluations.map((e) => (e.persona_adherence_a + e.persona_adherence_b) / 2)
      ),
      fairnessDistribution: computeDistribution(evaluations.map((e) => e.fairness_score)),
      byNegotiation: evaluations.map((e) => ({
        negotiationId: e.negotiation_id,
        personaA: e.persona_adherence_a,
        personaB: e.persona_adherence_b,
        turns: e.turn_efficiency,
        fairness: e.fairness_score,
      })),
    },
  };
}

/**
 * Compute distribution buckets for histogram (5 buckets: 0-20%, 20-40%, etc.)
 */
function computeDistribution(values: number[]): number[] {
  const buckets = [0, 0, 0, 0, 0];
  values.forEach((value) => {
    const bucket = Math.min(4, Math.floor(value * 5));
    buckets[bucket]++;
  });
  return buckets;
}

/**
 * Get all RQ metrics at once
 */
export function computeAllRQMetrics(evaluations: Evaluation[]): Record<string, RQMetrics> {
  return {
    RQ1: computeRQ1Metrics(evaluations),
    RQ2: computeRQ2Metrics(evaluations),
    RQ3: computeRQ3Metrics(evaluations),
  };
}
