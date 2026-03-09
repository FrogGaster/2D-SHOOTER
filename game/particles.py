"""Simple particle effects."""

import math
import random
from dataclasses import dataclass


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    color: tuple
    size: float = 3


def create_sparks(x: float, y: float, count: int = 6) -> list[Particle]:
    """Sparks when projectile hits wall."""
    particles = []
    for _ in range(count):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(50, 150)
        particles.append(Particle(
            x=x, y=y,
            vx=math.cos(angle) * speed,
            vy=math.sin(angle) * speed,
            life=0.3,
            color=(255, 200, 100),
            size=2,
        ))
    return particles


def create_hit(x: float, y: float) -> list[Particle]:
    """Impact effect when player hit."""
    particles = []
    for _ in range(4):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(30, 80)
        particles.append(Particle(
            x=x, y=y,
            vx=math.cos(angle) * speed,
            vy=math.sin(angle) * speed,
            life=0.2,
            color=(255, 80, 80),
            size=4,
        ))
    return particles


def update_particle(p: Particle, dt: float) -> bool:
    """Update particle. Returns False if dead."""
    p.x += p.vx * dt
    p.y += p.vy * dt
    p.life -= dt
    p.vx *= 0.95
    p.vy *= 0.95
    return p.life > 0
