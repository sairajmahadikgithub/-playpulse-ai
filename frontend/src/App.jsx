import React, { useState } from 'react';
import Layout from './components/Layout.jsx';
import IngestForm from './components/IngestForm.jsx';
import AlertBadge from './components/AlertBadge.jsx';
import ReviewDashboard from './components/ReviewDashboard.jsx';
import ReplyCopilot from './components/ReplyCopilot.jsx';
import CompetitorView from './components/CompetitorView.jsx';
import ReleaseNotes from './components/ReleaseNotes.jsx';
import ChatBot from './components/ChatBot.jsx';

export default function App() {
  const [currentPackage, setCurrentPackage] = useState('');
  const [currentTab, setCurrentTab] = useState('dashboard');

  return (
    <div className="bg-black min-h-screen text-white">
      <Layout currentTab={currentTab} onTabChange={setCurrentTab}>
        {/* Always visible: ingest form */}
        <div className="mb-5">
          <IngestForm
            onIngested={(pkg) => {
              setCurrentPackage(pkg);
              setCurrentTab('dashboard');
            }}
          />
        </div>

        {/* Alert badge (shown once a package is selected) */}
        {currentPackage && (
          <div className="mb-5">
            <AlertBadge packageName={currentPackage} />
          </div>
        )}

        {/* Tab content */}
        {currentPackage ? (
          <>
            {currentTab === 'dashboard' && (
              <ReviewDashboard packageName={currentPackage} />
            )}
            {currentTab === 'reply' && (
              <ReplyCopilot packageName={currentPackage} />
            )}
            {currentTab === 'competitor' && (
              <CompetitorView packageName={currentPackage} />
            )}
            {currentTab === 'release' && (
              <ReleaseNotes packageName={currentPackage} />
            )}
            {currentTab === 'chat' && (
              <ChatBot packageName={currentPackage} />
            )}
          </>
        ) : (
          <div className="text-gray-600 text-sm py-12 text-center">
            Enter a package name or use demo data above to get started.
          </div>
        )}
      </Layout>
    </div>
  );
}
