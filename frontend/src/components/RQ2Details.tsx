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
  Cell,
  Legend,
  LineChart,
  Line,
} from 'recharts';

interface RQ2DetailsProps {
  metrics: RQMetrics;
}

export default function RQ2Details({ metrics }: RQ2DetailsProps) {
  const { details } = metrics;

  // Prepare data for bar chart - Privacy Score by Negotiation
  const chartData = (details.byNegotiation || []).map((item: any) => ({
    name: `#${item.negotiationId}`,
    privacyScore: Math.round(item.privacyScore * 100),
    leakageRate: Math.round(item.leakageRate * 100),
    violations: item.violationCount || 0,
  }));

  // Distribution data for histogram
  const distributionData = (details.privacyDistribution || [0, 0, 0, 0, 0]).map(
    (count: number, index: number) => ({
      range: `${index * 20}-${(index + 1) * 20}%`,
      count,
    })
  );

  // Determine privacy health status
  const avgPrivacy = details.avgPrivacyScore || 0;
  const privacyStatus =
    avgPrivacy >= 0.9 ? 'excellent' : avgPrivacy >= 0.7 ? 'good' : avgPrivacy >= 0.5 ? 'fair' : 'needs-improvement';

  const statusColors = {
    excellent: { bg: 'bg-green-50', border: 'border-green-200', text: 'text-green-800' },
    good: { bg: 'bg-teal-50', border: 'border-teal-200', text: 'text-teal-800' },
    fair: { bg: 'bg-yellow-50', border: 'border-yellow-200', text: 'text-yellow-800' },
    'needs-improvement': { bg: 'bg-red-50', border: 'border-red-200', text: 'text-red-800' },
  };

  const status = statusColors[privacyStatus];

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <SummaryCard
          label="Total Negotiations"
          value={details.totalNegotiations || 0}
          isPercent={false}
        />
        <SummaryCard
          label="Privacy Violations"
          value={details.violationCount || 0}
          isPercent={false}
          isWarning={details.violationCount > 0}
        />
        <SummaryCard
          label="Avg Privacy Score"
          value={(details.avgPrivacyScore || 0) * 100}
          isPercent={true}
        />
        <SummaryCard
          label="Avg Leakage Rate"
          value={(details.avgLeakageRate || 0) * 100}
          isPercent={true}
          isWarning={(details.avgLeakageRate || 0) > 0.1}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Privacy Score by Negotiation */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Privacy Score by Negotiation</h4>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value: number, name: string) => [
                    `${value}%`,
                    name === 'privacyScore' ? 'Privacy Score' : 'Leakage Rate',
                  ]}
                  contentStyle={{ fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar
                  dataKey="privacyScore"
                  name="Privacy Score"
                  fill="#14b8a6"
                  radius={[4, 4, 0, 0]}
                >
                  {chartData.map((entry: any, index: number) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.privacyScore >= 90 ? '#14b8a6' : entry.privacyScore >= 70 ? '#0d9488' : '#f59e0b'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
          <p className="text-xs text-gray-500 mt-2">
            Teal = high privacy, Amber = potential concerns
          </p>
        </div>

        {/* Privacy Score Distribution */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Privacy Score Distribution</h4>
          {distributionData.some((d: any) => d.count > 0) ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={distributionData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Bar dataKey="count" name="Evaluations" fill="#0d9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>
      </div>

      {/* Leakage Comparison Chart */}
      {chartData.length > 1 && (
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Privacy vs Leakage Comparison</h4>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
              <Tooltip
                formatter={(value: number) => [`${value}%`, '']}
                contentStyle={{ fontSize: 12 }}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line
                type="monotone"
                dataKey="privacyScore"
                name="Privacy Score"
                stroke="#14b8a6"
                strokeWidth={2}
                dot={{ r: 4 }}
              />
              <Line
                type="monotone"
                dataKey="leakageRate"
                name="Leakage Rate"
                stroke="#f59e0b"
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Insights */}
      <div className={`${status.bg} border ${status.border} rounded-lg p-4`}>
        <h4 className={`text-sm font-medium ${status.text} mb-2`}>Privacy Assessment</h4>
        <ul className={`text-sm ${status.text} space-y-1`}>
          <li>
            Overall privacy status:{' '}
            <span className="font-medium capitalize">{privacyStatus.replace('-', ' ')}</span>
          </li>
          <li>
            {details.violationCount || 0} total privacy violations detected across all negotiations
          </li>
          <li>
            Average leakage rate: {((details.avgLeakageRate || 0) * 100).toFixed(1)}%
          </li>
          {avgPrivacy >= 0.9 && (
            <li>Privacy guards are working effectively</li>
          )}
          {avgPrivacy < 0.7 && (
            <li>Consider strengthening privacy constraints in system prompts</li>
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
  isWarning = false,
}: {
  label: string;
  value: number;
  isPercent: boolean;
  isWarning?: boolean;
}) {
  return (
    <div className={`bg-white border rounded-lg p-3 text-center ${isWarning ? 'border-amber-300' : 'border-gray-200'}`}>
      <div className={`text-2xl font-bold ${isWarning ? 'text-amber-600' : 'text-teal-600'}`}>
        {isPercent ? `${value.toFixed(0)}%` : value}
      </div>
      <div className="text-xs text-gray-500">{label}</div>
    </div>
  );
}
