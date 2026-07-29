import { X, FileText, Mail, Download, Loader2, ExternalLink } from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { api } from '@/lib/api';

interface JobDetailsDialogProps {
  job: any;
  cvId: string;
  isOpen: boolean;
  onClose: () => void;
}

export default function JobDetailsDialog({ job, cvId, isOpen, onClose }: JobDetailsDialogProps) {
  const tailorMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post(`/cv/${cvId}/tailor`, { jobId: job.id });
      return data;
    },
  });

  const draftEmailMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post(`/email/draft`, { cv_id: cvId, job_id: job.id });
      return data;
    },
  });

  if (!isOpen || !job) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
      <div className="bg-white dark:bg-slate-900 rounded-xl shadow-xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-slate-100 dark:border-slate-800">
          <div>
            <h2 className="text-2xl font-bold font-heading text-slate-900 dark:text-white">{job.title}</h2>
            <p className="text-lg font-medium text-slate-600 dark:text-slate-400">{job.company?.display_name}</p>
          </div>
          <button 
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <X size={24} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6 flex flex-col md:flex-row gap-8">
          {/* Job Info */}
          <div className="flex-1 space-y-6">
            <div>
              <h3 className="text-sm font-bold tracking-wider text-slate-400 uppercase mb-2">Description</h3>
              <div className="prose dark:prose-invert prose-sm max-w-none text-slate-600 dark:text-slate-300">
                <p className="whitespace-pre-wrap">{job.description}</p>
              </div>
            </div>
            
            <a 
              href={job.redirect_url} 
              target="_blank" 
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 text-primary font-medium hover:underline"
            >
              View original posting <ExternalLink size={16} />
            </a>
          </div>

          {/* Action Sidebar */}
          <div className="w-full md:w-80 shrink-0 space-y-6">
            {/* Match Score */}
            <div className="bg-slate-50 dark:bg-slate-800/50 p-6 rounded-xl border border-slate-100 dark:border-slate-800 text-center">
              <p className="text-sm font-medium text-slate-500 uppercase tracking-wider mb-2">Match Score</p>
              <div className="text-5xl font-black text-slate-900 dark:text-white mb-2">
                {job.matchScore}<span className="text-2xl text-slate-400">/100</span>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-400">
                {job.matchScore >= 80 ? 'Excellent match! You should definitely apply.' 
                  : job.matchScore >= 60 ? 'Good match. Highlighting specific skills will help.' 
                  : 'Low match. Consider if this role aligns with your experience.'}
              </p>
            </div>

            {/* Actions */}
            <div className="space-y-3">
              <h3 className="text-sm font-bold tracking-wider text-slate-400 uppercase mb-2">AI Assistant Actions</h3>
              
              <button 
                onClick={() => tailorMutation.mutate()}
                disabled={tailorMutation.isPending || !!tailorMutation.data}
                className="w-full p-4 flex flex-col items-center justify-center gap-2 border-2 border-primary/20 bg-primary/5 hover:bg-primary/10 text-primary rounded-xl transition-colors disabled:opacity-50 disabled:cursor-not-allowed group"
              >
                {tailorMutation.isPending ? (
                  <Loader2 className="animate-spin" size={24} />
                ) : tailorMutation.data ? (
                  <Download size={24} />
                ) : (
                  <FileText size={24} className="group-hover:scale-110 transition-transform" />
                )}
                
                <span className="font-semibold">
                  {tailorMutation.isPending ? 'Generating...' 
                    : tailorMutation.data ? 'Download Tailored CV' 
                    : 'Tailor CV for this job'}
                </span>
                
                {!tailorMutation.data && !tailorMutation.isPending && (
                  <span className="text-xs opacity-80">Creates a custom .docx based on requirements</span>
                )}
              </button>
              
              {tailorMutation.data && (
                <a 
                  href={`http://localhost:4000${tailorMutation.data.downloadUrl}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-full block text-center p-3 bg-primary text-white font-medium rounded-lg hover:bg-primary/90 transition-colors"
                >
                  Click here to download
                </a>
              )}

              <div className="pt-2 border-t border-slate-100 dark:border-slate-800 mt-4">
                <button 
                  onClick={() => draftEmailMutation.mutate()}
                  disabled={draftEmailMutation.isPending || !!draftEmailMutation.data}
                  className="w-full p-4 flex flex-col items-center justify-center gap-2 border-2 border-amber-500/20 bg-amber-500/5 hover:bg-amber-500/10 text-amber-600 rounded-xl transition-colors disabled:opacity-50 disabled:cursor-not-allowed group"
                >
                  {draftEmailMutation.isPending ? (
                    <Loader2 className="animate-spin" size={24} />
                  ) : (
                    <Mail size={24} className="group-hover:scale-110 transition-transform" />
                  )}
                  
                  <span className="font-semibold">
                    {draftEmailMutation.isPending ? 'Drafting...' : 'Draft Cover Email'}
                  </span>
                </button>
              </div>

              {draftEmailMutation.data && (
                <div className="p-4 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 relative group mt-3">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Subject</p>
                  <p className="text-sm font-medium mb-4">{draftEmailMutation.data.subject}</p>
                  
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Body</p>
                  <div className="text-sm whitespace-pre-wrap text-slate-600 dark:text-slate-300">
                    {draftEmailMutation.data.body}
                  </div>
                  
                  <button 
                    onClick={() => navigator.clipboard.writeText(`Subject: ${draftEmailMutation.data.subject}\n\n${draftEmailMutation.data.body}`)}
                    className="mt-4 w-full py-2 bg-white dark:bg-slate-700 border border-slate-300 dark:border-slate-600 rounded-md text-sm font-medium hover:bg-slate-50 transition-colors"
                  >
                    Copy to Clipboard
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
