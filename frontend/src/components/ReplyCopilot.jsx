import React, { useEffect, useState, useCallback } from 'react';
import { getReviews, generateReply, approveReply, exportReplies } from '../api.js';

const LANGUAGES = ['English', 'Hindi', 'Marathi', 'Hinglish'];
const STYLES = ['Support', 'Promotional'];

function ReviewReplyRow({ review, packageName }) {
  const [language, setLanguage] = useState('English');
  const [style, setStyle] = useState('Support');
  const [draft, setDraft] = useState(review.reply_text || '');
  const [generating, setGenerating] = useState(false);
  const [approved, setApproved] = useState(review.reply_status === 'approved');
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(null);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    try {
      const data = await generateReply(review.id, language, style);
      setDraft(data.reply_text ?? data.reply ?? data.draft ?? '');
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to generate reply.');
    } finally {
      setGenerating(false);
    }
  }

  async function handleApprove() {
    try {
      await approveReply(review.id);
      setApproved(true);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to approve.');
    }
  }

  async function handleCopy() {
    if (!draft) return;
    await navigator.clipboard.writeText(draft);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div
      className={`border rounded-lg p-4 space-y-3 transition-colors ${
        approved ? 'border-gray-600 bg-gray-900' : 'border-gray-800 bg-gray-950'
      }`}
    >
      {/* Review info */}
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="text-xs text-gray-500">{review.author ?? 'Anonymous'}</span>
          <span className="ml-2 text-xs text-gray-600">
            {review.date ? new Date(review.date).toLocaleDateString() : ''}
          </span>
          <span className="ml-2 text-xs border border-gray-700 rounded px-1.5 py-0.5 text-gray-400">
            {review.sentiment ?? '—'}
          </span>
        </div>
        <div className="text-sm text-gray-400">
          {'★'.repeat(review.rating ?? 0)}{'☆'.repeat(5 - (review.rating ?? 0))}
        </div>
      </div>
      <p className="text-sm text-gray-300 line-clamp-3">{review.text ?? review.content ?? ''}</p>

      {/* Controls */}
      <div className="flex flex-wrap gap-2 items-center">
        <select
          className="bg-black border border-gray-700 rounded px-2 py-1 text-xs text-white"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          {LANGUAGES.map((l) => <option key={l}>{l}</option>)}
        </select>
        <select
          className="bg-black border border-gray-700 rounded px-2 py-1 text-xs text-white"
          value={style}
          onChange={(e) => setStyle(e.target.value)}
        >
          {STYLES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="bg-white text-black text-xs font-semibold px-3 py-1 rounded hover:bg-gray-200 disabled:opacity-50 transition-colors"
        >
          {generating ? 'Generating…' : 'Generate Reply'}
        </button>
      </div>

      {error && <div className="text-red-400 text-xs">{error}</div>}

      {/* Draft textarea */}
      {draft && (
        <div className="space-y-2">
          <textarea
            className="w-full bg-black border border-gray-700 rounded px-3 py-2 text-sm text-white resize-y min-h-[80px] focus:outline-none focus:border-gray-400"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <div className="flex gap-2">
            <button
              onClick={handleCopy}
              className="text-xs border border-gray-600 rounded px-3 py-1 text-gray-300 hover:bg-gray-800 transition-colors"
            >
              {copied ? '✓ Copied' : 'Copy'}
            </button>
            <button
              onClick={handleApprove}
              disabled={approved}
              className="text-xs border border-gray-600 rounded px-3 py-1 text-gray-300 hover:bg-gray-800 disabled:opacity-50 transition-colors"
            >
              {approved ? '✓ Approved' : 'Approve'}
            </button>
          </div>
        </div>
      )}

      {approved && (
        <div className="text-xs text-gray-500">✓ Marked as approved. Post manually in Play Console.</div>
      )}
    </div>
  );
}

export default function ReplyCopilot({ packageName }) {
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);

  const fetchReviews = useCallback(async () => {
    if (!packageName) return;
    setLoading(true);
    try {
      const data = await getReviews(packageName, { page_size: 20 });
      const list = data.reviews ?? data ?? [];
      // Hide reviews whose reply has already been approved; keep drafts editable
      setReviews(list.filter((r) => r.reply_status !== 'approved'));
    } catch {
      // backend may not be running
    } finally {
      setLoading(false);
    }
  }, [packageName]);

  useEffect(() => { fetchReviews(); }, [fetchReviews]);

  async function handleExport() {
    setExporting(true);
    try {
      const data = await exportReplies(packageName);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${packageName}_approved_replies.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      // ignore
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Compliance disclaimer — required */}
      <div className="border border-yellow-700 bg-yellow-950 rounded-lg px-4 py-3 text-yellow-300 text-sm font-medium">
        ⚠ Replies are drafts only. You must manually post in Google Play Console — this app does not post automatically.
      </div>

      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Reply Copilot</h2>
        <button
          onClick={handleExport}
          disabled={exporting || !packageName}
          className="text-sm border border-gray-600 rounded px-3 py-1.5 text-gray-300 hover:bg-gray-800 disabled:opacity-50 transition-colors"
        >
          {exporting ? 'Exporting…' : 'Export All Approved'}
        </button>
      </div>

      {loading && (
        <div className="text-gray-500 text-sm animate-pulse">Loading reviews…</div>
      )}

      {!loading && reviews.length === 0 && (
        <div className="text-gray-600 text-sm py-8 text-center">
          No pending reviews. Fetch reviews first on the Dashboard tab.
        </div>
      )}

      <div className="space-y-3">
        {reviews.map((review) => (
          <ReviewReplyRow key={review.id} review={review} packageName={packageName} />
        ))}
      </div>
    </div>
  );
}
