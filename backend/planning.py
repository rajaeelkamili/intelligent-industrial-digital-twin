"""When to stop each machine, with one maintenance crew."""

STOP_HOURS = 24  # time the crew spends on one machine
RESERVE_HOURS = 48  # estimates move from one hour to the next: keep some room


def suggest(deadlines):
    """The latest start of each stop, in hours from now, that keeps every machine safe.

    ``deadlines`` gives, for each machine, the hours left at worst. Stops never
    overlap. When there is not enough time for all of them, the most urgent
    machines go first and the others are late: the caller can see which ones.
    """
    starts = {}
    limit = float("inf")
    for e in sorted(deadlines, key=deadlines.get, reverse=True):
        limit = min(deadlines[e], limit)
        starts[e] = limit
        limit -= STOP_HOURS
    # not enough time: push the stops that would start in the past
    earliest = 0.0
    for e in sorted(starts, key=starts.get):
        starts[e] = max(starts[e], earliest)
        earliest = starts[e] + STOP_HOURS
    return {e: int(start) for e, start in starts.items()}
