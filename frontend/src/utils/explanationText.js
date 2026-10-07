const PIECES = { K: 'king', Q: 'queen', R: 'rook', B: 'bishop', N: 'knight' };
const MOVE = /^(\.\.\.)?(O-O(?:-O)?|([KQRBN])?([a-h][1-8]|[a-h]|[1-8])?(x)?([a-h][1-8])(?:=([QRBN]))?)([+#])?$/;
const TOKENS = /(?<![\w-])(?:\.\.\.)?(?:O-O(?:-O)?|[KQRBN](?:[a-h][1-8]|[a-h]|[1-8])?x?[a-h][1-8]|[a-h]x[a-h][1-8]|[a-h][1-8])(?:=[QRBN])?[+#]?(?![\w-])/g;

/** Review both sides without calling the opponent's pieces "yours". */
export function explanationForSide(text, color) {
  if (!text) return '';
  const side = color === 'black' ? 'Black' : 'White';
  const opponent = color === 'black' ? 'White' : 'Black';
  return text.replace(/\byour opponent's\b/gi, `${opponent}'s`)
    .replace(/\byour opponent\b/gi, opponent)
    .replace(/\b(?:the )?opponent's\b/gi, `${opponent}'s`)
    .replace(/\b(?:the )?opponent\b/gi, opponent)
    .replace(/\byour\b/gi, `${side}'s`)
    .replace(/\byou have\b/gi, `${side} has`)
    .replace(/\byou are\b/gi, `${side} is`)
    .replace(/\byou play\b/gi, `${side} plays`)
    .replace(/\byou\b/gi, side);
}

/** Read SAN accurately, including captures, disambiguation, promotion and check. */
export function moveInWords(san, capitalize = true) {
  const match = MOVE.exec(san || '');
  if (!match) return san || '';
  const [, black, notation, piece, origin, capture, destination, promotion, check] = match;
  let text;
  if (notation.startsWith('O-O')) text = notation === 'O-O-O' ? 'queenside castling' : 'kingside castling';
  else {
    text = PIECES[piece] || (origin && capture ? `${origin}-pawn` : 'pawn');
    if (piece && origin) text += ` from ${origin}`;
    text += capture ? ` captures on ${destination}` : ` to ${destination}`;
    if (promotion) text += `, promotes to ${PIECES[promotion]}`;
  }
  if (black) text = `Black's ${text}`;
  if (check) text += check === '#' ? ', checkmate' : ', with check';
  return capitalize ? text[0].toUpperCase() + text.slice(1) : text;
}

/** Expand moves in prose while leaving board coordinates and pawn names intact. */
export function explanationInWords(text, enabled = false) {
  if (!enabled || !text) return text || '';
  // Rewrite warning grammar, rather than insert an action label as a subject.
  text = text.replace(/((?:\.\.\.)?[KQRBN]?[a-h]?[1-8]?x[a-h][1-8][+#]?) can capture this (pawn|knight|bishop|rook|queen) on ([a-h][1-8])\./g,
    (warning, san, victim, square) => {
      const move = MOVE.exec(san);
      if (!move) return warning;
      const check = move[8] === '#' ? ', delivering checkmate' : move[8] === '+' ? ', giving check' : '';
      return `Your ${victim} on ${square} can be captured by the opponent's ${PIECES[move[3]] || 'pawn'}${check}.`;
    });
  let previousMoveEnd = -1;
  return text.replace(TOKENS, (token, offset) => {
    const before = text.slice(0, offset);
    const after = text.slice(offset + token.length);
    if (/^[a-h][1-8]$/.test(token)) {
      // Bare e4 can mean a move or a square. Convert only explicit move contexts.
      const start = /^\s*$/.test(before) || /[.!?;:]\s*$/.test(before);
      const context = /\b(?:supports|prepares|play|plays|playing|reply|move|break|allows|prevents|opponent|after|before|with|via|for)\s*$/i.test(before);
      const line = previousMoveEnd >= 0 && /^\s+$/.test(text.slice(previousMoveEnd, offset));
      const square = /^\s+(?:is|are|was|were|pawn|pawns|square|squares)\b/i.test(after);
      if ((!start && !context && !line) || square) return token;
    }
    previousMoveEnd = offset + token.length;
    const startOfSentence = /^\s*$/.test(before) || /[.!?]\s*$/.test(before);
    const move = MOVE.exec(token);
    if (move && !move[2].startsWith('O-O')) {
      const [, black, , piece, origin, capture, destination, promotion, check] = move;
      const name = PIECES[piece] || (origin && capture ? `${origin}-pawn` : 'pawn');
      const owner = black ? `Black's ${name}` : `the ${name}`;
      // "Bg5 clears c1" reads as "Moving the bishop to g5 clears c1".
      if (/^\s+(?:attacks|defends|clears|keeps|removes|opens|develops|makes|controls|reinforces|avoids|adds|puts|takes|recovers|wins|trades|recaptures|completes|prepares|allows|leaves|offers|moves)\b/i.test(after)
          && !promotion && !check) {
        const action = capture ? `capturing on ${destination} with ${owner}` : `moving ${owner} to ${destination}`;
        return startOfSentence ? action[0].toUpperCase() + action.slice(1) : action;
      }
      // Make defensive lines read naturally: "answer a queen check on e1
      // with a rook capture on e1", preserving why the reply matters.
      if (/(?:\ba future|\bwith|\bagainst|\banswer|\bmet by|\bsupports|\bprepares|\ballows|\ballowing)\s*$/i.test(before) && !promotion) {
        if (/\ba future\s*$/i.test(before)) return black ? `move of Black's ${name} to ${destination}` : `${name} move to ${destination}`;
        const action = capture ? `${name} capture on ${destination}` : check ? `${name} ${check === '#' ? 'checkmate' : 'check'} on ${destination}` : `${name} move to ${destination}`;
        return black ? `Black's ${action}` : `a ${action}`;
      }
    }
    return moveInWords(token, startOfSentence);
  });
}
