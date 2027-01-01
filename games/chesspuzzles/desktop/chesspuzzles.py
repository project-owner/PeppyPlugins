import threading
import pygame
from ui.screen.gamescreen import GameScreen, FONT_SIZE
from ui.state import State
from util.config import LABELS
from util.keys import KEY_CHESS_PUZZLES
from game.chesspuzzles.desktop.chessutil import ChessUtil

class ChessPuzzlesScreen(GameScreen):
    """ Interactive Touch Chess Puzzles Screen powered by Lichess live puzzles """

    PIECE_SCALE = {
        "K": 0.9,
        "Q": 0.9,
        "R": 0.9,
        "B": 1.0,
        "N": 0.9,
        "P": 0.70,
    }

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_CHESS_PUZZLES, listeners)
        self.game = ChessUtil()

        self.selected = None   # Stored in board coordinates (r, c)
        self.hint_move = None  # ((r1, c1), (r2, c2), uci)
        self.square_buttons = [[None] * 8 for _ in range(8)]
        self.title_box = None
        self.status_box = None
        self.action_buttons = []
        self.action_labels = []
        self.btn_col_w = 0
        self.panel_w = 0
        self.title_row_h = 0
        self.status_row_h = 0
        self.action_row_h = 0
        self.label_font_size = 12
        self.sq_icon_size = 18
        self._piece_icons = {}
        self._placeholder_img = ("", pygame.Surface((1, 1), pygame.SRCALPHA))
        self._is_loading = False
        self._initial_loaded = False

        self.online_enabled = self.util.connected_to_internet
        self._load_labels()
        self._build_ui()

    def _start_fetch_worker(self, fetch_fn):
        """ Run puzzle fetch in background thread and refresh UI when complete """
        def _worker():
            try:
                ok = fetch_fn()
                if ok:
                    self._initial_loaded = True
                else:
                    self.online_enabled = False
                    self.game.clear_board()
            finally:
                self._is_loading = False
                if self.visible:
                    self._sync_ui()
                    self._notify_web_ui()

        threading.Thread(target=_worker, daemon=True).start()

    def _fetch_puzzle_async(self, fetch_fn):
        """ Show Loading status only on initial load; fetch silently in background afterward """
        if self._is_loading:
            return
        self._is_loading = True
        if not self._initial_loaded:
            self._sync_ui()
            self._notify_web_ui()
        self._start_fetch_worker(fetch_fn)

    def _to_board_coords(self, ui_r, ui_c):
        """ Map screen grid coordinates to board coordinates (flips 180° when Black to move) """
        if self.game.turn == "b":
            return 7 - ui_r, 7 - ui_c
        return ui_r, ui_c

    def _load_labels(self):
        labels = self.config[LABELS]
        self.lbl_white_move = labels.get("white.to.move", "White to Move")
        self.lbl_black_move = labels.get("black.to.move", "Black to Move")
        self.lbl_solved = labels.get("solved", "Solved!")
        self.lbl_try_again = labels.get("try.again", "Try Again")
        self.lbl_no_internet = labels.get("no.internet", "No Internet")
        self.lbl_loading = labels.get("loading", "Loading")
        self.action_labels = [
            labels.get("daily", "Daily"),
            labels.get("hint", "Hint"),
            labels.get("retry", "Retry"),
            labels.get("next", "Next"),
        ]

    def _make_square_button(self, name, rect, action, bg):
        """ Create an image-backed square Button for the 8x8 chess board """
        init_icon = self._get_piece_icon("P") or self._placeholder_img
        s = State()
        s.name = name
        s.l_name = ""
        s.bounding_box = rect
        s.bgr = bg
        s.show_bgr = True
        s.show_img = True
        s.show_label = False
        s.icon_base = init_icon
        s.auto_update = True

        btn = self.factory.create_menu_button(
            s, rect, action, scale=False, show_img=True, show_label=False, bgr=bg
        )
        self.add_component(btn)
        return btn

    def _build_ui(self):
        """ Build 8x8 Chess board and right-side Title (top) + 2x2 Action buttons + Turn Status (bottom) """
        center = self.layout.CENTER
        gap = 1
        board_x, board_y, _, board_px = self._get_game_area(gap)
        self.board_rect = pygame.Rect(board_x, board_y, board_px, board_px)

        usable_board = board_px - gap * 7
        base_sq, rem_sq = divmod(usable_board, 8)
        sq_sizes = [base_sq + (1 if i < rem_sq else 0) for i in range(8)]

        sq_x = [board_x]
        sq_y = [board_y]
        for i in range(7):
            sq_x.append(sq_x[-1] + sq_sizes[i] + gap)
            sq_y.append(sq_y[-1] + sq_sizes[i] + gap)

        self.sq_icon_size = max(18, int(base_sq * 0.94))

        for r in range(8):
            for c in range(8):
                rect = pygame.Rect(sq_x[c], sq_y[r], sq_sizes[c], sq_sizes[r])
                is_light = (r + c) % 2 == 0
                bg = self.c_dark_light if is_light else self.c_dark
                btn = self._make_square_button(
                    f"sq.{r}.{c}", rect,
                    lambda state, rr=r, cc=c: self._on_square_click(rr, cc),
                    bg
                )
                self.square_buttons[r][c] = btn

        # Right side: 4 rows -> [Puzzle Title/Task] + [Daily/Hint] + [Retry/Next] + [Whose Move Status]
        panel_x = self.board_rect.right + gap
        panel_y = board_y
        self.panel_w = (center.right - gap) - panel_x
        panel_h = board_px

        total_rows = 4
        total_cols = 2
        usable_w = self.panel_w - gap * (total_cols - 1)
        usable_h = panel_h - gap * (total_rows - 1)

        base_w, rem_w = divmod(usable_w, total_cols)
        col_widths = [base_w + (1 if c < rem_w else 0) for c in range(total_cols)]

        title_h = int(usable_h * 0.22)
        status_h = int(usable_h * 0.22)
        rem_btn_h = usable_h - title_h - status_h
        btn_h_1 = rem_btn_h // 2
        btn_h_2 = rem_btn_h - btn_h_1
        row_heights = [title_h, btn_h_1, btn_h_2, status_h]

        col_x = [panel_x, panel_x + col_widths[0] + gap]
        row_y = [panel_y]
        for h in row_heights[:-1]:
            row_y.append(row_y[-1] + h + gap)

        self.title_row_h = row_heights[0]
        self.action_row_h = row_heights[1]
        self.status_row_h = row_heights[3]

        self.btn_col_w = min(col_widths)
        self.label_font_size = self._fit_font_size(
            self.action_labels, self.btn_col_w, self.action_row_h, ratio=FONT_SIZE, pad_x=12, pad_y=6
        )

        # Row 0: Top field showing puzzle title / tactical goal
        title_rect = pygame.Rect(panel_x, row_y[0], self.panel_w, self.title_row_h)
        self.title_box = self._make_text_button(
            "chess.title", "", title_rect, self.label_font_size,
            lambda state: None, bgr=self.c_dark, fgr=self.c_bright
        )

        # Rows 1 & 2: 2x2 Action buttons (Daily, Hint, Retry, Next)
        actions = [
            ("daily", self.action_labels[0], lambda state: self._on_daily_click()),
            ("hint", self.action_labels[1], lambda state: self._on_hint_click()),
            ("retry", self.action_labels[2], lambda state: self._on_retry_click()),
            ("next", self.action_labels[3], lambda state: self._on_next_click()),
        ]
        self.action_buttons = []
        for idx, (key, label, handler) in enumerate(actions):
            r_idx = 1 + idx // 2
            c_idx = idx % 2
            rect = pygame.Rect(col_x[c_idx], row_y[r_idx], col_widths[c_idx], row_heights[r_idx])
            btn = self._make_text_button(key, label, rect, self.label_font_size, handler)
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.action_buttons.append(btn)

        # Row 3: Bottom field showing whose move is now & step progress
        status_rect = pygame.Rect(panel_x, row_y[3], self.panel_w, self.status_row_h)
        self.status_box = self._make_text_button(
            "chess.status", "", status_rect, self.label_font_size,
            lambda state: None, bgr=self.c_dark, fgr=self.c_bright
        )

    # --- Event Handlers ---
    def _on_square_click(self, ui_r, ui_c):
        if (self._is_loading and not self._initial_loaded) or not self.game.solution or self.game.is_solved:
            return

        r, c = self._to_board_coords(ui_r, ui_c)
        was_hint = self.hint_move is not None
        self.hint_move = None

        if self.selected is None:
            if self.game.is_player_piece(r, c):
                self.selected = (r, c)
                self.game.is_wrong = False
        else:
            sr, sc = self.selected
            if (sr, sc) == (r, c):
                if was_hint:
                    self.selected = (r, c)
                    self.game.is_wrong = False
                else:
                    self.selected = None
            elif self.game.is_player_piece(r, c):
                self.selected = (r, c)
                self.game.is_wrong = False
            else:
                self.game.try_move(sr, sc, r, c)
                self.selected = None

        self._sync_ui()
        self._notify_web_ui()

    def _load_puzzle_immediate(self, load_fn):
        """ Load a cached puzzle immediately without showing Loading status """
        ok = load_fn()
        if ok:
            self._initial_loaded = True
        else:
            self.online_enabled = False
            self.game.clear_board()
        self._sync_ui()
        self._notify_web_ui()

    def _on_daily_click(self):
        if not self.online_enabled or self._is_loading:
            return
        self.selected = None
        self.hint_move = None
        if self.game.has_cached_daily():
            self._load_puzzle_immediate(self.game.load_daily_puzzle)
        else:
            self._fetch_puzzle_async(self.game.load_daily_puzzle)

    def _on_hint_click(self):
        if (self._is_loading and not self._initial_loaded) or self.game.is_solved or not self.game.solution:
            return
        hint = self.game.get_hint_move()
        if hint is not None:
            (r1, c1), (r2, c2), uci = hint
            self.selected = (r1, c1)
            self.hint_move = ((r1, c1), (r2, c2), uci)
            self.game.is_wrong = False
        self._sync_ui()
        self._notify_web_ui()

    def _on_retry_click(self):
        if (self._is_loading and not self._initial_loaded) or not self.game.solution:
            return
        self.selected = None
        self.hint_move = None
        self.game.retry_puzzle()
        self._sync_ui()
        self._notify_web_ui()

    def _on_next_click(self):
        if not self.online_enabled or self._is_loading:
            return
        self.selected = None
        self.hint_move = None
        if self.game.has_cached_mate():
            self._load_puzzle_immediate(self.game.load_random_online_mate)
        else:
            self._fetch_puzzle_async(self.game.load_random_online_mate)

    def _get_piece_icon(self, piece):
        """ Return (mem_key, surf) tuple and register SVG in ImageUtil for Desktop & Web UI """
        if not piece:
            return None

        scale_factor = self.PIECE_SCALE.get(piece.upper(), 0.78)
        target_px = max(14, int(self.sq_icon_size * scale_factor))
        cache_id = (piece, target_px)
        if cache_id in self._piece_icons:
            return self._piece_icons[cache_id]

        surf = self.game.get_piece_surface(
            piece, target_px, self.c_bright, self.c_medium, self.c_dark
        )
        if not surf:
            return None

        code = f"{'w' if piece.isupper() else 'b'}-{piece.lower()}"
        mem_key = f"icons/chess/mem-chess-{code}.svg"
        img_util = getattr(self.util, "image_util", None)
        if img_util is not None:
            if mem_key not in img_util.svg_cache:
                img_util.svg_cache[mem_key] = self.game.get_colored_svg(piece)
            if mem_key not in img_util.image_cache_base64:
                img_util.image_cache_base64[mem_key] = self.game.get_piece_svg_base64(piece)
            img_util.image_cache[mem_key] = surf

        icon = (mem_key, surf)
        self._piece_icons[cache_id] = icon
        return icon

    def _style_square(self, btn, piece, bg):
        """ Update a chess square's background color and baseline-aligned piece sprite """
        btn.selected = False
        btn.bgr = bg
        btn.state.bgr = bg
        if btn.components[0]:
            btn.components[0].bgr = bg
            btn.components[0].fgr = bg

        icon = self._get_piece_icon(piece) if piece else None
        if icon is not None:
            mem_key, surf = icon
            btn.state.icon_base = icon
            btn.state.icon_selected = icon
            if len(btn.components) > 1 and btn.components[1]:
                img_comp = btn.components[1]
                bb = btn.bounding_box
                bottom_margin = max(2, int(bb.h * 0.08))
                img_comp.visible = True
                img_comp.bounding_box = None
                img_comp.content = surf
                img_comp.image_filename = mem_key
                img_comp.content_x = bb.x + (bb.w - surf.get_width()) // 2
                img_comp.content_y = bb.bottom - surf.get_height() - bottom_margin
        else:
            btn.state.icon_base = self._placeholder_img
            btn.state.icon_selected = self._placeholder_img
            if len(btn.components) > 1 and btn.components[1]:
                img_comp = btn.components[1]
                img_comp.visible = False
                img_comp.bounding_box = None
                img_comp.content = self._placeholder_img[1]
                img_comp.image_filename = None

        btn.clean_draw_update()

    def _sync_ui(self):
        """ Refresh all 64 chess squares, top puzzle title, action buttons, and bottom turn status """
        last_from, last_to = self.game.last_move if self.game.last_move else (None, None)
        hint_to = self.hint_move[1] if self.hint_move else None
        has_puzzle = bool(self.game.solution)
        show_loading = self._is_loading and not self._initial_loaded

        for ui_r in range(8):
            for ui_c in range(8):
                r, c = self._to_board_coords(ui_r, ui_c)
                btn = self.square_buttons[ui_r][ui_c]
                btn.handle_events = (not show_loading) and has_puzzle and not self.game.is_solved
                piece = self.game.board[r][c]
                is_light = (r + c) % 2 == 0

                if (r, c) == self.selected:
                    bg = self.c_bright
                elif (r, c) == hint_to:
                    bg = self.c_contrast
                elif (r, c) in (last_from, last_to):
                    bg = self.c_medium
                else:
                    bg = self.c_dark_light if is_light else self.c_dark

                self._style_square(btn, piece, bg)

        base_font = self._fit_font_size(
            self.action_labels, self.btn_col_w, self.action_row_h, ratio=FONT_SIZE, pad_x=12, pad_y=6
        )

        # Top field: Puzzle Title / Goal
        title_text = "" if show_loading else (self.game.puzzle_title or "")
        title_font = min(
            base_font,
            self._fit_font_size([title_text], self.panel_w, self.title_row_h, ratio=1.0, pad_x=12, pad_y=6),
        )
        self._style_button(self.title_box, title_text, self.c_dark, self.c_bright, title_font)

        # Middle 2x2 buttons: Daily, Hint, Retry, Next
        for idx, btn in enumerate(self.action_buttons):
            if show_loading:
                btn.handle_events = False
                fg = self.c_medium
            elif idx in (0, 3):  # Daily, Next
                btn.handle_events = self.online_enabled
                if not self.online_enabled:
                    fg = self.c_medium
                elif idx == 3 and self.game.is_solved:
                    fg = self.c_contrast
                else:
                    fg = self.c_bright
            else:  # Hint, Retry
                btn.handle_events = has_puzzle
                fg = self.c_bright if has_puzzle else self.c_medium
            self._style_button(btn, self.action_labels[idx], self.c_dark_light, fg, base_font)

        # Bottom field: Whose Move + Step Progress / Initial Loading / Offline Status
        status_bg = self.c_dark
        if show_loading:
            status_text = self.lbl_loading
            status_fg = self.c_contrast
        elif not has_puzzle and not self.online_enabled:
            status_text = self.lbl_no_internet
            status_fg = self.c_contrast
        elif self.game.is_solved:
            status_text = self.lbl_solved
            status_bg = self.c_contrast
            status_fg = self.c_dark
        elif self.hint_move is not None:
            uci = self.hint_move[2]
            status_text = f"{self.action_labels[1]}: {uci[:2]} \u2192 {uci[2:4]}"
            status_fg = self.c_contrast
        elif self.game.is_wrong:
            status_text = self.lbl_try_again
            status_fg = self.c_contrast
        else:
            total_steps = max(1, (len(self.game.solution) + 1) // 2)
            current_step = min(total_steps, self.game.move_index // 2 + 1)
            base_prompt = self.lbl_white_move if self.game.turn == "w" else self.lbl_black_move
            status_text = f"{base_prompt} ({current_step}/{total_steps})"
            status_fg = self.c_bright

        status_font = min(
            base_font,
            self._fit_font_size([status_text], self.panel_w, self.status_row_h, ratio=1.0, pad_x=12, pad_y=6),
        )
        self._style_button(self.status_box, status_text, status_bg, status_fg, status_font)

        center = self.layout.CENTER
        pygame.display.update(pygame.Rect(center.x, 0, center.w, self.layout.BOTTOM.top))

    def set_current(self, state=None):
        """ Reload localized labels and fetch a fresh puzzle (showing Loading only on initial load) """
        GameScreen.set_current(self, state)
        self.online_enabled = self.util.connected_to_internet
        self._load_labels()
        if not self.game.solution and self.online_enabled:
            self.game.trigger_cache_refill()
            if self.game.has_cached_mate():
                self._load_puzzle_immediate(self.game.load_random_online_mate)
            else:
                self._fetch_puzzle_async(self.game.load_random_online_mate)
        else:
            if self.online_enabled:
                self.game.trigger_cache_refill()
            self._sync_ui()
