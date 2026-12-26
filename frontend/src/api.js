import axios from 'axios';

const baseURL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD ? '' : 'http://localhost:8001');

const api = axios.create({
  baseURL,
});

/**
 * Trigger review ingestion for a package name.
 * @param {string} packageName
 * @param {boolean} useDemo
 */
export async function ingestApp(packageName, useDemo = false) {
  const { data } = await api.post('/api/ingest', {
    package_name: packageName,
    use_demo: useDemo,
  });
  return data;
}

/**
 * Retrieve stored reviews for a package, with optional filters.
 * @param {string} packageName
 * @param {object} params  e.g. { sentiment, topic, spam, page, page_size }
 */
export async function getReviews(packageName, params = {}) {
  const { data } = await api.get('/api/reviews', {
    params: { package_name: packageName, ...params },
  });
  return data;
}

/**
 * Get aggregate stats for a package.
 * @param {string} packageName
 */
export async function getStats(packageName) {
  const { data } = await api.get('/api/stats', {
    params: { package_name: packageName },
  });
  return data;
}

/**
 * Check for rating-spike / crash-surge alerts.
 * @param {string} packageName
 */
export async function getAlerts(packageName) {
  const { data } = await api.get('/api/alerts', {
    params: { package_name: packageName },
  });
  return data;
}

/**
 * Generate a draft reply for a review.
 * @param {string|number} reviewId
 * @param {string} language  e.g. 'English','Hindi','Marathi','Hinglish'
 * @param {string} style     e.g. 'Support','Promotional'
 */
export async function generateReply(reviewId, language = 'English', style = 'Support') {
  const { data } = await api.post('/api/replies/generate', {
    review_id: reviewId,
    language,
    style,
  });
  return data;
}

/**
 * Mark a reply as approved.
 * @param {string|number} reviewId
 */
export async function approveReply(reviewId) {
  const { data } = await api.post(`/api/replies/${reviewId}/approve`);
  return data;
}

/**
 * Export all approved replies for a package as JSON.
 * @param {string} packageName
 */
export async function exportReplies(packageName) {
  const { data } = await api.get('/api/replies/export', {
    params: { package_name: packageName },
  });
  return data;
}

/**
 * Compare two apps side-by-side.
 * @param {string} packageA
 * @param {string} packageB
 */
export async function compareCompetitors(packageA, packageB) {
  const { data } = await api.post('/api/competitor/compare', {
    package_a: packageA,
    package_b: packageB,
  });
  return data;
}

/**
 * Generate Play Store release notes and social media draft for a package.
 * @param {string} packageName
 */
export async function generateReleaseNotes(packageName) {
  const { data } = await api.post('/api/release-notes/generate', {
    package_name: packageName,
  });
  return data;
}

/**
 * Ask a natural-language question grounded in stored reviews.
 * @param {string} question
 * @param {string} packageName
 */
export async function chatQuery(question, packageName) {
  const { data } = await api.post('/api/chat/query', {
    question,
    package_name: packageName,
  });
  return data;
}

/**
 * List every package that has been ingested.
 */
export async function listApps() {
  const { data } = await api.get('/api/apps');
  return data;
}

export default api;
