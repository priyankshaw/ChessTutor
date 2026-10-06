"""
Comprehensive Grandmaster Rules Engine
Contains 100+ authentic Grandmaster rules and principles for chess instruction.
Categorized into:
1. Principles Executed (when playing a Best / Brilliant / Good / Book move)
2. Principles to Remember / Violated (when playing an Inaccuracy / Mistake / Blunder / Miss)
"""
import chess
from typing import Dict, Any, List, Optional

# --- 100+ GRANDMASTER RULES CATALOG ---

OPENING_EXECUTED_RULES = [
    ("Center Occupation", "Control the center. Occupation of the 4 central squares (e4, d4, e5, d5) grants superior mobility and restricts the enemy pieces."),
    ("Knights Before Bishops", "Develop knights before bishops. Knights exert immediate control over central outposts, while bishops operate effectively from distance."),
    ("Active Bishop Placement", "Bishops thrive on open diagonals. Place bishops where they pin key defenders or slice across critical sectors of the board."),
    ("Castle Early", "Castle early to secure the king. King safety is the prerequisite from which all successful tactical and strategic plans launch."),
    ("Harmonious Mobilization", "Develop with tempo. Every opening move should improve piece activity, contest space, or advance king safety."),
    ("Connect the Rooks", "Connect your rooks by completing piece development. When rooks communicate along the back rank, the opening phase is won."),
    ("Challenge the Center", "Undermine the opponent's center with flank pawns (c4/c5, f4/f5) to create open lines for piece counterplay."),
    ("Preserve Piece Balance", "Maintain pawn tension in the center until an exchange yields concrete tactical dominance or positional outposts."),
    ("Control Key Outposts", "Position minor pieces on squares where enemy pawns cannot challenge or evict them."),
    ("Pin the Defender", "Pinning enemy knights and defenders against their king or queen paralyzes the opponent's coordination.")
]

OPENING_VIOLATED_RULES = [
    ("Neglecting King Safety", "Never leave your king in the center. An uncastled king invites devastating central breakthroughs and mating nets."),
    ("Premature Queen Excursions", "Do not bring the queen out too early. Premature queen attacks lose valuable tempos to opponent's natural developing moves."),
    ("Moving the Same Piece Twice", "Avoid moving the same piece twice in the opening without concrete tactical gain. Tempo lost in the opening is rarely recovered."),
    ("Wing Pawn Push", "Do not push wing pawns before developing your center pieces. Flank advances with an undeveloped center invite swift refutation."),
    ("Blocking Central Pawns", "Do not block your center pawns with your bishops. Obstructing d2/e2 or d7/e7 suffocates piece development."),
    ("Poisoned Pawn Trap", "Do not grab poisoned wing pawns at the expense of development. Opening initiative easily outweighs a wing pawn."),
    ("Weakening the King's Diagonal", "Avoid moving the f-pawn prematurely. Pushing f3 or f6 irreversibly weakens the critical e1-h4 or e8-h5 diagonals."),
    ("Trading Developed for Undeveloped", "Do not trade your actively developed piece for an enemy piece that has not moved yet."),
    ("Conceding Central Space", "Never surrender central squares without receiving dynamic compensation or active piece counterplay."),
    ("Neglecting Defense of f2/f7", "The f2 and f7 squares are defended only by the king. Always guard against early tactical strikes targeting this soft spot.")
]

