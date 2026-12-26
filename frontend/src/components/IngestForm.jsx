import React, { useState } from 'react';
import { ingestApp } from '../api.js';

const DEMO_PACKAGE = 'com.demo.playpulse';

const INVALID_INPUT_MSG =
  'Enter a Play Store package name like com.whatsapp, or use Load Demo Dataset';

/**
 * Extract a package name from raw input (Play Store URL -> ?id= param),
 * or validate a plain package name. Returns { pkg } or { error }.
 */
function resolvePackageInput(raw) {
  const text = (raw || '').trim();
  if (!text) return { error: INVALID_INPUT_MSG };

  // Play Store URL: take the ?id= package parameter
  const idMatch = text.match(/[?&]id=([A-Za-z0-9_.]+)/);
  if (idMatch) return { pkg: idMatch[1] };

  // Any other URL / command-like text is not a usable package name
  if (text.includes('://') || /[\s'"\\]/.test(text)) {
    return { error: INVALID_INPUT_MSG };
  }

  if (!/^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$/.test(text)) {
    return { error: INVALID_INPUT_MSG };
  }

  return { pkg: text };
}

export default function IngestForm({ onIngested }) {
  const [packageName, setPackageName] = useState('');
  const [useDemo, setUseDemo] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);

    // Demo mode always targets the bundled demo dataset package
    const resolved = useDemo ? { pkg: DEMO_PACKAGE } : resolvePackageInput(packageName);
    if (resolved.error) {
      setError(resolved.error);
      setResult(null);
      return;
    }

    setLoading(true);
    setResult(null);
    try {
      const data = await ingestApp(resolved.pkg, useDemo);
      setResult(data);
      // Always propagate the CANONICAL package returned by the backend —
      // never the raw input text (which may be a full Play Store URL).
      const canonical = data.package_name || data.package || resolved.pkg;
      onIngested && onIngested(canonical);
    } catch (err) {
      const msg =
        err?.response?.data?.detail || err?.message || 'Failed to fetch reviews.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="border border-gray-800 rounded-lg p-5 bg-gray-950">
      <h2 className="text-lg font-semibold text-white mb-4">Fetch Reviews</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            className="flex-1 bg-black border border-gray-700 rounded px-3 py-2 text-white placeholder-gray-500 text-sm focus:outline-none focus:border-gray-400 disabled:opacity-50"
            placeholder="com.example.app or Play Store URL"
            value={packageName}
            onChange={(e) => setPackageName(e.target.value)}
            disabled={useDemo || loading}
          />
          <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer select-none">
            <input
              type="checkbox"
              className="w-4 h-4 accent-white"
              checked={useDemo}
              onChange={(e) => {
                setUseDemo(e.target.checked);
                setResult(null);
                setError(null);
              }}
            />
            Load Demo Dataset
          </label>
          <button
            type="submit"
            disabled={loading}
            className="bg-white text-black font-semibold px-5 py-2 rounded text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
          >
            {loading ? 'Fetching…' : 'Fetch Reviews'}
          </button>
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-gray-400 text-sm">
            <svg
              className="animate-spin h-4 w-4 text-gray-400"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
              />
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8v8z"
              />
            </svg>
            Fetching reviews…
          </div>
        )}

        {result && (
          <div className="text-green-400 text-sm">
            ✓ Ingested {result.stored ?? result.count ?? result.fetched ?? '?'} reviews
            for {result.package_name ?? result.package ?? '?'} (source: {result.source ?? 'unknown'})
          </div>
        )}

        {error && <div className="text-red-400 text-sm">✗ {error}</div>}
      </form>
    </div>
  );
}
