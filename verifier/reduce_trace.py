"""Deterministic deletion reduction. The predicate must replay the concrete binary."""
def minimize(trace, fails):
    current = [list(s) for s in trace]
    if not fails(current):
        raise ValueError("input does not reproduce the selected failure")
    changed = True
    while changed:
        changed = False
        for i, segment in enumerate(current):
            candidates = [current[:i] + current[i+1:]]
            candidates += [current[:i] + [segment[:j] + segment[j+1:]] + current[i+1:]
                           for j in range(len(segment))]
            for smaller in candidates:
                if smaller and fails(smaller):
                    current = smaller
                    changed = True
                    break
            if changed:
                break
    return current
