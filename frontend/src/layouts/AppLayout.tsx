import { useState } from "react";
import { Outlet } from "react-router-dom";

import Header from "../components/Header";
import JobActivity from "../components/JobActivity";
import Sidebar from "../components/Sidebar";

export default function AppLayout() {
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);

  return (
    <div className="min-h-screen bg-ink text-slate-100">
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -left-48 -top-56 h-[520px] w-[520px] rounded-full bg-indigo-600/[0.07] blur-[120px]" />
        <div className="absolute right-0 top-0 h-[360px] w-[360px] rounded-full bg-blue-500/[0.035] blur-[110px]" />
      </div>
      <div className="relative flex min-h-screen">
        <div className="hidden lg:block">
          <Sidebar />
        </div>
        {mobileNavigationOpen && (
          <div className="fixed inset-0 z-40 lg:hidden">
            <button
              type="button"
              className="absolute inset-0 h-full w-full bg-black/60"
              aria-label="Close navigation"
              onClick={() => setMobileNavigationOpen(false)}
            />
            <div className="relative h-full w-72 animate-slide-in">
              <Sidebar onNavigate={() => setMobileNavigationOpen(false)} />
            </div>
          </div>
        )}
        <div className="flex min-w-0 flex-1 flex-col">
          <Header onMenuClick={() => setMobileNavigationOpen(true)} />
          <JobActivity />
          <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-8 sm:px-8 sm:py-10">
            <Outlet />
          </main>
          <footer className="border-t border-line/70 px-5 py-4 text-center text-[10px] text-slate-600 sm:px-8">
            Evalspace <span className="mx-1.5 text-slate-700">·</span> RAG quality, made
            understandable
          </footer>
        </div>
      </div>
    </div>
  );
}
