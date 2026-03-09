"""Pickup items."""

from dataclasses import dataclass
from typing import Optional

PICKUP_HEALTH = "health"
PICKUP_WEAPON = "weapon"
PICKUP_AMMO = "ammo"
PICKUP_SHIELD = "shield"


@dataclass
class Pickup:
    """Pickup item on the map."""

    x: float
    y: float
    pickup_type: str
    value: str | int  # weapon id or amount
    respawn_time: float = 10.0
    radius: float = 20.0
    active: bool = True

    def to_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "pickup_type": self.pickup_type,
            "value": self.value if isinstance(self.value, int) else str(self.value),
            "respawn_time": self.respawn_time,
            "radius": self.radius,
            "active": self.active,
        }

    @staticmethod
    def from_dict(d: dict) -> "Pickup":
        val = d["value"]
        if d["pickup_type"] == PICKUP_WEAPON:
            val = str(val)
        else:
            val = int(val)
        return Pickup(
            x=d["x"],
            y=d["y"],
            pickup_type=d["pickup_type"],
            value=val,
            respawn_time=d.get("respawn_time", 10.0),
            radius=d.get("radius", 20.0),
            active=d.get("active", True),
        )
