import React, { useEffect, useState, useCallback } from 'react';
import { Chart as ChartJS, ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title } from 'chart.js';
import { Doughnut, Bar } from 'react-chartjs-2';
import { getStats, getReviews } from '../api.js';

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title);

const SENTIMENT_COLORS = {
  positive: '#d1d5db',
  neutral: '#6b7280',
  negative: '#374151',
};

const TOPICS = ['crash', 'ui_ux', 'pricing_ads', 'performance', 'feature_request', 'support'];
const SENTIMENTS = ['positive', 'neutral', 'negative'];

function StarDisplay({ rating }) {
  const stars = Math.round(rating || 0);
  return (
    <span className="text-sm">
      {Array.from({ length: 5 }, (_, i) => (
        <span key={i} className={i < stars ? 'text-white' : 'text-gray-700'}>
          ★
        </span>
      ))}
    </span>
  );
}

function Badge({ value, colorMap }) {
  const color = colorMap?.[value] || 'text-gray-400 border-gray-700';
  return (
    <span className={`text-xs border rounded px-1.5 py-0.5 ${color}`}>{value}</span>
  );
}

const sentimentBadgeColors = {
  positive: 'text-gray-200 border-gray-500',
  neutral: 'text-gray-400 border-gray-600',
  negative: 'text-gray-500 border-gray-700',
};

