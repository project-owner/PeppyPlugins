import base64
import io
import pygame
from ui.screen.gamescreen import GameScreen, FONT_SIZE
from ui.state import State
from util.config import LABELS
from util.keys import KEY_MINESWEEPER
from game.minesweeper.desktop.minesweeperutil import MinesweeperUtil

class MinesweeperScreen(GameScreen):
    """ Interactive Touch Minesweeper Screen with Desktop & Web UI Sprite Caching """

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_MINESWEEPER, listeners)
        self.game = MinesweeperUtil()

        self.flag_mode = False
        self.cell_buttons = []
        self.diff_buttons = []
        self.mode_buttons = []
        self.status_box = None
        self.new_button = None
        self._sprite_icons = {}

        self.diff_labels = []
        self.mode_labels = []
        self.lbl_mines = "Mines"
        self.lbl_new = "New"
        self.lbl_won = "Solved!"
        self.lbl_lost = "Game Over"

        self.max_col_w = 0
        self.panel_w = 0
        self.row_heights = []

        self._load_labels()
        self.game.new_game(0)
        self._build_ui()
        self._sync_ui()

    def _load_labels(self):
        labels = self.config[LABELS]
        self.diff_labels = [
            labels.get("easy", "Easy"),
            labels.get("medium", "Medium"),
            labels.get("hard", "Hard"),
        ]
        self.mode_labels = [
            labels.get("dig", "Dig"),
            labels.get("flag", "Flag"),
        ]
        self.lbl_mines = labels.get("mines", "Mines")
        self.lbl_new = labels.get("new", "New")
        self.lbl_won = labels.get("solved", "Solved!")
        self.lbl_lost = labels.get("game.over", "Game Over")

    def _make_cell_button(self, name, rect, action):
        """ Create an image-backed square cell Button with explicit release listener """
        init_icon = self._get_cell_icon("empty", rect.w, rect.h, self.c_dark_light)
        s = State()
        s.name = name
        s.l_name = ""
        s.bounding_box = rect
        s.bgr = self.c_dark
        s.show_bgr = True
        s.show_img = True
        s.show_label = False
        s.icon_base = init_icon
        s.icon_selected = init_icon
        s.auto_update = True

        btn = self.factory.create_menu_button(
            s, rect, action, scale=False, show_img=True, show_label=False, bgr=self.c_dark
        )
        btn.add_release_listener(action)
        if self.update_observer:
            btn.add_press_listener(self.update_observer)
            btn.add_release_listener(self.update_observer)
        self.add_component(btn)
        return btn

    def _build_board_buttons(self):
        """ Create square cell buttons tiled seamlessly inside self.grid_rect """
        for row in self.cell_buttons:
            for btn in row:
                if btn in self.components:
                    self.components.remove(btn)

        if hasattr(self, "grid_rect") and self.grid_rect:
            pygame.draw.rect(self.util.pygame_screen, self.c_dark, self.grid_rect)
            pygame.display.update(self.grid_rect)

        rows, cols = self.game.rows, self.game.cols
        board_x, board_y = self.grid_rect.x, self.grid_rect.y
        board_px = self.grid_rect.w

        base_sz, rem_sz = divmod(board_px, cols)
        sizes = [base_sz + (1 if i < rem_sz else 0) for i in range(cols)]

        xs = [board_x]
        ys = [board_y]
        for i in range(cols - 1):
            xs.append(xs[-1] + sizes[i])
            ys.append(ys[-1] + sizes[i])

        self.cell_buttons = [[None] * cols for _ in range(rows)]

        for r in range(rows):
            for c in range(cols):
                rect = pygame.Rect(xs[c], ys[r], sizes[c], sizes[r])
                btn = self._make_cell_button(
                    f"ms.{r}.{c}", rect,
                    lambda state, rr=r, cc=c: self._on_cell_click(rr, cc)
                )
                self.cell_buttons[r][c] = btn

    def _build_ui(self):
        """ Build square Minesweeper board on left and 4-row control panel on right """
        center = self.layout.CENTER
        gap = 1

        board_x, board_y, _, board_px = self._get_game_area(gap)
        self.grid_rect = pygame.Rect(board_x, board_y, board_px, board_px)

        self._build_board_buttons()

        # 1px from _get_cell_icon's right edge + 1px gap = exact 2px vertical divider
        panel_x = self.grid_rect.right + gap
        panel_y = board_y
        self.panel_w = (center.right - gap) - panel_x
        panel_h = board_px

        total_rows = 4
        usable_h = panel_h - gap * (total_rows - 1)
        base_h, rem_h = divmod(usable_h, total_rows)
        self.row_heights = [base_h + (1 if r < rem_h else 0) for r in range(total_rows)]

        row_y = [panel_y]
        for h in self.row_heights[:-1]:
            row_y.append(row_y[-1] + h + gap)

        # Row 0: Easy / Medium / Hard (3 columns)
        usable_w3 = self.panel_w - gap * 2
        bw3, rw3 = divmod(usable_w3, 3)
        w3 = [bw3 + (1 if c < rw3 else 0) for c in range(3)]
        x3 = [panel_x, panel_x + w3[0] + gap, panel_x + w3[0] + w3[1] + gap * 2]
        self.max_col_w = min(w3)

        all_btn_labels = self.diff_labels + self.mode_labels + [self.lbl_new]
        min_row_h = min(self.row_heights)
        self.label_font_size = self._fit_font_size(
            all_btn_labels, self.max_col_w, min_row_h, ratio=FONT_SIZE
        )

        self.diff_buttons = []
        for idx, label in enumerate(self.diff_labels):
            rect = pygame.Rect(x3[idx], row_y[0], w3[idx], self.row_heights[0])
            btn = self._make_text_button(
                f"diff.{idx}", label, rect, self.label_font_size,
                lambda state, i=idx: self._on_difficulty_click(i)
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.diff_buttons.append(btn)

        # Row 1: Dig / Flag mode toggle (2 columns)
        usable_w2 = self.panel_w - gap
        bw2, rw2 = divmod(usable_w2, 2)
        w2 = [bw2 + (1 if c < rw2 else 0) for c in range(2)]
        x2 = [panel_x, panel_x + w2[0] + gap]

        self.mode_buttons = []
        for idx, label in enumerate(self.mode_labels):
            rect = pygame.Rect(x2[idx], row_y[1], w2[idx], self.row_heights[1])
            btn = self._make_text_button(
                f"mode.{idx}", label, rect, self.label_font_size,
                lambda state, is_flag=(idx == 1): self._on_mode_click(is_flag)
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.mode_buttons.append(btn)

        # Row 2: Mine Counter / Win-Loss Status Readout
        status_rect = pygame.Rect(panel_x, row_y[2], self.panel_w, self.row_heights[2])
        self.status_box = self._make_text_button(
            "ms.status", "", status_rect, self.label_font_size,
            lambda state: None, bgr=self.c_dark, fgr=self.c_bright
        )

        # Row 3: New Game Button (1px shorter at bottom to align flush with cell bottom border = 2px gap)
        new_rect = pygame.Rect(panel_x, row_y[3], self.panel_w, self.row_heights[3] - 1)
        self.new_button = self._make_text_button(
            "ms.new", self.lbl_new, new_rect, self.label_font_size,
            lambda state: self._on_new_click()
        )
        self.new_button.add_press_listener(lambda state, b=self.new_button: self._on_button_press(b))

    # --- Event Handlers ---
    def _on_cell_click(self, r, c):
        if self.flag_mode:
            self.game.toggle_flag(r, c)
        else:
            self.game.reveal(r, c)
        self._sync_ui()

    def _on_difficulty_click(self, idx):
        old_rows = self.game.rows
        self.game.new_game(idx)
        self.flag_mode = False
        if self.game.rows != old_rows:
            self._build_board_buttons()
        self._sync_ui()

    def _on_mode_click(self, is_flag):
        self.flag_mode = is_flag
        self._sync_ui()

    def _on_new_click(self):
        self.game.new_game(self.game.difficulty_idx)
        self.flag_mode = False
        self._build_board_buttons()
        self._sync_ui()

    def _get_cell_icon(self, kind, bw, bh, bg, num=0, exploded=False):
        """ Render & cache cell surface with crisp 1px grid border visible on both dark and light tiles """
        border_col = self.c_dark_light if tuple(bg) == tuple(self.c_dark) else self.c_dark
        cache_id = (kind, bw, bh, tuple(bg), tuple(border_col), num, exploded)
        if cache_id in self._sprite_icons:
            return self._sprite_icons[cache_id]

        surf = pygame.Surface((bw, bh))
        surf.fill(border_col)
        inner = pygame.Rect(0, 0, max(1, bw - 1), max(1, bh - 1))
        pygame.draw.rect(surf, bg, inner)

        iw, ih = inner.w, inner.h
        if kind == "num" and num > 0:
            font = self.util.get_font(max(8, int(min(iw, ih) * 0.62)))
            lbl = font.render(str(num), True, self.c_bright)
            surf.blit(lbl, ((iw - lbl.get_width()) // 2, (ih - lbl.get_height()) // 2))

        elif kind == "flag":
            scale = 3
            w, h = iw * scale, ih * scale
            tmp = pygame.Surface((w, h), pygame.SRCALPHA)
            pad_x = max(8, int(w * 0.28))
            pad_y = max(6, int(h * 0.20))
            pole_w = max(4, int(w * 0.08))
            pole_x = pad_x
            top_y = pad_y
            bot_y = h - pad_y
            flag_h = int((bot_y - top_y) * 0.52)
            mid_y = top_y + flag_h
            tip_x = w - pad_x

            pygame.draw.rect(tmp, self.c_contrast, (pole_x, top_y, pole_w, bot_y - top_y))
            pygame.draw.polygon(
                tmp, self.c_contrast,
                [(pole_x + pole_w, top_y), (tip_x, top_y + flag_h // 2), (pole_x + pole_w, mid_y)]
            )
            surf.blit(pygame.transform.smoothscale(tmp, (iw, ih)), (0, 0))

        elif kind == "mine":
            scale = 3
            w, h = iw * scale, ih * scale
            tmp = pygame.Surface((w, h), pygame.SRCALPHA)
            cx, cy = w // 2, h // 2
            spike_r = int(min(w, h) * 0.36)
            diag_r = int(spike_r * 0.72)
            body_r = max(4, int(min(w, h) * 0.21))
            glint_r = max(2, int(body_r * 0.28))
            spike_w = max(3, int(min(w, h) * 0.07))

            spike_col = self.c_dark if exploded else self.c_medium
            body_col = self.c_dark if exploded else self.c_contrast
            glint_col = self.c_contrast if exploded else self.c_dark

            pygame.draw.line(tmp, spike_col, (cx, cy - spike_r), (cx, cy + spike_r), spike_w)
            pygame.draw.line(tmp, spike_col, (cx - spike_r, cy), (cx + spike_r, cy), spike_w)
            pygame.draw.line(tmp, spike_col, (cx - diag_r, cy - diag_r), (cx + diag_r, cy + diag_r), spike_w)
            pygame.draw.line(tmp, spike_col, (cx + diag_r, cy - diag_r), (cx - diag_r, cy + diag_r), spike_w)

            pygame.draw.circle(tmp, body_col, (cx, cy), body_r)
            pygame.draw.circle(tmp, glint_col, (cx - body_r // 3, cy - body_r // 3), glint_r)
            surf.blit(pygame.transform.smoothscale(tmp, (iw, ih)), (0, 0))

        bg_tag = f"{bg[0]}_{bg[1]}_{bg[2]}"
        mem_key = f"mem_ms_{kind}_{num}_{int(exploded)}_{bg_tag}_{bw}x{bh}.png"
        img_util = getattr(self.util, "image_util", None)
        if img_util is not None and mem_key not in img_util.image_cache_base64:
            buf = io.BytesIO()
            pygame.image.save(surf, buf, "PNG")
            img_util.image_cache_base64[mem_key] = base64.b64encode(buf.getvalue()).decode()

        icon = (mem_key, surf)
        self._sprite_icons[cache_id] = icon
        return icon

    def _style_cell(self, btn, icon):
        """ Assign baked cell surface icon for Desktop & Web UI """
        btn.selected = False
        btn.handle_events = True
        btn.bgr = self.c_dark
        btn.state.bgr = self.c_dark
        if btn.components[0]:
            btn.components[0].bgr = self.c_dark
            btn.components[0].fgr = self.c_dark

        btn.state.icon_base = icon
        btn.state.icon_selected = icon
        if len(btn.components) > 1 and btn.components[1]:
            btn.components[1].content = icon
            btn.components[1].image_filename = icon[0]
            btn.components[1].content_x = btn.bounding_box.x
            btn.components[1].content_y = btn.bounding_box.y

        btn.clean_draw_update()

    def _sync_ui(self):
        """ Refresh all board cells, difficulty tabs, Dig/Flag toggle, status, and New button """
        self._clear_outer_margins()

        for r in range(self.game.rows):
            for c in range(self.game.cols):
                btn = self.cell_buttons[r][c]
                bb = btn.bounding_box
                is_rev = self.game.revealed[r][c]
                is_flag = self.game.flagged[r][c]
                is_mine = self.game.mines[r][c]
                adj = self.game.adj[r][c]

                if not is_rev:
                    kind = "flag" if is_flag else "empty"
                    icon = self._get_cell_icon(kind, bb.w, bb.h, self.c_dark_light)
                else:
                    if is_mine:
                        exploded = (r, c) == self.game.exploded_cell
                        bg = self.c_contrast if exploded else self.c_dark
                        icon = self._get_cell_icon("mine", bb.w, bb.h, bg, exploded=exploded)
                    else:
                        kind = "num" if adj > 0 else "empty"
                        icon = self._get_cell_icon(kind, bb.w, bb.h, self.c_dark, num=adj)

                self._style_cell(btn, icon)

        all_btn_labels = self.diff_labels + self.mode_labels + [self.lbl_new]
        label_font = self._fit_font_size(
            all_btn_labels, self.max_col_w, min(self.row_heights), ratio=FONT_SIZE
        )

        for idx, btn in enumerate(self.diff_buttons):
            active = idx == self.game.difficulty_idx
            fg = self.c_contrast if active else self.c_bright
            self._style_button(btn, self.diff_labels[idx], self.c_dark_light, fg, label_font)

        for idx, btn in enumerate(self.mode_buttons):
            active = (idx == 1) == self.flag_mode
            fg = self.c_contrast if active else self.c_bright
            self._style_button(btn, self.mode_labels[idx], self.c_dark_light, fg, label_font)

        status_bg = self.c_dark
        if self.game.is_won:
            status_txt = self.lbl_won
            status_bg = self.c_contrast
            status_fg = self.c_dark
        elif self.game.game_over:
            status_txt = self.lbl_lost
            status_fg = self.c_contrast
        else:
            status_txt = f"{self.lbl_mines}: {self.game.flags_remaining()}"
            status_fg = self.c_bright

        status_font = min(
            label_font,
            self._fit_font_size([status_txt], self.panel_w, self.row_heights[2], ratio=1.0),
        )
        self._style_button(self.status_box, status_txt, status_bg, status_fg, status_font)

        new_fg = self.c_contrast if (self.game.is_won or self.game.game_over) else self.c_bright
        self._style_button(self.new_button, self.lbl_new, self.c_dark_light, new_fg, label_font)

        self._notify_web_ui()

    def draw(self):
        GameScreen.draw(self)
        self._sync_ui()

    def set_current(self, state=None):
        GameScreen.set_current(self, state)
        self._load_labels()
        self._sync_ui()
