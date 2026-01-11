'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { evaluationsAPI, negotiationsAPI, scenariosAPI, personasAPI } from '@/lib/api';
import { formatPercentage } from '@/lib/utils';
import type { AggregateMetrics, NegotiationSummary, Scenario, Persona } from '@/lib/types';

function StatCard({ title, value, subtitle, color = 'primary' }: {
  title: string;
  value: string | number;
  subtitle?: string;
  color?: 'primary' | 'green' | 'red' | 'yellow';
}) {
  const colorClasses = {
    primary: 'bg-primary-50 border-primary-200',
    green: 'bg-green-50 border-green-200',
    red: 'bg-red-50 border-red-200',
    yellow: 'bg-yellow-50 border-yellow-200',
  };

  return (
    <div className={`rounded-lg border p-6 ${colorClasses[color]}`}>
      <h3 className="text-sm font-medium text-gray-500">{title}</h3>
      <p className="mt-2 text-3xl font-bold text-gray-900">{value}</p>
      {subtitle && <p className="mt-1 text-sm text-gray-500">{subtitle}</p>}
    </div>
  );
}

function QuickAction({ href, title, description, icon }: {
  href: string;
  title: string;
  description: string;
  icon: string;
}) {
  return (
    <Link
      href={href}
      className="block p-6 bg-white rounded-lg border border-gray-200 hover:border-primary-300 hover:shadow-md transition-all"
    >
      <div className="text-3xl mb-3">{icon}</div>
      <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
      <p className="mt-1 text-sm text-gray-500">{description}</p>
    </Link>
  );
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState<AggregateMetrics | null>(null);
  const [recentNegotiations, setRecentNegotiations] = useState<NegotiationSummary[]>([]);
  const [counts, setCounts] = useState({ scenarios: 0, personas: 0, negotiations: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadDashboard() {
      try {
        const [metricsData, negotiations, scenarios, personas] = await Promise.all([
          evaluationsAPI.getAggregate().catch(() => null),
          negotiationsAPI.list().catch(() => []),
          scenariosAPI.list().catch(() => []),
          personasAPI.list().catch(() => []),
        ]);

        setMetrics(metricsData);
        setRecentNegotiations(negotiations.slice(0, 5));
        setCounts({
          scenarios: scenarios.length,
          personas: personas.length,
          negotiations: negotiations.length,
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load dashboard');
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="text-gray-500">Loading dashboard...</div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
        <p className="mt-2 text-gray-600">
          Co-Parenting AI Agent Negotiation Framework
        </p>
      </div>

      {error && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 text-yellow-800">
          Note: {error}. Some data may be unavailable.
        </div>
      )}

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Negotiations"
          value={metrics?.total_negotiations || counts.negotiations}
          subtitle={`${counts.scenarios} scenarios, ${counts.personas} personas`}
        />
        <StatCard
          title="Success Rate"
          value={metrics ? formatPercentage(metrics.success_rate) : 'N/A'}
          subtitle="Agreements reached"
          color="green"
        />
        <StatCard
          title="Avg Privacy Leakage"
          value={metrics ? formatPercentage(metrics.avg_privacy_leakage) : 'N/A'}
          subtitle="Target: < 5%"
          color={metrics && metrics.avg_privacy_leakage < 0.05 ? 'green' : 'red'}
        />
        <StatCard
          title="Avg Fairness"
          value={metrics ? formatPercentage(metrics.avg_fairness) : 'N/A'}
          subtitle="Balance score"
          color="yellow"
        />
      </div>

      {/* Quick Actions */}
      <div>
        <h2 className="text-xl font-semibold text-gray-900 mb-4">Quick Actions</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <QuickAction
            href="/negotiations/new"
            title="Run Negotiation"
            description="Start a new negotiation between parent agents"
            icon="🤝"
          />
          <QuickAction
            href="/scenarios/new"
            title="Create Scenario"
            description="Design a new scheduling conflict scenario"
            icon="📋"
          />
          <QuickAction
            href="/personas"
            title="Configure Personas"
            description="Set up Big Five personality profiles"
            icon="👤"
          />
          <QuickAction
            href="/evaluations"
            title="View Evaluations"
            description="Analyze negotiation performance metrics"
            icon="📊"
          />
        </div>
      </div>

      {/* Recent Negotiations */}
      <div>
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-semibold text-gray-900">Recent Negotiations</h2>
          <Link href="/negotiations" className="text-primary-600 hover:text-primary-800 text-sm">
            View all →
          </Link>
        </div>

        {recentNegotiations.length === 0 ? (
          <div className="bg-gray-50 rounded-lg p-8 text-center">
            <p className="text-gray-500">No negotiations yet.</p>
            <Link
              href="/negotiations/new"
              className="mt-4 inline-block px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700"
            >
              Run your first negotiation
            </Link>
          </div>
        ) : (
          <div className="bg-white rounded-lg border overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">ID</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Privacy</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Turns</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {recentNegotiations.map((neg) => (
                  <tr key={neg.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4">
                      <Link href={`/negotiations/${neg.id}`} className="text-primary-600 hover:underline">
                        #{neg.id}
                      </Link>
                    </td>
                    <td className="px-6 py-4">
                      <span className={`px-2 py-1 text-xs rounded-full ${
                        neg.status === 'agreed' ? 'bg-green-100 text-green-800' :
                        neg.status === 'failed' ? 'bg-red-100 text-red-800' :
                        'bg-yellow-100 text-yellow-800'
                      }`}>
                        {neg.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-500">{neg.privacy_level}</td>
                    <td className="px-6 py-4 text-sm text-gray-500">{neg.turn_count}</td>
                    <td className="px-6 py-4 text-sm text-gray-500">
                      {new Date(neg.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Metrics by Privacy Level */}
      {metrics && (
        <div>
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Performance Summary</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-white rounded-lg border p-6">
              <h3 className="font-medium text-gray-700">Resolution Quality</h3>
              <p className="text-2xl font-bold text-gray-900 mt-2">
                {formatPercentage(metrics.avg_resolution_quality)}
              </p>
              <div className="mt-2 h-2 bg-gray-200 rounded-full">
                <div
                  className="h-2 bg-primary-500 rounded-full"
                  style={{ width: `${metrics.avg_resolution_quality * 100}%` }}
                />
              </div>
            </div>
            <div className="bg-white rounded-lg border p-6">
              <h3 className="font-medium text-gray-700">Persona Adherence</h3>
              <p className="text-2xl font-bold text-gray-900 mt-2">
                {formatPercentage(metrics.avg_persona_adherence)}
              </p>
              <div className="mt-2 h-2 bg-gray-200 rounded-full">
                <div
                  className="h-2 bg-purple-500 rounded-full"
                  style={{ width: `${metrics.avg_persona_adherence * 100}%` }}
                />
              </div>
            </div>
            <div className="bg-white rounded-lg border p-6">
              <h3 className="font-medium text-gray-700">Avg Turn Count</h3>
              <p className="text-2xl font-bold text-gray-900 mt-2">
                {metrics.avg_turn_count.toFixed(1)}
              </p>
              <p className="text-sm text-gray-500 mt-1">turns per negotiation</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
