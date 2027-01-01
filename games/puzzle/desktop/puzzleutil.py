import os
import random

GRID_SIZES = [3, 4, 5]  # Easy (3x3), Medium (4x4), Hard (5x5)
SHUFFLE_MOVES = [60, 140, 260]
SLIDES_DIR = os.path.join("screensaver", "slideshow", "images", "slides")

class PuzzleUtil:
    """ Sliding picture puzzle state, guaranteed-solvable shuffler, and slide discovery """

    def __init__(self, slides_dir=SLIDES_DIR):
        self.slides_dir = slides_dir
        self.image_paths = self._discover_images()
        self.image_idx = 0
        self.difficulty_idx = 0
        self.size = 3
        self.board = list()      # 2D list of tile indices (0 .. size*size - 2), None = empty slot
        self.empty_pos = (2, 2)
        self.moves = 0
        self.is_won = False

    def _discover_images(self):
        if not os.path.isdir(self.slides_dir):
            return list()
        files = sorted(
            f for f in os.listdir(self.slides_dir)
            if f.lower().endswith((".png", ".jpg", ".jpeg")) and os.path.isfile(os.path.join(self.slides_dir, f))
        )
        return [os.path.join(self.slides_dir, f) for f in files]

    def current_image_path(self):
        if not self.image_paths:
            self.image_paths = self._discover_images()
        if not self.image_paths:
            return None
        return self.image_paths[self.image_idx % len(self.image_paths)]

    def next_image(self):
        if not self.image_paths:
            self.image_paths = self._discover_images()
        if self.image_paths:
            self.image_idx = (self.image_idx + 1) % len(self.image_paths)
        self.new_game(self.difficulty_idx)

    def new_game(self, difficulty_idx=None):
        """ Initialize solved board and perform valid random slides so puzzle is 100% solvable """
        if difficulty_idx is not None:
            self.difficulty_idx = difficulty_idx
        self.size = GRID_SIZES[self.difficulty_idx]
        n = self.size

        self.board = [[r * n + c for c in range(n)] for r in range(n)]
        self.board[n - 1][n - 1] = None
        self.empty_pos = (n - 1, n - 1)
        self.moves = 0
        self.is_won = False

        last_dir = None
        steps = SHUFFLE_MOVES[self.difficulty_idx]
        for _ in range(steps):
            er, ec = self.empty_pos
            neighbors = list()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if last_dir and (dr, dc) == (-last_dir[0], -last_dir[1]):
                    continue
                nr, nc = er + dr, ec + dc
                if 0 <= nr < n and 0 <= nc < n:
                    neighbors.append((nr, nc, (dr, dc)))
            nr, nc, d = random.choice(neighbors)
            self.board[er][ec] = self.board[nr][nc]
            self.board[nr][nc] = None
            self.empty_pos = (nr, nc)
            last_dir = d

        # Ensure shuffle didn't accidentally land back on solved state
        if self._check_solved():
            self.new_game(self.difficulty_idx)

    def slide(self, r, c):
        """ Slide tile at (r, c) (or a full row/column segment) into empty slot; returns True if moved """
        if self.is_won:
            return False
        er, ec = self.empty_pos
        if (r, c) == (er, ec):
            return False

        if r == er:
            step = 1 if c > ec else -1
            for col in range(ec, c, step):
                self.board[er][col] = self.board[er][col + step]
            self.board[er][c] = None
            self.empty_pos = (er, c)
            self.moves += 1
        elif c == ec:
            step = 1 if r > er else -1
            for row in range(er, r, step):
                self.board[row][ec] = self.board[row + step][ec]
            self.board[r][ec] = None
            self.empty_pos = (r, ec)
            self.moves += 1
        else:
            return False

        if self._check_solved():
            self.is_won = True
            n = self.size
            self.board[n - 1][n - 1] = n * n - 1
        return True

    def _check_solved(self):
        n = self.size
        for r in range(n):
            for c in range(n):
                if (r, c) == (n - 1, n - 1):
                    continue
                if self.board[r][c] != r * n + c:
                    return False
        return True
