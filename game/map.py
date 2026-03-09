"""Map and walls."""

import json
from pathlib import Path
from typing import List, Tuple

MapData = List[Tuple[float, float, float, float]]  # [(x, y, w, h), ...]


def load_map(map_path: str) -> tuple[MapData, list[tuple[float, float]]]:
    """Load map from JSON. Returns (walls, spawn_points)."""
    path = Path(map_path)
    if not path.exists():
        return _default_map()

    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    walls = [tuple(w) for w in data.get("walls", [])]
    spawns = [tuple(s) for s in data.get("spawn_points", [(100, 100), (700, 500)])]
    return walls, spawns


def _default_map() -> tuple[MapData, list[tuple[float, float]]]:
    """Simple default arena."""
    walls = [
        (0, 0, 800, 20),
        (0, 580, 800, 20),
        (0, 0, 20, 600),
        (780, 0, 20, 600),
    ]
    spawns = [(150, 300), (650, 300)]
    return walls, spawns
