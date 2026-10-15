/** Read real engine progress without exposing an unfinished game to the review. */
export async function readAnalysisResponse(response, onProgress) {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || 'Analysis failed. Please try again.');
  }
  // Older backends and API clients can still exchange the completed JSON review.
  if (!response.headers.get('content-type')?.includes('application/x-ndjson')) return response.json();
  if (!response.body) throw new Error('The analysis connection was interrupted. Please try again.');

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  const consume = line => {
    if (!line.trim()) return;
    let event;
    try { event = JSON.parse(line); }
    catch { throw new Error('The analysis response was interrupted. Please try again.'); }
    if (!event || !['progress', 'complete', 'error', 'heartbeat'].includes(event.type)) {
      throw new Error('The analysis response was incomplete. Please try again.');
    }
    if (event.type === 'error') throw new Error(event.detail || 'Analysis failed. Please try again.');
    if (event.type === 'progress') {
      const { completed_plies, total_plies, completed_moves, total_moves } = event;
      if (![completed_plies, total_plies, completed_moves, total_moves].every(Number.isInteger)
          || total_plies <= 0 || total_moves <= 0 || completed_plies < 0 || completed_plies > total_plies
          || completed_moves < 0 || completed_moves > total_moves) {
        throw new Error('The analysis progress was incomplete. Please try again.');
      }
      onProgress?.({ completed_plies, total_plies, completed_moves, total_moves });
    }
    if (event.type === 'complete') return event.data;
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let newline;
      while ((newline = buffer.indexOf('\n')) >= 0) {
        const result = consume(buffer.slice(0, newline));
        buffer = buffer.slice(newline + 1);
        if (result) return result;
      }
      if (done) {
        const result = consume(buffer);
        if (result) return result;
        throw new Error('The analysis connection ended before your review was ready. Please try again.');
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
