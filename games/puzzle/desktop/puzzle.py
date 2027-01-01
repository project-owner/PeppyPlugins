import base64
import io
import time
import pygame
from ui.screen.gamescreen import GameScreen, FONT_SIZE
from ui.state import State
from util.config import LABELS
from util.keys import KEY_PUZZLE
from game.puzzle.desktop.puzzleutil import PuzzleUtil

class PuzzleScreen(GameScreen):
    """ Interactive Sliding Picture Puzzle Screen with Live Finger-Drag & Web/Desktop Preview """

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_PUZZLE, listeners)
        self.game = PuzzleUtil()

        self.grid_rect = None
        self.tile_buttons = []
        self.tile_surfaces = []      # list of (mem_key, pygame.Surface)
        self.full_image_surface = None
        self.full_image_key = None
        self.preview_overlay_btn = None
        self.diff_buttons = []
        self.image_button = None
        self.preview_button = None
        self.status_box = None
        self.new_button = None
        self.is_previewing = False

        self.drag_start_pos = None
        self.drag_start_cell = None
        self.drag_chain = []
        self.drag_axis = None
        self.drag_max_delta = 0
        self.drag_offset = 0
        self.did_drag = False

        self.diff_labels = []
        self.lbl_image = "Image"
        self.lbl_preview = "Preview"
        self.lbl_moves = "Moves"
        self.lbl_new = "New"
        self.lbl_won = "Solved!"

        self.max_col_w = 0
        self.panel_w = 0
        self.row_heights = []
        self.label_font_size = 12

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
        self.lbl_image = labels.get("image", "Image")
        self.lbl_preview = labels.get("preview", "Preview")
        self.lbl_moves = labels.get("moves", "Moves")
        self.lbl_new = labels.get("new", "New")
        self.lbl_won = labels.get("solved", "Solved!")

    def _make_tile_button(self, name, rect, action):
        """ Create image-backed tile Button with release listener for Web UI & touch """
        s = State()
        s.name = name
        s.l_name = ""
        s.bounding_box = pygame.Rect(0, 0, rect.w, rect.h)
        s.bgr = self.c_dark
        s.show_bgr = True
        s.show_img = True
        s.show_label = False
        s.icon_base = ("", pygame.Surface((rect.w, rect.h), pygame.SRCALPHA))
        s.auto_update = True

        btn = self.factory.create_menu_button(
            s, rect, action, scale=False, show_img=True, show_label=False, bgr=self.c_dark
        )
        btn.add_release_listener(action)
        btn.draw = lambda: None
        btn.clean_draw_update = lambda: None
        self.add_component(btn)
        return btn

    def _prepare_tile_surfaces(self, sizes, xs, ys):
        """ Slice active slide PNG into tiles and cache base64 PNG strings in ImageUtil for Web UI """
        n = self.game.size
        board_px = self.grid_rect.w
        board_x, board_y = self.grid_rect.x, self.grid_rect.y
        path = self.game.current_image_path()

        base_img = None
        if path:
            try:
                loaded = pygame.image.load(path).convert()
                iw, ih = loaded.get_size()
                side = min(iw, ih)
                crop_rect = pygame.Rect((iw - side) // 2, (ih - side) // 2, side, side)
                cropped = loaded.subsurface(crop_rect)
                base_img = pygame.transform.smoothscale(cropped, (board_px, board_px))
            except Exception:
                base_img = None

        self.full_image_surface = base_img
        self.full_image_key = None
        img_util = getattr(self.util, "image_util", None)

        if base_img is not None and img_util is not None:
            full_buf = io.BytesIO()
            pygame.image.save(base_img, full_buf, "PNG")
            self.full_image_key = f"mem_puzzle_full_{self.game.image_idx}_{board_px}.png"
            img_util.image_cache_base64[self.full_image_key] = base64.b64encode(full_buf.getvalue()).decode()

        self.tile_surfaces = []
        for idx in range(n * n):
            r, c = divmod(idx, n)
            tw, th = sizes[c], sizes[r]
            tx, ty = xs[c] - board_x, ys[r] - board_y
            surf = pygame.Surface((tw, th))
            if base_img is not None:
                surf.blit(base_img, (0, 0), pygame.Rect(tx, ty, tw, th))
            else:
                surf.fill(self.c_dark_light)
                font = self.util.get_font(max(12, int(th * 0.45)))
                lbl = font.render(str(idx + 1), True, self.c_bright)
                surf.blit(lbl, ((tw - lbl.get_width()) // 2, (th - lbl.get_height()) // 2))

            mem_key = f"mem_puzzle_{self.game.image_idx}_{n}_{idx}.png"
            if img_util is not None:
                buf = io.BytesIO()
                pygame.image.save(surf, buf, "PNG")
                img_util.image_cache_base64[mem_key] = base64.b64encode(buf.getvalue()).decode()
            self.tile_surfaces.append((mem_key, surf))

    def _build_board_buttons(self):
        """ Create n x n equal-sized tile buttons with flush grid_rect bounds for Desktop & Web UI """
        for row in self.tile_buttons:
            for btn in row:
                if btn in self.components:
                    self.components.remove(btn)

        if self.preview_overlay_btn and self.preview_overlay_btn in self.components:
            self.components.remove(self.preview_overlay_btn)

        if getattr(self, "max_board_rect", None):
            pygame.draw.rect(self.util.pygame_screen, self.c_dark, self.max_board_rect)
            pygame.display.update(self.max_board_rect)

        n = self.game.size
        board_x, board_y = self.max_board_rect.x, self.max_board_rect.y
        max_px = self.max_board_rect.w
        gap = 1

        usable = max_px - gap * (n - 1)
        tile_sz = usable // n
        actual_px = n * tile_sz + gap * (n - 1)
        self.grid_rect = pygame.Rect(board_x, board_y, actual_px, actual_px)

        sizes = [tile_sz] * n
        xs = [board_x + i * (tile_sz + gap) for i in range(n)]
        ys = [board_y + i * (tile_sz + gap) for i in range(n)]

        self._prepare_tile_surfaces(sizes, xs, ys)
        self.tile_buttons = [[None] * n for _ in range(n)]

        for r in range(n):
            for c in range(n):
                rect = pygame.Rect(xs[c], ys[r], tile_sz, tile_sz)
                btn = self._make_tile_button(
                    f"pz.{r}.{c}", rect,
                    lambda state, rr=r, cc=c: self._on_tile_click(rr, cc)
                )
                self.tile_buttons[r][c] = btn

        self.preview_overlay_btn = self._make_tile_button(
            "pz.preview.overlay", self.grid_rect.copy(),
            lambda state: None
        )
        self.preview_overlay_btn.handle_events = False
        self.preview_overlay_btn.visible = False
        if self.full_image_key and self.full_image_surface is not None:
            self._set_tile_surface(self.preview_overlay_btn, (self.full_image_key, self.full_image_surface))

    def _build_ui(self):
        """ Build square Picture Puzzle board on left and 4-row control panel on right """
        center = self.layout.CENTER
        gap = 1

        board_x, board_y, _, area_h = self._get_game_area(gap)
        self.max_board_rect = pygame.Rect(board_x, board_y, area_h, area_h)
        self.grid_rect = self.max_board_rect.copy()

        self._build_board_buttons()

        panel_x = self.grid_rect.right + gap
        panel_y = board_y
        self.panel_w = (center.right - gap) - panel_x
        panel_h = area_h

        total_rows = 4
        usable_h = panel_h - gap * (total_rows - 1)
        base_h, rem_h = divmod(usable_h, total_rows)
        self.row_heights = [base_h + (1 if r < rem_h else 0) for r in range(total_rows)]

        row_y = [panel_y]
        for h in self.row_heights[:-1]:
            row_y.append(row_y[-1] + h + gap)

        # Row 0: Easy (3x3) / Medium (4x4) / Hard (5x5)
        usable_w3 = self.panel_w - gap * 2
        bw3, rw3 = divmod(usable_w3, 3)
        w3 = [bw3 + (1 if c < rw3 else 0) for c in range(3)]
        x3 = [panel_x, panel_x + w3[0] + gap, panel_x + w3[0] + w3[1] + gap * 2]
        self.max_col_w = min(w3)

        all_btn_labels = self.diff_labels + [self.lbl_image, self.lbl_preview, self.lbl_new]
        min_row_h = min(self.row_heights)
        self.label_font_size = self._fit_font_size(
            all_btn_labels, self.max_col_w, min_row_h, ratio=FONT_SIZE
        )

        self.diff_buttons = []
        for idx, label in enumerate(self.diff_labels):
            rect = pygame.Rect(x3[idx], row_y[0], w3[idx], self.row_heights[0])
            btn = self._make_text_button(
                f"pz.diff.{idx}", label, rect, self.label_font_size,
                lambda state, i=idx: self._on_difficulty_click(i)
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.diff_buttons.append(btn)

        # Row 1: Next Slide Image Selector (left) + Hold-to-Preview Button (right)
        usable_w2 = self.panel_w - gap
        w2_left = usable_w2 // 2
        w2_right = usable_w2 - w2_left

        img_rect = pygame.Rect(panel_x, row_y[1], w2_left, self.row_heights[1])
        self.image_button = self._make_text_button(
            "pz.image", self.lbl_image, img_rect, self.label_font_size,
            lambda state: self._on_next_image_click()
        )
        self.image_button.add_press_listener(lambda state, b=self.image_button: self._on_button_press(b))

        prev_rect = pygame.Rect(panel_x + w2_left + gap, row_y[1], w2_right, self.row_heights[1])
        self.preview_button = self._make_text_button(
            "pz.preview", self.lbl_preview, prev_rect, self.label_font_size,
            lambda state: self._on_preview_release()
        )
        self.preview_button.add_press_listener(lambda state: self._on_preview_press())

        # Row 2: Move Counter / Solved Status Readout
        status_rect = pygame.Rect(panel_x, row_y[2], self.panel_w, self.row_heights[2])
        self.status_box = self._make_text_button(
            "pz.status", "", status_rect, self.label_font_size,
            lambda state: None, bgr=self.c_dark, fgr=self.c_bright
        )

        # Row 3: New Game / Shuffle Button
        new_rect = pygame.Rect(panel_x, row_y[3], self.panel_w, self.row_heights[3] - 1)
        self.new_button = self._make_text_button(
            "pz.new", self.lbl_new, new_rect, self.label_font_size,
            lambda state: self._on_new_click()
        )
        self.new_button.add_press_listener(lambda state, b=self.new_button: self._on_button_press(b))

    # --- Live Visual Drag & Slide Animation ---
    def _cell_at_pos(self, pos):
        if not self.grid_rect or not self.grid_rect.collidepoint(pos):
            return None
        n = self.game.size
        for r in range(n):
            for c in range(n):
                if self.tile_buttons[r][c].bounding_box.collidepoint(pos):
                    return (r, c)
        return None

    def _begin_drag(self, pos):
        self.drag_start_pos = pos
        self.drag_start_cell = self._cell_at_pos(pos)
        self.drag_chain = []
        self.drag_axis = None
        self.drag_max_delta = 0
        self.drag_offset = 0
        self.did_drag = False

        if not self.drag_start_cell or self.game.is_won or self.is_previewing:
            return

        r, c = self.drag_start_cell
        er, ec = self.game.empty_pos
        if (r, c) == (er, ec):
            return

        if r == er:
            self.drag_axis = "x"
            step = 1 if ec > c else -1
            self.drag_chain = [(r, col) for col in range(c, ec, step)]
            src_x = self.tile_buttons[r][c].bounding_box.x
            dst_x = self.tile_buttons[r][c + step].bounding_box.x
            self.drag_max_delta = dst_x - src_x
        elif c == ec:
            self.drag_axis = "y"
            step = 1 if er > r else -1
            self.drag_chain = [(row, c) for row in range(r, er, step)]
            src_y = self.tile_buttons[r][c].bounding_box.y
            dst_y = self.tile_buttons[r + step][c].bounding_box.y
            self.drag_max_delta = dst_y - src_y

    def _render_drag_frame(self, offset):
        """ Draw the sliding tile chain shifted by offset pixels inside self.grid_rect """
        if not self.drag_chain:
            return
        surf = self.util.pygame_screen
        pygame.draw.rect(surf, self.c_dark, self.grid_rect)

        chain_set = set(self.drag_chain)
        n = self.game.size
        for r in range(n):
            for c in range(n):
                if (r, c) in chain_set:
                    continue
                tile_idx = self.game.board[r][c]
                if tile_idx is not None:
                    bb = self.tile_buttons[r][c].bounding_box
                    _, tile_surf = self.tile_surfaces[tile_idx]
                    surf.blit(tile_surf, (bb.x, bb.y), pygame.Rect(0, 0, bb.w, bb.h))

        dx = int(offset) if self.drag_axis == "x" else 0
        dy = int(offset) if self.drag_axis == "y" else 0
        for r, c in self.drag_chain:
            tile_idx = self.game.board[r][c]
            if tile_idx is not None:
                bb = self.tile_buttons[r][c].bounding_box
                _, tile_surf = self.tile_surfaces[tile_idx]
                surf.blit(tile_surf, (bb.x + dx, bb.y + dy), pygame.Rect(0, 0, bb.w, bb.h))

        pygame.display.update(self.grid_rect)

    def _animate_slide(self, start_offset, end_offset, frames=5):
        """ Smoothly interpolate tile chain from start_offset to end_offset """
        if not self.drag_chain:
            return
        for step in range(1, frames + 1):
            t = step / float(frames)
            eased = 1.0 - (1.0 - t) * (1.0 - t)
            cur = start_offset + (end_offset - start_offset) * eased
            self._render_drag_frame(cur)
            time.sleep(0.01)

    def _extract_pointer(self, event):
        """ Return (action_type, pos) for both native mouse events and Peppy WebSocket USEREVENTs """
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP):
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and getattr(event, "button", 1) != 1:
                return None, None
            return event.type, event.pos
        if event.type == pygame.USEREVENT and hasattr(event, "action") and hasattr(event, "pos"):
            return event.action, event.pos
        return None, None

    def handle_event(self, event):
        if not self.visible:
            return

        act, pos = self._extract_pointer(event)
        if act == pygame.MOUSEBUTTONDOWN and pos:
            self._begin_drag(pos)
            if self.drag_chain:
                return

        elif act == pygame.MOUSEMOTION and self.drag_start_pos and pos:
            if self.drag_chain:
                raw = (
                    pos[0] - self.drag_start_pos[0]
                    if self.drag_axis == "x"
                    else pos[1] - self.drag_start_pos[1]
                )
                if abs(raw) >= 4:
                    self.did_drag = True
                if self.drag_max_delta > 0:
                    clamped = max(0, min(self.drag_max_delta, raw))
                else:
                    clamped = min(0, max(self.drag_max_delta, raw))
                if clamped != self.drag_offset:
                    self.drag_offset = clamped
                    self._render_drag_frame(self.drag_offset)
            return

        elif act == pygame.MOUSEBUTTONUP and pos:
            if self.drag_start_cell and self.drag_chain and not self.game.is_won:
                r, c = self.drag_start_cell
                threshold = abs(self.drag_max_delta) * 0.35
                commit = (not self.did_drag) or (abs(self.drag_offset) >= threshold)
                if commit:
                    self._animate_slide(self.drag_offset, self.drag_max_delta, frames=5)
                    self.game.slide(r, c)
                else:
                    self._animate_slide(self.drag_offset, 0, frames=4)
                self.drag_start_pos = None
                self.drag_start_cell = None
                self.drag_chain = []
                self._sync_ui()
                self._notify_web_ui()
                return
            self.drag_start_pos = None
            self.drag_start_cell = None
            self.drag_chain = []

            if self.is_previewing:
                GameScreen.handle_event(self, event)
                self._on_preview_release()
                return

        GameScreen.handle_event(self, event)

    # --- Hold-to-Preview Handlers ---
    def _draw_preview_overlay(self):
        """ Render the complete unshuffled image over self.grid_rect while Preview is held """
        if not self.grid_rect:
            return
        surf = self.util.pygame_screen
        if self.full_image_surface is not None:
            surf.blit(self.full_image_surface, (self.grid_rect.x, self.grid_rect.y))
        else:
            n = self.game.size
            for idx in range(n * n):
                r, c = divmod(idx, n)
                bb = self.tile_buttons[r][c].bounding_box
                _, tile_surf = self.tile_surfaces[idx]
                surf.blit(tile_surf, (bb.x, bb.y))
        pygame.display.update(self.grid_rect)

    def _on_preview_press(self):
        self.is_previewing = True
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = True
        self._style_button(self.preview_button, self.lbl_preview, self.c_dark_light, self.c_contrast, self.label_font_size)
        self._draw_preview_overlay()
        self._notify_web_ui()

    def _on_preview_release(self):
        if not self.is_previewing:
            return
        self.is_previewing = False
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = False
        self._sync_ui()
        self._notify_web_ui()

    # --- Control Panel Handlers ---
    def _on_tile_click(self, r, c):
        if self.game.slide(r, c):
            self._sync_ui()
            self._notify_web_ui()

    def _on_difficulty_click(self, idx):
        self.is_previewing = False
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = False
        self.game.new_game(idx)
        self._build_board_buttons()
        self._sync_ui()
        self._notify_web_ui()

    def _on_next_image_click(self):
        self.is_previewing = False
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = False
        self.game.next_image()
        self._build_board_buttons()
        self._sync_ui()
        self._notify_web_ui()

    def _on_new_click(self):
        self.is_previewing = False
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = False
        self.game.new_game(self.game.difficulty_idx)
        self._build_board_buttons()
        self._sync_ui()
        self._notify_web_ui()

    def _set_tile_surface(self, btn, tile_item):
        is_empty = tile_item is None
        cell_bg = self.c_dark_light if is_empty else self.c_dark

        btn.selected = False
        btn.bgr = cell_bg
        btn.state.bgr = cell_bg
        if btn.components[0]:
            btn.components[0].bgr = cell_bg
            btn.components[0].fgr = cell_bg

        if not is_empty:
            icon = tile_item
        else:
            icon = ("", pygame.Surface((btn.bounding_box.w, btn.bounding_box.h), pygame.SRCALPHA))

        btn.state.icon_base = icon
        btn.state.icon_selected = icon
        if len(btn.components) > 1 and btn.components[1]:
            btn.components[1].bounding_box = btn.bounding_box.copy()
            btn.components[1].content = icon
            btn.components[1].image_filename = icon[0] if icon[0] else None
            btn.components[1].content_x = btn.bounding_box.x
            btn.components[1].content_y = btn.bounding_box.y

    def _sync_ui(self):
        """ Refresh puzzle tiles, difficulty tabs, image/preview buttons, move counter, and New button """
        self._clear_outer_margins()
        surf = self.util.pygame_screen
        if self.grid_rect:
            pygame.draw.rect(surf, self.c_dark, self.grid_rect)

        n = self.game.size
        for r in range(n):
            for c in range(n):
                btn = self.tile_buttons[r][c]
                tile_idx = self.game.board[r][c]
                if tile_idx is None:
                    btn.handle_events = False
                    self._set_tile_surface(btn, None)
                else:
                    btn.handle_events = not self.game.is_won
                    self._set_tile_surface(btn, self.tile_surfaces[tile_idx])
                    bb = btn.bounding_box
                    _, tile_surf = self.tile_surfaces[tile_idx]
                    surf.blit(tile_surf, (bb.x, bb.y), pygame.Rect(0, 0, bb.w, bb.h))

        all_btn_labels = self.diff_labels + [self.lbl_image, self.lbl_preview, self.lbl_new]
        label_font = self._fit_font_size(
            all_btn_labels, self.max_col_w, min(self.row_heights), ratio=FONT_SIZE
        )
        self.label_font_size = label_font

        for idx, btn in enumerate(self.diff_buttons):
            active = idx == self.game.difficulty_idx
            fg = self.c_contrast if active else self.c_bright
            self._style_button(btn, self.diff_labels[idx], self.c_dark_light, fg, label_font)

        w2_left = self.image_button.bounding_box.w
        total_imgs = len(self.game.image_paths)
        img_txt = f"{self.lbl_image} {self.game.image_idx + 1}/{total_imgs}" if total_imgs > 0 else self.lbl_image
        img_font = min(
            label_font,
            self._fit_font_size([img_txt], w2_left, self.row_heights[1], ratio=1.0),
        )
        self._style_button(self.image_button, img_txt, self.c_dark_light, self.c_bright, img_font)

        prev_fg = self.c_contrast if self.is_previewing else self.c_bright
        self._style_button(self.preview_button, self.lbl_preview, self.c_dark_light, prev_fg, label_font)

        status_bg = self.c_dark
        if self.game.is_won:
            status_txt = self.lbl_won
            status_bg = self.c_contrast
            status_fg = self.c_dark
        else:
            status_txt = f"{self.lbl_moves}: {self.game.moves}"
            status_fg = self.c_bright
        status_font = min(
            label_font,
            self._fit_font_size([status_txt], self.panel_w, self.row_heights[2], ratio=1.0),
        )
        self._style_button(self.status_box, status_txt, status_bg, status_fg, status_font)

        new_fg = self.c_contrast if self.game.is_won else self.c_bright
        self._style_button(self.new_button, self.lbl_new, self.c_dark_light, new_fg, label_font)

        if self.is_previewing:
            self._draw_preview_overlay()
        elif self.grid_rect:
            pygame.display.update(self.grid_rect)

    def draw(self):
        GameScreen.draw(self)
        self._sync_ui()

    def set_current(self, state=None):
        GameScreen.set_current(self, state)
        self.is_previewing = False
        if self.preview_overlay_btn:
            self.preview_overlay_btn.visible = False
        self._load_labels()
        self._sync_ui()

    def add_screen_observers(self, update_observer, redraw_observer):
        self.update_observer = update_observer
        GameScreen.add_screen_observers(self, update_observer, redraw_observer)
        tile_set = {btn for row in self.tile_buttons for btn in row}
        for comp in self.components:
            if comp in tile_set or comp is self.preview_overlay_btn:
                if hasattr(comp, "press_listeners"):
                    comp.press_listeners.clear()
                if hasattr(comp, "release_listeners") and update_observer in comp.release_listeners:
                    comp.release_listeners.remove(update_observer)
