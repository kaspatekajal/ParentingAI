'use client';

import { RQMetrics } from '@/lib/rqMetrics';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
} from 'recharts';

interface RQ3DetailsProps {
  metrics: RQMetrics;
}

export default function RQ3Details({ metrics }: RQ3DetailsProps) {
  const { details } = metrics;

  // Prepare data for bar chart - Metrics by Negotiation
  const chartData = (details.byNegotiation || []).map((item: any) => ({
    name: `#${item.negotiationId}`,
    personaA: Math.round(item.personaA * 100),
    personaB: Math.round(item.personaB * 100),
    fairness: Math.round(item.fairness * 100),
    turns: item.turns,
  }));

  // Radar chart data for average metrics
  const radarData = [
    { metric: 'Persona A', value: Math.round((details.avgPersonaA || 0) * 100), fullMark: 100 },
    { metric: 'Persona B', value: Math.round((details.avgPersonaB || 0) * 100), fullMark: 100 },
    { metric: 'Fairness', value: Math.round((details.avgFairness || 0) * 100), fullMark: 100 },
    { metric: 'Efficiency', value: Math.round((details.efficiencyScore || 0) * 100), fullMark: 100 },
  ];

  // Distribution data for histogram
  const personaDistribution = (details.personaDistribution || [0, 0, 0, 0, 0]).map(
    (count: number, index: number) => ({
      range: `${index * 20}-${(index + 1) * 20}%`,
      count,
    })
  );

  const fairnessDistribution = (details.fairnessDistribution || [0, 0, 0, 0, 0]).map(
    (count: number, index: number) => ({
      range: `${index * 20}-${(index + 1) * 20}%`,
      count,
    })
  );

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <SummaryCard
          label="Total Negotiations"
          value={details.totalNegotiations || 0}
          isPercent={false}
        />
        <SummaryCard
          label="Avg Turns"
          value={details.avgTurns || 0}
          isPercent={false}
          decimals={1}
        />
        <SummaryCard
          label="Persona Adherence"
          value={(details.avgPersonaAdherence || 0) * 100}
          isPercent={true}
        />
        <SummaryCard
          label="Avg Fairness"
          value={(details.avgFairness || 0) * 100}
          isPercent={true}
        />
        <SummaryCard
          label="Efficiency"
          value={(details.efficiencyScore || 0) * 100}
          isPercent={true}
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Radar Chart - Overview */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Behavioral Metrics Overview</h4>
          <ResponsiveContainer width="100%" height={280}>
            <RadarChart data={radarData}>
              <PolarGrid />
              <PolarAngleAxis dataKey="metric" tick={{ fontSize: 12 }} />
              <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fontSize: 10 }} />
              <Radar
                name="Score"
                dataKey="value"
                stroke="#f97316"
                fill="#fb923c"
                fillOpacity={0.5}
              />
              <Tooltip
                formatter={(value: number) => [`${value}%`, 'Score']}
                contentStyle={{ fontSize: 12 }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>

        {/* Persona Adherence by Parent */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Persona Adherence by Negotiation</h4>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value: number) => [`${value}%`, '']}
                  contentStyle={{ fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="personaA" name="Parent A" fill="#f97316" radius={[4, 4, 0, 0]} />
                <Bar dataKey="personaB" name="Parent B" fill="#fb923c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Fairness Score by Negotiation */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Fairness Score by Negotiation</h4>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value: number) => [`${value}%`, 'Fairness']}
                  contentStyle={{ fontSize: 12 }}
                />
                <Bar dataKey="fairness" name="Fairness" fill="#ea580c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>

        {/* Turn Efficiency */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Turn Count by Negotiation</h4>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value: number) => [value, 'Turns']}
                  contentStyle={{ fontSize: 12 }}
                />
                <Bar dataKey="turns" name="Turns" fill="#c2410c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
          <p className="text-xs text-gray-500 mt-2">
            Lower turn count = more efficient negotiation
          </p>
        </div>
      </div>

      {/* Distribution Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Persona Adherence Distribution</h4>
          {personaDistribution.some((d: any) => d.count > 0) ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={personaDistribution} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Bar dataKey="count" name="Evaluations" fill="#f97316" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>

        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Fairness Score Distribution</h4>
          {fairnessDistribution.some((d: any) => d.count > 0) ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={fairnessDistribution} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Bar dataKey="count" name="Evaluations" fill="#ea580c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>
      </div>

      {/* Insights */}
      <div className="bg-orange-50 border border-orange-200 rounded-lg p-4">
        <h4 className="text-sm font-medium text-orange-800 mb-2">Behavioral Insights</h4>
        <ul className="text-sm text-orange-700 space-y-1">
          <li>
            Average negotiation takes {(details.avgTurns || 0).toFixed(1)} turns to resolve
          </li>
          <li>
            Parent A persona adherence: {((details.avgPersonaA || 0) * 100).toFixed(0)}% |
            Parent B: {((details.avgPersonaB || 0) * 100).toFixed(0)}%
          </li>
          <li>
            Average fairness score: {((details.avgFairness || 0) * 100).toFixed(0)}%
          </li>
          {(details.avgFairness || 0) >= 0.7 && (
            <li>Negotiations generally produce balanced outcomes</li>
          )}
          {(details.avgTurns || 0) > 10 && (
            <li>High turn counts may indicate difficulty reaching consensus</li>
          )}
          {Math.abs((details.avgPersonaA || 0) - (details.avgPersonaB || 0)) > 0.2 && (
            <li>Significant difference in persona adherence between parents</li>
          )}
        </ul>
      </div>
    </div>
  );
}

function SummaryCard({
  label,
  value,
  isPercent,
  decimals = 0,
}: {
  label: string;
  value: number;
  isPercent: boolean;
  decimals?: number;
}) {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-3 text-center">
      <div className="text-2xl font-bold text-orange-600">
        {isPercent ? `${value.toFixed(decimals)}%` : value.toFixed(decimals)}
      </div>
      <div className="text-xs text-gray-500">{label}</div>
    </div>
  );
}
