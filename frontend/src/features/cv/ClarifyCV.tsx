import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { Loader2, ArrowRight, CheckCircle2 } from 'lucide-react';

export default function ClarifyCV() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const { data, isLoading, isError } = useQuery({
    queryKey: ['cv', id],
    queryFn: async () => {
      const { data } = await api.get(`/cv/${id}`);
      return data;
    },
  });

  const clarifyMutation = useMutation({
    mutationFn: async (payload: { answers: Record<string, string> }) => {
      await api.post(`/cv/clarify`, { cv_id: id, answers: payload.answers });
    },
    onSuccess: () => {
      navigate(`/cv/${id}/search`);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    clarifyMutation.mutate({ answers });
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-slate-500">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p>Loading questions...</p>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="text-center py-12 text-destructive">
        <p>Error loading CV. Please try again.</p>
      </div>
    );
  }

  const questions = data.clarifyingQuestions || [];

  if (questions.length === 0) {
    // If there are no questions, or they've already been answered, go to search
    return (
      <div className="max-w-2xl mx-auto text-center space-y-6 py-12">
        <div className="flex justify-center text-teal-600 mb-4">
          <CheckCircle2 size={64} />
        </div>
        <h2 className="text-2xl font-bold font-heading text-slate-900 dark:text-white">
          Your CV is fully parsed!
        </h2>
        <p className="text-slate-500">We have all the information we need.</p>
        <button
          onClick={() => navigate(`/cv/${id}/search`)}
          className="inline-flex items-center gap-2 px-6 py-3 bg-primary text-white font-medium rounded-lg hover:bg-primary/90 transition-colors"
        >
          Continue to Job Search
          <ArrowRight size={18} />
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-heading font-bold text-slate-900 dark:text-white">
          Clarifying Questions
        </h1>
        <p className="text-slate-500 mt-2 text-lg">
          Our AI found a few gaps in your CV. Answering these questions will significantly improve your match rate and the quality of your tailored CVs.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-sm overflow-hidden p-8">
        <form onSubmit={handleSubmit} className="space-y-8">
          {questions.map((q: any, index: number) => (
            <div key={q.id} className="space-y-3">
              <label className="block text-base font-medium text-slate-900 dark:text-white">
                <span className="text-primary mr-2">{index + 1}.</span>
                {q.question}
              </label>
              {q.context && (
                <p className="text-sm text-slate-500 bg-slate-50 dark:bg-slate-800 p-3 rounded-lg border border-slate-100 dark:border-slate-700">
                  <span className="font-semibold">Context:</span> {q.context}
                </p>
              )}
              <textarea
                value={answers[q.id] || ''}
                onChange={(e) => setAnswers(prev => ({ ...prev, [q.id]: e.target.value }))}
                rows={3}
                required
                className="w-full p-3 border border-slate-300 dark:border-slate-700 dark:bg-slate-800 rounded-lg focus:ring-2 focus:ring-primary focus:border-primary resize-none"
                placeholder="Type your answer here..."
              />
            </div>
          ))}

          <div className="pt-6 border-t border-slate-200 dark:border-slate-800 flex justify-end">
            <button
              type="submit"
              disabled={clarifyMutation.isPending || Object.keys(answers).length !== questions.length}
              className="px-6 py-3 text-sm font-medium text-white bg-primary hover:bg-primary/90 rounded-lg disabled:opacity-50 flex items-center gap-2 transition-colors"
            >
              {clarifyMutation.isPending ? (
                <>
                  <Loader2 size={18} className="animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  Submit Answers & Continue
                  <ArrowRight size={18} />
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
