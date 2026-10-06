// Calculate captured pieces and material differences from standard FEN
export function calculateMaterial(fen) {
  if (!fen) {
    return {
      whiteCaptured: [],
      blackCaptured: [],
      whiteDiff: 0,
      blackDiff: 0
    };
  }

  const piecePlacement = fen.split(' ')[0];
  
  const boardCount = {
    p: 0, n: 0, b: 0, r: 0, q: 0,
    P: 0, N: 0, B: 0, R: 0, Q: 0
  };

  for (const ch of piecePlacement) {
    if (boardCount[ch] !== undefined) {
      boardCount[ch]++;
    }
  }

  const initial = {
    p: 8, n: 2, b: 2, r: 2, q: 1,
    P: 8, N: 2, B: 2, R: 2, Q: 1
  };

  const values = { p: 1, n: 3, b: 3, r: 5, q: 9 };
  const pieceOrder = ['q', 'r', 'b', 'n', 'p'];

  const whiteCaptured = [];
  const blackCaptured = [];
  let whiteMaterial = 0;
  let blackMaterial = 0;

  // Pieces captured from Black (captured by White)
  for (const p of pieceOrder) {
    const missingBlack = Math.max(0, initial[p] - boardCount[p]);
    for (let i = 0; i < missingBlack; i++) {
      whiteCaptured.push(p);
    }
    blackMaterial += boardCount[p] * values[p];
  }

  // Pieces captured from White (captured by Black)
  for (const p of pieceOrder) {
    const P = p.toUpperCase();
    const missingWhite = Math.max(0, initial[P] - boardCount[P]);
    for (let i = 0; i < missingWhite; i++) {
      blackCaptured.push(p);
    }
    whiteMaterial += boardCount[P] * values[p];
  }

  const diff = whiteMaterial - blackMaterial;

  return {
    whiteCaptured,
    blackCaptured,
    whiteDiff: diff > 0 ? diff : 0,
    blackDiff: diff < 0 ? Math.abs(diff) : 0
  };
}
