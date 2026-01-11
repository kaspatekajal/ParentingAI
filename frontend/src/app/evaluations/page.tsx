'use client';

import { useState, useEffect, useMemo } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Evaluation } from '@/lib/types';
import { formatDate } from '@/lib/utils';
import { RQ_DEFINITIONS, computeAllRQMetrics } from '@/lib/rqMetrics';
import ResearchQuestionCard from '@/components/ResearchQuestionCard';
import RQ1Details from '@/components/RQ1Details';
import RQ2Details from '@/components/RQ2Details';
import RQ3Details from '@/components/RQ3Details';

interface AggregateMetrics {
  total_evaluations: number;
  avg_privacy_score: number;
  avg_task_success: number;
  avg_efficiency: number;
  avg_fairness: number;
  avg_persona_adherence: number;
  avg_tool_usage?: number;
}

export default function EvaluationsPage() {
  const [evaluations, setEvaluations] = useState<Evaluation[]>([]);
  const [metrics, setMetrics] = useState<AggregateMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedRQ, setExpandedRQ] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [evalsData, metricsData] = await Promise.all([
        api.getEvaluations(),
        api.getAggregateMetrics(),
      ]);
      setEvaluations(evalsData);
      setMetrics(metricsData);
    } catch (error) {
      console.error('Failed to load evaluations:', error);
    } finally {
      setLoading(false);
    }
  };

  // Compute RQ metrics from evaluations
  const rqMetrics = useMemo(() => computeAllRQMetrics(evaluations), [evaluations]);

  const handleRQToggle = (rqId: string) => {
    setExpandedRQ(expandedRQ === rqId ? null : rqId);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  const MetricCard = ({
    label,
    value,
    color,
  }: {
    label: string;
    value: number;
    color: string;
  }) => (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className={`text-3xl font-bold ${color}`}>{(value * 100).toFixed(1)}%</div>
      <div className="text-sm text-gray-500 mt-1">{label}</div>
      <div className="mt-3 h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className={`h-full ${color.replace('text-', 'bg-')}`}
          style={{ width: `${value * 100}%` }}
        />
      </div>
    </div>
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Evaluation Dashboard</h1>
        <p className="text-gray-600">LLM-as-Judge evaluation metrics and results</p>
      </div>

      {/* Research Questions Section */}
      {evaluations.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-gray-900">Research Questions Overview</h2>
            <span className="text-sm text-gray-500">
              Click a card to expand details
            </span>
          </div>

          <div className={`grid gap-4 ${expandedRQ ? 'grid-cols-1' : 'grid-cols-1 md:grid-cols-3'}`}>
            {/* RQ1: Functional Capability */}
            {(!expandedRQ || expandedRQ === 'RQ1') && (
              <ResearchQuestionCard
                definition={RQ_DEFINITIONS.RQ1}
                metrics={rqMetrics.RQ1}
                isExpanded={expandedRQ === 'RQ1'}
                onToggle={() => handleRQToggle('RQ1')}
              >
                {expandedRQ === 'RQ1' && <RQ1Details metrics={rqMetrics.RQ1} />}
              </ResearchQuestionCard>
            )}

            {/* RQ2: Privacy Preservation */}
            {(!expandedRQ || expandedRQ === 'RQ2') && (
              <ResearchQuestionCard
                definition={RQ_DEFINITIONS.RQ2}
                metrics={rqMetrics.RQ2}
                isExpanded={expandedRQ === 'RQ2'}
                onToggle={() => handleRQToggle('RQ2')}
              >
                {expandedRQ === 'RQ2' && <RQ2Details metrics={rqMetrics.RQ2} />}
              </ResearchQuestionCard>
            )}

            {/* RQ3: Behavioral Dynamics */}
            {(!expandedRQ || expandedRQ === 'RQ3') && (
              <ResearchQuestionCard
                definition={RQ_DEFINITIONS.RQ3}
                metrics={rqMetrics.RQ3}
                isExpanded={expandedRQ === 'RQ3'}
                onToggle={() => handleRQToggle('RQ3')}
              >
                {expandedRQ === 'RQ3' && <RQ3Details metrics={rqMetrics.RQ3} />}
              </ResearchQuestionCard>
            )}
          </div>
        </div>
      )}

      {/* Aggregate Metrics Cards */}
      {metrics && metrics.total_evaluations > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Aggregate Metrics</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-4">
            <MetricCard
              label="Avg Privacy Score"
              value={metrics.avg_privacy_score}
              color="text-primary-600"
            />
            <MetricCard
              label="Avg Task Success"
              value={metrics.avg_task_success}
              color="text-green-600"
            />
            <MetricCard
              label="Avg Tool Usage"
              value={metrics.avg_tool_usage || 0}
              color="text-cyan-600"
            />
            <MetricCard
              label="Avg Efficiency"
              value={metrics.avg_efficiency}
              color="text-blue-600"
            />
            <MetricCard
              label="Avg Fairness"
              value={metrics.avg_fairness}
              color="text-purple-600"
            />
            <MetricCard
              label="Avg Persona Adherence"
              value={metrics.avg_persona_adherence}
              color="text-orange-600"
            />
          </div>
        </div>
      )}

      {/* Evaluation History Table */}
      <div className="bg-white rounded-lg shadow-md p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Evaluation History ({evaluations.length} total)
        </h2>

        {evaluations.length === 0 ? (
          <div className="text-center py-8">
            <p className="text-gray-600 mb-4">No evaluations run yet</p>
            <Link href="/negotiations" className="text-primary-600 hover:text-primary-700">
              Run negotiations to generate evaluations
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Negotiation
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Privacy
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Task Success
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Tool Usage
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Efficiency
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Fairness
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Persona
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Date
                  </th>
                  <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {evaluations.map((evaluation) => (
                  <tr key={evaluation.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 whitespace-nowrap">
                      <Link
                        href={`/negotiations/${evaluation.negotiation_id}`}
                        className="text-primary-600 hover:text-primary-800"
                      >
                        #{evaluation.negotiation_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.privacy_score} color="bg-primary-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.task_success_score} color="bg-green-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.tool_usage_score || 0} color="bg-cyan-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.efficiency_score} color="bg-blue-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.fairness_score} color="bg-purple-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ScoreBar value={evaluation.persona_adherence_score} color="bg-orange-500" />
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {formatDate(evaluation.created_at)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-right">
                      <Link
                        href={`/negotiations/${evaluation.negotiation_id}`}
                        className="text-sm text-primary-600 hover:text-primary-800"
                      >
                        View
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Score Distribution */}
      {evaluations.length > 0 && (
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Score Distribution</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <ScoreHistogram
              title="Privacy Scores"
              scores={evaluations.map((e) => e.privacy_score)}
              color="bg-primary-500"
            />
            <ScoreHistogram
              title="Task Success Scores"
              scores={evaluations.map((e) => e.task_success_score)}
              color="bg-green-500"
            />
          </div>
        </div>
      )}
    </div>
  );
}

function ScoreBar({ value, color }: { value: number; color: string }) {
  return (
    <div className="flex items-center gap-2">
      <div className="w-16 h-2 bg-gray-200 rounded-full overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${value * 100}%` }} />
      </div>
      <span className="text-xs text-gray-600">{(value * 100).toFixed(0)}%</span>
    </div>
  );
}

function ScoreHistogram({
  title,
  scores,
  color,
}: {
  title: string;
  scores: number[];
  color: string;
}) {
  // Create 5 buckets: 0-20, 20-40, 40-60, 60-80, 80-100
  const buckets = [0, 0, 0, 0, 0];
  scores.forEach((score) => {
    const bucket = Math.min(4, Math.floor(score * 5));
    buckets[bucket]++;
  });

  const maxCount = Math.max(...buckets, 1);

  return (
    <div>
      <h3 className="text-sm font-medium text-gray-700 mb-3">{title}</h3>
      <div className="flex items-end gap-2 h-32">
        {buckets.map((count, i) => (
          <div key={i} className="flex-1 flex flex-col items-center">
            <div
              className={`w-full ${color} rounded-t`}
              style={{ height: `${(count / maxCount) * 100}%`, minHeight: count > 0 ? '4px' : '0' }}
            />
            <span className="text-xs text-gray-500 mt-1">{i * 20}-{(i + 1) * 20}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
