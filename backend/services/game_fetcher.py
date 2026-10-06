import httpx
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

async def fetch_chesscom_games(username: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Fetches the latest games for a Chess.com player using their free public API."""
    headers = {"User-Agent": "ChessTutor/1.0 (chess tutor analysis software)"}
    username = username.strip().lower()
    
    async with httpx.AsyncClient(headers=headers, timeout=10.0) as client:
        # 1. Fetch archives list
        archives_url = f"https://api.chess.com/pub/player/{username}/games/archives"
        resp = await client.get(archives_url)
        if resp.status_code != 200:
            raise ValueError(f"Could not find Chess.com player '{username}' (Status {resp.status_code})")
        
        archives = resp.json().get("archives", [])
        if not archives:
            return []
        
        # 2. Fetch the latest monthly archive
        latest_archive_url = archives[-1]
        games_resp = await client.get(latest_archive_url)
        if games_resp.status_code != 200:
            return []
            
        raw_games = games_resp.json().get("games", [])
        # Take the most recent games
        recent_games = raw_games[-limit:][::-1]
        
        results = []
        for g in recent_games:
            white_data = g.get("white", {})
            black_data = g.get("black", {})
            results.append({
                "source": "chess.com",
                "id": g.get("url", "").split("/")[-1],
                "url": g.get("url"),
                "white": white_data.get("username", "White"),
                "black": black_data.get("username", "Black"),
                "white_rating": white_data.get("rating"),
                "black_rating": black_data.get("rating"),
                "time_class": g.get("time_class", "blitz"),
                "time_control": g.get("time_control", ""),
                "result": f"{white_data.get('result', '')} - {black_data.get('result', '')}",
                "pgn": g.get("pgn", ""),
                "end_time": g.get("end_time")
            })
            
        return results

async def fetch_lichess_games(username: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Fetches the latest games for a Lichess player using their free public API."""
    headers = {"Accept": "application/x-ndjson", "User-Agent": "ChessTutor/1.0"}
    username = username.strip()
    url = f"https://lichess.org/api/games/user/{username}?max={limit}&pgnInBody=true&moves=true&evals=false"
    
    async with httpx.AsyncClient(headers=headers, timeout=10.0) as client:
        resp = await client.get(url)
        if resp.status_code != 200:
            raise ValueError(f"Could not find Lichess player '{username}' (Status {resp.status_code})")
        
        import json
        lines = resp.text.strip().split("\n")
        results = []
        for line in lines:
            if not line:
                continue
            try:
                g = json.loads(line)
                players = g.get("players", {})
                white_player = players.get("white", {})
                black_player = players.get("black", {})
                
                results.append({
                    "source": "lichess",
                    "id": g.get("id"),
                    "url": f"https://lichess.org/{g.get('id')}",
                    "white": white_player.get("user", {}).get("name", "White"),
                    "black": black_player.get("user", {}).get("name", "Black"),
                    "white_rating": white_player.get("rating"),
                    "black_rating": black_player.get("rating"),
                    "time_class": g.get("speed", "rapid"),
                    "time_control": "",
                    "result": g.get("winner", "draw"),
                    "pgn": g.get("pgn", "")
                })
            except Exception:
                continue
                
        return results
