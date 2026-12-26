import React, { useState } from 'react';
import { generateReleaseNotes } from '../api.js';

function CopyBox({ title, content }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    if (!content) return;
    await navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="border border-gray-800 rounded-lg p-4 bg-gray-950 space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-gray-300">{title}</h3>
        <button
          onClick={handleCopy}
          disabled={!content}
          className="text-xs border border-gray-600 rounded px-2 py-1 text-gray-400 hover:bg-gray-800 disabled:opacity-40 transition-colors"
        >
          {copied ? '✓ Copied' : 'Copy'}
        </button>
      </div>
      {content ? (
        <pre className="text-sm text-gray-300 whitespace-pre-wrap font-sans">{content}</pre>
      ) : (
        <p className="text-gray-600 text-sm">No content generated yet.</p>
      )}
    </div>
  );
}

export default function ReleaseNotes({ packageName }) {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  async function handleGenerate() {
    if (!packageName) return;
    setLoading(true);
    setError(null);
    try {
      const result = await generateReleaseNotes(packageName);
      setData(result);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Generation failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Release Notes &amp; Social Draft</h2>
        <button
          onClick={handleGenerate}
          disabled={loading || !packageName}
          className="bg-white text-black font-semibold px-4 py-2 rounded text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Generating…' : 'Generate'}
        </button>
      </div>

      {error && <div className="text-red-400 text-sm">{error}</div>}

      {data && (
        <div className="space-y-4">
          <CopyBox title="What's New (Play Store)" content={data.release_notes} />
          <CopyBox title="Social Media Draft" content={data.social_draft} />

          {data.source_review_ids?.length > 0 && (
            <div className="text-xs text-gray-600 mt-2">
              <span className="text-gray-500">Sources:</span>{' '}
              {data.source_review_ids.map((id) => (
                <span key={id} className="mr-2 font-mono">[review #{id}]</span>
              ))}
            </div>
          )}

          <p className="text-xs text-gray-600">[Draft — review before posting]</p>
        </div>
      )}

      {!data && !loading && (
        <div className="text-gray-600 text-sm py-8 text-center">
          Click Generate to produce release notes from your top positive reviews.
        </div>
      )}
    </div>
  );
}
