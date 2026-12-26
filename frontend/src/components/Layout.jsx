import React from 'react';

const NAV_TABS = [
  { key: 'dashboard', label: 'Dashboard' },
  { key: 'reply', label: 'Reply Copilot' },
  { key: 'competitor', label: 'Competitor' },
  { key: 'release', label: 'Release Notes' },
  { key: 'chat', label: 'Ask Reviews' },
];

export default function Layout({ children, currentTab, onTabChange }) {
  return (
    <div className="min-h-screen bg-black text-white font-sans">
      {/* Top nav bar */}
      <header className="border-b border-gray-800 bg-black sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div>
            <span className="font-bold text-white text-xl tracking-tight">PlayPulse AI</span>
            <span className="ml-2 text-gray-400 text-sm hidden sm:inline">
              — App Review Intelligence &amp; Promotional Reply Copilot
            </span>
          </div>
          <nav className="flex gap-1">
            {NAV_TABS.map((tab) => (
              <button
                key={tab.key}
                onClick={() => onTabChange && onTabChange(tab.key)}
                className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                  currentTab === tab.key
                    ? 'bg-white text-black'
                    : 'text-gray-400 hover:text-white hover:bg-gray-800'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {/* Page content */}
      <main className="max-w-7xl mx-auto px-4 py-6">{children}</main>
    </div>
  );
}