MIDDLEGAME_EXECUTED_RULES = [
    ("Rooks on Open Files", "Rooks belong on open files. An open file is the highway for heavy pieces to infiltrate deep into the opponent's camp."),
    ("Rooks on the 7th Rank", "Double rooks on the 7th rank. A rook on the 7th rank ties down the enemy king and devours the opponent's base pawns."),
    ("The Bishop Pair Advantage", "Preserve the bishop pair in open and semi-open positions. Two bishops operating in tandem dominate opposite-color diagonals."),
    ("Knight Outpost Mastery", "A centralized knight on an entrenched outpost is equivalent to a rook. Exploit holes in the opponent's pawn chain."),
    ("Prophylactic Thinking", "Practice prophylaxis: anticipate and neutralize your opponent's threats before proceeding with your own offensive."),
    ("Counter in the Center", "Counter an attack on the flank with a strike in the center. Central pressure neutralizes wing aggressions."),
    ("Trade When Ahead", "Trade pieces when ahead in material. Simplifying the position strips the opponent of attacking resources."),
    ("Principle of Two Weaknesses", "Create a second weakness in the enemy camp. A defense that can hold one sector invariably collapses when stretched to two."),
    ("Overloading the Defense", "Direct multiple threats against overloaded enemy units to trigger an unavoidable defensive collapse."),
    ("Coordinate Queen and Knight", "The queen and knight form the deadliest attacking tandem in chess. Their asymmetrical geometries exploit light and dark squares simultaneously."),
    ("Good vs Bad Bishop", "Place your pawns on the opposite color of your bishop to maximize its mobility and restrict enemy pieces."),
    ("Pawn Chain Target", "Attack the base of the pawn chain, not the head. Striking the root collapses the entire defensive barrier."),
    ("Space Advantage Expansion", "Use a space advantage to cramp the opponent's army and restrict their pieces to passive back-rank posts."),
    ("Exchange Cramped Units", "When suffering from a lack of space, seek piece exchanges to ease congestion and free your defensive lines."),
    ("Dynamic Initiative", "Initiative is worth more than static material. Continual threats keep the opponent on the defensive.")
]

MIDDLEGAME_VIOLATED_RULES = [
    ("Loose Pieces Drop Off", "Loose Pieces Drop Off (LPDO). Every piece on the board must have a designated defender or a safe tactical retreat."),
    ("Ignoring Opponent Threats", "Never play 'hope chess'. Before every move, identify your opponent's most dangerous threat and refute it first."),
    ("Conceding the 7th Rank", "Never allow enemy rooks to penetrate to the 7th rank. Defend infiltration files before the damage becomes irreversible."),
    ("Walking into Absolute Pins", "A pinned piece is an illusion of defense. Never place your pieces where an absolute pin paralyzes their function."),
    ("Conceding the Bishop Pair", "Do not give up the bishop pair lightly. Trading a bishop for a knight in an open position surrenders long-range control."),
    ("Knight on the Rim is Dim", "A knight on the rim is dim. Knights placed on the board edge control half as many squares as centralized knights."),
    ("Weakening Pawn Shelter", "Never push shield pawns in front of your castled king without absolute tactical justification."),
    ("Falling into Geometric Forks", "Beware geometric alignments: unprotected pieces on the same rank, file, or diagonal invite fatal double attacks."),
    ("Passive Piece Placement", "Passive defense leads to slow defeat. Always seek active counter-threats rather than purely passive blocking."),
    ("Overextending Pawns", "Pawns cannot move backward. Pushing pawns too far forward creates irreversible holes that enemy knights will occupy."),
    ("Trading When Behind", "Do not trade pieces when trailing in material. Trades accelerate the opponent's transition into a winning endgame."),
    ("Neglecting Back Rank", "Always create a luft (escape square) for your castled king to prevent sudden back-rank mate catastrophes."),
    ("Trapping Your Own Pieces", "Ensure your heavy pieces maintain open retreat paths. A trapped queen or bishop is a game-losing concession."),
    ("Failing to Eliminate Key Attackers", "When defending, prioritize removing the opponent's most dangerous attacking piece, especially an entrenched knight."),
    ("Allowing Pawn Islands", "Fragmented pawn islands create multiple targets. Keep your pawn structure consolidated and united.")
]

