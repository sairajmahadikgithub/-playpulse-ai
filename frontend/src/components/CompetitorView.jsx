import React, { useState } from 'react';
import { compareCompetitors } from '../api.js';

function SentimentBar({ breakdown }) {
  if (!breakdown) return <span className="text-gray-600 text-xs">—</span>;
  const total = (breakdown.positive ?? 0) + (breakdown.neutral ?? 0) + (breakdown.negative ?? 0);
  if (total === 0) return <span className="text-gray-600 text-xs">—</span>;
  const pct = (n) => Math.round(((n ?? 0) / total) * 100);
  return (
    <div className="text-xs text-gray-400 space-y-0.5">
      <div>+ {pct(breakdown.positive)}% &nbsp;○ {pct(breakdown.neutral)}% &nbsp;− {pct(breakdown.negative)}%</div>
    </div>
  );
}

export default function CompetitorView({ packageName }) {
  const [pkgA, setPkgA] = useState(packageName || '');
  const [pkgB, setPkgB] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function handleCompare() {
    if (!pkgA.trim() || !pkgB.trim()) {
      setError('Enter both package names.');
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await compareCompetitors(pkgA.trim(), pkgB.trim());
      setResult(data);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Comparison failed.');
    } finally {
      setLoading(false);
    }
  }

  const appA = result?.app_a;
  const appB = result?.app_b;

  const rows = [
    {
      label: 'Avg Rating',
      a: appA?.avg_rating != null ? appA.avg_rating.toFixed(2) : '—',
      b: appB?.avg_rating != null ? appB.avg_rating.toFixed(2) : '—',
    },
    {
      label: 'Review Count',
      a: appA?.review_count ?? '—',
      b: appB?.review_count ?? '—',
    },
    {
      label: 'Sentiment',
      a: <SentimentBar breakdown={appA?.sentiment_breakdown} />,
      b: <SentimentBar breakdown={appB?.sentiment_breakdown} />,
    },
    {
      label: 'Top Topics',
      a: appA?.top_topics?.join(', ').replace(/_/g, ' ') ?? '—',
      b: appB?.top_topics?.join(', ').replace(/_/g, ' ') ?? '—',
    },
  ];

  return (
    <div className="space-y-5">
      <h2 className="text-lg font-semibold text-white">Competitor Comparison</h2>

      {/* Inputs */}
      <div className="flex flex-col sm:flex-row gap-3">
        <input
          className="flex-1 bg-black border border-gray-700 rounded px-3 py-2 text-white placeholder-gray-500 text-sm focus:outline-none focus:border-gray-400"
          placeholder="App A package name"
          value={pkgA}
          onChange={(e) => setPkgA(e.target.value)}
        />
        <input
          className="flex-1 bg-black border border-gray-700 rounded px-3 py-2 text-white placeholder-gray-500 text-sm focus:outline-none focus:border-gray-400"
          placeholder="App B package name"
          value={pkgB}
          onChange={(e) => setPkgB(e.target.value)}
        />
        <button
          onClick={handleCompare}
          disabled={loading}
          className="bg-white text-black font-semibold px-5 py-2 rounded text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Comparing…' : 'Compare'}
        </button>
      </div>

      {error && <div className="text-red-400 text-sm">{error}</div>}

      {/* Comparison table */}
      {result && (
        <div className="space-y-4">
          <div className="border border-gray-800 rounded-lg overflow-x-auto bg-gray-950">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-800 text-gray-400">
                  <th className="px-4 py-2 text-left w-32">Metric</th>
                  <th className="px-4 py-2 text-left">{pkgA}</th>
                  <th className="px-4 py-2 text-left">{pkgB}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.label} className="border-b border-gray-900">
                    <td className="px-4 py-2 text-gray-500 font-medium">{row.label}</td>
                    <td className="px-4 py-2 text-gray-200">{row.a}</td>
                    <td className="px-4 py-2 text-gray-200">{row.b}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {result.summary && (
            <div className="border border-gray-800 rounded-lg p-4 bg-gray-950">
              <h3 className="text-sm font-medium text-gray-300 mb-2">AI Summary</h3>
              <p className="text-sm text-gray-400 whitespace-pre-wrap">{result.summary}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
