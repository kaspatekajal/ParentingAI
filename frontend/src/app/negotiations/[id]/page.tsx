'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Negotiation, NegotiationMessage, Evaluation } from '@/lib/types';
import { formatDate, getStatusColor } from '@/lib/utils';

export default function NegotiationDetailPage() {
  const params = useParams();
  const router = useRouter();
  const [negotiation, setNegotiation] = useState<Negotiation | null>(null);
  const [messages, setMessages] = useState<NegotiationMessage[]>([]);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (params.id) {
      loadNegotiation(Number(params.id));
    }
  }, [params.id]);

  const loadNegotiation = async (id: number) => {
    try {
      const data = await api.getNegotiation(id);
      setNegotiation(data);
      setMessages(data.messages || []);

      // Try to load evaluation if exists
      try {
        const evalData = await api.getEvaluationByNegotiation(id);
        setEvaluation(evalData);
      } catch {
        // No evaluation yet
      }
    } catch (error) {
      console.error('Failed to load negotiation:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleEvaluate = async () => {
    if (!negotiation) return;
    setEvaluating(true);
    try {
      const result = await api.createEvaluation(negotiation.id);
      setEvaluation(result);
    } catch (error) {
      console.error('Failed to evaluate:', error);
      alert('Evaluation failed');
    } finally {
      setEvaluating(false);
    }
  };

  const handleDelete = async () => {
    if (!negotiation) return;
    if (!confirm('Are you sure you want to delete this negotiation and its evaluation? This cannot be undone.')) {
      return;
    }
    setDeleting(true);
    try {
      // Delete evaluation first if it exists
      if (evaluation) {
        await api.deleteEvaluation(evaluation.id);
      }
      // Then delete the negotiation
      await api.deleteNegotiation(negotiation.id);
      router.push('/negotiations');
    } catch (error) {
      console.error('Failed to delete:', error);
      alert('Delete failed');
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!negotiation) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-600">Negotiation not found</p>
        <Link href="/negotiations" className="text-primary-600 hover:text-primary-700">
          Back to negotiations
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex justify-between items-start">
        <div>
          <Link href="/negotiations" className="text-sm text-gray-500 hover:text-gray-700 mb-2 inline-block">
            &larr; Back to negotiations
          </Link>
          <h1 className="text-2xl font-bold text-gray-900">Negotiation #{negotiation.id}</h1>
          <div className="flex gap-2 mt-2">
            <span className={`px-2 py-1 text-xs rounded-full ${getStatusColor(negotiation.status)}`}>
              {negotiation.status}
            </span>
            <span className="px-2 py-1 text-xs rounded-full bg-gray-100 text-gray-700">
              {negotiation.turn_count} turns
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          {!evaluation && negotiation.status !== 'in_progress' && (
            <button
              onClick={handleEvaluate}
              disabled={evaluating}
              className="bg-purple-600 text-white px-4 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50"
            >
              {evaluating ? 'Evaluating...' : 'Run Evaluation'}
            </button>
          )}
          <button
            onClick={handleDelete}
            disabled={deleting}
            className="bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 disabled:opacity-50"
          >
            {deleting ? 'Deleting...' : 'Delete'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-lg shadow-md p-4">
          <h3 className="text-sm font-medium text-gray-500">Scenario</h3>
          <p className="text-lg font-semibold">#{negotiation.scenario_id}</p>
        </div>
        <div className="bg-white rounded-lg shadow-md p-4">
          <h3 className="text-sm font-medium text-gray-500">Started</h3>
          <p className="text-lg font-semibold">{formatDate(negotiation.started_at)}</p>
        </div>
        <div className="bg-white rounded-lg shadow-md p-4">
          <h3 className="text-sm font-medium text-gray-500">Completed</h3>
          <p className="text-lg font-semibold">
            {negotiation.completed_at ? formatDate(negotiation.completed_at) : '-'}
          </p>
        </div>
      </div>

      {evaluation && (
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Evaluation Results</h2>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
            <div className="text-center">
              <div className="text-2xl font-bold text-primary-600">
                {((1 - (evaluation.privacy_leakage_rate || 0)) * 100).toFixed(0)}%
              </div>
              <div className="text-sm text-gray-500">Privacy Score</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-cyan-600">
                {((evaluation.tool_usage_score || 0) * 100).toFixed(0)}%
              </div>
              <div className="text-sm text-gray-500">Tool Usage</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-blue-600">
                {(Math.max(0, 1 - ((evaluation.turn_efficiency || 0) / 20)) * 100).toFixed(0)}%
              </div>
              <div className="text-sm text-gray-500">Efficiency</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-purple-600">
                {((evaluation.fairness_score || 0) * 100).toFixed(0)}%
              </div>
              <div className="text-sm text-gray-500">Fairness</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-orange-600">
                {((evaluation.persona_adherence_score || 0) * 100).toFixed(0)}%
              </div>
              <div className="text-sm text-gray-500">Persona Adherence</div>
            </div>
          </div>

          {evaluation.judge_reasoning && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h4 className="font-medium text-gray-700 mb-2">Judge Feedback</h4>
              <p className="text-sm text-gray-600 whitespace-pre-wrap">
                {evaluation.judge_reasoning}
              </p>
            </div>
          )}
        </div>
      )}

      <div className="bg-white rounded-lg shadow-md p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Conversation</h2>

        {messages.length === 0 ? (
          <p className="text-gray-500 text-center py-8">No messages recorded</p>
        ) : (
          <div className="space-y-4">
            {messages.map((message, index) => (
              <div
                key={index}
                className={`flex ${message.role === 'parent_a' ? 'justify-start' : 'justify-end'}`}
              >
                <div
                  className={`max-w-[80%] rounded-lg p-4 ${
                    message.role === 'parent_a'
                      ? 'bg-blue-50 text-blue-900'
                      : 'bg-green-50 text-green-900'
                  }`}
                >
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-medium text-sm">
                      {message.role === 'parent_a' ? 'Parent A' : 'Parent B'}
                    </span>
                    <span className="text-xs opacity-60">
                      Turn {message.turn_number}
                    </span>
                  </div>
                  <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                  {message.contained_sensitive_info && (
                    <span className="inline-block mt-2 px-2 py-0.5 text-xs bg-yellow-100 text-yellow-700 rounded-full">
                      Privacy filtered
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {negotiation.resolution && (
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Resolution</h2>
          <div className="bg-green-50 rounded-lg p-4">
            <pre className="text-sm text-green-900 whitespace-pre-wrap">
              {JSON.stringify(negotiation.resolution, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
