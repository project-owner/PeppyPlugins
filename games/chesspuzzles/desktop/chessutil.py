import base64
import io
import json
import logging
import os
import random
import re
import threading
import urllib.request
import pygame

DAILY_URL = "https://" + "lichess." + "org/api/puzzle/daily"
NEXT_MATE_URLS = [
    "https://" + "lichess." + "org/api/puzzle/next?theme=mateIn1",
    "https://" + "lichess." + "org/api/puzzle/next?theme=mateIn2",
    "https://" + "lichess." + "org/api/puzzle/next?theme=mateIn3",
]

THEME_LABELS = {
    "mateIn1": "Mate in 1",
    "mateIn2": "Mate in 2",
    "mateIn3": "Mate in 3",
    "mate": "Find Checkmate",
    "fork": "Win Material (Fork)",
    "pin": "Win Material (Pin)",
    "skewer": "Win Material (Skewer)",
    "discoveredAttack": "Discovered Attack",
    "sacrifice": "Tactical Sacrifice",
    "backRankMate": "Back Rank Mate",
    "smotheredMate": "Smothered Mate",
    "crushing": "Win Material",
    "advantage": "Gain Advantage",
    "endgame": "Endgame Tactic",
}

PIECE_FILES = {
    "P": "pawn.svg",
    "R": "rook.svg",
    "N": "knight.svg",
    "B": "bishop.svg",
    "Q": "queen.svg",
    "K": "king.svg",
}


def _default_svg_dir():
    """ Resolve <PeppyRoot>/icons/chess directly from <PeppyRoot>/util/chessutil.py """
    util_dir = os.path.abspath(os.path.dirname(__file__))
    peppy_root = os.path.dirname(util_dir)
    candidate = os.path.join(peppy_root, "game", "chesspuzzles", "images", "chess")
    if os.path.isdir(candidate):
        return candidate
    logging.error(f"Chess SVG folder not found at {candidate}, falling back to icons/chess")
    return os.path.join("icons", "chess")


