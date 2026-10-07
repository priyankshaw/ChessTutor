import chess
import httpx
import logging
from typing import Dict, Any, Optional, List
from .tactics import (
    PIECE_NAMES, PIECE_VALUES, square_name,
    get_hanging_pieces, find_forks, find_pins, detect_sacrifice
)
from .classifier import MoveClassification

logger = logging.getLogger(__name__)

from .gm_rules import get_comprehensive_gm_rule

def _generate_legacy_explanation(
    board_before: chess.Board,
    board_after: chess.Board,
    played_move: chess.Move,
    best_move_obj: Optional[Dict[str, Any]],
    eval_after_obj: Optional[Dict[str, Any]],
    classification: str,
    opening_info: Optional[Dict[str, str]] = None,
    sacrifice_info: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Generates authentic, human-like explanations with exact tactical refutations and contextual GM rules.
    """
    player_color = board_before.turn
    enemy_color = not player_color
    player_str = "White" if player_color == chess.WHITE else "Black"
    enemy_str = "Black" if player_color == chess.WHITE else "White"

    played_san = board_before.san(played_move)
    best_san = best_move_obj.get("move_san", "") if best_move_obj else ""
    best_uci = best_move_obj.get("move_uci", "") if best_move_obj else ""
    best_pv = best_move_obj.get("pv_san", []) if best_move_obj else []

    opp_top_move = (eval_after_obj.get("best_move") or {}) if eval_after_obj else {}
    opp_refutation_san = opp_top_move.get("move_san", "")
    opp_refutation_uci = opp_top_move.get("move_uci", "")
    opp_pv = opp_top_move.get("pv_san", [])

    piece_moved = board_before.piece_at(played_move.from_square)
    piece_name = PIECE_NAMES.get(piece_moved.piece_type, "piece") if piece_moved else "piece"
    to_sq_name = square_name(played_move.to_square)

    hanging_pieces = get_hanging_pieces(board_after, player_color)
    enemy_forks = find_forks(board_after, enemy_color)
    pins = find_pins(board_after, player_color)
    is_check = board_after.is_check()

    best_move_details = None
    if best_uci and len(best_uci) >= 4:
        try:
            b_move = chess.Move.from_uci(best_uci)
            b_piece = board_before.piece_at(b_move.from_square)
            b_captured = board_before.piece_at(b_move.to_square)
            best_move_details = {
                "piece": PIECE_NAMES.get(b_piece.piece_type, "piece") if b_piece else "piece",
                "captured": PIECE_NAMES.get(b_captured.piece_type, "") if b_captured else None,
                "to_sq": square_name(b_move.to_square),
                "is_castling": board_before.is_castling(b_move)
            }
        except Exception:
            pass

    # Contextual GM Rule computed from 100+ GM rules catalog
    gm_rule_data = get_comprehensive_gm_rule(
        board_before=board_before,
        board_after=board_after,
        played_move=played_move,
        classification=classification,
        piece_name=piece_name,
        hanging_pieces=hanging_pieces,
        enemy_forks=enemy_forks,
        pins=pins,
        opp_refutation_san=opp_refutation_san
    )
    proverb = gm_rule_data["rule"]
    proverb_title = gm_rule_data["title"]

    # 0. CHECKMATE DELIVERED
    if board_after.is_checkmate():
        return {
            "headline": f"Checkmate! {played_san} delivers checkmate and wins the game!",
            "why_played": f"{played_san} delivers an inescapable checkmate against {enemy_str}'s king.",
            "why_best": "Checkmate is the ultimate objective in chess, terminating the game in immediate victory.",
            "what_it_prevents_or_creates": f"Checkmates {enemy_str}'s king.",
            "refutation_san": [],
            "motif": "Checkmate",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 0.5. FORCED MOVE (➔)
    if classification == MoveClassification.FORCED:
        return {
            "headline": f"Forced Move. {played_san} was your only legal move.",
            "why_played": f"{played_san} was the only legal move available on the board.",
            "why_best": f"With no alternative legal responses, {played_san} was mandatory.",
            "what_it_prevents_or_creates": "Responds to the threat according to the rules of chess.",
            "refutation_san": best_pv[:3],
            "motif": "Forced Response",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 1. BOOK MOVE
    if classification == MoveClassification.BOOK:
        op_name = opening_info.get("name") if opening_info else ""
        op_eco = opening_info.get("eco") if opening_info else ""
        if op_name and op_name != "Custom / Unnamed Opening":
            headline = f"Book Move. {played_san} follows the {op_name} ({op_eco})."
            why_played = f"{played_san} is established theory in the {op_name}, developing actively and contesting central squares."
            motif_str = f"Opening: {op_name}"
        else:
            headline = f"Book Move. {played_san} follows master opening theory."
            why_played = f"{played_san} is recognized opening theory, developing actively and competing for central space."
            motif_str = "Opening Theory"

        return {
            "headline": headline,
            "why_played": why_played,
            "why_best": "Follows standard opening principles: develops pieces with purpose and prepares king safety.",
            "what_it_prevents_or_creates": "Controls vital center squares and maintains piece harmony.",
            "refutation_san": [],
            "motif": motif_str,
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 2. BRILLIANT MOVE (!!)
    if classification == MoveClassification.BRILLIANT:
        pv_str = " ".join(best_pv[:4]) if best_pv else played_san
        sac_piece = piece_name
        sac_sq = to_sq_name
        is_passive = False
        if sacrifice_info and isinstance(sacrifice_info, dict):
            sac_piece = sacrifice_info.get("sacrificed_piece", piece_name)
            sac_sq = sacrifice_info.get("square", to_sq_name)
            is_passive = (sacrifice_info.get("type") == "hanging_piece_sacrifice")

        if is_passive:
            why_played = f"Magnificent tactical vision! You ignored the threat to your {sac_piece} on {sac_sq} to force a decisive breakthrough."
            headline = f"Brilliant! {played_san}!! sacrifices the {sac_piece} on {sac_sq} to unleash a winning attack."
        else:
            why_played = f"Magnificent tactical vision! You offered your {sac_piece} on {sac_sq} to destroy {enemy_str}'s position."
            headline = f"Brilliant! {played_san}!! sacrifices material to force a winning breakthrough."

        return {
            "headline": headline,
            "why_played": why_played,
            "why_best": f"The engine confirms {played_san} is the crushing continuation: {pv_str}.",
            "what_it_prevents_or_creates": f"Converts tactical dominance into a decisive advantage.",
            "refutation_san": best_pv[:5],
            "motif": "Material Sacrifice",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 3. GREAT MOVE (!)
    if classification == MoveClassification.GREAT:
        return {
            "headline": f"Great Move! {played_san}! was the only move that maintains the advantage.",
            "why_played": f"Under pressure, you found the critical resource. Other moves would have conceded the initiative to {enemy_str}.",
            "why_best": f"{played_san} neutralizes {enemy_str}'s threats while keeping your position coordinated and active.",
            "what_it_prevents_or_creates": f"Denies {enemy_str} any tactical counterplay and preserves your winning chances.",
            "refutation_san": best_pv[:4],
            "motif": "Critical Defense",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 4. BEST MOVE (★)
    if classification == MoveClassification.BEST:
        best_desc = []
        if is_check:
            best_desc.append(f"delivers a forcing check")
        if best_move_details and best_move_details["is_castling"]:
            best_desc.append("castles your king to safety and connects your rooks")
        elif best_move_details and best_move_details["captured"]:
            best_desc.append(f"captures the {best_move_details['captured']} on {best_move_details['to_sq']}")
        else:
            best_desc.append(f"activates your {piece_name} to {to_sq_name} with strong positional control")

        reason_str = " and ".join(best_desc)
        return {
            "headline": f"Best Move. {played_san} is the top engine choice.",
            "why_played": f"{played_san} was the most accurate continuation in the position.",
            "why_best": f"This move {reason_str}, maintaining optimal piece synergy.",
            "what_it_prevents_or_creates": f"Restricts {enemy_str}'s active possibilities while consolidating your advantages.",
            "refutation_san": best_pv[:4],
            "motif": "Top Recommendation",
            "proverb": proverb,
            "proverb_title": proverb_title
        }


    # EXCELLENT (✓)
    if classification == MoveClassification.EXCELLENT:
        return {
            "headline": f"Excellent Move. {played_san} is an outstanding choice that maintains your advantage.",
            "why_played": f"{played_san} is practically equal to the top engine recommendation, keeping active control.",
            "why_best": f"The engine marginally preferred {best_san} ({best_san} {' '.join(best_pv[1:3]) if best_pv else ''}), but {played_san} preserves the decisive edge.",
            "what_it_prevents_or_creates": f"Preserves pressure on {enemy_str} and coordinates your pieces effectively.",
            "refutation_san": best_pv[:3],
            "motif": "Positional Precision",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 5. GOOD (✓)
    if classification == MoveClassification.GOOD:
        return {
            "headline": f"Good Move. {played_san} is solid and keeps the position balanced.",
            "why_played": f"{played_san} is a fine, playable move that does not compromise your position.",
            "why_best": f"The engine slightly preferred {best_san} for sharper initiative: {best_san} {' '.join(best_pv[1:3]) if best_pv else ''}.",
            "what_it_prevents_or_creates": f"Maintains defensive integrity, though {best_san} would have applied more dynamic pressure.",
            "refutation_san": best_pv[:3],
            "motif": "Solid Play",
            "proverb": proverb,
            "proverb_title": proverb_title
        }

    # 6. BLUNDER (??), MISTAKE (?), MISS (✕), INACCURACY (?!)
    threat_text = ""
    headline = ""
    motif = "Tactical Concession"

    # Checkmate threat
    if opp_refutation_san.endswith("#"):
        threat_text = f"allows {enemy_str} to immediately deliver checkmate with {opp_refutation_san}."
        headline = f"{classification.capitalize()}: {played_san} allows {opp_refutation_san} checkmate. Engine move was {best_san}."
        motif = "Checkmate Allowed"
    elif hanging_pieces:
        h = hanging_pieces[0]
        opp_dest = ""
        if opp_refutation_uci and len(opp_refutation_uci) >= 4:
            try:
                opp_dest = chess.square_name(chess.Move.from_uci(opp_refutation_uci).to_square)
            except Exception:
                pass

        if opp_dest == h['square']:
            threat_text = f"leaves your {h['piece']} on {h['square']} unprotected. {enemy_str} can capture it with {opp_refutation_san}."
            headline = f"{classification.capitalize()}: {played_san} drops the {h['piece']} on {h['square']}. Best was {best_san}."
        elif opp_refutation_san:
            threat_text = f"overlooks {enemy_str}'s tactical threat: {enemy_str} can play {opp_refutation_san} to seize a decisive advantage."
            headline = f"{classification.capitalize()}: {played_san} allows {opp_refutation_san}. Best was {best_san}."
        else:
            threat_text = f"leaves your {h['piece']} on {h['square']} {h['reason']}."
            headline = f"{classification.capitalize()}: {played_san} leaves {h['piece']} vulnerable. Best was {best_san}."
        motif = "Tactical Concession"
    elif enemy_forks:
        ef = enemy_forks[0]
        targets_str = " and ".join(f"{t['piece']}" for t in ef["targets"][:2])
        threat_text = f"allows {enemy_str} to play a fork with {opp_refutation_san}, attacking your {targets_str}."
        headline = f"{classification.capitalize()}: {played_san} allows {opp_refutation_san} fork. Engine move was {best_san}."
        motif = "Fork Allowed"
    elif pins:
        p = pins[0]
        threat_text = f"walks into an absolute pin: your {p['pinned_piece']} on {p['square']} is pinned to your {p['pinned_to']}."
        headline = f"{classification.capitalize()}: {played_san} walks into a pin on {p['pinned_piece']}. Engine move was {best_san}."
        motif = "Pin Created"
    elif classification == MoveClassification.MISS:
        threat_text = f"misses a tactical win. You had an opportunity to punish {enemy_str}'s oversight, but {played_san} lets them off the hook."
        headline = f"Miss: {played_san} misses a tactical win. Engine move was {best_san}."
        motif = "Missed Tactic"
    else:
        threat_text = f"concedes the initiative and eases the pressure on {enemy_str}."
        headline = f"{classification.capitalize()}: {played_san}. Engine move was {best_san}."
        motif = "Positional Concession"

    best_reason = f"Engine choice was {best_san}."
    if best_move_details:
        if best_move_details["is_castling"]:
            best_reason += " Castling immediately tucks your king to safety and connects your rooks."
        elif best_move_details["captured"]:
            best_reason += f" Capturing the {best_move_details['captured']} on {best_move_details['to_sq']} wins material or equalizes."
        else:
            best_reason += f" Moving the {best_move_details['piece']} to {best_move_details['to_sq']} defends critical squares and maintains piece coordination."
    
    if best_pv:
        best_reason += f" The recommended line was: {' '.join(best_pv[:4])}."

    what_it_prevents = f"Playing {best_san} would have neutralized {enemy_str}'s threats and prevented {threat_text}"

    return {
        "headline": headline,
        "why_played": f"You played {played_san}, which {threat_text}",
        "why_best": best_reason,
        "what_it_prevents_or_creates": what_it_prevents,
        "refutation_san": opp_pv[:4] if opp_pv else ([opp_refutation_san] if opp_refutation_san else []),
        "motif": motif,
        "proverb": proverb,
        "proverb_title": proverb_title
    }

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
    from .teaching import apply_teaching
    from .purpose import add_complete_explanations

    reply = eval_after_obj.get('best_move') if eval_after_obj else None
    explanation = concrete_explanation(board_before, played_move, best_move_obj, reply)
    explanation = apply_teaching(board_before, played_move, best_move_obj, reply, classification, explanation)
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
                    ai_text = res.json().get("response", "").strip()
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
                    text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    heuristic["ai_coach_commentary"] = text
                    return heuristic
        except Exception:
            pass

    return heuristic
