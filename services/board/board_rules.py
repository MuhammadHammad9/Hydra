"""Board rules: the p95 percentile and the four-phase game engine (PRD 4.2, 4.4, 10.2)."""

MIN_SAMPLES = 5
BANNER_S = 8.0


def percentile(values, p=95):
    """Nearest rank over the sorted values: index round(p/100 x (n-1)); None below 5 samples."""
    n = len(values)
    if n < MIN_SAMPLES:
        return None
    return sorted(values)[round(p / 100 * (n - 1))]


class Game:
    """The four-phase rules engine (section 4.2). Time is passed in, so tests need no sleeping."""

    def __init__(self, settings):
        self.s = settings
        self.reset()

    def reset(self):
        self.round = getattr(self, "round", 0)
        self.start = self.end = self.winner = self.winner_at = self.breach_since = None
        self.peak_pods = 0
        self.peak_rps = 0.0
        self.max_breach = 0.0
        self.frozen_leaders = None
        self.history = []
        self._history_second = -1

    def start_round(self, now, round_id):
        self.reset()
        self.round = round_id
        self.start, self.end = now, now + self.s.round_seconds

    def phase(self, now):
        if self.start is None:
            return "lobby"
        if self.winner is not None:
            return "over"
        return "warmup" if now - self.start < self.s.grace_seconds else "battle"

    def update(self, now, p95, rps, ready_pods, leaders):
        """One tick of the rules (10.2). The breach is checked before the clock."""
        if self.start is None or self.winner is not None:
            return
        self.peak_pods = max(self.peak_pods, ready_pods)
        self.peak_rps = max(self.peak_rps, rps)
        second = int(now - self.start)
        if second != self._history_second and len(self.history) < 400:
            self._history_second = second
            self.history.append([float(second), p95])
        if p95 is not None and p95 >= self.s.threshold_ms and self.phase(now) == "battle":
            self.breach_since = self.breach_since if self.breach_since is not None else now
            self.max_breach = max(self.max_breach, now - self.breach_since)
            if now - self.breach_since >= self.s.breach_seconds:
                self._end("players", now, leaders)
        else:
            self.breach_since = None
        if self.winner is None and now >= self.end:
            self._end("cloud", now, leaders)

    def _end(self, winner, now, leaders):
        self.winner, self.winner_at = winner, now
        self.frozen_leaders = list(leaders)

    def breach_seconds(self, now):
        if self.breach_since is None:
            return self.s.breach_seconds * 1.0 if self.winner == "players" else 0.0
        ref = self.winner_at if self.winner_at is not None else now  # frozen once the round ends
        return min(ref - self.breach_since, float(self.s.breach_seconds))

    def time_left(self, now):
        if self.start is None:
            return None
        return 0.0 if self.winner is not None else max(0.0, self.end - now)

    def banner_ms_left(self, now):
        if self.winner_at is None:
            return 0
        return max(0, int((BANNER_S - (now - self.winner_at)) * 1000))
