'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Persona, BigFiveTraits } from '@/lib/types';
import PersonaSliders, { PersonaTraitBadges } from '@/components/PersonaSliders';

const DEFAULT_TRAITS: BigFiveTraits = {
  openness: 0.5,
  conscientiousness: 0.5,
  extraversion: 0.5,
  agreeableness: 0.5,
  neuroticism: 0.5,
};

const PRESET_PERSONAS = [
  {
    name: 'Strict Parent',
    description: 'Prioritizes schedules and punctuality',
    traits: { openness: 0.3, conscientiousness: 0.9, extraversion: 0.4, agreeableness: 0.5, neuroticism: 0.3 },
  },
  {
    name: 'Flexible Parent',
    description: 'Adaptable and accommodating',
    traits: { openness: 0.8, conscientiousness: 0.5, extraversion: 0.6, agreeableness: 0.8, neuroticism: 0.3 },
  },
  {
    name: 'Anxious Parent',
    description: 'Worries about details and seeks reassurance',
    traits: { openness: 0.4, conscientiousness: 0.7, extraversion: 0.3, agreeableness: 0.6, neuroticism: 0.8 },
  },
  {
    name: 'Assertive Parent',
    description: 'Direct and confident in communication',
    traits: { openness: 0.5, conscientiousness: 0.6, extraversion: 0.8, agreeableness: 0.4, neuroticism: 0.2 },
  },
];

export default function PersonasPage() {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [editingPersona, setEditingPersona] = useState<Persona | null>(null);

  const [formData, setFormData] = useState({
    name: '',
    description: '',
    traits: DEFAULT_TRAITS,
    privacy_level: 'medium' as 'low' | 'medium' | 'high',
  });

  useEffect(() => {
    loadPersonas();
  }, []);

  const loadPersonas = async () => {
    try {
      const data = await api.getPersonas();
      setPersonas(data);
    } catch (error) {
      console.error('Failed to load personas:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingPersona) {
        await api.updatePersona(editingPersona.id, formData);
      } else {
        await api.createPersona(formData);
      }
      loadPersonas();
      resetForm();
    } catch (error) {
      console.error('Failed to save persona:', error);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this persona?')) return;
    try {
      await api.deletePersona(id);
      loadPersonas();
    } catch (error) {
      console.error('Failed to delete persona:', error);
    }
  };

  const resetForm = () => {
    setFormData({
      name: '',
      description: '',
      traits: DEFAULT_TRAITS,
      privacy_level: 'medium',
    });
    setShowCreate(false);
    setEditingPersona(null);
  };

  const startEdit = (persona: Persona) => {
    setFormData({
      name: persona.name,
      description: persona.description || '',
      traits: persona.traits,
      privacy_level: persona.privacy_level,
    });
    setEditingPersona(persona);
    setShowCreate(true);
  };

  const applyPreset = (preset: typeof PRESET_PERSONAS[0]) => {
    setFormData({
      ...formData,
      name: preset.name,
      description: preset.description,
      traits: preset.traits,
    });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Personas</h1>
          <p className="text-gray-600">Configure Big Five personality traits for parent agents</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700"
        >
          Create Persona
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-lg shadow-md p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-semibold">
              {editingPersona ? 'Edit Persona' : 'Create New Persona'}
            </h2>
            <button onClick={resetForm} className="text-gray-500 hover:text-gray-700">
              Cancel
            </button>
          </div>

          <div className="mb-4">
            <p className="text-sm text-gray-600 mb-2">Quick presets:</p>
            <div className="flex flex-wrap gap-2">
              {PRESET_PERSONAS.map((preset) => (
                <button
                  key={preset.name}
                  onClick={() => applyPreset(preset)}
                  className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 rounded-full"
                >
                  {preset.name}
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Privacy Level</label>
                <select
                  value={formData.privacy_level}
                  onChange={(e) => setFormData({ ...formData, privacy_level: e.target.value as 'low' | 'medium' | 'high' })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                >
                  <option value="low">Low - Minimal filtering</option>
                  <option value="medium">Medium - Standard filtering</option>
                  <option value="high">High - Maximum filtering</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
              <textarea
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
                rows={2}
              />
            </div>

            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">Big Five Personality Traits</h3>
              <PersonaSliders
                values={formData.traits}
                onChange={(trait, value) =>
                  setFormData({
                    ...formData,
                    traits: { ...formData.traits, [trait]: value },
                  })
                }
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={resetForm}
                className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700"
              >
                {editingPersona ? 'Update' : 'Create'} Persona
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {personas.map((persona) => (
          <div key={persona.id} className="bg-white rounded-lg shadow-md p-4">
            <div className="flex justify-between items-start mb-2">
              <div>
                <h3 className="font-semibold text-gray-900">{persona.name}</h3>
                <span className={`text-xs px-2 py-0.5 rounded-full ${
                  persona.privacy_level === 'high' ? 'bg-red-100 text-red-700' :
                  persona.privacy_level === 'medium' ? 'bg-yellow-100 text-yellow-700' :
                  'bg-green-100 text-green-700'
                }`}>
                  {persona.privacy_level} privacy
                </span>
              </div>
              <div className="flex gap-1">
                <button
                  onClick={() => startEdit(persona)}
                  className="p-1 text-gray-500 hover:text-gray-700"
                >
                  Edit
                </button>
                <button
                  onClick={() => handleDelete(persona.id)}
                  className="p-1 text-red-500 hover:text-red-700"
                >
                  Delete
                </button>
              </div>
            </div>
            {persona.description && (
              <p className="text-sm text-gray-600 mb-3">{persona.description}</p>
            )}
            <PersonaTraitBadges values={persona.traits} />
          </div>
        ))}

        {personas.length === 0 && !showCreate && (
          <div className="col-span-full text-center py-12 bg-white rounded-lg shadow-md">
            <p className="text-gray-600 mb-4">No personas created yet</p>
            <button
              onClick={() => setShowCreate(true)}
              className="text-primary-600 hover:text-primary-700"
            >
              Create your first persona
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
