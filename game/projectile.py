"""Projectile logic."""

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Projectile:
    """A single projectile."""

    x: float
    y: float
    angle: float
    speed: float
    damage: float
    owner_id: str
    lifetime: float = 2.0
    radius: float = 4.0

    def update(self, dt: float) -> bool:
        """Update position. Returns False if projectile should be removed."""
        self.x += math.cos(self.angle) * self.speed * dt
        self.y += math.sin(self.angle) * self.speed * dt
        self.lifetime -= dt
        return self.lifetime > 0

    def to_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "angle": self.angle,
            "speed": self.speed,
            "damage": self.damage,
            "owner_id": self.owner_id,
            "lifetime": self.lifetime,
            "radius": self.radius,
        }

    @staticmethod
    def from_dict(d: dict) -> "Projectile":
        return Projectile(
            x=d["x"],
            y=d["y"],
            angle=d["angle"],
            speed=d["speed"],
            damage=d["damage"],
            owner_id=d["owner_id"],
            lifetime=d.get("lifetime", 2.0),
            radius=d.get("radius", 4.0),
        )
