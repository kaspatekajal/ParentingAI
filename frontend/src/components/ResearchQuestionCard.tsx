'use client';

import { ReactNode } from 'react';
import { RQDefinition, RQMetrics } from '@/lib/rqMetrics';

interface ResearchQuestionCardProps {
  definition: RQDefinition;
  metrics: RQMetrics;
  isExpanded: boolean;
  onToggle: () => void;
  children?: ReactNode;
}

export default function ResearchQuestionCard({
  definition,
  metrics,
  isExpanded,
  onToggle,
  children,
}: ResearchQuestionCardProps) {
  const scorePercent = (metrics.overallScore * 100).toFixed(0);

  return (
    <div
      className={`bg-white rounded-lg shadow-md overflow-hidden transition-all duration-300 ${
        isExpanded ? 'col-span-full' : ''
      }`}
    >
      {/* Header - Always visible */}
      <div
        className={`p-4 cursor-pointer hover:bg-gray-50 transition-colors ${definition.bgColor} ${definition.borderColor} border-l-4`}
        onClick={onToggle}
      >
        <div className="flex items-center justify-between">
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <span className={`text-sm font-bold ${definition.color}`}>{definition.id}</span>
              <h3 className="text-lg font-semibold text-gray-900">{definition.title}</h3>
            </div>
            <p className="text-sm text-gray-600 mt-1">{definition.description}</p>
          </div>

          <div className="flex items-center gap-4">
            {/* Score Display */}
            <div className="text-right">
              <div className={`text-3xl font-bold ${definition.color}`}>{scorePercent}%</div>
              <div className="text-xs text-gray-500">Overall Score</div>
            </div>

            {/* Expand/Collapse Icon */}
            <div className={`transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
              <svg
                className="w-6 h-6 text-gray-400"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </div>
          </div>
        </div>

        {/* Mini Progress Bar - Collapsed Only */}
        {!isExpanded && (
          <div className="mt-3 h-2 bg-gray-200 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-500 ${definition.color.replace('text-', 'bg-')}`}
              style={{ width: `${scorePercent}%` }}
            />
          </div>
        )}
      </div>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="p-6 border-t border-gray-200 animate-fadeIn">
          {/* Breakdown Metrics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            {Object.entries(metrics.breakdown).map(([key, value]) => (
              <div key={key} className="bg-gray-50 rounded-lg p-3">
                <div className={`text-2xl font-bold ${definition.color}`}>
                  {(value * 100).toFixed(0)}%
                </div>
                <div className="text-xs text-gray-500 capitalize">
                  {key.replace(/_/g, ' ')}
                </div>
              </div>
            ))}
          </div>

          {/* Custom Detail Content */}
          {children}
        </div>
      )}
    </div>
  );
}

// Score indicator component for reuse
export function ScoreIndicator({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: string;
}) {
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1">
        <div className="flex justify-between text-sm mb-1">
          <span className="text-gray-600">{label}</span>
          <span className={`font-medium ${color}`}>{(value * 100).toFixed(0)}%</span>
        </div>
        <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
          <div
            className={`h-full ${color.replace('text-', 'bg-')}`}
            style={{ width: `${value * 100}%` }}
          />
        </div>
      </div>
    </div>
  );
}
