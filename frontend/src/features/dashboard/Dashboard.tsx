import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { Link } from 'react-router-dom';
import { FileText, Plus, Search, Calendar, ChevronRight, Loader2 } from 'lucide-react';
import { useAuth } from '@/features/auth/AuthContext';

export default function Dashboard() {
  const { user } = useAuth();

  const { data: cvs, isLoading: loadingCVs } = useQuery({
    queryKey: ['cvs'],
    queryFn: async () => {
      const { data } = await api.get('/cv');
      return data;
    },
  });

  const { data: searches, isLoading: loadingSearches } = useQuery({
    queryKey: ['searches'],
    queryFn: async () => {
      const { data } = await api.get('/jobs/searches');
      return data;
    },
  });

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-3xl font-heading font-bold text-slate-900 dark:text-white">
          Welcome back, {user?.email.split('@')[0]}
        </h1>
        <p className="text-slate-500 mt-1">Here is an overview of your CVs and job searches.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* CVs Section */}
        <section className="bg-white dark:bg-slate-900 rounded-xl shadow-sm border border-slate-200 dark:border-slate-800 p-6 flex flex-col">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold flex items-center gap-2">
              <FileText className="text-primary" size={20} />
              My Resumes
            </h2>
            <div className="flex gap-2">
              <Link
                to="/cv/create"
                className="text-sm font-medium text-emerald-600 hover:text-emerald-500 bg-emerald-50 dark:bg-emerald-500/10 px-3 py-1.5 rounded-full flex items-center gap-1 transition-colors"
              >
                <Plus size={16} />
                Create with AI
              </Link>
              <Link
                to="/cv/upload"
                className="text-sm font-medium text-primary hover:text-primary/80 bg-primary/10 px-3 py-1.5 rounded-full flex items-center gap-1 transition-colors"
              >
                <Plus size={16} />
                Upload CV
              </Link>
            </div>
          </div>

          {loadingCVs ? (
            <div className="flex-1 flex justify-center items-center py-8 text-slate-400">
              <Loader2 className="animate-spin" size={24} />
            </div>
          ) : cvs?.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center py-8 text-center border-2 border-dashed border-slate-200 dark:border-slate-700 rounded-lg">
              <FileText size={32} className="text-slate-300 mb-3" />
              <p className="text-sm font-medium text-slate-600 dark:text-slate-400">No CVs uploaded yet</p>
              <p className="text-xs text-slate-500 mt-1">Upload your first CV to get started</p>
            </div>
          ) : (
            <div className="space-y-3 flex-1 overflow-auto max-h-80">
              {cvs?.map((cv: any) => (
                <div key={cv.id} className="flex items-center justify-between p-3 rounded-lg border border-slate-100 dark:border-slate-800 hover:border-primary/50 transition-colors group cursor-pointer">
                  <div className="flex items-start gap-3">
                    <div className="p-2 bg-slate-100 dark:bg-slate-800 rounded-md text-slate-500 group-hover:text-primary transition-colors">
                      <FileText size={20} />
                    </div>
                    <div>
                      <p className="font-medium text-sm text-slate-900 dark:text-white line-clamp-1">{cv.original_filename}</p>
                      <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <Calendar size={12} />
                        {new Date(cv.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <ChevronRight size={16} className="text-slate-300 group-hover:text-primary transition-colors" />
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Job Searches Section */}
        <section className="bg-white dark:bg-slate-900 rounded-xl shadow-sm border border-slate-200 dark:border-slate-800 p-6 flex flex-col">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold flex items-center gap-2">
              <Search className="text-amber-500" size={20} />
              Recent Searches
            </h2>
            <Link
              to="/jobs/search"
              className="text-sm font-medium text-amber-600 hover:text-amber-500 bg-amber-50 dark:bg-amber-500/10 px-3 py-1.5 rounded-full flex items-center gap-1 transition-colors"
            >
              <Search size={16} />
              Search Jobs
            </Link>
          </div>

          {loadingSearches ? (
            <div className="flex-1 flex justify-center items-center py-8 text-slate-400">
              <Loader2 className="animate-spin" size={24} />
            </div>
          ) : searches?.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center py-8 text-center border-2 border-dashed border-slate-200 dark:border-slate-700 rounded-lg">
              <Search size={32} className="text-slate-300 mb-3" />
              <p className="text-sm font-medium text-slate-600 dark:text-slate-400">No job searches yet</p>
              <p className="text-xs text-slate-500 mt-1">Start matching your CV with jobs</p>
            </div>
          ) : (
            <div className="space-y-3 flex-1 overflow-auto max-h-80">
              {searches?.map((search: any) => (
                <div key={search.id} className="flex items-center justify-between p-3 rounded-lg border border-slate-100 dark:border-slate-800 hover:border-amber-500/50 transition-colors group cursor-pointer">
                  <div className="flex items-start gap-3">
                    <div className="p-2 bg-slate-100 dark:bg-slate-800 rounded-md text-slate-500 group-hover:text-amber-500 transition-colors">
                      <Search size={20} />
                    </div>
                    <div>
                      <p className="font-medium text-sm text-slate-900 dark:text-white capitalize">{search.keywords} in {search.location}</p>
                      <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <Calendar size={12} />
                        {new Date(search.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <ChevronRight size={16} className="text-slate-300 group-hover:text-amber-500 transition-colors" />
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
