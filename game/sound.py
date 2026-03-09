"""Procedural sound effects."""

import math
import pygame
import array


def _make_tone(freq: float, duration: float, volume: float = 0.3, sample_rate: int = 22050) -> pygame.mixer.Sound:
    """Generate a simple tone without numpy."""
    n_samples = int(duration * sample_rate)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        wave = math.sin(2 * math.pi * freq * t) * volume
        wave *= math.exp(-3 * t / duration)
        buf.append(int(wave * 32767))
    return pygame.mixer.Sound(buffer=buf.tobytes())


_sounds: dict[str, pygame.mixer.Sound] = {}


def init_sounds() -> None:
    """Initialize sound effects."""
    try:
        pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        _sounds["shot"] = _make_tone(800, 0.05, 0.2)
        _sounds["shot_heavy"] = _make_tone(400, 0.08, 0.25)
        _sounds["hit"] = _make_tone(200, 0.1, 0.3)
    except Exception:
        pass


def play_shot(weapon: str = "pistol") -> None:
    """Play shoot sound."""
    if "shot" not in _sounds:
        return
    try:
        if weapon in ("shotgun",):
            _sounds["shot_heavy"].play()
        else:
            _sounds["shot"].play()
    except Exception:
        pass


def play_hit() -> None:
    """Play hit/damage sound."""
    if "hit" in _sounds:
        try:
            _sounds["hit"].play()
        except Exception:
            pass
