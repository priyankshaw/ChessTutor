import { Chess } from 'chess.js';

export function buildAnalysisPgn(gameData, variation = null) {
  const positions = gameData?.positions || [];
  const headers = gameData?.headers || {};
  const start = headers.FEN || positions[0]?.fen_before;
  const game = start ? new Chess(start) : new Chess();
  Object.entries(headers).forEach(([key, value]) => {
    if (value != null && key !== 'Result') game.header(key, String(value));
  });
  const line = variation
    ? [...positions.slice(0, variation.branchIndex + 1), ...variation.positions]
    : positions;
  line.forEach(position => {
    if (position.san) game.move(position.san);
    else game.move({ from: position.uci.slice(0, 2), to: position.uci.slice(2, 4), promotion: position.uci[4] });
  });
  const result = game.isCheckmate() ? (game.turn() === 'w' ? '0-1' : '1-0')
    : game.isDraw() ? '1/2-1/2' : variation ? '*' : headers.Result || '*';
  game.header('Result', result);
  return game.pgn({ maxWidth: 80 });
}
