import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { Users, FileText, Search, Activity, Zap, Shield, AlertTriangle } from 'lucide-react';

export default function AdminDashboard() {
  const { data: metrics, isLoading } = useQuery({
    queryKey: ['admin', 'metrics'],
    queryFn: async () => {
      const { data } = await api.get('/admin/metrics');
      return data;
    },
    refetchInterval: 30000, // Refresh every 30s
  });

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-heading font-bold text-slate-900 dark:text-white flex items-center gap-3">
          <Shield className="text-amber-500" size={32} />
          Admin Dashboard
        </h1>
        <p className="text-slate-500 mt-1">System health, usage metrics, and LLM token budgets.</p>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="bg-white dark:bg-slate-900 rounded-xl p-6 h-32 animate-pulse border border-slate-200 dark:border-slate-800" />
          ))}
        </div>
      ) : metrics ? (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <MetricCard 
              title="Total Users" 
              value={metrics.users.total} 
              icon={<Users size={24} />} 
              color="text-blue-500" 
              bgColor="bg-blue-500/10" 
            />
            <MetricCard 
              title="Total CVs" 
              value={metrics.cvs.total} 
              icon={<FileText size={24} />} 
              color="text-indigo-500" 
              bgColor="bg-indigo-500/10" 
            />
            <MetricCard 
              title="Total Searches" 
              value={metrics.searches.total} 
              icon={<Search size={24} />} 
              color="text-amber-500" 
              bgColor="bg-amber-500/10" 
            />
            <MetricCard 
              title="Tokens Today" 
              value={metrics.tokens_today.total.toLocaleString()} 
              icon={<Zap size={24} />} 
              color="text-emerald-500" 
              bgColor="bg-emerald-500/10" 
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <section className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
              <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
                <Activity className="text-slate-500" size={20} />
                <h2 className="font-semibold text-slate-900 dark:text-white">API Circuit Breakers</h2>
              </div>
              <div className="p-6 space-y-4">
                <CircuitBreakerStatus name="Anthropic / LLM API" state={metrics.circuit_breakers.anthropic} />
                <CircuitBreakerStatus name="Adzuna Jobs API" state={metrics.circuit_breakers.adzuna} />
              </div>
            </section>

            <section className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
              <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
                <Zap className="text-slate-500" size={20} />
                <h2 className="font-semibold text-slate-900 dark:text-white">Token Usage (Today)</h2>
              </div>
              <div className="p-6">
                <div className="space-y-4">
                  <div className="flex justify-between items-center pb-4 border-b border-slate-100 dark:border-slate-800">
                    <span className="text-slate-500">Input Tokens</span>
                    <span className="font-medium text-slate-900 dark:text-white">{metrics.tokens_today.input.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between items-center pb-4 border-b border-slate-100 dark:border-slate-800">
                    <span className="text-slate-500">Output Tokens</span>
                    <span className="font-medium text-slate-900 dark:text-white">{metrics.tokens_today.output.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="font-semibold text-slate-900 dark:text-white">Total</span>
                    <span className="font-bold text-emerald-600 dark:text-emerald-500">{metrics.tokens_today.total.toLocaleString()}</span>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </>
      ) : (
        <div className="p-12 text-center text-destructive bg-destructive/5 rounded-xl border border-destructive/20">
          <AlertTriangle size={32} className="mx-auto mb-3 opacity-80" />
          <p className="font-medium">Failed to load admin metrics.</p>
        </div>
      )}
    </div>
  );
}

function MetricCard({ title, value, icon, color, bgColor }: { title: string, value: string | number, icon: React.ReactNode, color: string, bgColor: string }) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm flex flex-col justify-between">
      <div className="flex justify-between items-start mb-4">
        <p className="text-sm font-medium text-slate-500">{title}</p>
        <div className={`p-2 rounded-lg ${color} ${bgColor}`}>
          {icon}
        </div>
      </div>
      <h3 className="text-3xl font-black text-slate-900 dark:text-white">{value}</h3>
    </div>
  );
}

function CircuitBreakerStatus({ name, state }: { name: string, state: string }) {
  const isClosed = state === 'closed';
  const isOpen = state === 'open';
  
  return (
    <div className="flex items-center justify-between p-4 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-100 dark:border-slate-700/50">
      <span className="font-medium text-slate-700 dark:text-slate-300">{name}</span>
      <div className="flex items-center gap-2">
        <div className={`w-2 h-2 rounded-full ${isClosed ? 'bg-emerald-500' : isOpen ? 'bg-red-500 animate-pulse' : 'bg-amber-500'}`} />
        <span className={`text-sm font-bold uppercase tracking-wider ${isClosed ? 'text-emerald-600 dark:text-emerald-500' : isOpen ? 'text-red-600 dark:text-red-500' : 'text-amber-600 dark:text-amber-500'}`}>
          {state}
        </span>
      </div>
    </div>
  );
}
