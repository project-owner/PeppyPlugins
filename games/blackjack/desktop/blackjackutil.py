import random

SUITS = ["spades", "hearts", "diamonds", "clubs"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


class BlackjackUtil:
    """ Game engine for Blackjack (6-deck shoe, Hit, Stand, Double, and Won/Lost score tracking) """

    def __init__(self):
        self.shoe = []
        self.player_hand = []
        self.dealer_hand = []
        self.hide_dealer_hole = True
        self.round_over = False
        self.outcome = None  # "blackjack", "win", "bust", "lose", "push"
        self.wins = 0
        self.losses = 0
        self._build_shoe()

    def _build_shoe(self, decks=6):
        self.shoe = [(rank, suit) for _ in range(decks) for suit in SUITS for rank in RANKS]
        random.shuffle(self.shoe)

    def _draw_card(self):
        if len(self.shoe) < 20:
            self._build_shoe()
        return self.shoe.pop()

    @staticmethod
    def hand_value(hand):
        """ Return optimal Blackjack total (counting Aces as 11 or 1) """
        total = 0
        aces = 0
        for rank, _ in hand:
            if rank == "A":
                aces += 1
                total += 11
            elif rank in ("K", "Q", "J"):
                total += 10
            else:
                total += int(rank)
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total

    def visible_dealer_value(self):
        """ Return visible dealer score (only first card while hole card is hidden) """
        if not self.dealer_hand:
            return 0
        if self.hide_dealer_hole:
            return self.hand_value([self.dealer_hand[0]])
        return self.hand_value(self.dealer_hand)

    def can_hit(self):
        return not self.round_over and self.hand_value(self.player_hand) < 21

    def can_stand(self):
        return not self.round_over

    def can_double(self):
        return not self.round_over and len(self.player_hand) == 2

    def new_deal(self):
        """ Start a fresh hand and check for immediate naturals """
        self.player_hand = [self._draw_card(), self._draw_card()]
        self.dealer_hand = [self._draw_card(), self._draw_card()]
        self.hide_dealer_hole = True
        self.round_over = False
        self.outcome = None

        p_val = self.hand_value(self.player_hand)
        d_val = self.hand_value(self.dealer_hand)
        if p_val == 21 or d_val == 21:
            self.hide_dealer_hole = False
            self.round_over = True
            if p_val == 21 and d_val == 21:
                self.outcome = "push"
            elif p_val == 21:
                self.outcome = "blackjack"
                self.wins += 1
            else:
                self.outcome = "lose"
                self.losses += 1

    def hit(self):
        """ Draw one card for the player; end round immediately on bust or 21 """
        if not self.can_hit():
            return False
        self.player_hand.append(self._draw_card())
        val = self.hand_value(self.player_hand)
        if val > 21:
            self.hide_dealer_hole = False
            self.round_over = True
            self.outcome = "bust"
            self.losses += 1
        elif val == 21:
            self.stand()
        return True

    def double_down(self):
        """ Draw one card and stand """
        if not self.can_double():
            return False
        self.player_hand.append(self._draw_card())
        if self.hand_value(self.player_hand) > 21:
            self.hide_dealer_hole = False
            self.round_over = True
            self.outcome = "bust"
            self.losses += 1
        else:
            self.stand()
        return True

    def stand(self):
        """ Reveal dealer's hole card, draw dealer to 17+, and resolve outcome """
        if self.round_over:
            return False
        self.hide_dealer_hole = False
        while self.hand_value(self.dealer_hand) < 17:
            self.dealer_hand.append(self._draw_card())

        p_val = self.hand_value(self.player_hand)
        d_val = self.hand_value(self.dealer_hand)
        self.round_over = True

        if d_val > 21 or p_val > d_val:
            self.outcome = "win"
            self.wins += 1
        elif p_val < d_val:
            self.outcome = "lose"
            self.losses += 1
        else:
            self.outcome = "push"
        return True

    def reset_score(self):
        """ Reset cumulative Won / Lost counters to zero """
        self.wins = 0
        self.losses = 0    
