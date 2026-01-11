'use client';

import { getTraitLabel, getTraitColor } from '@/lib/utils';

interface PersonaSlidersProps {
  values: {
    openness: number;
    conscientiousness: number;
    extraversion: number;
    agreeableness: number;
    neuroticism: number;
  };
  onChange: (trait: string, value: number) => void;
  readonly?: boolean;
}

const TRAIT_INFO = {
  openness: {
    label: 'Openness',
    low: 'Prefers routine, traditional approaches',
    high: 'Open to creative, flexible solutions',
    description: 'Affects flexibility in scheduling',
  },
  conscientiousness: {
    label: 'Conscientiousness',
    low: 'Relaxed about timing and details',
    high: 'Very precise about schedules',
    description: 'Affects attention to scheduling details',
  },
  extraversion: {
    label: 'Extraversion',
    low: 'Brief, direct communication',
    high: 'Detailed discussion and explanation',
    description: 'Affects communication verbosity',
  },
  agreeableness: {
    label: 'Agreeableness',
    low: 'Competitive, prioritizes own constraints',
    high: 'Cooperative, seeks compromise',
    description: 'Affects negotiation style',
  },
  neuroticism: {
    label: 'Neuroticism',
    low: 'Calm and composed in conflicts',
    high: 'Anxious, seeks reassurance',
    description: 'Affects stress response in conflicts',
  },
};

const DEFAULT_VALUES = {
  openness: 0.5,
  conscientiousness: 0.5,
  extraversion: 0.5,
  agreeableness: 0.5,
  neuroticism: 0.5,
};

export default function PersonaSliders({ values, onChange, readonly = false }: PersonaSlidersProps) {
  const traits = Object.keys(TRAIT_INFO) as Array<keyof typeof TRAIT_INFO>;
  const safeValues = values || DEFAULT_VALUES;

  return (
    <div className="space-y-6">
      {traits.map((trait) => {
        const info = TRAIT_INFO[trait];
        const value = safeValues[trait];

        return (
          <div key={trait} className="space-y-2">
            <div className="flex justify-between items-center">
              <label className="text-sm font-medium text-gray-700">
                {info.label}
              </label>
              <span className={`text-sm font-medium ${getTraitColor(value)}`}>
                {getTraitLabel(value)} ({(value * 100).toFixed(0)}%)
              </span>
            </div>

            <input
              type="range"
              min="0"
              max="100"
              value={value * 100}
              onChange={(e) => onChange(trait, parseInt(e.target.value) / 100)}
              disabled={readonly}
              className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-primary-600 disabled:cursor-not-allowed"
            />

            <div className="flex justify-between text-xs text-gray-500">
              <span>{info.low}</span>
              <span>{info.high}</span>
            </div>

            <p className="text-xs text-gray-400 italic">{info.description}</p>
          </div>
        );
      })}
    </div>
  );
}

// Compact version for displaying in cards
export function PersonaTraitBadges({ values }: { values: PersonaSlidersProps['values'] }) {
  const traits = Object.keys(TRAIT_INFO) as Array<keyof typeof TRAIT_INFO>;

  if (!values) {
    return null;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {traits.map((trait) => {
        const value = values[trait];
        const label = getTraitLabel(value);
        const info = TRAIT_INFO[trait];

        if (label === 'Moderate') return null; // Only show notable traits

        return (
          <span
            key={trait}
            className={`px-2 py-1 text-xs rounded-full ${
              value > 0.67
                ? 'bg-purple-100 text-purple-700'
                : 'bg-blue-100 text-blue-700'
            }`}
            title={`${info.label}: ${label}`}
          >
            {label} {info.label.slice(0, 4)}
          </span>
        );
      })}
    </div>
  );
}
