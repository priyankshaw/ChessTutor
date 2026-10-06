import assert from 'node:assert/strict';
import fs from 'node:fs';
import { Chess } from 'chess.js';
import { buildAnalysisPgn } from '../src/utils/pgn.js';

const original = new Chess();
original.loadPgn(fs.readFileSync('../backend/tests/data/ai_review.pgn', 'utf8'));
const positions = original.history({ verbose: true }).map(move => ({ san: move.san, fen_before: move.before, uci: `${move.from}${move.to}${move.promotion || ''}` }));
const data = { headers: original.header(), positions };
const exported = new Chess();
exported.loadPgn(buildAnalysisPgn(data));
assert.deepEqual(exported.history(), original.history());
assert.equal(exported.header().Result, '0-1');
assert.equal(exported.header().Event, original.header().Event);
assert.equal(exported.history().length, 90);

const variation = { branchIndex: 54, positions: [{ san: 'Qxd4' }] };
const branch = new Chess();
branch.loadPgn(buildAnalysisPgn(data, variation));
assert.equal(branch.history().length, 56);
assert.equal(branch.history().at(-1), 'Qxd4');
assert.equal(branch.header().Result, '*');
assert.equal(original.history().at(-1), 'Rh1#');

const promotion = new Chess('7k/P7/8/8/8/8/8/7K w - - 0 1');
promotion.move('a8=N');
const promoted = new Chess();
promoted.loadPgn(buildAnalysisPgn({ headers: promotion.header(), positions: [{ uci: 'a7a8n' }] }));
assert.equal(promoted.history()[0], 'a8=N');
assert.equal(promoted.header().FEN, '7k/P7/8/8/8/8/8/7K w - - 0 1');
const resigned = new Chess();
resigned.loadPgn(buildAnalysisPgn({ headers: { Result: '0-1' }, positions: positions.slice(0, 2) }));
assert.equal(resigned.header().Result, '0-1');
console.log('PASS: full PGN, headers, checkmate result, independent variation, starting FEN, underpromotion, resignation.');
