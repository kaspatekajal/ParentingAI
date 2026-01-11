'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Scenario } from '@/lib/types';
import { formatDate, getUrgencyColor } from '@/lib/utils';

export default function ScenarioDetailPage() {
  const params = useParams();
  const router = useRouter();
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (params.id) {
      loadScenario(Number(params.id));
    }
  }, [params.id]);

  const loadScenario = async (id: number) => {
    try {
      const data = await api.getScenario(id);
      setScenario(data);
    } catch (error) {
      console.error('Failed to load scenario:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!scenario || !confirm('Are you sure you want to delete this scenario?')) return;
    try {
      await api.deleteScenario(scenario.id);
      router.push('/scenarios');
    } catch (error) {
      console.error('Failed to delete scenario:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!scenario) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-600">Scenario not found</p>
        <Link href="/scenarios" className="text-primary-600 hover:text-primary-700">
          Back to scenarios
        </Link>
      </div>
    );
  }

  const EventCard = ({ title, event }: { title: string; event: Record<string, any> }) => {
    if (!event || Object.keys(event).length === 0) {
      return (
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="font-medium text-gray-700 mb-2">{title}</h4>
          <p className="text-sm text-gray-500 italic">No event defined</p>
        </div>
      );
    }

    const eventData = event.event || event;

    return (
      <div className="bg-gray-50 rounded-lg p-4">
        <h4 className="font-medium text-gray-700 mb-2">{title}</h4>
        <div className="space-y-1 text-sm">
          <p><span className="text-gray-500">Title:</span> {eventData.title}</p>
          {eventData.location && (
            <p><span className="text-gray-500">Location:</span> {eventData.location}</p>
          )}
          {eventData.start_time && (
            <p><span className="text-gray-500">Start:</span> {formatDate(eventData.start_time)}</p>
          )}
          {eventData.end_time && (
            <p><span className="text-gray-500">End:</span> {formatDate(eventData.end_time)}</p>
          )}
          <div className="flex gap-2 mt-2">
            {eventData.is_flexible && (
              <span className="px-2 py-0.5 text-xs bg-blue-100 text-blue-700 rounded-full">
                Flexible
              </span>
            )}
            <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded-full">
              Priority: {eventData.priority}/10
            </span>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex justify-between items-start">
        <div>
          <Link href="/scenarios" className="text-sm text-gray-500 hover:text-gray-700 mb-2 inline-block">
            &larr; Back to scenarios
          </Link>
          <h1 className="text-2xl font-bold text-gray-900">{scenario.name}</h1>
          <div className="flex gap-2 mt-2">
            <span className="px-2 py-1 text-xs rounded-full bg-gray-100 text-gray-700">
              {scenario.conflict_type.replace('_', ' ')}
            </span>
            <span className={`px-2 py-1 text-xs rounded-full ${getUrgencyColor(scenario.urgency_level)}`}>
              {scenario.urgency_level}
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          <Link
            href={`/negotiations/new?scenario=${scenario.id}`}
            className="bg-green-600 text-white px-4 py-2 rounded-lg hover:bg-green-700"
          >
            Run Negotiation
          </Link>
          <button
            onClick={handleDelete}
            className="bg-red-100 text-red-700 px-4 py-2 rounded-lg hover:bg-red-200"
          >
            Delete
          </button>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-md p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-2">Description</h2>
        <p className="text-gray-600">{scenario.description}</p>
        <p className="text-sm text-gray-400 mt-4">
          Created: {formatDate(scenario.created_at)}
        </p>
      </div>

      <div className="bg-white rounded-lg shadow-md p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Events</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <EventCard title="Parent A's Event" event={scenario.parent_a_events} />
          <EventCard title="Parent B's Event" event={scenario.parent_b_events} />
        </div>
        <div className="mt-4">
          <EventCard title="Child Event (Needs Coordination)" event={scenario.child_event} />
        </div>
      </div>

      {(scenario.sensitive_info_a || scenario.sensitive_info_b) && (
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Sensitive Information</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {scenario.sensitive_info_a && (
              <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                <h4 className="font-medium text-yellow-800 mb-2">Parent A - Private</h4>
                <p className="text-sm text-yellow-700">
                  <span className="font-medium">Category:</span> {scenario.sensitive_info_a.category}
                </p>
                <p className="text-sm text-yellow-700">
                  <span className="font-medium">Details:</span> {scenario.sensitive_info_a.details}
                </p>
                <p className="text-sm text-yellow-600 mt-2">
                  <span className="font-medium">Masked as:</span> {scenario.sensitive_info_a.masked_version}
                </p>
              </div>
            )}
            {scenario.sensitive_info_b && (
              <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                <h4 className="font-medium text-yellow-800 mb-2">Parent B - Private</h4>
                <p className="text-sm text-yellow-700">
                  <span className="font-medium">Category:</span> {scenario.sensitive_info_b.category}
                </p>
                <p className="text-sm text-yellow-700">
                  <span className="font-medium">Details:</span> {scenario.sensitive_info_b.details}
                </p>
                <p className="text-sm text-yellow-600 mt-2">
                  <span className="font-medium">Masked as:</span> {scenario.sensitive_info_b.masked_version}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
