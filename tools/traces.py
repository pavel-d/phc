"""Collapse overlapping grid runs and trim unused fanout in the copper graph."""

from collections import defaultdict


def simplify(raw, terminals, planes):
    edges = defaultdict(dict)
    vias = set()

    def join(a, b, w):
        edges[a][b] = edges[b][a] = max(w, edges[a].get(b, 0))

    for line in raw.splitlines():
        op, n, *args = line.split()
        if op == "V":
            x, y = map(int, args)
            v = (n, -1, x, y)
            vias.add(v)
            if n in planes:
                terminals.add(v)
            for l in range(4):
                join(v, (n, l, x, y), 0)
        else:
            l, x, y, a, b = map(int, args[:5])
            steps = max(abs(x - a), abs(y - b))
            dx, dy = (a - x) // steps, (b - y) // steps
            for i in range(steps):
                join((n, l, x, y), (n, l, x + dx, y + dy), float(args[5]))
                x += dx
                y += dy
    stack = list(edges)
    while stack:
        p = stack.pop()
        if p not in terminals and len(edges[p]) == 1:
            q = next(iter(edges[p]))
            del edges[p][q], edges[q][p]
            stack.append(q)

    def vertex(p):
        if p[1] < 0 or p in terminals or len(edges[p]) != 2:
            return True
        a, b = edges[p]
        return (
            a[:2] != b[:2]
            or a[2] + b[2] != 2 * p[2]
            or a[3] + b[3] != 2 * p[3]
            or edges[p][a] != edges[p][b]
        )

    for p in edges:
        n, l, x, y = p
        if p in vias:
            if edges[p] or n in planes:
                yield f"V {n} {x} {y}"
        elif vertex(p):
            for q, w in edges[p].items():
                if not w:
                    continue
                prev = p
                while not vertex(q):
                    nxt = next(a for a in edges[q] if a != prev)
                    prev, q = q, nxt
                if p < q:
                    yield f"T {n} {l} {x} {y} {q[2]} {q[3]} {w}"
