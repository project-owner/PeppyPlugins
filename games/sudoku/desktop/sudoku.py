import pygame
from ui.screen.gamescreen import GameScreen
from util.config import LABELS
from util.keys import KEY_SUDOKU
from game.sudoku.desktop.sudokuutil import SudokuUtil

FONT_SIZE = 0.28
FONT_SIZE_NUMBERS = 0.36

class SudokuScreen(GameScreen):
    """ Interactive Touch Sudoku Screen using native Peppy Player Button components """

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_SUDOKU, listeners)
        self.game = SudokuUtil()

        self.diff_labels = list()
        self.action_labels = list()
        self._load_labels()

        self.selected = (0, 0)
        self.cell_buttons = [[None] * 9 for _ in range(9)]
        self.diff_buttons = list()
        self.num_buttons = list()
        self.action_buttons = list()
        self.max_btn_text_w = 0
        self.diff_row_h = 0
        self.num_row_h = 0
        self.action_row_h = 0

        self._build_ui()
        self._new_game()

    def _load_labels(self):
        labels = self.config[LABELS]
        self.diff_labels = [
            labels.get("easy", "Easy"),
            labels.get("medium", "Medium"),
            labels.get("hard", "Hard"),
        ]
        self.action_labels = [
            labels.get("clear", "Clear"),
            labels.get("hint", "Hint"),
            labels.get("new", "New"),
        ]

    def _build_ui(self):
        """ Build 9x9 Sudoku cell buttons and 5x3 control panel buttons with exact 1px gaps """
        center = self.layout.CENTER
        gap = 1
        board_x, board_y, _, board_px = self._get_game_area(gap)
        self.grid_rect = pygame.Rect(board_x, board_y, board_px, board_px)

        gaps_x = [2 if c in (3, 6) else 1 for c in range(1, 9)]
        total_inner_gaps = sum(gaps_x)
        usable_board = board_px - total_inner_gaps
        base_cell, rem_cell = divmod(usable_board, 9)
        cell_sizes = [base_cell + (1 if i < rem_cell else 0) for i in range(9)]

        cell_x = [board_x]
        cell_y = [board_y]
        for i in range(8):
            cell_x.append(cell_x[-1] + cell_sizes[i] + gaps_x[i])
            cell_y.append(cell_y[-1] + cell_sizes[i] + gaps_x[i])

        cell_font = max(14, int(base_cell * 0.62))

        for r in range(9):
            for c in range(9):
                rect = pygame.Rect(cell_x[c], cell_y[r], cell_sizes[c], cell_sizes[r])
                btn = self._make_text_button(
                    f"cell.{r}.{c}", "", rect, cell_font,
                    lambda state, rr=r, cc=c: self._on_cell_click(rr, cc),
                    bgr=self.c_dark
                )
                self.cell_buttons[r][c] = btn

        panel_x = self.grid_rect.right + gap
        panel_y = board_y
        panel_w = (center.right - gap) - panel_x
        panel_h = self.grid_rect.bottom - panel_y

        total_rows = 5
        total_cols = 3
        usable_w = panel_w - gap * (total_cols - 1)
        usable_h = panel_h - gap * (total_rows - 1)

        base_w, rem_w = divmod(usable_w, total_cols)
        base_h, rem_h = divmod(usable_h, total_rows)

        col_widths = [base_w + (1 if c < rem_w else 0) for c in range(total_cols)]
        row_heights = [base_h + (1 if r < rem_h else 0) for r in range(total_rows)]

        col_x = [panel_x]
        for w in col_widths[:-1]:
            col_x.append(col_x[-1] + w + gap)

        row_y = [panel_y]
        for h in row_heights[:-1]:
            row_y.append(row_y[-1] + h + gap)

        self.max_btn_text_w = min(col_widths)
        self.diff_row_h = row_heights[0]
        self.num_row_h = row_heights[1]
        self.action_row_h = row_heights[4]

        all_labels = self.diff_labels + self.action_labels
        min_label_row_h = min(self.diff_row_h, self.action_row_h)
        self.label_font_size = self._fit_font_size(
            all_labels, self.max_btn_text_w, min_label_row_h, ratio=FONT_SIZE
        )
        self.num_font_size = self._fit_font_size(
            [str(n) for n in range(1, 10)], self.max_btn_text_w, self.num_row_h, ratio=FONT_SIZE_NUMBERS
        )

        # Row 0: Easy / Medium / Hard
        self.diff_buttons = list()
        for idx, label in enumerate(self.diff_labels):
            rect = pygame.Rect(col_x[idx], row_y[0], col_widths[idx], row_heights[0])
            btn = self._make_text_button(
                f"diff.{idx}", label, rect, self.label_font_size,
                lambda state, i=idx: self._on_difficulty_click(i)
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.diff_buttons.append(btn)

        # Rows 1-3: 1-9 Keypad
        self.num_buttons = list()
        for n in range(1, 10):
            r_idx = 1 + (n - 1) // 3
            c_idx = (n - 1) % 3
            rect = pygame.Rect(col_x[c_idx], row_y[r_idx], col_widths[c_idx], row_heights[r_idx])
            btn = self._make_text_button(
                f"num.{n}", str(n), rect, self.num_font_size,
                lambda state, val=n: self._on_number_click(val)
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.num_buttons.append(btn)

        # Row 4: Clear / Hint / New
        actions = [
            ("clear", self.action_labels[0], lambda state: self._on_number_click(0)),
            ("hint", self.action_labels[1], lambda state: self._on_hint_click()),
            ("new", self.action_labels[2], lambda state: self._new_game()),
        ]
        self.action_buttons = list()
        for c_idx, (key, label, handler) in enumerate(actions):
            rect = pygame.Rect(col_x[c_idx], row_y[4], col_widths[c_idx], row_heights[4])
            btn = self._make_text_button(key, label, rect, self.label_font_size, handler)
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.action_buttons.append(btn)

    # --- Button Event Callbacks ---
    def _on_cell_click(self, r, c):
        self.selected = (r, c)
        self._sync_ui()

    def _on_difficulty_click(self, idx):
        self._new_game(idx)

    def _on_number_click(self, num):
        r, c = self.selected
        self.game.place_number(r, c, num)
        self._sync_ui()

    def _on_hint_click(self):
        hinted_cell = self.game.get_hint(self.selected)
        if hinted_cell is not None:
            self.selected = hinted_cell
        self._sync_ui()

    def _new_game(self, difficulty_idx=None):
        self.selected = self.game.new_game(difficulty_idx)
        self._sync_ui()

    def _sync_ui(self):
        """ Refresh visual states of all 81 Sudoku cells and 15 control buttons """
        sel_r, sel_c = self.selected

        for r in range(9):
            for c in range(9):
                btn = self.cell_buttons[r][c]
                val = self.game.user_grid[r][c]
                is_fixed = self.game.is_fixed(r, c)

                if (r, c) == self.selected:
                    bg = self.c_bright
                elif r == sel_r or c == sel_c or (r // 3 == sel_r // 3 and c // 3 == sel_c // 3):
                    bg = self.c_dark_light
                else:
                    bg = self.c_dark

                if val == 0:
                    fg = self.c_bright
                elif (r, c) == self.selected:
                    fg = self.c_dark
                elif self.game.is_solved or (not is_fixed and self.game.has_conflict(r, c, val)):
                    fg = self.c_contrast
                elif is_fixed:
                    fg = self.c_bright
                else:
                    fg = self.c_medium

                self._style_button(btn, str(val) if val != 0 else "", bg, fg)

        min_label_row_h = min(self.diff_row_h, self.action_row_h)
        label_font = self._fit_font_size(
            self.diff_labels + self.action_labels, self.max_btn_text_w, min_label_row_h, ratio=FONT_SIZE
        )
        num_font = self._fit_font_size(
            [str(n) for n in range(1, 10)], self.max_btn_text_w, self.num_row_h, ratio=FONT_SIZE_NUMBERS
        )

        for idx, btn in enumerate(self.diff_buttons):
            active = idx == self.game.difficulty_idx
            fg = self.c_contrast if active else self.c_bright
            self._style_button(btn, self.diff_labels[idx], self.c_dark_light, fg, label_font)

        for btn in self.num_buttons:
            self._style_button(btn, btn.state.l_name, self.c_dark_light, self.c_bright, num_font)

        for idx, btn in enumerate(self.action_buttons):
            is_new_solved = idx == 2 and self.game.is_solved
            fg = self.c_contrast if is_new_solved else self.c_bright
            self._style_button(btn, self.action_labels[idx], self.c_dark_light, fg, label_font)

        pygame.display.update(self.layout.CENTER)
        self._notify_web_ui()

    def set_current(self, state=None):
        GameScreen.set_current(self, state)
        self._load_labels()
        self._sync_ui()
