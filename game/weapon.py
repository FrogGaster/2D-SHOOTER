"""Weapon definitions and logic."""

from .constants import WEAPON_PISTOL, WEAPON_SHOTGUN, WEAPON_MACHINEGUN

WEAPONS = {
    WEAPON_PISTOL: {
        "damage": 15,
        "speed": 600,
        "fire_rate": 0.3,  # seconds between shots
        "bullet_count": 1,
        "spread": 0,
        "ammo": -1,  # infinite
    },
    WEAPON_SHOTGUN: {
        "damage": 8,
        "speed": 500,
        "fire_rate": 0.8,
        "bullet_count": 5,
        "spread": 0.3,
        "ammo": 20,
    },
    WEAPON_MACHINEGUN: {
        "damage": 6,
        "speed": 700,
        "fire_rate": 0.08,
        "bullet_count": 1,
        "spread": 0.05,
        "ammo": 60,
    },
}


def get_weapon_data(weapon_id: str) -> dict:
    """Get weapon stats by id."""
    return WEAPONS.get(weapon_id, WEAPONS[WEAPON_PISTOL])
