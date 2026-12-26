import React, { useEffect, useState, useCallback } from 'react';
import { getAlerts } from '../api.js';

export default function AlertBadge({ packageName }) {
  const [alertData, setAlertData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchAlerts = useCallback(async () => {
    if (!packageName) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getAlerts(packageName);
      setAlertData(data);
    } catch (err) {
      setError('Could not fetch alerts');
    } finally {
      setLoading(false);
    }
  }, [packageName]);

  useEffect(() => {
    fetchAlerts();
    const interval = setInterval(fetchAlerts, 60000);
    return () => clearInterval(interval);
  }, [fetchAlerts]);

  if (loading && !alertData) {
    return (
      <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-gray-700 text-gray-400 text-sm">
        <span className="animate-pulse">●</span> Checking alerts…
      </div>
    );
  }

  if (error) {
    return (
      <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-gray-700 text-gray-500 text-sm">
        ⚠ {error}
      </div>
    );
  }

  if (!alertData) return null;

  if (alertData.spike_detected) {
    return (
      <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-red-600 bg-red-950 text-red-400 text-sm font-medium">
        <span>⚠ Alert: Rating spike or crash surge detected</span>
        {alertData.low_star_count != null && (
          <span className="text-red-300">
            ({alertData.low_star_count} low-star ·{' '}
            {alertData.crash_count ?? alertData.crash_mentions ?? 0} crash mentions)
          </span>
        )}
      </div>
    );
  }

  return (
    <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-gray-700 text-gray-400 text-sm">
      <span className="text-green-500">●</span> All clear
    </div>
  );
}