class ChessUtil:
    """ Utility class for fetching, parsing, validating, and rendering Lichess Chess Puzzles """

    def __init__(self, svg_dir=None, cache_size=6):
        self.board = [[""] * 8 for _ in range(8)]
        self.turn = "w"  # 'w' or 'b'
        self.initial_fen = ""
        self.solution = []
        self.move_index = 0
        self.last_move = None  # ((r1, c1), (r2, c2))
        self.is_solved = False
        self.is_wrong = False
        self.puzzle_title = ""

        self.cache_size = max(2, cache_size)
        self._mate_cache = []
        self._daily_cache = None
        self._seen_fens = set()
        self._cache_lock = threading.Lock()
        self._refill_running = False

        self.svg_dir = svg_dir or _default_svg_dir()
        self.svg_templates = {}
        self.colored_svg_cache = {}
        self.svg_base64_cache = {}
        self.piece_cache = {}
        self._load_svg_templates()

    def _load_svg_templates(self):
        """ Load the 6 base SVG files from Peppy/icons/chess """
        if not os.path.isdir(self.svg_dir):
            logging.error(f"Chess SVG directory missing: {self.svg_dir}")
            return

        for kind, filename in PIECE_FILES.items():
            path = os.path.join(self.svg_dir, filename)
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    self.svg_templates[kind] = f.read()
            else:
                logging.error(f"Missing chess SVG file: {path}")

    def get_colored_svg(self, piece):
        """ Return recolored SVG XML string with 0-based padded viewBox for Pygame & Web UI """
        if not piece:
            return ""
        if piece in self.colored_svg_cache:
            return self.colored_svg_cache[piece]

        svg = self.svg_templates.get(piece.upper(), "")
        if not svg:
            return ""

        is_white = piece.isupper()
        fill_hex = "#ffffff" if is_white else "#000000"
        stroke_hex = "#000000" if is_white else "#ffffff"

        # Normalize viewBox to start at (0, 0) with 8% padding via <g transform="translate(pad, pad)">
        vb_match = re.search(
            r'\bviewBox=["\']\s*([+-]?[\d.eE+-]+)[\s,]+([+-]?[\d.eE+-]+)[\s,]+([+-]?[\d.eE+-]+)[\s,]+([+-]?[\d.eE+-]+)\s*["\']',
            svg,
            flags=re.IGNORECASE,
        )
        if vb_match:
            vx, vy, vw, vh = (float(vb_match.group(i)) for i in range(1, 5))
            pad = max(vw, vh) * 0.08
            nvw, nvh = vw + 2 * pad, vh + 2 * pad
            tx, ty = pad - vx, pad - vy

            def _fix_svg_tag(m):
                tag = m.group(0)
                tag = re.sub(r'\s*\bwidth=["\'][^"\']*["\']', '', tag, flags=re.IGNORECASE)
                tag = re.sub(r'\s*\bheight=["\'][^"\']*["\']', '', tag, flags=re.IGNORECASE)
                tag = re.sub(r'\s*\bviewBox=["\'][^"\']*["\']', '', tag, flags=re.IGNORECASE)
                return (
                    tag[:-1]
                    + f' viewBox="0 0 {nvw:.3f} {nvh:.3f}" width="{nvw:.3f}px" height="{nvh:.3f}px">'
                    + f'<g fill="{fill_hex}" transform="translate({tx:.3f},{ty:.3f})">'
                )

            svg = re.sub(r'<svg\b[^>]*>', _fix_svg_tag, svg, count=1, flags=re.IGNORECASE)
            svg = re.sub(r'</svg\s*>', '</g></svg>', svg, count=1, flags=re.IGNORECASE)

        # 0. Ensure every <path> has an explicit fill attribute (SVG defaults to black when omitted)
        def _ensure_path_fill(m):
            tag = m.group(0)
            if not re.search(r'\bfill\s*[:=]', tag, flags=re.IGNORECASE):
                if tag.endswith("/>"):
                    return tag[:-2] + ' fill="__FILL__"/>'
                return tag[:-1] + ' fill="__FILL__">'
            return tag

        svg = re.sub(r'<path\b[^>]*>', _ensure_path_fill, svg, flags=re.IGNORECASE)

        # 1. Replace any non-'none' fill color with placeholder
        svg = re.sub(
            r'(\bfill\s*[:=]\s*["\']?)(?!none\b)(#[0-9a-fA-F]{3,8}|rgb\([^)]+\)|[a-zA-Z]+)(["\';]?)',
            r'\1__FILL__\3',
            svg,
            flags=re.IGNORECASE,
        )
        # 2. Replace any non-'none' stroke color with placeholder
        svg = re.sub(
            r'(\bstroke\s*[:=]\s*["\']?)(?!none\b)(#[0-9a-fA-F]{3,8}|rgb\([^)]+\)|[a-zA-Z]+)(["\';]?)',
            r'\1__STROKE__\3',
            svg,
            flags=re.IGNORECASE,
        )
        # 3. Apply target fill & outline colors
        svg = svg.replace("__FILL__", fill_hex).replace("__STROKE__", stroke_hex)
        self.colored_svg_cache[piece] = svg
        return svg

    def get_piece_svg_base64(self, piece):
        """ Return raw base64-encoded SVG string for Peppy Web UI 'image' components """
        if not piece:
            return ""
        if piece in self.svg_base64_cache:
            return self.svg_base64_cache[piece]

        svg = self.get_colored_svg(piece)
        if not svg:
            return ""

        b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        self.svg_base64_cache[piece] = b64
        return b64

    def get_piece_data_uri(self, piece):
        """ Return a base64 SVG Data URI for direct use in Web UI <img> tags or CSS """
        b64 = self.get_piece_svg_base64(piece)
        if not b64:
            return ""
        return f"data:image/svg+xml;base64,{b64}"

    def get_piece_surface(self, piece, size_px, c_bright=None, c_medium=None, c_dark=None):
        """ Render and cache a crisp Pygame surface from Peppy/icons/chess SVG """
        if not piece:
            return None

        key = (piece, size_px)
        if key in self.piece_cache:
            return self.piece_cache[key]

        svg_str = self.get_colored_svg(piece)
        if not svg_str:
            logging.error(f"Chess SVG not found in {self.svg_dir} for piece '{piece}'")
            return None

        try:
            svg_bytes = io.BytesIO(svg_str.encode("utf-8"))
            surf = pygame.image.load(svg_bytes).convert_alpha()
        except Exception as e:
            logging.error(f"Failed to load chess SVG for {piece}: {e}")
            return None

        orig_w, orig_h = surf.get_size()
        if orig_w <= 0 or orig_h <= 0:
            return None

        scale = size_px / max(orig_w, orig_h)
        target_size = (max(1, int(orig_w * scale)), max(1, int(orig_h * scale)))
        surf = pygame.transform.smoothscale(surf, target_size)

        self.piece_cache[key] = surf
        return surf

    def _extract_lichess_puzzle(self, data):
        """ Extract (fen, solution, goal) tuple from Lichess JSON payload """
        puzzle = data.get("puzzle", {})
        solution = puzzle.get("solution", [])
        fen = puzzle.get("fen")
        themes = puzzle.get("themes", [])
        if fen and solution:
            goal = next((THEME_LABELS[t] for t in themes if t in THEME_LABELS), None)
            if not goal:
                moves_needed = (len(solution) + 1) // 2
                goal = f"Find Checkmate ({moves_needed} {'move' if moves_needed == 1 else 'moves'})"
            return (fen, list(solution), goal)
        return None

    def _parse_lichess_payload(self, data):
        """ Parse Lichess puzzle JSON response and load into board """
        extracted = self._extract_lichess_puzzle(data)
        if extracted:
            fen, solution, goal = extracted
            self.load_fen(fen, solution, goal)
            return True
        return False

    def _fetch_one_online_mate(self):
        """ Fetch a single Mate-in-1/2/3 puzzle from Lichess API; return (fen, solution, goal) or None """
        mate_themes = {"mate", "mateIn1", "mateIn2", "mateIn3"}
        for _ in range(12):
            try:
                url = random.choice(NEXT_MATE_URLS)
                req = urllib.request.Request(
                    url,
                    headers={"Accept": "application/json", "User-Agent": "PeppyPlayer/1.0"},
                )
                with urllib.request.urlopen(req, timeout=4) as resp:
                    data = json.loads(resp.read().decode("utf-8"))

                puzzle = data.get("puzzle", {})
                themes = set(puzzle.get("themes", []))
                solution = puzzle.get("solution", [])
                moves_needed = (len(solution) + 1) // 2

                if (themes & mate_themes) and 1 <= moves_needed <= 3:
                    extracted = self._extract_lichess_puzzle(data)
                    if extracted:
                        with self._cache_lock:
                            if extracted[0] in self._seen_fens:
                                continue
                            self._seen_fens.add(extracted[0])
                        return extracted
            except Exception:
                return None

        return None

    def _refill_mate_cache_worker(self):
        """ Background worker that tops up _mate_cache to cache_size """
        try:
            while True:
                with self._cache_lock:
                    if len(self._mate_cache) >= self.cache_size:
                        break
                item = self._fetch_one_online_mate()
                if not item:
                    break
                with self._cache_lock:
                    if len(self._mate_cache) < self.cache_size:
                        self._mate_cache.append(item)
        finally:
            with self._cache_lock:
                self._refill_running = False

    def trigger_cache_refill(self):
        """ Start background refill thread if cache is not full and no worker is active """
        with self._cache_lock:
            if self._refill_running or len(self._mate_cache) >= self.cache_size:
                return
            self._refill_running = True

        t = threading.Thread(target=self._refill_mate_cache_worker, daemon=True)
        t.start()

    def load_daily_puzzle(self):
        """ Fetch today's puzzle from Lichess API (cached in memory); return True on success """
        if self._daily_cache is not None:
            fen, solution, goal = self._daily_cache
            self.load_fen(fen, solution, goal)
            return True

        try:
            req = urllib.request.Request(
                DAILY_URL,
                headers={"Accept": "application/json", "User-Agent": "PeppyPlayer/1.0"},
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            extracted = self._extract_lichess_puzzle(data)
            if extracted:
                self._daily_cache = extracted
                fen, solution, goal = extracted
                self.load_fen(fen, solution, goal)
                return True
            return False
        except Exception:
            return False

    def load_random_online_mate(self):
        """ Pop a cached Mate-in-1/2/3 puzzle immediately, refilling cache in background """
        cached_item = None
        with self._cache_lock:
            if self._mate_cache:
                cached_item = self._mate_cache.pop(0)

        if cached_item is not None:
            fen, solution, goal = cached_item
            self.load_fen(fen, solution, goal)
            self.trigger_cache_refill()
            return True

        # Cache empty (e.g., initial screen open): fetch 1 synchronously, then fill rest in background
        fresh = self._fetch_one_online_mate()
        if fresh is not None:
            fen, solution, goal = fresh
            self.load_fen(fen, solution, goal)
            self.trigger_cache_refill()
            return True

        return False

    def clear_board(self):
        """ Reset board to empty state when offline """
        self.board = [[""] * 8 for _ in range(8)]
        self.turn = "w"
        self.initial_fen = ""
        self.solution = []
        self.move_index = 0
        self.last_move = None
        self.is_solved = False
        self.is_wrong = False
        self.puzzle_title = ""

    def retry_puzzle(self):
        """ Reset the current puzzle back to its starting position """
        if self.initial_fen:
            self.load_fen(self.initial_fen, list(self.solution), self.puzzle_title)

    def load_fen(self, fen, solution, title=""):
        """ Parse a FEN string and initialize puzzle state """
        self.initial_fen = fen
        self.solution = list(solution)
        self.puzzle_title = title
        self.move_index = 0
        self.last_move = None
        self.is_solved = False
        self.is_wrong = False

        parts = fen.split()
        rows = parts[0].split("/")
        self.turn = parts[1] if len(parts) > 1 else "w"

        self.board = [[""] * 8 for _ in range(8)]
        for r, row_str in enumerate(rows[:8]):
            c = 0
            for ch in row_str:
                if ch.isdigit():
                    c += int(ch)
                elif c < 8:
                    self.board[r][c] = ch
                    c += 1

    def is_player_piece(self, r, c):
        """ Return True if square (r, c) holds a piece belonging to the side to move """
        piece = self.board[r][c]
        if not piece:
            return False
        return piece.isupper() if self.turn == "w" else piece.islower()

    @staticmethod
    def coords_to_uci(r1, c1, r2, c2):
        """ Convert board coordinates (0..7) to UCI string like 'e2e4' """
        files = "abcdefgh"
        return f"{files[c1]}{8 - r1}{files[c2]}{8 - r2}"

    @staticmethod
    def uci_to_coords(uci):
        """ Convert UCI move string like 'e2e4' to ((r1, c1), (r2, c2)) """
        files = "abcdefgh"
        c1 = files.index(uci[0])
        r1 = 8 - int(uci[1])
        c2 = files.index(uci[2])
        r2 = 8 - int(uci[3])
        return (r1, c1), (r2, c2)

    def _apply_uci_move(self, uci):
        """ Move piece on board according to UCI string (handles promotion if present) """
        (r1, c1), (r2, c2) = self.uci_to_coords(uci)
        piece = self.board[r1][c1]
        self.board[r1][c1] = ""
        if len(uci) >= 5:
            promo = uci[4]
            piece = promo.upper() if piece.isupper() else promo.lower()
        self.board[r2][c2] = piece
        self.last_move = ((r1, c1), (r2, c2))

    def try_move(self, r1, c1, r2, c2):
        """ Validate player's move against the puzzle solution

        :return: 'solved', 'correct', or 'wrong'
        """
        if self.is_solved or self.move_index >= len(self.solution):
            return "solved"

        expected_uci = self.solution[self.move_index]
        player_uci = self.coords_to_uci(r1, c1, r2, c2)

        if player_uci == expected_uci[:4]:
            self.is_wrong = False
            self._apply_uci_move(expected_uci)
            self.move_index += 1

            if self.move_index >= len(self.solution):
                self.is_solved = True
                return "solved"

            reply_uci = self.solution[self.move_index]
            self._apply_uci_move(reply_uci)
            self.move_index += 1

            if self.move_index >= len(self.solution):
                self.is_solved = True
                return "solved"

            return "correct"

        self.is_wrong = True
        return "wrong"

    def get_hint_move(self):
        """ Return ((r1, c1), (r2, c2), uci_str) for the next correct move """
        if self.is_solved or self.move_index >= len(self.solution):
            return None
        uci = self.solution[self.move_index]
        (r1, c1), (r2, c2) = self.uci_to_coords(uci)
        return (r1, c1), (r2, c2), uci

    def has_cached_mate(self):
        """ Return True if at least one prefetched mate puzzle is ready in _mate_cache """
        with self._cache_lock:
            return len(self._mate_cache) > 0

    def has_cached_daily(self):
        """ Return True if today's Daily puzzle is already cached in memory """
        return self._daily_cache is not None