export default function ReviewDashboard({ packageName }) {
  const [stats, setStats] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ sentiment: '', topic: '', spam: '' });
  const [loading, setLoading] = useState(false);

  const PAGE_SIZE = 10;

  const fetchData = useCallback(async () => {
    if (!packageName) return;
    setLoading(true);
    try {
      const [statsData, reviewsData] = await Promise.all([
        getStats(packageName),
        getReviews(packageName, {
          sentiment: filters.sentiment || undefined,
          topic: filters.topic || undefined,
          spam: filters.spam !== '' ? filters.spam === 'true' : undefined,
          page,
          page_size: PAGE_SIZE,
        }),
      ]);
      setStats(statsData);
      setReviews(reviewsData.reviews ?? reviewsData ?? []);
      setTotal(reviewsData.total ?? (reviewsData.reviews ?? reviewsData ?? []).length);
    } catch (err) {
      // surface the failure so the UI does not silently show stale dashes
      console.error('Dashboard fetch failed:', err?.response?.status ?? err);
    } finally {
      setLoading(false);
    }
  }, [packageName, filters, page]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const sentimentChartData = {
    labels: ['Positive', 'Neutral', 'Negative'],
    datasets: [
      {
        data: [
          (stats?.sentiment_breakdown ?? stats?.by_sentiment)?.positive ?? 0,
          (stats?.sentiment_breakdown ?? stats?.by_sentiment)?.neutral ?? 0,
          (stats?.sentiment_breakdown ?? stats?.by_sentiment)?.negative ?? 0,
        ],
        backgroundColor: ['#d1d5db', '#6b7280', '#374151'],
        borderColor: '#111827',
        borderWidth: 2,
      },
    ],
  };

  const topicLabels = TOPICS;
  const topicSource = stats?.topic_breakdown ?? stats?.by_topic ?? {};
  const topicCounts = topicLabels.map((t) => topicSource?.[t] ?? 0);

  const topicChartData = {
    labels: topicLabels.map((t) => t.replace('_', ' ')),
    datasets: [
      {
        label: 'Reviews',
        data: topicCounts,
        backgroundColor: '#6b7280',
        borderColor: '#9ca3af',
        borderWidth: 1,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    plugins: {
      legend: { labels: { color: '#d1d5db' } },
    },
    scales: {
      x: { ticks: { color: '#9ca3af' }, grid: { color: '#1f2937' } },
      y: { ticks: { color: '#9ca3af' }, grid: { color: '#1f2937' } },
    },
  };

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div className="space-y-6">
      {/* Stat cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          {
            label: 'Total Reviews',
            value: stats?.total_reviews ?? stats?.total ?? '—',
          },
          {
            label: 'Avg Rating',
            value: stats?.avg_rating ? stats.avg_rating.toFixed(2) : stats?.total ? '0.00' : '—',
          },
          { label: 'Spam Flagged', value: stats?.spam_count ?? (stats?.total ? 0 : '—') },
          {
            label: 'Alerts',
            value:
              stats?.alert_count != null
                ? stats.alert_count
                : stats?.alert?.spike_detected != null
                ? stats.alert.spike_detected ? 1 : 0
                : '—',
          },
        ].map((card) => (
          <div key={card.label} className="border border-gray-800 rounded-lg p-4 bg-gray-950">
            <div className="text-2xl font-bold text-white">{card.value}</div>
            <div className="text-xs text-gray-500 mt-1">{card.label}</div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="border border-gray-800 rounded-lg p-4 bg-gray-950">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Sentiment Breakdown</h3>
          <div className="max-h-56 flex justify-center">
            <Doughnut
              data={sentimentChartData}
              options={{
                responsive: true,
                plugins: { legend: { labels: { color: '#d1d5db' } } },
              }}
            />
          </div>
        </div>
        <div className="border border-gray-800 rounded-lg p-4 bg-gray-950">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Topic Distribution</h3>
          <Bar data={topicChartData} options={chartOptions} />
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 items-center">
        <select
          className="bg-black border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none"
          value={filters.sentiment}
          onChange={(e) => { setFilters((f) => ({ ...f, sentiment: e.target.value })); setPage(1); }}
        >
          <option value="">All Sentiments</option>
          {SENTIMENTS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select
          className="bg-black border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none"
          value={filters.topic}
          onChange={(e) => { setFilters((f) => ({ ...f, topic: e.target.value })); setPage(1); }}
        >
          <option value="">All Topics</option>
          {TOPICS.map((t) => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
        </select>
        <select
          className="bg-black border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none"
          value={filters.spam}
          onChange={(e) => { setFilters((f) => ({ ...f, spam: e.target.value })); setPage(1); }}
        >
          <option value="">All (incl. spam)</option>
          <option value="false">Authentic only</option>
          <option value="true">Spam only</option>
        </select>
        {loading && <span className="text-gray-500 text-xs animate-pulse">Loading…</span>}
      </div>

      {/* Reviews table */}
      <div className="border border-gray-800 rounded-lg overflow-x-auto bg-gray-950">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-gray-400 text-left">
              <th className="px-3 py-2">Author</th>
              <th className="px-3 py-2">Rating</th>
              <th className="px-3 py-2">Sentiment</th>
              <th className="px-3 py-2">Topic</th>
              <th className="px-3 py-2">Spam</th>
              <th className="px-3 py-2">Date</th>
              <th className="px-3 py-2">Review</th>
            </tr>
          </thead>
          <tbody>
            {reviews.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-3 py-6 text-center text-gray-600">
                  No reviews to display.
                </td>
              </tr>
            ) : (
              reviews.map((r) => (
                <tr key={r.id} className="border-b border-gray-900 hover:bg-gray-900 transition-colors">
                  <td className="px-3 py-2 text-gray-300 max-w-[8rem] truncate">{r.author ?? '—'}</td>
                  <td className="px-3 py-2"><StarDisplay rating={r.rating} /></td>
                  <td className="px-3 py-2">
                    <Badge value={r.sentiment ?? '—'} colorMap={sentimentBadgeColors} />
                  </td>
                  <td className="px-3 py-2">
                    <span className="text-xs text-gray-400">{r.topic?.replace('_', ' ') ?? '—'}</span>
                  </td>
                  <td className="px-3 py-2">
                    {r.is_spam ? (
                      <span className="text-xs text-gray-500 border border-gray-700 rounded px-1.5 py-0.5">spam</span>
                    ) : (
                      <span className="text-xs text-gray-700">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-gray-500 text-xs whitespace-nowrap">
                    {r.date ? new Date(r.date).toLocaleDateString() : '—'}
                  </td>
                  <td className="px-3 py-2 text-gray-300 max-w-xs">
                    <span className="line-clamp-2">{r.text ?? r.content ?? ''}</span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex gap-2 items-center justify-end text-sm">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="px-3 py-1 rounded border border-gray-700 text-gray-300 disabled:opacity-40 hover:bg-gray-800"
          >
            ← Prev
          </button>
          <span className="text-gray-500">
            {page} / {totalPages}
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1 rounded border border-gray-700 text-gray-300 disabled:opacity-40 hover:bg-gray-800"
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
}