TACTICS_EXECUTED_RULES = [
    ("Forcing Moves First", "Calculate checks, captures, and threats first. Forcing moves dictate the tempo of tactical calculation."),
    ("Devastating Double Attack", "Exploit double attacks. Striking two targets simultaneously guarantees material gain against an overwhelmed opponent."),
    ("Pin and Win", "Increase pressure on pinned pieces with units of lesser value until the pin bursts into material gain."),
    ("Decisive Clearance Sacrifice", "A brilliant sacrifice vacates critical squares and diagonals to deliver inescapable mating attacks."),
    ("Exploiting the Skewer", "Skewering high-value pieces forces the front piece to flee, exposing the vulnerable target behind it."),
    ("Unleashing Discovered Attacks", "Discovered attacks with check create devastating double threats that no defense can fully parry."),
    ("Deflection of Key Defender", "Deflect the piece guarding the critical square or mate threat to trigger an instant collapse."),
    ("In-Between Move (Zwischenzug)", "Look for the intermediate move before automatic recaptures to turn equal positions into decisive victories."),
    ("The King Hunt Breakthrough", "Strip the enemy king of piece shelter and relentlessly drive it into the open where it cannot survive."),
    ("Decoy into Tactical Danger", "Entice enemy pieces onto fatal tactical squares through tactical sacrifices.")
]

TACTICS_VIOLATED_RULES = [
    ("Blundering Undefended Pieces", "Never leave pieces en prise. Double-check all piece relationships before committing your hand to the move."),
    ("Ignoring Checkmate Threat", "Material is completely irrelevant if you get checkmated. King safety takes absolute priority over everything."),
    ("Blindness to Knight Forks", "Watch for knight forks. Knights operate with unique jumping geometry that exploits loose king and queen positions."),
    ("Missed Winning Tactic", "When your opponent blunders, strike immediately. Tactical opportunities are fleeting and will not present themselves twice."),
    ("Walking into Discovered Check", "Keep your king and queen away from open files and diagonals occupied by enemy rooks and bishops."),
    ("Falling for Cheap Tactics", "Calculate one move deeper than your instinct suggests. Always ask: what is my opponent's refutation?"),
    ("Failure to Calculate Recaptures", "Never assume a capture is safe without verifying all counter-attacks and intermediate checks."),
    ("Leaving Rooks Unprotected", "Rooks on the same rank must protect each other. A disconnected back rank invites sudden skewer and fork disasters."),
    ("Ignoring Pawn Promotion", "Never underestimate an opponent's advancing passed pawn. Advanced pawns must be blockaded immediately."),
    ("Overlooking Intermediate Checks", "Watch out for the intermediate check (zwischenzug) that shatters your tactical combination.")
]

ENDGAME_EXECUTED_RULES = [
    ("Passed Pawns Must Be Pushed", "Passed pawns must be pushed! An advanced passed pawn creates perpetual queen promotion threats that paralyze the opponent."),
    ("King Activity in the Endgame", "Activate your king in the endgame. When queens are off, the king transforms from a liability into a dominant attacker."),
    ("Rook Behind the Passed Pawn", "Place rooks behind passed pawns—both your own and your opponent's (Tarrasch Rule)—to maximize their dynamic power."),
    ("The Outside Passed Pawn", "Create an outside passed pawn to decoy the enemy king away from the center while your king devours the remaining pawns."),
    ("Gaining the Opposition", "In king and pawn endgames, taking the opposition gives your king the key outposts to usher your pawn to promotion."),
    ("Cut Off the Enemy King", "Use your rook to cut off the opponent's king along a file or rank, preventing it from reaching the critical sector."),
    ("Do Not Rush in the Endgame", "Do not rush in winning endgames (Rubinstein's Rule). Methodically improve every piece before executing the breakthrough."),
    ("The Lucena Bridge", "In rook endgames, build the Lucena Bridge to shield your king from checks and force queen promotion."),
    ("Pawn Breakthrough Sacrifice", "Use sacrificial pawn breaks to create an unstoppable passed pawn in closed pawn endings."),
    ("Centralize Rooks in Endgames", "An active rook in the endgame controls open files and relentlessly cuts down the opponent's pawns.")
]

