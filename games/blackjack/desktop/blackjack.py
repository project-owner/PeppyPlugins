import base64
import io
import pygame
from ui.component import Component
from ui.screen.gamescreen import GameScreen
from ui.state import State
from util.config import LABELS
from util.keys import KEY_BLACKJACK
from game.blackjack.desktop.blackjackutil import BlackjackUtil

class BlackjackScreen(GameScreen):
    """ Interactive Touch Blackjack Screen with 3x Supersampled Cards & Web UI Sync """

    def __init__(self, util, listeners):
        GameScreen.__init__(self, util, KEY_BLACKJACK, listeners)
        self.game = BlackjackUtil()

        self.table_comp = None
        self.table_rect = None
        self.dealer_rect = None
        self.status_rect = None
        self.player_rect = None
        self.reset_btn = None
        self.action_buttons = []
        self.btn_w = 0
        self.btn_h = 0
        self.uniform_font_size = 14
        self._render_seq = 0
        self._reset_seq = 0

        self.lbl_dealer = "Dealer"
        self.lbl_player = "Player"
        self.lbl_hit = "Hit"
        self.lbl_stand = "Stand"
        self.lbl_double = "Double"
        self.lbl_deal = "Deal"
        self.lbl_bust = "Bust"
        self.lbl_push = "Push"
        self.lbl_win = "You Win!"
        self.lbl_lose = "Game Over"
        self.lbl_bj = "Blackjack!"
        self.lbl_won = "Won"
        self.lbl_lost = "Lost"

        self._load_labels()
        self.game.new_deal()
        self._build_ui()
        self._sync_ui()

    def _load_labels(self):
        labels = self.config[LABELS]
        self.lbl_dealer = labels.get("dealer", "Dealer")
        self.lbl_player = labels.get("player", "Player")
        self.lbl_hit = labels.get("hit", "Hit")
        self.lbl_stand = labels.get("stand", "Stand")
        self.lbl_double = labels.get("double", "Double")
        self.lbl_deal = labels.get("deal", "Deal")
        self.lbl_bust = labels.get("bust", "Bust")
        self.lbl_push = labels.get("push", "Push")
        self.lbl_win = labels.get("you.win", "You Win!")
        self.lbl_lose = labels.get("game.over", "Game Over")
        self.lbl_bj = labels.get("blackjack", "Blackjack") + "!"
        self.lbl_won = labels.get("won", "Won")
        self.lbl_lost = labels.get("lost", "Lost")

    def _render_reset_icon(self, w, h, color):
        """ Load and tint Peppy Player's native delete.svg icon with primary & secondary theme colors """
        icon_size = max(12, int(min(w, h) * 0.50))
        img_util = getattr(self.util, "image_util", None)
        if img_util is not None:
            c1 = f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}" if isinstance(color, tuple) else color
            sec = self.c_medium if color == self.c_bright else self.c_dark
            c2 = f"#{sec[0]:02x}{sec[1]:02x}{sec[2]:02x}" if isinstance(sec, tuple) else sec
            loaded = img_util.load_svg_icon("delete", c1, pygame.Rect(0, 0, icon_size, icon_size), color_2=c2)
            if loaded is not None:
                _, svg_surf = loaded
                surf = pygame.Surface((w, h), pygame.SRCALPHA)
                sx = (w - svg_surf.get_width()) // 2
                sy = (h - svg_surf.get_height()) // 2
                surf.blit(svg_surf, (sx, sy))
                return surf

        return pygame.Surface((w, h), pygame.SRCALPHA)

    def _build_ui(self):
        """ Build Dealer zone, full-width Center Communication Bar + Reset icon, Player zone, and 4 Action Buttons """
        center = self.layout.CENTER
        bottom_bar = self.layout.BOTTOM
        left_gap = 1
        right_gap = 1
        top_gap = 1
        nav_gap = 1
        btn_gap = 1

        area_x = center.x + left_gap
        area_y = top_gap
        area_w = center.right - area_x
        area_h = (bottom_bar.top - nav_gap) - area_y

        self.btn_h = max(32, int(area_h * 0.17))
        table_h = area_h - self.btn_h
        self.table_rect = pygame.Rect(area_x, area_y, area_w, table_h)

        init_surf = pygame.Surface((area_w, table_h))
        init_surf.fill(self.c_dark)
        self.table_comp = Component(self.util, ("", init_surf), area_x, area_y, bb=self.table_rect)
        self.table_comp.name = "bj.table"
        self.add_component(self.table_comp)

        status_h = max(26, int(table_h * 0.18))
        hand_h = (table_h - status_h) // 2
        self.dealer_rect = pygame.Rect(0, 0, area_w, hand_h)
        self.status_rect = pygame.Rect(0, hand_h, area_w, status_h)
        self.player_rect = pygame.Rect(0, hand_h + status_h, area_w, table_h - hand_h - status_h)

        # Compact Reset Score icon button on the right edge of the middle communication bar
        reset_h = status_h - 3
        reset_w = max(reset_h + 6, int(status_h * 1.25))
        reset_x = area_x + area_w - reset_w - right_gap
        reset_y = area_y + hand_h + 1
        reset_rect = pygame.Rect(reset_x, reset_y, reset_w, reset_h)

        rst_surf = self._render_reset_icon(reset_w, reset_h, self.c_bright)
        s = State()
        s.name = "bj.reset"
        s.l_name = ""
        s.bounding_box = reset_rect
        s.bgr = self.c_dark_light
        s.show_bgr = True
        s.show_img = True
        s.show_label = False
        s.icon_base = ("", rst_surf)
        s.auto_update = True
        self.reset_btn = self.factory.create_menu_button(
            s, reset_rect, lambda state: self._on_reset_score(),
            scale=False, show_img=True, show_label=False, bgr=self.c_dark_light
        )
        self.reset_btn.add_press_listener(lambda state, b=self.reset_btn: self._on_button_press(b))
        self.add_component(self.reset_btn)

        # Bottom 4 Action Buttons: Deal | Hit | Stand | Double (with 1px gap on right edge)
        usable_w4 = area_w - btn_gap * 3 - right_gap
        bw4, rw4 = divmod(usable_w4, 4)
        w4 = [bw4 + (1 if c < rw4 else 0) for c in range(4)]
        x4 = [area_x]
        for w in w4[:-1]:
            x4.append(x4[-1] + w + btn_gap)
        self.btn_w = min(w4)
        btn_y = area_y + table_h

        action_specs = [
            ("bj.deal", self.lbl_deal, lambda state: self._on_deal()),
            ("bj.hit", self.lbl_hit, lambda state: self._on_hit()),
            ("bj.stand", self.lbl_stand, lambda state: self._on_stand()),
            ("bj.double", self.lbl_double, lambda state: self._on_double()),
        ]
        all_labels = [lbl for _, lbl, _ in action_specs] + [
            f"{self.lbl_dealer}: 21",
            f"{self.lbl_player}: 21",
            self.lbl_bj,
            self.lbl_win,
            self.lbl_lose,
            self.lbl_bust,
            self.lbl_push,
        ]
        self.uniform_font_size = self._fit_font_size(
            all_labels, self.btn_w, self.btn_h, ratio=0.52, pad_x=10
        )

        self.action_buttons = []
        for idx, (name, label, cb) in enumerate(action_specs):
            rect = pygame.Rect(x4[idx], btn_y, w4[idx], self.btn_h)
            btn = self._make_text_button(name, label, rect, self.uniform_font_size, cb)
            btn.add_press_listener(lambda state, b=btn: self._on_button_press(b))
            self.action_buttons.append(btn)

    def _draw_suit(self, surf, suit, cx, cy, r, color):
        """ Draw crisp vector suit pip centered at (cx, cy) with radius r """
        if suit == "diamonds":
            pts = [(cx, cy - r), (cx + int(r * 0.8), cy), (cx, cy + r), (cx - int(r * 0.8), cy)]
            pygame.draw.polygon(surf, color, pts)
        elif suit == "hearts":
            hr = int(r * 0.46)
            pygame.draw.circle(surf, color, (cx - hr, cy - int(r * 0.22)), hr)
            pygame.draw.circle(surf, color, (cx + hr, cy - int(r * 0.22)), hr)
            pts = [
                (cx - int(r * 0.92), cy - int(r * 0.08)),
                (cx + int(r * 0.92), cy - int(r * 0.08)),
                (cx, cy + int(r * 0.95)),
            ]
            pygame.draw.polygon(surf, color, pts)
        elif suit == "spades":
            sr = int(r * 0.44)
            pts = [
                (cx, cy - int(r * 0.95)),
                (cx + int(r * 0.90), cy + int(r * 0.12)),
                (cx - int(r * 0.90), cy + int(r * 0.12)),
            ]
            pygame.draw.polygon(surf, color, pts)
            pygame.draw.circle(surf, color, (cx - sr, cy + int(r * 0.22)), sr)
            pygame.draw.circle(surf, color, (cx + sr, cy + int(r * 0.22)), sr)
            stem = [(cx - int(r * 0.25), cy + r), (cx + int(r * 0.25), cy + r), (cx, cy + int(r * 0.25))]
            pygame.draw.polygon(surf, color, stem)
        else:  # clubs
            cr = int(r * 0.38)
            pygame.draw.circle(surf, color, (cx, cy - int(r * 0.38)), cr)
            pygame.draw.circle(surf, color, (cx - int(r * 0.42), cy + int(r * 0.18)), cr)
            pygame.draw.circle(surf, color, (cx + int(r * 0.42), cy + int(r * 0.18)), cr)
            stem = [(cx - int(r * 0.24), cy + r), (cx + int(r * 0.24), cy + r), (cx, cy + int(r * 0.15))]
            pygame.draw.polygon(surf, color, stem)

    def _render_card_surface(self, cw, ch, card=None, face_down=False):
        """ Render a 3x supersampled playing card surface (Diamond Lattice back / white-red-black face) """
        scale = 3
        sw, sh = cw * scale, ch * scale
        tmp = pygame.Surface((sw, sh), pygame.SRCALPHA)

        radius = max(10, int(min(sw, sh) * 0.12))
        card_rect = pygame.Rect(0, 0, sw, sh)
        white_bg = (255, 255, 255)
        black_ink = (0, 0, 0)
        border_w = scale  # Exact 1px crisp black outline after 3x smoothscale

        if face_down or card is None:
            # White card base + 1px black border matching face-up cards
            pygame.draw.rect(tmp, white_bg, card_rect, border_radius=radius)
            pygame.draw.rect(tmp, black_ink, card_rect, width=border_w, border_radius=radius)

            # Inner teal back panel
            margin = max(10, int(min(sw, sh) * 0.08))
            inner = card_rect.inflate(-margin * 2, -margin * 2)
            inner_r = max(6, radius - margin // 2)

            if inner.w > 12 and inner.h > 12:
                panel = pygame.Surface((inner.w, inner.h), pygame.SRCALPHA)
                panel_rect = pygame.Rect(0, 0, inner.w, inner.h)
                pygame.draw.rect(panel, self.c_dark_light, panel_rect, border_radius=inner_r)

                # Diagonal lattice crosshatch lines
                step = max(14, int(min(inner.w, inner.h) * 0.15))
                line_w = max(2, scale // 2)
                for offset in range(-inner.h, inner.w + inner.h, step):
                    pygame.draw.line(panel, self.c_medium, (offset, 0), (offset + inner.h, inner.h), line_w)
                    pygame.draw.line(panel, self.c_medium, (offset, inner.h), (offset + inner.h, 0), line_w)

                # Mask lattice cleanly to the rounded inner rectangle
                mask = pygame.Surface((inner.w, inner.h), pygame.SRCALPHA)
                pygame.draw.rect(mask, (255, 255, 255, 255), panel_rect, border_radius=inner_r)
                panel.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
                tmp.blit(panel, inner.topleft)

                # Crisp inner frame border
                pygame.draw.rect(tmp, self.c_bright, inner, width=max(3, scale), border_radius=inner_r)

                # Central diamond medallion
                cx, cy = sw // 2, sh // 2
                mr = max(14, int(min(inner.w, inner.h) * 0.23))
                outer_diamond = [
                    (cx, cy - mr),
                    (cx + int(mr * 0.72), cy),
                    (cx, cy + mr),
                    (cx - int(mr * 0.72), cy),
                ]
                pygame.draw.polygon(tmp, self.c_dark, outer_diamond)
                pygame.draw.polygon(tmp, self.c_bright, outer_diamond, width=max(3, scale))

                ir = max(6, int(mr * 0.44))
                inner_diamond = [
                    (cx, cy - ir),
                    (cx + int(ir * 0.72), cy),
                    (cx, cy + ir),
                    (cx - int(ir * 0.72), cy),
                ]
                pygame.draw.polygon(tmp, self.c_contrast, inner_diamond)

            return pygame.transform.smoothscale(tmp, (cw, ch))

        rank, suit = card
        red_ink = (205, 32, 38)
        ink = red_ink if suit in ("hearts", "diamonds") else black_ink

        pygame.draw.rect(tmp, white_bg, card_rect, border_radius=radius)
        pygame.draw.rect(tmp, black_ink, card_rect, width=border_w, border_radius=radius)

        font_sz = max(18, int(sh * 0.27))
        font = self.util.get_font(font_sz)
        r_surf = font.render(rank, True, ink)
        pad = max(8, int(sw * 0.10))
        tmp.blit(r_surf, (pad, int(sh * 0.06)))

        pip_r = max(10, int(min(sw, sh) * 0.19))
        self._draw_suit(tmp, suit, sw // 2, int(sh * 0.62), pip_r, ink)

        return pygame.transform.smoothscale(tmp, (cw, ch))

    def _draw_hand_row(self, target_surf, zone_rect, header_text, hand, hide_second=False):
        """ Render header label on left and fanned/spaced playing cards on right onto target_surf """
        pygame.draw.rect(target_surf, self.c_dark, zone_rect)

        pad = 8
        label_w = max(80, int(zone_rect.w * 0.30))
        l_font = self.util.get_font(self.uniform_font_size)
        t_surf = l_font.render(header_text, True, self.c_bright)
        tx = zone_rect.x + pad
        ty = zone_rect.y + (zone_rect.h - t_surf.get_height()) // 2
        target_surf.blit(t_surf, (tx, ty))

        cards_x0 = zone_rect.x + label_w
        cards_area_w = zone_rect.right - cards_x0 - pad
        ch = max(24, zone_rect.h - pad * 2)
        cw = max(18, int(ch * 0.70))

        n = len(hand)
        if n == 0:
            return

        gap = 6
        total_w = n * cw + (n - 1) * gap
        if total_w <= cards_area_w:
            step = cw + gap
            start_x = cards_x0 + (cards_area_w - total_w) // 2
        else:
            step = max(14, (cards_area_w - cw) // max(1, n - 1))
            start_x = cards_x0

        cy = zone_rect.y + (zone_rect.h - ch) // 2
        for i, card in enumerate(hand):
            cx = start_x + i * step
            c_surf = self._render_card_surface(cw, ch, card, face_down=(hide_second and i == 1))
            target_surf.blit(c_surf, (cx, cy))

    def _clear_blackjack_margins(self):
        """ Clear left, right button edge, top, and bottom separator in black """
        surf = self.util.pygame_screen
        screen_w = surf.get_width()
        center = self.layout.CENTER
        top_b = self.layout.BOTTOM.top
        rects = [
            pygame.Rect(0, 0, center.x + 1, top_b),
            pygame.Rect(center.right - 1, self.table_rect.bottom, screen_w - center.right + 1, top_b - self.table_rect.bottom),
            pygame.Rect(0, 0, screen_w, 1),
            pygame.Rect(0, top_b - 1, screen_w, 1),
        ]
        for r in rects:
            pygame.draw.rect(surf, (0, 0, 0), r)
        pygame.display.update(rects)

    def _draw_table(self):
        """ Render Dealer hand, middle communication bar (Messages left, Score + Reset right), and Player hand """
        if not self.table_rect or not self.table_comp:
            return

        self._clear_blackjack_margins()

        table_surf = pygame.Surface((self.table_rect.w, self.table_rect.h))
        table_surf.fill(self.c_dark)

        d_header = f"{self.lbl_dealer}: {self.game.visible_dealer_value()}"
        self._draw_hand_row(table_surf, self.dealer_rect, d_header, self.game.dealer_hand, hide_second=self.game.hide_dealer_hole)

        # Full-width horizontal communication panel in the middle
        pygame.draw.rect(table_surf, self.c_dark_light, self.status_rect)
        pygame.draw.line(table_surf, (0, 0, 0), (0, self.status_rect.top), (self.status_rect.right, self.status_rect.top), 1)
        pygame.draw.line(table_surf, (0, 0, 0), (0, self.status_rect.bottom - 1), (self.status_rect.right, self.status_rect.bottom - 1), 1)

        pad = 8
        font = self.util.get_font(self.uniform_font_size)

        # Outcome / status message on LEFT of the middle communication panel
        if self.game.outcome == "blackjack":
            msg, col = self.lbl_bj, self.c_contrast
        elif self.game.outcome == "win":
            msg, col = self.lbl_win, self.c_contrast
        elif self.game.outcome == "bust":
            msg, col = self.lbl_bust, self.c_contrast
        elif self.game.outcome == "lose":
            msg, col = self.lbl_lose, self.c_contrast
        elif self.game.outcome == "push":
            msg, col = self.lbl_push, self.c_bright
        else:
            msg, col = "", self.c_bright

        if msg:
            msg_surf = font.render(msg, True, col)
            msg_y = self.status_rect.y + (self.status_rect.h - msg_surf.get_height()) // 2
            table_surf.blit(msg_surf, (self.status_rect.x + pad, msg_y))

        # Permanent Won / Lost score positioned directly left of the Reset button
        score_txt = f"{self.lbl_won}: {self.game.wins}   {self.lbl_lost}: {self.game.losses}"
        score_surf = font.render(score_txt, True, self.c_bright)
        reset_local_x = (self.reset_btn.bounding_box.x - self.table_rect.x) if self.reset_btn else self.status_rect.right
        # 1px black vertical separator before Reset button
        pygame.draw.line(table_surf, (0, 0, 0), (reset_local_x - 1, self.status_rect.top), (reset_local_x - 1, self.status_rect.bottom - 1), 1)
        score_x = reset_local_x - 1 - score_surf.get_width() - pad
        score_y = self.status_rect.y + (self.status_rect.h - score_surf.get_height()) // 2
        table_surf.blit(score_surf, (score_x, score_y))

        p_header = f"{self.lbl_player}: {self.game.hand_value(self.game.player_hand)}"
        self._draw_hand_row(table_surf, self.player_rect, p_header, self.game.player_hand, hide_second=False)

        self._render_seq += 1
        mem_key = f"mem_bj_table_{self._render_seq}.png"
        img_util = getattr(self.util, "image_util", None)
        if img_util is not None:
            buf = io.BytesIO()
            pygame.image.save(table_surf, buf, "PNG")
            img_util.image_cache_base64[mem_key] = base64.b64encode(buf.getvalue()).decode()

        icon = (mem_key, table_surf)
        self.table_comp.content = icon
        self.table_comp.image_filename = mem_key
        self.table_comp.content_x = self.table_rect.x
        self.table_comp.content_y = self.table_rect.y
        self.table_comp.draw()
        self.table_comp.update()

    # --- Event Handlers ---
    def _on_hit(self):
        if self.game.hit():
            self._sync_ui()

    def _on_stand(self):
        if self.game.stand():
            self._sync_ui()

    def _on_double(self):
        if self.game.double_down():
            self._sync_ui()

    def _on_deal(self):
        self.game.new_deal()
        self._sync_ui()

    def _on_reset_score(self):
        self.game.reset_score()
        self._sync_ui()

    def _sync_ui(self):
        """ Refresh table cards, communication banner, reset icon button, and bottom action buttons """
        self._draw_table()

        if self.reset_btn:
            has_score = (self.game.wins > 0 or self.game.losses > 0)
            self.reset_btn.handle_events = has_score
            bb = self.reset_btn.bounding_box
            rst_surf = self._render_reset_icon(bb.w, bb.h, self.c_bright)
            self._reset_seq += 1
            rst_key = f"mem_bj_reset_{self._reset_seq}.png"
            img_util = getattr(self.util, "image_util", None)
            if img_util is not None:
                buf = io.BytesIO()
                pygame.image.save(rst_surf, buf, "PNG")
                img_util.image_cache_base64[rst_key] = base64.b64encode(buf.getvalue()).decode()

            icon = (rst_key, rst_surf)
            self.reset_btn.selected = False
            self.reset_btn.bgr = self.c_dark_light
            self.reset_btn.state.bgr = self.c_dark_light
            if self.reset_btn.components[0]:
                self.reset_btn.components[0].bgr = self.c_dark_light
                self.reset_btn.components[0].fgr = self.c_dark_light
            self.reset_btn.state.icon_base = icon
            self.reset_btn.state.icon_selected = icon
            if len(self.reset_btn.components) > 1 and self.reset_btn.components[1]:
                self.reset_btn.components[1].content = icon
                self.reset_btn.components[1].image_filename = rst_key
                self.reset_btn.components[1].content_x = bb.x
                self.reset_btn.components[1].content_y = bb.y
            self.reset_btn.clean_draw_update()

        states = [
            (self.lbl_deal, True, self.game.round_over),
            (self.lbl_hit, self.game.can_hit(), False),
            (self.lbl_stand, self.game.can_stand(), False),
            (self.lbl_double, self.game.can_double(), False),
        ]

        for idx, (label, enabled, highlight) in enumerate(states):
            btn = self.action_buttons[idx]
            btn.handle_events = enabled
            if highlight:
                fg = self.c_contrast
            elif enabled:
                fg = self.c_bright
            else:
                fg = self.c_medium
            self._style_button(btn, label, self.c_dark_light, fg, self.uniform_font_size, border_color=self.c_dark, border_thickness=0)

        self._notify_web_ui()

    def draw(self):
        GameScreen.draw(self)
        self._sync_ui()

    def set_current(self, state=None):
        GameScreen.set_current(self, state)
        self._load_labels()
        self._sync_ui()
