import random

DIFFICULTIES = [
    ("Easy", 8, 8, 10),
    ("Medium", 10, 10, 16),
    ("Hard", 12, 12, 24),
]

class MinesweeperUtil:
    """ Utility class for Minesweeper board generation, flood-fill reveal, and flagging """

    def __init__(self):
        self.difficulty_idx = 0
        self.rows = 8
        self.cols = 8
        self.total_mines = 10
        self.mines = []
        self.adj = []
        self.revealed = []
        self.flagged = []
        self.first_click = True
        self.game_over = False
        self.is_won = False
        self.exploded_cell = None

    def new_game(self, difficulty_idx=None):
        """ Initialize a fresh unmined grid (mines are placed safely on first reveal) """
        if difficulty_idx is not None:
            self.difficulty_idx = difficulty_idx

        _, self.rows, self.cols, self.total_mines = DIFFICULTIES[self.difficulty_idx]
        self.mines = [[False] * self.cols for _ in range(self.rows)]
        self.adj = [[0] * self.cols for _ in range(self.rows)]
        self.revealed = [[False] * self.cols for _ in range(self.rows)]
        self.flagged = [[False] * self.cols for _ in range(self.rows)]
        self.first_click = True
        self.game_over = False
        self.is_won = False
        self.exploded_cell = None

    def _neighbors(self, r, c):
        """ Yield valid neighboring (row, col) coordinates around (r, c) """
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < self.rows and 0 <= nc < self.cols:
                    yield nr, nc

    def _place_mines(self, safe_r, safe_c):
        """ Place mines randomly while keeping (safe_r, safe_c) and its neighbors safe """
        safe_zone = {(safe_r, safe_c)} | set(self._neighbors(safe_r, safe_c))
        candidates = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if (r, c) not in safe_zone
        ]
        for r, c in random.sample(candidates, min(self.total_mines, len(candidates))):
            self.mines[r][c] = True

        for r in range(self.rows):
            for c in range(self.cols):
                if not self.mines[r][c]:
                    self.adj[r][c] = sum(1 for nr, nc in self._neighbors(r, c) if self.mines[nr][nc])

    def flags_remaining(self):
        """ Return remaining unflagged mine count """
        used = sum(sum(1 for f in row if f) for row in self.flagged)
        return self.total_mines - used

    def toggle_flag(self, r, c):
        """ Toggle flag on an unrevealed cell """
        if self.game_over or self.is_won or self.revealed[r][c]:
            return False
        self.flagged[r][c] = not self.flagged[r][c]
        return True

    def reveal(self, r, c):
        """ Reveal cell (r, c); flood-fill empty neighbors and check win/loss """
        if self.game_over or self.is_won or self.flagged[r][c] or self.revealed[r][c]:
            return False

        if self.first_click:
            self._place_mines(r, c)
            self.first_click = False

        if self.mines[r][c]:
            self.revealed[r][c] = True
            self.exploded_cell = (r, c)
            self.game_over = True
            for rr in range(self.rows):
                for cc in range(self.cols):
                    if self.mines[rr][cc]:
                        self.revealed[rr][cc] = True
            return True

        stack = [(r, c)]
        while stack:
            cr, cc = stack.pop()
            if self.revealed[cr][cc] or self.flagged[cr][cc]:
                continue
            self.revealed[cr][cc] = True
            if self.adj[cr][cc] == 0:
                for nr, nc in self._neighbors(cr, cc):
                    if not self.revealed[nr][nc] and not self.flagged[nr][nc]:
                        stack.append((nr, nc))

        self._check_win()
        return True

    def _check_win(self):
        """ Mark game won when all non-mine cells are revealed """
        for r in range(self.rows):
            for c in range(self.cols):
                if not self.mines[r][c] and not self.revealed[r][c]:
                    return False
        self.is_won = True
        for r in range(self.rows):
            for c in range(self.cols):
                if self.mines[r][c]:
                    self.flagged[r][c] = True
        return True
