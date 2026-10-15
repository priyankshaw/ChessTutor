import assert from 'node:assert/strict';
import { explanationForSide, explanationInWords, moveInWords } from '../src/utils/explanationText.js';

const moves = {
  Nb4: 'Knight to b4',
  Nxb4: 'Knight captures on b4',
  Kxb4: 'King captures on b4',
  Qe1: 'Queen to e1',
  'Qe1#': 'Queen to e1, checkmate',
  'Bxh7+': 'Bishop captures on h7, with check',
  Rxe1: 'Rook captures on e1',
  axb4: 'A-pawn captures on b4',
  h3: 'Pawn to h3',
  Nbd2: 'Knight from b to d2',
  R1e1: 'Rook from 1 to e1',
  Nb1d2: 'Knight from b1 to d2',
  'O-O': 'Kingside castling',
  'O-O-O+': 'Queenside castling, with check',
  'a8=N': 'Pawn to a8, promotes to knight',
  'bxa8=Q+': 'B-pawn captures on a8, promotes to queen, with check',
  '...Bg4': "Black's bishop to g4",
};
for (const [san, words] of Object.entries(moves)) assert.equal(moveInWords(san), words, san);
const read = text => explanationInWords(text, true);
assert.equal(read('Qxb7 recovers a pawn.'), 'Capturing on b7 with the queen recovers a pawn.');
assert.equal(read('Nxe6 wins a pawn.'), 'Capturing on e6 with the knight wins a pawn.');
assert.equal(read('Adds a defender to your pawn on d4 against the knight on c6.'), 'Adds a defender to your pawn on d4 against the knight on c6.');
assert.equal(read('Guards g4 against a future bishop attack on your knight on f3.'), 'Guards g4 against a future bishop attack on your knight on f3.');
assert.equal(read('Advances the passed a-pawn toward promotion on a8.'), 'Advances the passed a-pawn toward promotion on a8.');
assert.equal(read('Bg5 clears c1, letting your rook on a1 answer Qe1+ with Rxe1.'), 'Moving the bishop to g5 clears c1, letting your rook on a1 answer a queen check on e1 with a rook capture on e1.');
assert.equal(read('Supports e4: a pawn advancing to e4 would be defended by the knight on c3.'), 'Supports a pawn move to e4: a pawn advancing to e4 would be defended by the knight on c3.');
assert.equal(read('Engine reply: e5. Attacks the pawn on d4.'), 'Engine reply: pawn to e5. Attacks the pawn on d4.');
assert.equal(read('Controls g4 and h5. The g2 pawn shields the king on g1.'), 'Controls g4 and h5. The g2 pawn shields the king on g1.');
assert.equal(read('The f6-knight still guards e4.'), 'The f6-knight still guards e4.');
assert.equal(read('Allows Nxe6 after the bishop exchange, forking your queen and rook.'), 'Allows a knight capture on e6 after the bishop exchange, forking your queen and rook.');
assert.equal(read('e4 is attacked; d5 is defended.'), 'e4 is attacked; d5 is defended.');
assert.equal(read('Nxd3 can capture this knight on d3.'), "Your knight on d3 can be captured by the opponent's knight.");
assert.equal(read('Nxd3+ can capture this bishop on d3.'), "Your bishop on d3 can be captured by the opponent's knight, giving check.");
assert.equal(read('Controls g4 to discourage a future ...Bg4 against your knight on f3.'), "Controls g4 to discourage a future move of Black's bishop to g4 against your knight on f3.");
assert.equal(read('h3 d6 O-O Bg4 hxg4 is a legal illustration.'), 'Pawn to h3 pawn to d6 kingside castling bishop to g4 h-pawn captures on g4 is a legal illustration.');
assert.equal(read('bxa8=N+ promotes with check.'), 'B-pawn captures on a8, promotes to knight, with check promotes with check.');
assert.equal(explanationInWords('Nxd3 can capture this knight on d3.', false), 'Nxd3 can capture this knight on d3.');
assert.equal(explanationForSide('Your knight stays on f6 to defend h7 against your opponent.', 'black'), "Black's knight stays on f6 to defend h7 against White.");
assert.equal(explanationForSide("Adds a defender to your pawn on d4 against the opponent's knight on c6.", 'white'), "Adds a defender to White's pawn on d4 against Black's knight on c6.");
assert.equal(explanationForSide('You have two attackers; you are safe; you play h3.', 'black'), 'Black has two attackers; Black is safe; Black plays h3.');
assert.equal(explanationForSide(read('Nxd3+ can capture this bishop on d3.'), 'black'), "Black's bishop on d3 can be captured by White's knight, giving check.");
console.log('PASS: king/knight distinction, captures, quiet moves, promotions, castling, disambiguation; board coordinates and pawn labels preserved.');
