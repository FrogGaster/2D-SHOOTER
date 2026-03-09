"""Player entity."""

import math
from dataclasses import dataclass, field
from typing import Optional

from .constants import (
    PLAYER_MAX_HP,
    PLAYER_MAX_SHIELD,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    PLAYER_SPRINT_COOLDOWN,
    PLAYER_SPRINT_DURATION,
    PLAYER_SPRINT_MULT,
)
from .weapon import WEAPON_PISTOL, get_weapon_data


@dataclass
class Player:
    """Player state."""

    player_id: str
    x: float
    y: float
    angle: float
    hp: float = PLAYER_MAX_HP
    weapon: str = WEAPON_PISTOL
    ammo: int = -1  # -1 = infinite
    kills: int = 0
    deaths: int = 0
    last_shot: float = 0.0
    color: tuple = (100, 150, 255)
    nickname: str = ""
    shield: float = 0
    sprint_remaining: float = PLAYER_SPRINT_DURATION
    sprint_cooldown: float = 0

    def move(self, dx: float, dy: float, walls: list, dt: float, sprinting: bool = False) -> None:
        """Move player with wall collision."""
        if sprinting and self.sprint_cooldown <= 0 and self.sprint_remaining > 0:
            mult = PLAYER_SPRINT_MULT
            self.sprint_remaining = max(0, self.sprint_remaining - dt)
            if self.sprint_remaining <= 0:
                self.sprint_cooldown = PLAYER_SPRINT_COOLDOWN
        else:
            mult = 1
            if self.sprint_cooldown > 0:
                self.sprint_cooldown = max(0, self.sprint_cooldown - dt)
            elif not sprinting and self.sprint_remaining < PLAYER_SPRINT_DURATION:
                self.sprint_remaining = min(PLAYER_SPRINT_DURATION, self.sprint_remaining + dt * 0.5)
        step = PLAYER_SPEED * mult * dt
        new_x = self.x + dx * step
        new_y = self.y + dy * step

        for wall in walls:
            rx, ry, rw, rh = wall
            # Check horizontal movement
            test_x = new_x
            if self._rect_circle_collide(rx, ry, rw, rh, test_x, self.y):
                new_x = self.x
            # Check vertical movement
            test_y = new_y
            if self._rect_circle_collide(rx, ry, rw, rh, self.x, test_y):
                new_y = self.y

        self.x = new_x
        self.y = new_y

    def _rect_circle_collide(self, rx: float, ry: float, rw: float, rh: float, cx: float, cy: float) -> bool:
        """Check if circle at (cx, cy) collides with rect."""
        closest_x = max(rx, min(cx, rx + rw))
        closest_y = max(ry, min(cy, ry + rh))
        dist_sq = (cx - closest_x) ** 2 + (cy - closest_y) ** 2
        return dist_sq <= PLAYER_RADIUS ** 2

    def take_damage(self, amount: float) -> bool:
        """Apply damage (shield first). Returns True if player died."""
        if self.shield > 0:
            from_shield = min(self.shield, amount)
            self.shield -= from_shield
            amount -= from_shield
        if amount > 0:
            self.hp = max(0, self.hp - amount)
        if self.hp <= 0:
            self.deaths += 1
            return True
        return False

    def heal(self, amount: float) -> None:
        """Heal player."""
        self.hp = min(PLAYER_MAX_HP, self.hp + amount)

    def can_shoot(self, current_time: float) -> bool:
        """Check if player can fire based on fire rate."""
        data = get_weapon_data(self.weapon)
        if self.ammo == 0:
            return False
        return current_time - self.last_shot >= data["fire_rate"]

    def consume_ammo(self) -> None:
        """Use one ammo (if not infinite)."""
        if self.ammo > 0:
            self.ammo -= 1

    def to_dict(self) -> dict:
        return {
            "player_id": self.player_id,
            "x": self.x,
            "y": self.y,
            "angle": self.angle,
            "hp": self.hp,
            "weapon": self.weapon,
            "ammo": self.ammo,
            "kills": self.kills,
            "deaths": self.deaths,
            "color": list(self.color),
            "nickname": self.nickname,
            "shield": self.shield,
            "sprint_remaining": self.sprint_remaining,
            "sprint_cooldown": self.sprint_cooldown,
        }

    @staticmethod
    def from_dict(d: dict) -> "Player":
        return Player(
            player_id=d["player_id"],
            x=d["x"],
            y=d["y"],
            angle=float(d["angle"]),
            hp=float(d.get("hp", PLAYER_MAX_HP)),
            weapon=d.get("weapon", WEAPON_PISTOL),
            ammo=int(d.get("ammo", -1)),
            kills=int(d.get("kills", 0)),
            deaths=int(d.get("deaths", 0)),
            color=tuple(d["color"]) if "color" in d else (100, 150, 255),
            nickname=d.get("nickname", ""),
            shield=float(d.get("shield", 0)),
            sprint_remaining=float(d.get("sprint_remaining", PLAYER_SPRINT_DURATION)),
            sprint_cooldown=float(d.get("sprint_cooldown", 0)),
        )
