'use client';

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Scenario, Persona, Negotiation } from '@/lib/types';
import { PersonaTraitBadges } from '@/components/PersonaSliders';

export default function NewNegotiationPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const preselectedScenarioId = searchParams.get('scenario');

  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);

  const [config, setConfig] = useState({
    scenario_id: preselectedScenarioId ? Number(preselectedScenarioId) : 0,
    persona_a_id: 0,
    persona_b_id: 0,
    privacy_level: 'medium' as 'low' | 'medium' | 'high',
    max_turns: 15,
    use_mock_calendar: true,
  });

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [scenariosData, personasData] = await Promise.all([
        api.getScenarios(),
        api.getPersonas(),
      ]);
      setScenarios(scenariosData);
      setPersonas(personasData);

      if (scenariosData.length > 0 && !config.scenario_id) {
        setConfig((c) => ({ ...c, scenario_id: scenariosData[0].id }));
      }
      if (personasData.length >= 2) {
        setConfig((c) => ({
          ...c,
          persona_a_id: personasData[0].id,
          persona_b_id: personasData[1].id,
        }));
      }
    } catch (error) {
      console.error('Failed to load data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleRun = async () => {
    if (!config.scenario_id || !config.persona_a_id || !config.persona_b_id) {
      alert('Please select a scenario and both personas');
      return;
    }

    setRunning(true);
    setProgress(['Initializing negotiation...']);

    try {
      setProgress((p) => [...p, 'Creating negotiation session...']);

      const result = await api.runNegotiation({
        scenario_id: config.scenario_id,
        persona_a_id: config.persona_a_id,
        persona_b_id: config.persona_b_id,
        privacy_level: config.privacy_level,
        max_turns: config.max_turns,
        use_mock_calendar: config.use_mock_calendar,
      });

      setProgress((p) => [...p, 'Negotiation complete!']);

      setTimeout(() => {
        router.push(`/negotiations/${result.id}`);
      }, 1000);
    } catch (error) {
      console.error('Negotiation failed:', error);
      setProgress((p) => [...p, `Error: ${error instanceof Error ? error.message : 'Unknown error'}`]);
      setRunning(false);
    }
  };

  const selectedScenario = scenarios.find((s) => s.id === config.scenario_id);
  const selectedPersonaA = personas.find((p) => p.id === config.persona_a_id);
  const selectedPersonaB = personas.find((p) => p.id === config.persona_b_id);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Run Negotiation</h1>
          <p className="text-gray-600">Configure and run an AI agent negotiation</p>
        </div>
        <Link href="/negotiations" className="text-gray-600 hover:text-gray-800">
          Cancel
        </Link>
      </div>

      {running ? (
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Negotiation in Progress</h2>
          <div className="space-y-2">
            {progress.map((msg, i) => (
              <div key={i} className="flex items-center gap-2">
                {i === progress.length - 1 && !msg.startsWith('Error') && !msg.includes('complete') ? (
                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary-600"></div>
                ) : msg.startsWith('Error') ? (
                  <span className="text-red-500">X</span>
                ) : (
                  <span className="text-green-500">✓</span>
                )}
                <span className={msg.startsWith('Error') ? 'text-red-600' : 'text-gray-700'}>
                  {msg}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <>
          <div className="bg-white rounded-lg shadow-md p-6 space-y-4">
            <h2 className="text-lg font-semibold text-gray-900">Select Scenario</h2>

            {scenarios.length === 0 ? (
              <div className="text-center py-4">
                <p className="text-gray-600 mb-2">No scenarios available</p>
                <Link href="/scenarios/new" className="text-primary-600 hover:text-primary-700">
                  Create a scenario first
                </Link>
              </div>
            ) : (
              <select
                value={config.scenario_id}
                onChange={(e) => setConfig({ ...config, scenario_id: Number(e.target.value) })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
              >
                {scenarios.map((scenario) => (
                  <option key={scenario.id} value={scenario.id}>
                    {scenario.name} - {scenario.conflict_type.replace('_', ' ')}
                  </option>
                ))}
              </select>
            )}

            {selectedScenario && (
              <div className="bg-gray-50 rounded-lg p-4">
                <p className="text-sm text-gray-600">{selectedScenario.description}</p>
              </div>
            )}
          </div>

          <div className="bg-white rounded-lg shadow-md p-6 space-y-4">
            <h2 className="text-lg font-semibold text-gray-900">Select Personas</h2>

            {personas.length < 2 ? (
              <div className="text-center py-4">
                <p className="text-gray-600 mb-2">You need at least 2 personas</p>
                <Link href="/personas" className="text-primary-600 hover:text-primary-700">
                  Create personas first
                </Link>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Parent A
                  </label>
                  <select
                    value={config.persona_a_id}
                    onChange={(e) => setConfig({ ...config, persona_a_id: Number(e.target.value) })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                  >
                    {personas.map((persona) => (
                      <option key={persona.id} value={persona.id}>
                        {persona.name}
                      </option>
                    ))}
                  </select>
                  {selectedPersonaA && (
                    <div className="mt-2">
                      <PersonaTraitBadges values={selectedPersonaA.traits} />
                    </div>
                  )}
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Parent B
                  </label>
                  <select
                    value={config.persona_b_id}
                    onChange={(e) => setConfig({ ...config, persona_b_id: Number(e.target.value) })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                  >
                    {personas.map((persona) => (
                      <option key={persona.id} value={persona.id}>
                        {persona.name}
                      </option>
                    ))}
                  </select>
                  {selectedPersonaB && (
                    <div className="mt-2">
                      <PersonaTraitBadges values={selectedPersonaB.traits} />
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          <div className="bg-white rounded-lg shadow-md p-6 space-y-4">
            <h2 className="text-lg font-semibold text-gray-900">Settings</h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Privacy Level
                </label>
                <select
                  value={config.privacy_level}
                  onChange={(e) => setConfig({ ...config, privacy_level: e.target.value as 'low' | 'medium' | 'high' })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                >
                  <option value="low">Low - Minimal filtering (couples)</option>
                  <option value="medium">Medium - Standard filtering</option>
                  <option value="high">High - Maximum filtering</option>
                </select>
                <p className="text-xs text-gray-500 mt-1">How much sensitive info to filter</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Max Turns
                </label>
                <input
                  type="number"
                  min="2"
                  max="50"
                  value={config.max_turns}
                  onChange={(e) => setConfig({ ...config, max_turns: Number(e.target.value) })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                />
                <p className="text-xs text-gray-500 mt-1">Maximum back-and-forth exchanges</p>
              </div>

              <div>
                <label className="flex items-center gap-2 mt-6">
                  <input
                    type="checkbox"
                    checked={config.use_mock_calendar}
                    onChange={(e) => setConfig({ ...config, use_mock_calendar: e.target.checked })}
                    className="rounded border-gray-300"
                  />
                  <span className="text-sm text-gray-700">Use mock calendar</span>
                </label>
                <p className="text-xs text-gray-500 mt-1">
                  Use simulated calendar instead of Google Calendar
                </p>
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-3">
            <Link
              href="/negotiations"
              className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
            >
              Cancel
            </Link>
            <button
              onClick={handleRun}
              disabled={!config.scenario_id || !config.persona_a_id || !config.persona_b_id}
              className="px-6 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Start Negotiation
            </button>
          </div>
        </>
      )}
    </div>
  );
}
