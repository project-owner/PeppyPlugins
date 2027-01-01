import html
import random
import threading
import time
import requests
from util.config import CURRENT, LANGUAGE

OPENTDB_HOST = "https://opentdb.com"
OPENTDB_BASE = OPENTDB_HOST + "/api.php?amount=10&type=multiple"
PREFETCH_TARGET = 3

TRIVIA_CATEGORIES = [
    ("any", "Any", None),
    ("history", "History", 23),
    ("sports", "Sports", 21),
    ("film", "Film", 11),
    ("music", "Music", 12),
    ("animals", "Animals", 27),
    ("art", "Art", 25),
    ("computers", "Computers", 18),
    ("vehicles", "Vehicles", 28),
]

class TriviaUtil:
    """ Utility class for fetching OpenTDB trivia questions with rate-limit handling & background cache """

    def __init__(self, util, on_question_ready=None):
        self.util = util
        self.on_question_ready = on_question_ready
        self.category_idx = 0
        self.raw_queues = {}      # cat_idx -> list of raw OpenTDB dicts
        self.ready_cache = {}     # (cat_idx, lang) -> list of translated question dicts
        self.history = []
        self.history_idx = -1
        self.score = 0
        self.total_answered = 0

        self.lock = threading.Lock()
        self.generation = 0
        self.worker_running = False
        self.waiting_for_first = False
        self.last_fetch_ts = 0.0

    @property
    def current(self):
        if 0 <= self.history_idx < len(self.history):
            return self.history[self.history_idx]
        return None

    def get_current_language_code(self):
        code = self.util.get_weather_language_code(self.util.config[CURRENT][LANGUAGE])
        if code == "cz":
            code = "cs"
        return code

    def _translate_text(self, text, lang):
        """ Translate English text to target language without truncating quotes, numbers, or final characters """
        if not text or lang == "en":
            return text
        stripped = text.strip()
        if not any(ch.isalpha() for ch in stripped):
            return stripped
        try:
            safe_text = stripped.replace('"', "'")
            ends_with_q = safe_text.endswith("?")
            ends_with_punct = safe_text[-1] in ".!?"
            query = safe_text if ends_with_punct else safe_text + "."
            translated = self.util.translate(query, "en", lang)
            if not translated:
                return stripped
            translated = translated.strip()
            if not ends_with_punct and translated.endswith("."):
                translated = translated[:-1].strip()
            if ends_with_q and not translated.endswith("?"):
                translated += "?"
            return translated
        except Exception:
            return stripped

    def set_category(self, idx):
        """ Switch active category, bump generation token, and reset history """
        with self.lock:
            self.category_idx = idx
            self.generation += 1
            self.history = []
            self.history_idx = -1

    def can_go_prev(self):
        return self.history_idx > 0

    def prev_question(self):
        """ Step back to the previous question in history """
        if self.history_idx > 0:
            self.history_idx -= 1
            return True
        return False

    def _fetch_raw_batch(self, cat_idx, gen):
        """ Fetch 10 raw questions from OpenTDB, respecting its 5-second rate limit """
        _, _, cat_id = TRIVIA_CATEGORIES[cat_idx]
        url = OPENTDB_BASE + (f"&category={cat_id}" if cat_id is not None else "")

        for _ in range(3):
            with self.lock:
                if gen != self.generation:
                    return []
                elapsed = time.monotonic() - self.last_fetch_ts

            # OpenTDB enforces 1 request per 5 seconds per IP
            if elapsed < 5.1:
                time.sleep(5.1 - elapsed)

            with self.lock:
                if gen != self.generation:
                    return []
                self.last_fetch_ts = time.monotonic()

            try:
                r = requests.get(url, timeout=6)
                data = r.json()
                code = data.get("response_code")
                if code == 0:
                    return data.get("results", [])
                if code == 5:
                    # Rate limited: loop will wait 5.1s and retry
                    continue
                return []
            except Exception:
                return []
        return []

    def _prepare_item(self, raw, lang):
        """ Unescape HTML, shuffle answers, and translate question & choices into target language """
        question = html.unescape(raw.get("question", ""))
        correct = html.unescape(raw.get("correct_answer", ""))
        incorrect = [html.unescape(ans) for ans in raw.get("incorrect_answers", [])]

        choices = [correct] + incorrect
        random.shuffle(choices)
        correct_idx = choices.index(correct)

        if lang != "en":
            question = self._translate_text(question, lang)
            choices = [self._translate_text(c, lang) for c in choices]

        return {
            "question": question,
            "choices": choices,
            "correct_idx": correct_idx,
            "selected_idx": None,
        }

    def _pop_raw_or_fetch(self, cat_idx, gen):
        """ Pop one raw question from queue or fetch a new batch from OpenTDB """
        with self.lock:
            if gen != self.generation:
                return None
            q = self.raw_queues.setdefault(cat_idx, [])
            if q:
                return q.pop(0)

        batch = self._fetch_raw_batch(cat_idx, gen)
        if not batch:
            return None

        with self.lock:
            if gen != self.generation:
                return None
            q = self.raw_queues.setdefault(cat_idx, [])
            q.extend(batch)
            return q.pop(0) if q else None

    def ensure_prefetch(self):
        """ Start background daemon thread to fill ready_cache up to PREFETCH_TARGET items """
        with self.lock:
            if self.worker_running:
                return
            cat_idx = self.category_idx
            lang = self.get_current_language_code()
            cached = self.ready_cache.get((cat_idx, lang), [])
            if len(cached) >= PREFETCH_TARGET and not self.waiting_for_first:
                return
            self.worker_running = True

        t = threading.Thread(target=self._prefetch_worker, daemon=True)
        t.start()

    def _prefetch_worker(self):
        """ Background loop translating questions and notifying UI if waiting on initial load """
        try:
            while True:
                with self.lock:
                    cat_idx = self.category_idx
                    lang = self.get_current_language_code()
                    gen = self.generation
                    cached = self.ready_cache.setdefault((cat_idx, lang), [])
                    need_notify = self.waiting_for_first
                    if len(cached) >= PREFETCH_TARGET and not need_notify:
                        break

                raw = self._pop_raw_or_fetch(cat_idx, gen)
                if raw is None:
                    with self.lock:
                        if gen == self.generation and self.waiting_for_first:
                            self.waiting_for_first = False
                            cb = self.on_question_ready
                        else:
                            cb = None
                    if cb:
                        cb(False)
                    break

                item = self._prepare_item(raw, lang)

                cb = None
                with self.lock:
                    if gen != self.generation:
                        continue
                    if self.waiting_for_first:
                        self.waiting_for_first = False
                        self.history.append(item)
                        self.history_idx = len(self.history) - 1
                        cb = self.on_question_ready
                    else:
                        self.ready_cache.setdefault((cat_idx, lang), []).append(item)

                if cb:
                    cb(True)
        finally:
            with self.lock:
                self.worker_running = False
                cat_idx = self.category_idx
                lang = self.get_current_language_code()
                need_more = (
                    len(self.ready_cache.get((cat_idx, lang), [])) < PREFETCH_TARGET
                    or self.waiting_for_first
                )
            if need_more:
                self.ensure_prefetch()

    def request_next_question(self):
        """ Pop from ready_cache immediately if available; otherwise queue async load and return False """
        with self.lock:
            if self.history_idx + 1 < len(self.history):
                self.history_idx += 1
                need_prefetch = True
                ready = True
            else:
                cat_idx = self.category_idx
                lang = self.get_current_language_code()
                cached = self.ready_cache.get((cat_idx, lang), [])
                if cached:
                    item = cached.pop(0)
                    self.history.append(item)
                    self.history_idx = len(self.history) - 1
                    self.waiting_for_first = False
                    ready = True
                else:
                    self.waiting_for_first = True
                    ready = False
                need_prefetch = True

        if need_prefetch:
            self.ensure_prefetch()
        return ready

    def answer(self, idx):
        """ Record player's answer choice for the current question """
        q = self.current
        if q is None or q["selected_idx"] is not None:
            return False
        q["selected_idx"] = idx
        self.total_answered += 1
        if idx == q["correct_idx"]:
            self.score += 1
        return True
