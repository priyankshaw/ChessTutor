import chess
import httpx
from typing import Dict, Any, Optional


def generate_heuristic_explanation(
    board_before: chess.Board,
    board_after: chess.Board,
    played_move: chess.Move,
    best_move_obj: Optional[Dict[str, Any]],
    eval_after_obj: Optional[Dict[str, Any]],
    classification: str,
    opening_info: Optional[Dict[str, str]] = None,
    sacrifice_info: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    from .move_evidence import concrete_explanation
    from .teaching import apply_teaching, legal_line
    from .purpose import add_complete_explanations

    reply = eval_after_obj.get('best_move') if eval_after_obj else None
    # The analyzer avoids a second engine search when the played move is best.
    # Its existing PV still contains the opponent's legal reply and recaptures.
    if not reply:
        line = legal_line(board_before, best_move_obj)
        if len(line) > 1 and line[0]['move'] == played_move:
            reply = {'move_uci': line[1]['move'].uci(), 'pv_san': [step['san'] for step in line[1:]]}
    explanation = concrete_explanation(board_before, played_move, best_move_obj, reply)
    explanation = apply_teaching(board_before, played_move, best_move_obj, reply, classification, explanation)
    line = legal_line(board_after, reply)
    if classification == 'brilliant' and sacrifice_info:
        square = chess.parse_square(sacrifice_info['square'])
        piece = board_after.piece_at(square)
        if piece and piece.color == board_before.turn:
            offer = f"Offers your {chess.piece_name(piece.piece_type)} on {chess.square_name(square)}"
            detail = 'with engine-confirmed compensation.'
            for fact in explanation['played_facts']:
                target = board_after.piece_at(chess.parse_square(fact['squares'][0])) if fact['squares'] else None
                if fact['kind'] == 'new_defense' and target and target.piece_type in (chess.ROOK, chess.QUEEN):
                    detail = fact['text']
                    break
            if len(line) >= 2 and detail == 'with engine-confirmed compensation.':
                from .move_evidence import move_facts
                for fact in move_facts(line[1]['before'], line[1]['move']):
                    if fact['kind'] == 'attack':
                        detail = f"After {line[0]['san']} {line[1]['san']}, {fact['text']}"
                        break
            for acceptance in board_after.legal_moves:
                if acceptance.to_square != square or not board_after.is_capture(acceptance):
                    continue
                accepted = board_after.copy()
                accepted.push(acceptance)
                for answer in accepted.legal_moves:
                    proof = accepted.copy()
                    proof.push(answer)
                    if proof.is_checkmate():
                        detail = f"After {board_after.san(acceptance)}, {accepted.san(answer)} delivers checkmate."
                        explanation['teaching']['comparison_line'] = [board_before.san(played_move), board_after.san(acceptance), accepted.san(answer)]
                        explanation['teaching']['comparison_label'] = 'Test sacrifice acceptance'
                        explanation['teaching']['evidence'].append('This acceptance line is legal; the opponent can decline.')
                        break
                if detail.endswith('delivers checkmate.'):
                    break
            explanation['why_played'] = f"{offer}. {detail}" if detail != 'with engine-confirmed compensation.' else f"{offer} {detail}"
            explanation['what_it_prevents_or_creates'] = explanation['why_played']
            explanation['teaching'].update(theme='Sound sacrifice', label='Why this move',
                                          lesson='Check the strongest defensive reply before offering material.')
    if classification in ('inaccuracy', 'mistake', 'miss', 'blunder') and len(line) > 1:
        final = line[-1]['before'].copy()
        final.push(line[-1]['move'])
        if final.is_checkmate() and final.turn == board_before.turn:
            explanation['why_played'] = f"The engine line {' '.join(step['san'] for step in line)} ends in checkmate."
            explanation['what_it_prevents_or_creates'] = explanation['why_played']
            explanation['teaching']['theme'] = 'Mating attack'
            explanation['teaching']['lesson'] = 'Check the opponent’s forcing checks before taking material.'
    # Keep classification separate from causal claims; facts and legal PVs above
    # provide the evidence rather than a canned assertion of a tactical loss.
    if board_after.is_checkmate():
        explanation['headline'] = f"Checkmate: {board_before.san(played_move)}."
    else:
        best_san = best_move_obj.get('move_san', '') if best_move_obj else ''
        explanation['headline'] = f"{classification.capitalize()}: {board_before.san(played_move)}."
        if best_san and best_san != board_before.san(played_move):
            explanation['headline'] += f" Engine prefers {best_san}."
    teaching = explanation.get('teaching', {})
    explanation['motif'] = teaching.get('theme') or 'Move consequence'
    explanation['proverb'] = teaching.get('lesson', '')
    explanation['proverb_title'] = 'Lesson' if explanation['proverb'] else ''
    explanation['refutation_san'] = [step['san'] for step in explanation.get('refutation_steps', [])]
    return add_complete_explanations(board_before, played_move, best_move_obj, reply, explanation)


async def generate_enhanced_ai_explanation(
    heuristic: Dict[str, Any],
    board_fen: str,
    played_san: str,
    best_san: str,
    classification: str,
    ollama_url: Optional[str] = None,
    ollama_model: Optional[str] = "llama3.2",
    gemini_api_key: Optional[str] = None
) -> Dict[str, Any]:
    """Enriches verified heuristic facts using local Ollama or free Gemini API."""
    prompt = f"""You are a Chess Grandmaster Coach reviewing a student's move.
Move: {played_san}
Classification: {classification}
Engine Best Move: {best_san}
Tactical breakdown: {heuristic.get('why_played', '')}
Best move justification: {heuristic.get('why_best', '')}

Write one short coaching sentence (at most 20 words) using only the verified facts above.
Focus on the main consequence. Omit routine piece movement and defence lists.
Name the affected pieces and squares. Do not invent threats, call a defended piece
lost, or claim a continuation is forced unless checkmate or forced moves are verified.
If the move is sound, describe its specific effect rather than claiming it fails."""

    if ollama_url:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                res = await client.post(
                    f"{ollama_url.rstrip('/')}/api/generate",
                    json={"model": ollama_model or "llama3.2", "prompt": prompt, "stream": False}
                )
                if res.status_code == 200:
                    ai_text = res.json().get("response", "").strip()[:400]
                    if ai_text:
                        heuristic["ai_coach_commentary"] = ai_text
                        return heuristic
        except Exception:
            pass

    if gemini_api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_api_key}"
            async with httpx.AsyncClient(timeout=4.0) as client:
                res = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                if res.status_code == 200:
                    text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()[:400]
                    heuristic["ai_coach_commentary"] = text
                    return heuristic
        except Exception:
            pass

    return heuristic