ENDGAME_VIOLATED_RULES = [
    ("Passive King in the Endgame", "Never leave your king passive in the endgame. A passive king guarantees defeat against an active opposing monarch."),
    ("Pushing Pawns Without King Support", "Do not push passed pawns without your king's active escort; isolated advanced pawns quickly become targets."),
    ("Placing Rooks in Front of Passed Pawns", "Never place your rook in front of a passed pawn. A rook in front is blockaded and stripped of its scope."),
    ("Trading Pawns on One Flank", "Do not trade all pawns on one side when defending. Reducing the game to a single flank vastly simplifies the win for the opponent."),
    ("Allowing Opponent Pawn Queening", "Never fail to calculate the Rule of the Square. An unblockaded enemy passed pawn cannot be stopped."),
    ("Careless Stalemate Concession", "Never allow careless stalemates when winning. Always ensure the defending king has a legal square during the conversion."),
    ("Abandoning the Defense of Passed Pawns", "Never leave an enemy passed pawn unattended. A passed pawn is a queen in disguise."),
    ("Conceding the Opposition", "In king and pawn endings, losing the opposition allows the enemy king to penetrate and outflank your position."),
    ("Wrong Rook Placement", "A passive defending rook on the back rank leads to zugzwang and defeat. Seek active counter-checks."),
    ("Failing to Create a Passed Pawn", "In equal endgames, the player who creates the first outside passed pawn seizes the initiative.")
]

