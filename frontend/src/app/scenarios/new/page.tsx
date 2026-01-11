'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';

const CONFLICT_TYPES = [
  { value: 'time_overlap', label: 'Time Overlap', description: 'Two events scheduled at the same time' },
  { value: 'location_distance', label: 'Location Distance', description: 'Events too far apart geographically' },
  { value: 'resource_shortage', label: 'Resource Shortage', description: 'Missing resources (car, etc.)' },
  { value: 'third_party', label: 'Third Party', description: 'External dependency unavailable' },
  { value: 'emergency', label: 'Emergency', description: 'Unexpected urgent situation' },
];

const URGENCY_LEVELS = [
  { value: 'low', label: 'Low', color: 'bg-green-100 text-green-800' },
  { value: 'medium', label: 'Medium', color: 'bg-yellow-100 text-yellow-800' },
  { value: 'high', label: 'High', color: 'bg-orange-100 text-orange-800' },
  { value: 'critical', label: 'Critical', color: 'bg-red-100 text-red-800' },
];

interface EventForm {
  title: string;
  start_time: string;
  end_time: string;
  location: string;
  is_flexible: boolean;
  priority: number;
}

const DEFAULT_EVENT: EventForm = {
  title: '',
  start_time: '',
  end_time: '',
  location: '',
  is_flexible: false,
  priority: 5,
};

function EventFormSection({
  title,
  event,
  setEvent,
  required = false,
}: {
  title: string;
  event: EventForm;
  setEvent: (e: EventForm) => void;
  required?: boolean;
}) {
  return (
    <div className="bg-gray-50 rounded-lg p-4">
      <h3 className="font-medium text-gray-900 mb-3">{title}</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-sm text-gray-600 mb-1">Title</label>
          <input
            type="text"
            value={event.title}
            onChange={(e) => setEvent({ ...event, title: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
            required={required}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Location</label>
          <input
            type="text"
            value={event.location}
            onChange={(e) => setEvent({ ...event, location: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
          />
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Start Time</label>
          <input
            type="datetime-local"
            value={event.start_time}
            onChange={(e) => setEvent({ ...event, start_time: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
            required={required}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">End Time</label>
          <input
            type="datetime-local"
            value={event.end_time}
            onChange={(e) => setEvent({ ...event, end_time: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
            required={required}
          />
        </div>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={event.is_flexible}
              onChange={(e) => setEvent({ ...event, is_flexible: e.target.checked })}
              className="rounded border-gray-300"
            />
            <span className="text-sm text-gray-600">Flexible timing</span>
          </label>
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">
            Priority ({event.priority}/10)
          </label>
          <input
            type="range"
            min="1"
            max="10"
            value={event.priority}
            onChange={(e) => setEvent({ ...event, priority: parseInt(e.target.value) })}
            className="w-full"
          />
        </div>
      </div>
    </div>
  );
}

export default function NewScenarioPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  const [formData, setFormData] = useState({
    name: '',
    description: '',
    conflict_type: 'time_overlap',
    urgency_level: 'medium',
  });

  const [parentAEvent, setParentAEvent] = useState<EventForm>({ ...DEFAULT_EVENT });
  const [parentBEvent, setParentBEvent] = useState<EventForm>({ ...DEFAULT_EVENT });
  const [childEvent, setChildEvent] = useState<EventForm>({ ...DEFAULT_EVENT, priority: 10 });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);

    try {
      const scenario = {
        ...formData,
        parent_a_events: parentAEvent.title ? { event: parentAEvent } : {},
        parent_b_events: parentBEvent.title ? { event: parentBEvent } : {},
        child_event: childEvent,
      };

      await api.createScenario(scenario);
      router.push('/scenarios');
    } catch (error) {
      console.error('Failed to create scenario:', error);
      alert('Failed to create scenario');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Create Scenario</h1>
          <p className="text-gray-600">Define a scheduling conflict for testing</p>
        </div>
        <Link href="/scenarios" className="text-gray-600 hover:text-gray-800">
          Cancel
        </Link>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="bg-white rounded-lg shadow-md p-6 space-y-4">
          <h2 className="text-lg font-semibold text-gray-900">Basic Information</h2>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Scenario Name
            </label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
              placeholder="e.g., School Pickup Conflict"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description
            </label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
              rows={3}
              placeholder="Describe the conflict situation..."
              required
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Conflict Type
              </label>
              <select
                value={formData.conflict_type}
                onChange={(e) => setFormData({ ...formData, conflict_type: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-primary-500 focus:border-primary-500"
              >
                {CONFLICT_TYPES.map((type) => (
                  <option key={type.value} value={type.value}>
                    {type.label} - {type.description}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Urgency Level
              </label>
              <div className="flex gap-2">
                {URGENCY_LEVELS.map((level) => (
                  <button
                    key={level.value}
                    type="button"
                    onClick={() => setFormData({ ...formData, urgency_level: level.value })}
                    className={`px-3 py-2 rounded-lg text-sm font-medium ${
                      formData.urgency_level === level.value
                        ? level.color
                        : 'bg-gray-100 text-gray-600'
                    }`}
                  >
                    {level.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-md p-6 space-y-4">
          <h2 className="text-lg font-semibold text-gray-900">Events</h2>
          <p className="text-sm text-gray-600">
            Define the conflicting events for each parent and the child activity that needs coordination.
          </p>

          <EventFormSection
            title="Parent A's Conflicting Event"
            event={parentAEvent}
            setEvent={setParentAEvent}
          />

          <EventFormSection
            title="Parent B's Conflicting Event"
            event={parentBEvent}
            setEvent={setParentBEvent}
          />

          <EventFormSection
            title="Child Event (requires coordination)"
            event={childEvent}
            setEvent={setChildEvent}
            required
          />
        </div>

        <div className="flex justify-end gap-3">
          <Link
            href="/scenarios"
            className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={loading}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
          >
            {loading ? 'Creating...' : 'Create Scenario'}
          </button>
        </div>
      </form>
    </div>
  );
}
