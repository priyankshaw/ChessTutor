import assert from 'node:assert/strict';
import { readAnalysisResponse } from '../src/utils/analysisStream.js';

const packet = { type: 'progress', completed_plies: 6, total_plies: 63, completed_moves: 3, total_moves: 32 };
const review = { headers: { White: 'José' }, positions: ['completed'] };
const encoder = new TextEncoder();
const response = chunks => new Response(new ReadableStream({
  start(controller) { for (const chunk of chunks) controller.enqueue(chunk); controller.close(); },
}), { headers: { 'Content-Type': 'application/x-ndjson' } });
const body = `${JSON.stringify(packet)}\n\n${JSON.stringify({ type: 'heartbeat' })}\n${JSON.stringify({ type: 'complete', data: review })}\n`;
const bytes = encoder.encode(body);
for (const size of [1, 5, 31, bytes.length]) {
  const chunks = [];
  for (let i = 0; i < bytes.length; i += size) chunks.push(bytes.slice(i, i + size));
  const progress = [];
  assert.deepEqual(await readAnalysisResponse(response(chunks), value => progress.push(value)), review);
  assert.deepEqual(progress, [{ completed_plies: 6, total_plies: 63, completed_moves: 3, total_moves: 32 }]);
}
assert.deepEqual(await readAnalysisResponse(Response.json(review)), review, 'Legacy JSON remains compatible');
await assert.rejects(readAnalysisResponse(Response.json({ detail: 'Engine unavailable.' }, { status: 503 })), /Engine unavailable/);
await assert.rejects(readAnalysisResponse(response([encoder.encode(`${JSON.stringify(packet)}\n`)])), /ended before your review was ready/);
await assert.rejects(readAnalysisResponse(response([encoder.encode('{bad\n')])), /interrupted/);
await assert.rejects(readAnalysisResponse(response([encoder.encode('null\n')])), /incomplete/);
await assert.rejects(readAnalysisResponse(response([encoder.encode(`${JSON.stringify({ ...packet, completed_moves: 33 })}\n`)])), /progress was incomplete/);
await assert.rejects(readAnalysisResponse(response([encoder.encode(`${JSON.stringify({ type: 'error', detail: 'Engine stopped.' })}\n`)])), /Engine stopped/);

// Progress must be delivered while the body is still open, not after buffering it.
let open;
let received;
const live = new Response(new ReadableStream({ start(controller) { open = controller; } }), {
  headers: { 'Content-Type': 'application/x-ndjson' },
});
const running = readAnalysisResponse(live, value => { received = value; });
open.enqueue(encoder.encode(`${JSON.stringify(packet)}\n`));
await new Promise(resolve => setTimeout(resolve, 0));
assert.equal(received.completed_moves, 3);
open.enqueue(encoder.encode(JSON.stringify({ type: 'complete', data: review })));
open.close();
assert.deepEqual(await running, review);
console.log('PASS: live progress before completion, fragmented UTF-8 packets, JSON compatibility, stream errors and premature disconnects.');
