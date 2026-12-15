"""A clock the tests move by hand, and a helper that drives the rules engine tick by tick."""


class FakeClock:
    def __init__(self, start=1_000_000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds
        return self.now


def run_ticks(game, clock, seconds, p95, tick=0.25, rps=10.0, ready_pods=2, leaders=()):
    """Advance `seconds` in `tick` steps; `p95` is a number, None, or a function of elapsed round
    time. Stops early when the round ends. Returns the clock value of the last tick."""
    steps = round(seconds / tick)
    for _ in range(steps):
        clock.advance(tick)
        elapsed = clock.now - game.start if game.start is not None else 0.0
        value = p95(elapsed) if callable(p95) else p95
        game.update(clock.now, value, rps, ready_pods, list(leaders))
        if game.winner is not None:
            break
    return clock.now
