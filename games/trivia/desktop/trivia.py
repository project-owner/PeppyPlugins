import base64
import io
import pygame
from ui.screen.gamescreen import GameScreen
from ui.state import State
from util.config import LABELS
from util.keys import KEY_TRIVIA
from game.trivia.desktop.triviautil import TriviaUtil, TRIVIA_CATEGORIES

class TriviaScreen(GameScreen):
    """ Interactive Multilingual Trivia Screen powered by OpenTDB """

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_TRIVIA, listeners)
        self.game = TriviaUtil(util, on_question_ready=self._on_async_question_ready)

        self.cat_labels = []
        self.cat_buttons = []
        self.question_box = None
        self.question_rect = None
        self.choice_buttons = []
        self.prev_button = None
        self.status_box = None
        self.next_button = None
        self._render_seq = 0

        self.cat_col_w = 0
        self.cat_row_h = 0
        self.status_w = 0
        self.bottom_h = 0

        self.lbl_score = "Score"
        self.lbl_loading = "Loading"
        self.lbl_no_internet = "No Internet"
        self.online_enabled = self.util.connected_to_internet

        self._load_labels()
        self._build_ui()
        self._load_next_question()

    def _load_labels(self):
        labels = self.config[LABELS]
        self.cat_labels = [labels.get(key, fallback) for key, fallback, _ in TRIVIA_CATEGORIES]
        self.lbl_score = labels.get("score", "Score")
        self.lbl_loading = labels.get("loading", "Loading")
        self.lbl_no_internet = labels.get("no.internet", "No Internet")

    def _make_custom_button(self, name, rect, action, bgr=None):
        """ Create an image-backed Button whose surface persists across release redraws & Web UI """
        s = State()
        s.name = name
        s.l_name = ""
        s.bounding_box = rect
        s.bgr = bgr if bgr is not None else self.c_dark_light
        s.show_bgr = True
        s.show_img = True
        s.show_label = False
        s.icon_base = ("", pygame.Surface((rect.w, rect.h), pygame.SRCALPHA))
        s.auto_update = True

        btn = self.factory.create_menu_button(
            s, rect, action, scale=False, show_img=True, show_label=False, bgr=s.bgr
        )
        self.add_component(btn)
        return btn

    def _build_ui(self):
        """ Build 3x3 Category Bar + Question Box + 2x2 Answer Buttons + Bottom [<< | Score | >>] Row """
        gap = 1
        area_x, area_y, area_w, area_h = self._get_game_area(gap)

        usable_h = area_h - gap * 6
        cat_h = int(usable_h * 0.095)
        self.cat_row_h = cat_h
        q_h = int(usable_h * 0.255)
        self.bottom_h = int(usable_h * 0.14)
        rem_h = usable_h - (cat_h * 3) - q_h - self.bottom_h
        c_h1 = rem_h // 2
        c_h2 = rem_h - c_h1

        # Top 3x3 Category Buttons
        usable_w3 = area_w - gap * 2
        bw3, rw3 = divmod(usable_w3, 3)
        w3 = [bw3 + (1 if c < rw3 else 0) for c in range(3)]
        x3 = [area_x, area_x + w3[0] + gap, area_x + w3[0] + w3[1] + gap * 2]
        self.cat_col_w = min(w3)
        cat_font = self._fit_font_size(self.cat_labels, self.cat_col_w, cat_h, ratio=0.58, pad_x=10)

        self.cat_buttons = []
        for idx, label in enumerate(self.cat_labels):
            r_idx = idx // 3
            c_idx = idx % 3
            cy = area_y + r_idx * (cat_h + gap)
            rect = pygame.Rect(x3[c_idx], cy, w3[c_idx], cat_h)
            btn = self._make_text_button(
                f"trivia.cat.{idx}", label, rect, cat_font,
                lambda state, i=idx: self._on_category_click(i),
                bgr=self.c_dark_light
            )
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.cat_buttons.append(btn)

        # Question Box
        q_y = area_y + (cat_h + gap) * 3
        self.question_rect = pygame.Rect(area_x, q_y, area_w, q_h)
        self.question_box = self._make_custom_button(
            "trivia.question", self.question_rect,
            lambda state: None,
            bgr=self.c_dark
        )
        self.question_box.handle_events = False

        # 2x2 Answer Buttons
        usable_w2 = area_w - gap
        w1 = usable_w2 // 2
        w2 = usable_w2 - w1
        col_x = [area_x, area_x + w1 + gap]
        ans_y0 = q_y + q_h + gap
        ans_y1 = ans_y0 + c_h1 + gap

        self.choice_buttons = []
        for idx in range(4):
            r_idx = idx // 2
            c_idx = idx % 2
            cw = w1 if c_idx == 0 else w2
            ch = c_h1 if r_idx == 0 else c_h2
            ay = ans_y0 if r_idx == 0 else ans_y1
            rect = pygame.Rect(col_x[c_idx], ay, cw, ch)
            btn = self._make_custom_button(
                f"trivia.choice.{idx}", rect,
                lambda state, i=idx: self._on_choice_click(i),
                bgr=self.c_dark_light
            )
            self.choice_buttons.append(btn)

        # Bottom Row: [Prev << (22%)] + [Score (56%)] + [Next >> (22%)]
        bot_y = ans_y1 + c_h2 + gap
        nav_w = int(usable_w3 * 0.22)
        self.status_w = usable_w3 - nav_w * 2

        prev_rect = pygame.Rect(area_x, bot_y, nav_w, self.bottom_h)
        self.prev_button = self._make_custom_button(
            "trivia.prev", prev_rect,
            lambda state: self._on_prev_click(),
            bgr=self.c_dark
        )

        status_rect = pygame.Rect(area_x + nav_w + gap, bot_y, self.status_w, self.bottom_h)
        self.status_box = self._make_text_button(
            "trivia.status", "", status_rect, 14,
            lambda state: None, bgr=self.c_dark, fgr=self.c_bright
        )

        next_rect = pygame.Rect(area_x + nav_w + self.status_w + gap * 2, bot_y, nav_w, self.bottom_h)
        self.next_button = self._make_custom_button(
            "trivia.next", next_rect,
            lambda state: self._on_next_click(),
            bgr=self.c_dark
        )

    def _clear_center(self):
        center = self.layout.CENTER
        rect = pygame.Rect(center.x, 0, center.w, self.layout.BOTTOM.top)
        pygame.draw.rect(self.util.pygame_screen, (0, 0, 0), rect)

    def _wrap_text(self, text, font, max_w):
        words = text.split()
        lines = []
        cur = ""
        for word in words:
            test = f"{cur} {word}".strip()
            if font.size(test)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def _render_wrapped_surface(self, w, h, text, color, max_lines=None, max_font_cap=24, pad_x=10, pad_y=4):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        if not text:
            return surf

        max_w = max(8, w - pad_x * 2)
        max_h = max(8, h - pad_y * 2)

        best_size = 8
        best_lines = [text]
        upper = min(max_font_cap, max_h if max_lines == 1 else max_h // 2)
        for sz in range(max(9, upper), 7, -1):
            font = self.util.get_font(sz)
            lines = self._wrap_text(text, font, max_w)
            if max_lines is not None and len(lines) > max_lines:
                continue
            if len(lines) * font.get_linesize() <= max_h:
                best_size = sz
                best_lines = lines
                break
        else:
            font = self.util.get_font(best_size)
            lines = self._wrap_text(text, font, max_w)
            best_lines = lines[:max_lines] if max_lines else lines

        font = self.util.get_font(best_size)
        line_h = font.get_linesize()
        descent = abs(font.get_descent())
        visual_h = len(best_lines) * line_h - descent
        cur_y = max(pad_y, (h - visual_h) // 2)

        for line in best_lines:
            txt_surf = font.render(line, True, color)
            tx = (w - txt_surf.get_width()) // 2
            surf.blit(txt_surf, (tx, cur_y))
            cur_y += line_h

        return surf

    def _render_nav_surface(self, w, h, direction, color):
        scale = 3
        sw, sh = w * scale, h * scale
        tmp = pygame.Surface((sw, sh), pygame.SRCALPHA)

        cx, cy = sw // 2, sh // 2
        chev_h = max(12, int(sh * 0.42))
        chev_w = max(8, int(chev_h * 0.55))
        spacing = max(6, int(chev_w * 0.85))
        stroke = max(4, int(sh * 0.08))

        half_h = chev_h // 2
        for offset in (-spacing // 2, spacing // 2):
            if direction == "next":
                x_tip = cx + offset + chev_w // 2
                x_base = x_tip - chev_w
                pts = [(x_base, cy - half_h), (x_tip, cy), (x_base, cy + half_h)]
            else:
                x_tip = cx + offset - chev_w // 2
                x_base = x_tip + chev_w
                pts = [(x_base, cy - half_h), (x_tip, cy), (x_base, cy + half_h)]
            pygame.draw.lines(tmp, color, False, pts, stroke)

        return pygame.transform.smoothscale(tmp, (w, h))

    # --- Event Handlers ---
    def _on_async_question_ready(self, success):
        if not success:
            self.online_enabled = self.util.connected_to_internet
        if self.visible:
            self._sync_ui()

    def _on_category_click(self, idx):
        self.game.set_category(idx)
        self._load_next_question()

    def _on_choice_click(self, idx):
        if self.game.answer(idx):
            self._sync_ui()

    def _on_prev_click(self):
        if self.game.prev_question():
            self._sync_ui()

    def _on_next_click(self):
        self._load_next_question()

    def _load_next_question(self):
        if self.online_enabled:
            self.game.request_next_question()
        self._sync_ui()

    def _set_custom_button_surface(self, btn, bg, surf, cache_tag=""):
        btn.selected = False
        btn.bgr = bg
        btn.state.bgr = bg
        if btn.components[0]:
            btn.components[0].bgr = bg
            btn.components[0].fgr = bg

        self._render_seq += 1
        mem_key = f"mem_trivia_{cache_tag}_{self._render_seq}.png"
        img_util = getattr(self.util, "image_util", None)
        if img_util is not None:
            buf = io.BytesIO()
            pygame.image.save(surf, buf, "PNG")
            img_util.image_cache_base64[mem_key] = base64.b64encode(buf.getvalue()).decode()

        icon = (mem_key, surf)
        btn.state.icon_base = icon
        btn.state.icon_selected = icon
        if len(btn.components) > 1 and btn.components[1]:
            btn.components[1].content = icon
            btn.components[1].image_filename = mem_key
            btn.components[1].content_x = btn.bounding_box.x
            btn.components[1].content_y = btn.bounding_box.y
        btn.clean_draw_update()

    def _sync_ui(self):
        self._clear_center()

        cat_font = self._fit_font_size(self.cat_labels, self.cat_col_w, self.cat_row_h, ratio=0.58, pad_x=10)
        for idx, btn in enumerate(self.cat_buttons):
            active = idx == self.game.category_idx
            fg = self.c_contrast if active else self.c_bright
            self._style_button(btn, self.cat_labels[idx], self.c_dark_light, fg, cat_font)

        q = self.game.current
        if not q:
            msg = self.lbl_no_internet if not self.online_enabled else self.lbl_loading
            q_surf = self._render_wrapped_surface(
                self.question_rect.w, self.question_rect.h, msg, self.c_contrast,
                max_lines=2, max_font_cap=22
            )
        else:
            q_surf = self._render_wrapped_surface(
                self.question_rect.w, self.question_rect.h, q["question"], self.c_bright,
                max_font_cap=22, pad_x=14, pad_y=6
            )
        self._set_custom_button_surface(self.question_box, self.c_dark, q_surf, "q")

        has_q = q is not None
        choices = q["choices"] if has_q else ["", "", "", ""]
        correct_idx = q["correct_idx"] if has_q else -1
        sel_idx = q["selected_idx"] if has_q else None

        for idx, btn in enumerate(self.choice_buttons):
            btn.handle_events = has_q and sel_idx is None
            if not has_q:
                fg = self.c_medium
            elif sel_idx is None:
                fg = self.c_bright
            elif idx == correct_idx:
                fg = self.c_contrast
            else:
                fg = self.c_medium
            bb = btn.bounding_box
            surf = self._render_wrapped_surface(
                bb.w, bb.h, choices[idx] if has_q else "", fg,
                max_lines=2, max_font_cap=18, pad_x=8, pad_y=4
            )
            self._set_custom_button_surface(btn, self.c_dark_light, surf, f"c{idx}")

        can_prev = self.game.can_go_prev()
        self.prev_button.handle_events = can_prev
        prev_col = self.c_bright if can_prev else self.c_medium
        prev_surf = self._render_nav_surface(
            self.prev_button.bounding_box.w, self.prev_button.bounding_box.h, "prev", prev_col
        )
        self._set_custom_button_surface(self.prev_button, self.c_dark, prev_surf, "prev")

        score_txt = f"{self.lbl_score}: {self.game.score}/{self.game.total_answered}"
        s_font = self._fit_font_size([score_txt], self.status_w, self.bottom_h, ratio=0.55, pad_x=10)
        self._style_button(self.status_box, score_txt, self.c_dark, self.c_bright, s_font)

        self.next_button.handle_events = self.online_enabled or (self.game.history_idx + 1 < len(self.game.history))
        next_col = self.c_contrast if (has_q and sel_idx is not None) else self.c_bright
        next_surf = self._render_nav_surface(
            self.next_button.bounding_box.w, self.next_button.bounding_box.h, "next", next_col
        )
        self._set_custom_button_surface(self.next_button, self.c_dark, next_surf, "next")

        center = self.layout.CENTER
        pygame.display.update(pygame.Rect(center.x, 0, center.w, self.layout.BOTTOM.top))
        self._notify_web_ui()

    def set_current(self, state=None):
        GameScreen.set_current(self, state)
        self.online_enabled = self.util.connected_to_internet
        self._load_labels()
        if self.online_enabled:
            self.game.ensure_prefetch()
        if not self.game.current and self.online_enabled:
            self._load_next_question()
        else:
            self._sync_ui()
