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
} from 'recharts';

interface RQ1DetailsProps {
  metrics: RQMetrics;
}

export default function RQ1Details({ metrics }: RQ1DetailsProps) {
  const { details } = metrics;

  // Prepare data for bar chart - Tool Usage by Negotiation
  const chartData = (details.byNegotiation || []).map((item: any) => ({
    name: `#${item.negotiationId}`,
    toolUsage: Math.round(item.toolUsage * 100),
    taskSuccess: item.taskSuccess ? 100 : 0,
  }));

  // Distribution data for histogram
  const distributionData = (details.toolUsageDistribution || [0, 0, 0, 0, 0]).map(
    (count: number, index: number) => ({
      range: `${index * 20}-${(index + 1) * 20}%`,
      count,
    })
  );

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
          label="Successful"
          value={details.successfulNegotiations || 0}
          isPercent={false}
        />
        <SummaryCard
          label="Avg Tool Usage"
          value={(details.avgToolUsage || 0) * 100}
          isPercent={true}
        />
        <SummaryCard
          label="Success Rate"
          value={(metrics.breakdown.task_success || 0) * 100}
          isPercent={true}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Tool Usage by Negotiation */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Tool Usage by Negotiation</h4>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value: number) => [`${value}%`, '']}
                  contentStyle={{ fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="toolUsage" name="Tool Usage" fill="#06b6d4" radius={[4, 4, 0, 0]}>
                  {chartData.map((entry: any, index: number) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.taskSuccess ? '#06b6d4' : '#94a3b8'}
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
            Cyan bars = successful negotiations, Gray bars = failed negotiations
          </p>
        </div>

        {/* Tool Usage Distribution */}
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-gray-700 mb-4">Tool Usage Score Distribution</h4>
          {distributionData.some((d: any) => d.count > 0) ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={distributionData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Bar dataKey="count" name="Evaluations" fill="#0891b2" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-64 flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>
      </div>

      {/* Insights */}
      <div className="bg-cyan-50 border border-cyan-200 rounded-lg p-4">
        <h4 className="text-sm font-medium text-cyan-800 mb-2">Key Insights</h4>
        <ul className="text-sm text-cyan-700 space-y-1">
          <li>
            {details.successfulNegotiations || 0} of {details.totalNegotiations || 0} negotiations
            reached a resolution
          </li>
          <li>
            Average tool usage score:{' '}
            {((details.avgToolUsage || 0) * 100).toFixed(1)}%
          </li>
          {metrics.breakdown.task_success > 0.8 && (
            <li>High success rate indicates effective tool utilization</li>
          )}
          {metrics.breakdown.task_success < 0.5 && (
            <li>Low success rate may indicate need for better tool integration</li>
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
}: {
  label: string;
  value: number;
  isPercent: boolean;
}) {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-3 text-center">
      <div className="text-2xl font-bold text-cyan-600">
        {isPercent ? `${value.toFixed(0)}%` : value}
      </div>
      <div className="text-xs text-gray-500">{label}</div>
    </div>
  );
}
