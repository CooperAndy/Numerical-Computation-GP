"""Binary-mask preparation and ordered outer-contour extraction.

Coordinates are always stored as ``(x, y)``.  The returned contour is closed:
the first point is repeated as the last point.  Only NumPy and Pillow are
required so the reference artifacts can be reproduced without OpenCV.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image


_DIRS = np.asarray(
    [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)],
    dtype=np.int64,
)


def load_binary_mask(path: str | Path) -> np.ndarray:
    """Load any nonzero mask value as foreground and return a bool array."""
    return np.asarray(Image.open(path).convert("L")) > 0


def largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep the largest 8-connected foreground component."""
    src = np.asarray(mask, dtype=bool)
    h, w = src.shape
    seen = np.zeros_like(src)
    best: list[tuple[int, int]] = []
    for y, x in zip(*np.nonzero(src & ~seen)):
        if seen[y, x]:
            continue
        q = deque([(int(y), int(x))])
        seen[y, x] = True
        component: list[tuple[int, int]] = []
        while q:
            cy, cx = q.popleft()
            component.append((cy, cx))
            for dx, dy in _DIRS:
                ny, nx = cy + int(dy), cx + int(dx)
                if 0 <= ny < h and 0 <= nx < w and src[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if len(component) > len(best):
            best = component
    out = np.zeros_like(src)
    if best:
        yy, xx = zip(*best)
        out[np.asarray(yy), np.asarray(xx)] = True
    return out


def fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill background regions not connected to the image border (4-neighbour)."""
    src = np.asarray(mask, dtype=bool)
    h, w = src.shape
    external = np.zeros_like(src)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not src[y, x] and not external[y, x]:
                external[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if not src[y, x] and not external[y, x]:
                external[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and not src[ny, nx] and not external[ny, nx]:
                external[ny, nx] = True
                q.append((ny, nx))
    return ~external


def trace_outer_contour(mask: np.ndarray) -> np.ndarray:
    """Trace one ordered 8-connected outer boundary with Moore-neighbour tracing."""
    src = np.pad(np.asarray(mask, dtype=bool), 1)
    ys, xs = np.nonzero(src)
    if len(xs) == 0:
        raise ValueError("mask has no foreground")
    # Deterministic start: leftmost foreground pixel on the topmost occupied row.
    min_y = int(ys.min())
    start_x = int(xs[ys == min_y].min())
    start = np.asarray((start_x, min_y), dtype=np.int64)
    current = start.copy()
    back = current + np.asarray((-1, 0), dtype=np.int64)
    initial_back = back.copy()
    points = [current.copy()]
    max_steps = int(src.size * 4)
    for _ in range(max_steps):
        rel = tuple((back - current).tolist())
        try:
            start_idx = [tuple(v) for v in _DIRS].index(rel)
        except ValueError as exc:
            raise RuntimeError("invalid Moore backtrack state") from exc
        found = None
        found_idx = None
        for offset in range(1, 9):
            idx = (start_idx + offset) % 8
            candidate = current + _DIRS[idx]
            if src[candidate[1], candidate[0]]:
                found, found_idx = candidate, idx
                break
        if found is None or found_idx is None:
            raise ValueError("isolated foreground pixel cannot form a contour")
        new_back = current + _DIRS[(found_idx - 1) % 8]
        current, back = found, new_back
        if np.array_equal(current, start) and np.array_equal(back, initial_back):
            points.append(current.copy())
            break
        points.append(current.copy())
    else:
        raise RuntimeError("contour tracing did not close")
    contour = np.asarray(points, dtype=np.float64)
    contour -= 1.0  # remove padding offset
    return contour


def prepare_outer_mask(mask: np.ndarray) -> np.ndarray:
    """Keep the principal vehicle component and fill its internal holes."""
    return fill_holes(largest_component(mask))


def save_mask_255(mask: np.ndarray, path: str | Path) -> None:
    """Save a binary mask with the documented PNG encoding 0/255."""
    Image.fromarray(np.asarray(mask, dtype=np.uint8) * 255, mode="L").save(path)
