import random

DIFFICULTIES = [
    ("Easy", 34),
    ("Medium", 44),
    ("Hard", 54),
]

class SudokuUtil:
    """ Utility class for Sudoku board generation, validation, and hints """

    def __init__(self):
        self.difficulty_idx = 0
        self.solved_grid = [[0] * 9 for _ in range(9)]
        self.puzzle_grid = [[0] * 9 for _ in range(9)]
        self.user_grid = [[0] * 9 for _ in range(9)]
        self.is_solved = False

    def new_game(self, difficulty_idx=None):
        """ Generate a fresh valid Sudoku board and mask cells by difficulty

        :param difficulty_idx: optional difficulty index (0=Easy, 1=Medium, 2=Hard)
        :return: (row, col) tuple of the first empty cell
        """
        if difficulty_idx is not None:
            self.difficulty_idx = difficulty_idx

        base = 3
        side = base * base

        def pattern(r, c):
            return (base * (r % base) + r // base + c) % side

        def shuffle(s):
            return random.sample(s, len(s))

        r_base = range(base)
        rows = [g * base + r for g in shuffle(r_base) for r in shuffle(r_base)]
        cols = [g * base + c for g in shuffle(r_base) for c in shuffle(r_base)]
        nums = shuffle(range(1, side + 1))

        self.solved_grid = [[nums[pattern(r, c)] for c in cols] for r in rows]
        self.puzzle_grid = [row[:] for row in self.solved_grid]

        empties = DIFFICULTIES[self.difficulty_idx][1]
        for pos in random.sample(range(side * side), empties):
            self.puzzle_grid[pos // side][pos % side] = 0

        self.user_grid = [row[:] for row in self.puzzle_grid]
        self.is_solved = False

        for r in range(9):
            for c in range(9):
                if self.puzzle_grid[r][c] == 0:
                    return (r, c)
        return (0, 0)

    def is_fixed(self, r, c):
        """ Return True if cell (r, c) is a fixed starting clue """
        return self.puzzle_grid[r][c] != 0

    def place_number(self, r, c, num):
        """ Enter or clear a number at (r, c) if not a fixed clue

        :return: True if the board was updated
        """
        if self.is_fixed(r, c):
            return False
        self.user_grid[r][c] = num
        self.check_solved()
        return True

    def get_hint(self, selected):
        """ Fill selected cell if empty, otherwise pick and fill another empty cell

        :param selected: current (row, col) selection
        :return: (row, col) tuple of the hinted cell, or None if no empty cells remain
        """
        r, c = selected
        if self.is_fixed(r, c) or self.user_grid[r][c] != 0:
            empty_cells = [
                (rr, cc)
                for rr in range(9)
                for cc in range(9)
                if not self.is_fixed(rr, cc) and self.user_grid[rr][cc] == 0
            ]
            if not empty_cells:
                return None
            r, c = random.choice(empty_cells)

        self.user_grid[r][c] = self.solved_grid[r][c]
        self.check_solved()
        return (r, c)

    def has_conflict(self, r, c, val):
        """ Check if value at (r, c) violates Sudoku row, column, or 3x3 box rules """
        if val == 0:
            return False
        for i in range(9):
            if i != c and self.user_grid[r][i] == val:
                return True
            if i != r and self.user_grid[i][c] == val:
                return True
        br, bc = (r // 3) * 3, (c // 3) * 3
        for i in range(br, br + 3):
            for j in range(bc, bc + 3):
                if (i != r or j != c) and self.user_grid[i][j] == val:
                    return True
        return False

    def check_solved(self):
        """ Update and return whether all cells are filled without conflicts """
        for r in range(9):
            for c in range(9):
                val = self.user_grid[r][c]
                if val == 0 or self.has_conflict(r, c, val):
                    self.is_solved = False
                    return False
        self.is_solved = True
        return True
