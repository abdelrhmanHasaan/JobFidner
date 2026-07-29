import React from 'react';
import { Outlet, Link } from 'react-router-dom';
import { useAuth } from '@/features/auth/AuthContext';
import { FileText, Home, Search, Shield, LogOut } from 'lucide-react';
import { cn } from '@/lib/utils';

export default function AppLayout() {
  const { user, logout } = useAuth();

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950">
      {/* Sidebar */}
      <aside className="w-64 border-r bg-white dark:bg-slate-900 flex flex-col">
        <div className="p-6">
          <h1 className="text-xl font-heading font-bold text-primary">JobFinder</h1>
        </div>
        
        <nav className="flex-1 px-4 space-y-1">
          <NavItem to="/dashboard" icon={<Home size={20} />} label="Dashboard" />
          <NavItem to="/cv/upload" icon={<FileText size={20} />} label="My CVs" />
          <NavItem to="/jobs/search" icon={<Search size={20} />} label="Job Searches" />
          
          {user?.role === 'admin' && (
            <div className="pt-4 mt-4 border-t">
              <NavItem to="/admin" icon={<Shield size={20} />} label="Admin Panel" className="text-amber-600" />
            </div>
          )}
        </nav>

        <div className="p-4 border-t">
          <div className="flex items-center gap-3 px-2 py-3">
            <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold">
              {user?.email[0].toUpperCase()}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate">{user?.email}</p>
              <p className="text-xs text-slate-500 capitalize">{user?.role}</p>
            </div>
          </div>
          <button 
            onClick={logout}
            className="w-full flex items-center gap-2 px-3 py-2 mt-2 text-sm text-slate-600 hover:bg-slate-100 rounded-md transition-colors"
          >
            <LogOut size={16} />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden">
        <header className="h-16 border-b bg-white dark:bg-slate-900 flex items-center px-8">
          {/* Breadcrumbs or top nav could go here */}
        </header>
        <div className="flex-1 overflow-auto p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

function NavItem({ to, icon, label, className }: { to: string, icon: React.ReactNode, label: string, className?: string }) {
  return (
    <Link 
      to={to} 
      className={cn(
        "flex items-center gap-3 px-3 py-2 text-sm font-medium rounded-md text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 transition-colors",
        className
      )}
    >
      {icon}
      {label}
    </Link>
  );
}