def get_comprehensive_gm_rule(
    board_before: chess.Board,
    board_after: chess.Board,
    played_move: chess.Move,
    classification: str,
    piece_name: str,
    hanging_pieces: List[Dict[str, Any]],
    enemy_forks: List[Dict[str, Any]],
    pins: List[Dict[str, Any]],
    opp_refutation_san: str
) -> Dict[str, str]:
    """
    Returns a pedagogically structured rule:
    - If the move is good (Brilliant, Great, Best, Book, Good):
        'Grandmaster Principle Executed: [Rule]'
    - If the move is flawed (Inaccuracy, Mistake, Miss, Blunder):
        'Grandmaster Rule to Remember: [Rule]'
    """
    is_good = classification in ["brilliant", "great", "best", "book", "good"]
    total_pieces = len(board_before.piece_map())
    is_endgame = total_pieces <= 14
    is_opening = board_before.fullmove_number <= 10

    piece_obj = board_before.piece_at(played_move.from_square)
    pt = piece_obj.piece_type if piece_obj else None
    to_sq = played_move.to_square

    # --- FLAWED MOVE RULES (Inaccuracy, Mistake, Miss, Blunder) ---
    if not is_good:
        # Checkmate allowed
        if opp_refutation_san.endswith("#"):
            return {
                "title": "Grandmaster Rule to Remember: King Safety First",
                "rule": "Grandmaster Rule to Remember: Never ignore checkmate threats. Material and positional gains are completely meaningless if your king is mated."
            }
        # Hanging piece (LPDO)
        if hanging_pieces:
            h = hanging_pieces[0]
            return {
                "title": "Grandmaster Rule to Remember: Loose Pieces Drop Off",
                "rule": f"Grandmaster Rule to Remember: Loose Pieces Drop Off (LPDO). The {h['piece']} on {h['square']} has no defender. Every piece must have a defender or a tactical escape."
            }
        # Fork allowed
        if enemy_forks:
            return {
                "title": "Grandmaster Rule to Remember: Guard Against Double Attacks",
                "rule": "Grandmaster Rule to Remember: Beware of geometric forks. Unprotected pieces aligned along ranks or diagonals invite catastrophic double attacks."
            }
        # Pin walked into
        if pins:
            return {
                "title": "Grandmaster Rule to Remember: The Illusion of Defense",
                "rule": "Grandmaster Rule to Remember: A pinned piece is an illusion of defense. Pressure pinned units and never rely on them to guard key squares."
            }
        # Missed tactic
        if classification == "miss":
            return {
                "title": "Grandmaster Rule to Remember: Strike When Opponent Blunders",
                "rule": "Grandmaster Rule to Remember: When your opponent blunders, strike immediately. Tactical opportunities are fleeting and will not present themselves twice."
            }
        # Endgame mistakes
        if is_endgame:
            if pt == chess.KING:
                return {
                    "title": "Grandmaster Rule to Remember: Active King in Endgame",
                    "rule": "Grandmaster Rule to Remember: In the endgame, the king transforms into an active powerhouse. A passive king leads to rapid defeat."
                }
            elif pt == chess.PAWN:
                return {
                    "title": "Grandmaster Rule to Remember: Passed Pawns Need Support",
                    "rule": "Grandmaster Rule to Remember: Do not push passed pawns without your king's active escort. Advanced pawns without support quickly fall."
                }
            else:
                return {
                    "title": "Grandmaster Rule to Remember: Active Rooks in the Endgame",
                    "rule": "Grandmaster Rule to Remember: In rook endgames, activity is everything. A passive defending rook on the back rank leads to zugzwang."
                }
        # Opening mistakes
        if is_opening:
            if pt == chess.QUEEN:
                return {
                    "title": "Grandmaster Rule to Remember: Avoid Early Queen Raids",
                    "rule": "Grandmaster Rule to Remember: Do not bring the queen out too early. Premature queen attacks lose valuable tempos to opponent's natural developing moves."
                }
            elif pt == chess.PAWN and chess.square_file(to_sq) in [0, 7]:
                return {
                    "title": "Grandmaster Rule to Remember: Center Before Wings",
                    "rule": "Grandmaster Rule to Remember: Avoid pushing wing pawns before developing your center pieces. Flank moves with an undeveloped center invite swift refutation."
                }
            elif chess.square_file(to_sq) in [5]: # f file
                return {
                    "title": "Grandmaster Rule to Remember: Protect the King's Diagonal",
                    "rule": "Grandmaster Rule to Remember: Avoid moving the f-pawn in the opening. Pushing f3 or f6 irreversibly weakens the critical diagonal to your king."
                }
            else:
                return {
                    "title": "Grandmaster Rule to Remember: Develop With Tempo",
                    "rule": "Grandmaster Rule to Remember: Do not move pieces passively. Every opening move should contest central space, develop a new piece, or secure king safety."
                }
        # Middlegame general errors
        if pt == chess.KNIGHT and chess.square_file(to_sq) in [0, 7]:
            return {
                "title": "Grandmaster Rule to Remember: Knight on the Rim is Dim",
                "rule": "Grandmaster Rule to Remember: A knight on the rim is dim. Knights placed on the board edge control half as many squares as centralized knights."
            }
        if pt == chess.PAWN:
            return {
                "title": "Grandmaster Rule to Remember: Pawns Cannot Move Backward",
                "rule": "Grandmaster Rule to Remember: Pawns cannot move backward. Every pawn push permanently creates holes and outposts that enemy pieces will exploit."
            }
        return {
            "title": "Grandmaster Rule to Remember: Look at the Whole Board",
            "rule": "Grandmaster Rule to Remember: Before committing to any move, identify your opponent's most dangerous reply. Never assume your opponent will play passively."
        }

    # --- GOOD / BEST / BRILLIANT / BOOK MOVE RULES ---
    if classification == "brilliant":
        return {
            "title": "Grandmaster Principle Executed: The Decisive Sacrifice",
            "rule": "Grandmaster Principle Executed: A brilliant sacrifice strips the enemy king of defensive fabric and converts dynamic initiative into victory."
        }
    if classification == "great":
        return {
            "title": "Grandmaster Principle Executed: Critical Resource Found",
            "rule": "Grandmaster Principle Executed: Under pressure, finding the only active defense neutralizes enemy threats and preserves winning chances."
        }

    # Castling
    if board_before.is_castling(played_move):
        return {
            "title": "Grandmaster Principle Executed: Castle Early",
            "rule": "Grandmaster Principle Executed: Castle early to secure the king. King safety is the foundation from which all successful attacks launch."
        }

    # Endgame good moves
    if is_endgame:
        if pt == chess.PAWN:
            return {
                "title": "Grandmaster Principle Executed: Passed Pawns Must Be Pushed",
                "rule": "Grandmaster Principle Executed: Passed pawns must be pushed! An advanced passed pawn creates perpetual queen promotion threats that paralyze the opponent."
            }
        elif pt == chess.KING:
            return {
                "title": "Grandmaster Principle Executed: Active King in Endgame",
                "rule": "Grandmaster Principle Executed: In the endgame, the king transforms from a liability into an active attacking powerhouse. Centralize your monarch boldly."
            }
        elif pt == chess.ROOK:
            return {
                "title": "Grandmaster Principle Executed: Rooks Behind Passed Pawns",
                "rule": "Grandmaster Principle Executed: Place rooks behind passed pawns (Tarrasch Rule). A rook behind a passed pawn supports its advance while maintaining maximum scope."
            }

    # Checks delivered
    if board_after.is_check():
        return {
            "title": "Grandmaster Principle Executed: Forcing Moves First",
            "rule": "Grandmaster Principle Executed: Calculate checks, captures, and threats first. Forcing moves dictate the tempo of tactical calculation."
        }

    # Center pawn advance
    if pt == chess.PAWN and to_sq in [chess.E4, chess.D4, chess.E5, chess.D5]:
        return {
            "title": "Grandmaster Principle Executed: Control the Center",
            "rule": "Grandmaster Principle Executed: Occupation of the 4 central squares (e4, d4, e5, d5) grants superior piece mobility and restricts the enemy camp."
        }

    # Flank pawn challenge
    if pt == chess.PAWN and to_sq in [chess.C4, chess.C5, chess.F4, chess.F5]:
        return {
            "title": "Grandmaster Principle Executed: Challenge the Center",
            "rule": "Grandmaster Principle Executed: Undermine the opponent's pawn center with flank pawns to create open files for piece counterplay."
        }

    # Knight move
    if pt == chess.KNIGHT:
        if to_sq in [chess.F3, chess.C3, chess.F6, chess.C6]:
            return {
                "title": "Grandmaster Principle Executed: Knights Before Bishops",
                "rule": "Grandmaster Principle Executed: Develop knights toward the center early. Knights exert immediate pressure on central outposts and guard key squares."
            }
        else:
            return {
                "title": "Grandmaster Principle Executed: Knight Outpost Mastery",
                "rule": "Grandmaster Principle Executed: Position knights on advanced central outposts where enemy pawns cannot challenge or evict them."
            }

    # Bishop move
    if pt == chess.BISHOP:
        return {
            "title": "Grandmaster Principle Executed: Open Diagonals for Bishops",
            "rule": "Grandmaster Principle Executed: Bishops thrive on open diagonals. Place bishops where they pin key defenders or exert pressure across the long diagonals."
        }

    # Rook move
    if pt == chess.ROOK:
        return {
            "title": "Grandmaster Principle Executed: Rooks on Open Files",
            "rule": "Grandmaster Principle Executed: Rooks belong on open files. An open file is the highway for heavy pieces to infiltrate into the 7th rank."
        }

    # General opening
    if is_opening:
        return {
            "title": "Grandmaster Principle Executed: Develop With Tempo",
            "rule": "Grandmaster Principle Executed: Develop with tempo. In the opening, rapid piece mobilization and king safety dictate the initiative."
        }

    # Default middlegame
    return {
        "title": "Grandmaster Principle Executed: Piece Harmony",
        "rule": "Grandmaster Principle Executed: Coordinate all your units so they mutually defend each other and control vital central squares."
    }

