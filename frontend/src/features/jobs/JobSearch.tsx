import { useState, useEffect, memo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { Search, MapPin, Briefcase, Loader2 } from 'lucide-react';
import JobDetailsDialog from './JobDetailsDialog';

export default function JobSearch() {
  const { id } = useParams<{ id: string }>(); // cv_id from URL
  const navigate = useNavigate();
  
  const [selectedCvId, setSelectedCvId] = useState<string>(id || '');
  const [keywords, setKeywords] = useState('');
  const [location, setLocation] = useState('');
  const [remoteOnly, setRemoteOnly] = useState(false);

  // Fetch user CVs for the dropdown if we didn't arrive via /cv/:id/search
  const { data: cvs, isLoading: loadingCvs } = useQuery({
    queryKey: ['cvs'],
    queryFn: async () => {
      const { data } = await api.get('/cv');
      return data;
    },
    enabled: !id,
  });

  // Pre-select the first CV if none is selected and they have CVs
  useEffect(() => {
    if (!id && cvs && cvs.length > 0 && !selectedCvId) {
      setSelectedCvId(cvs[0].id);
    }
  }, [cvs, id, selectedCvId]);

  const searchMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post('/jobs/search', {
        cv_id: selectedCvId,
        keywordsOverride: keywords || null,
        location: location || null,
        remoteOnly: remoteOnly
      });
      return data.jobs;
    },
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCvId) return;
    searchMutation.mutate();
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-heading font-bold text-slate-900 dark:text-white">
          Find Your Next Role
        </h1>
        <p className="text-slate-500 mt-1">
          We match jobs against your CV and score them so you only apply to the best fits.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-sm p-6">
        <form onSubmit={handleSearch} className="space-y-4">
          
          {!id && (
            <div className="mb-4 pb-4 border-b border-slate-100 dark:border-slate-800">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                Select CV to Match Against
              </label>
              {loadingCvs ? (
                <div className="h-10 bg-slate-100 dark:bg-slate-800 rounded-lg animate-pulse" />
              ) : cvs?.length === 0 ? (
                <div className="text-sm text-amber-600 bg-amber-50 p-3 rounded-lg flex items-center justify-between">
                  <span>You need to upload a CV first before searching for jobs.</span>
                  <button 
                    onClick={(e) => { e.preventDefault(); navigate('/cv/upload'); }}
                    className="font-medium hover:underline"
                  >
                    Upload CV
                  </button>
                </div>
              ) : (
                <select
                  value={selectedCvId}
                  onChange={(e) => setSelectedCvId(e.target.value)}
                  className="w-full h-10 px-3 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg focus:ring-2 focus:ring-primary focus:border-primary text-sm"
                  required
                >
                  <option value="" disabled>Select a CV</option>
                  {cvs?.map((cv: any) => (
                    <option key={cv.id} value={cv.id}>
                      {cv.original_filename} (Uploaded {new Date(cv.created_at).toLocaleDateString()})
                    </option>
                  ))}
                </select>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            <div className="md:col-span-5">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                Job Title or Keywords (Optional)
              </label>
              <div className="relative">
                <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                  placeholder="e.g. Frontend Developer"
                  className="w-full h-10 pl-10 pr-4 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg focus:ring-2 focus:ring-primary focus:border-primary text-sm"
                />
              </div>
              <p className="text-xs text-slate-500 mt-1.5">Leave blank to let AI extract keywords from your CV.</p>
            </div>

            <div className="md:col-span-4">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                Location (Optional)
              </label>
              <div className="relative">
                <MapPin size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. London, UK"
                  className="w-full h-10 pl-10 pr-4 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg focus:ring-2 focus:ring-primary focus:border-primary text-sm"
                />
              </div>
            </div>

            <div className="md:col-span-3 flex flex-col justify-end">
              <button
                type="submit"
                disabled={searchMutation.isPending || !selectedCvId}
                className="h-10 w-full bg-primary hover:bg-primary/90 text-white font-medium rounded-lg flex items-center justify-center gap-2 transition-colors disabled:opacity-50"
              >
                {searchMutation.isPending ? (
                  <Loader2 size={18} className="animate-spin" />
                ) : (
                  <>
                    <Search size={18} />
                    Search Jobs
                  </>
                )}
              </button>
            </div>
          </div>
          
          <div className="flex items-center gap-2 pt-2">
            <input 
              type="checkbox" 
              id="remoteOnly" 
              checked={remoteOnly}
              onChange={(e) => setRemoteOnly(e.target.checked)}
              className="w-4 h-4 text-primary bg-slate-100 border-slate-300 rounded focus:ring-primary dark:focus:ring-primary dark:ring-offset-slate-900 focus:ring-2 dark:bg-slate-700 dark:border-slate-600"
            />
            <label htmlFor="remoteOnly" className="text-sm font-medium text-slate-700 dark:text-slate-300">
              Remote only
            </label>
          </div>
        </form>
      </div>

      {searchMutation.isPending && (
        <div className="text-center p-12 text-slate-500">
          <Loader2 className="animate-spin mb-4 mx-auto text-primary" size={40} />
          <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">Analyzing Jobs</h3>
          <p>Our AI is scoring jobs against your CV to find the best matches...</p>
        </div>
      )}

      {searchMutation.data && searchMutation.data.length === 0 && (
        <div className="text-center p-12 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-sm">
          <p className="text-slate-500">No jobs found matching your criteria.</p>
        </div>
      )}

      {searchMutation.data && searchMutation.data.length > 0 && (
        <div className="space-y-6">
          <h2 className="text-xl font-heading font-semibold text-slate-900 dark:text-white">
            Recommended Jobs
          </h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {searchMutation.data.map((job: any) => (
              <JobCard key={job.id} job={job} cvId={selectedCvId} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ⚡ Bolt: Wrapped in React.memo to prevent unnecessary re-renders of expensive JobCard components
// (which include SVG score visualizers) when typing in the search form inputs.
const JobCard = memo(function JobCard({ job, cvId }: { job: any, cvId: string }) {
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  // Score visualization: Teal if >80, Orange if >60, Red otherwise
  const scoreColor = job.matchScore >= 80 
    ? 'text-teal-500' 
    : job.matchScore >= 60 
      ? 'text-amber-500' 
      : 'text-red-500';
      
  const strokeColor = job.matchScore >= 80 
    ? 'stroke-teal-500' 
    : job.matchScore >= 60 
      ? 'stroke-amber-500' 
      : 'stroke-red-500';

  const radius = 24;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (job.matchScore / 100) * circumference;

  return (
    <>
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm hover:shadow-md transition-shadow flex flex-col h-full group">
        <div className="flex items-start justify-between gap-4 mb-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white line-clamp-1">{job.title}</h3>
            <p className="text-slate-600 dark:text-slate-400 font-medium">{job.company?.display_name || 'Unknown Company'}</p>
          </div>
          
          {/* Circular Progress Score */}
          <div className="relative shrink-0 flex items-center justify-center w-16 h-16">
            <svg className="w-full h-full -rotate-90" viewBox="0 0 64 64">
              <circle
                className="stroke-slate-100 dark:stroke-slate-800"
                strokeWidth="6"
                fill="transparent"
                r={radius}
                cx="32"
                cy="32"
              />
              <circle
                className={`${strokeColor} transition-all duration-1000 ease-out`}
                strokeWidth="6"
                strokeLinecap="round"
                fill="transparent"
                r={radius}
                cx="32"
                cy="32"
                style={{ strokeDasharray: circumference, strokeDashoffset }}
              />
            </svg>
            <div className="absolute flex flex-col items-center justify-center">
              <span className={`text-lg font-bold ${scoreColor}`}>{job.matchScore}</span>
            </div>
          </div>
        </div>
        
        <div className="flex flex-wrap gap-2 mb-4 text-sm text-slate-500">
          <div className="flex items-center gap-1">
            <MapPin size={14} />
            {job.location?.display_name || 'Remote'}
          </div>
          <div className="flex items-center gap-1">
            <Briefcase size={14} />
            {job.category?.label || 'Full Time'}
          </div>
        </div>
        
        <p className="text-sm text-slate-600 dark:text-slate-400 line-clamp-3 mb-6 flex-1">
          {job.description}
        </p>
        
        <div className="mt-auto border-t border-slate-100 dark:border-slate-800 pt-4 flex gap-3">
          <a 
            href={job.redirect_url} 
            target="_blank" 
            rel="noopener noreferrer"
            className="flex-1 px-4 py-2 text-sm font-medium text-slate-700 bg-slate-100 dark:bg-slate-800 dark:text-slate-300 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 text-center transition-colors"
          >
            View Listing
          </a>
          <button 
            onClick={() => setIsDialogOpen(true)}
            className="flex-1 px-4 py-2 text-sm font-medium text-white bg-primary hover:bg-primary/90 rounded-lg text-center transition-colors shadow-sm"
          >
            AI Tailor
          </button>
        </div>
      </div>
      
      <JobDetailsDialog 
        job={job} 
        cvId={cvId} 
        isOpen={isDialogOpen} 
        onClose={() => setIsDialogOpen(false)} 
      />
    </>
  );
});
