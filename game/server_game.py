"""Server-side game logic."""

import logging
import math
import random
from typing import Optional

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("game")

from .constants import KILL_LIMIT, PLAYER_MAX_HP, PLAYER_MAX_SHIELD, WEAPON_PISTOL, WEAPON_SHOTGUN, WEAPON_MACHINEGUN
from .map import MapData, load_map
from .pickup import PICKUP_AMMO, PICKUP_HEALTH, PICKUP_SHIELD, PICKUP_WEAPON, Pickup
from .player import Player
from .projectile import Projectile
from .weapon import get_weapon_data


class ServerGame:
    """Authoritative game state on server."""

    def __init__(self, map_path: str = "maps/arena.json"):
        self.walls: MapData = []
        self.spawn_points: list[tuple[float, float]] = []
        self.load_map(map_path)

        self.players: dict[str, Player] = {}
        self.projectiles: list[Projectile] = []
        self.pickups: list[Pickup] = []
        self.tick: int = 0
        self.game_started: bool = False
        self.game_over: bool = False
        self.winner_id: str | None = None
        self.round_num: int = 1
        self.round_start_tick: int = 0

    def load_map(self, map_path: str) -> None:
        """Load map and optionally spawn pickups."""
        self.walls, self.spawn_points = load_map(map_path)
        self.pickups = self._create_default_pickups()

    def _create_default_pickups(self) -> list[Pickup]:
        """Create pickup locations on map (in open areas)."""
        pickups = []
        for _ in range(2):
            for _ in range(20):
                x = random.randint(100, 700)
                y = random.randint(80, 520)
                if not self._point_in_wall(x, y):
                    pickups.append(Pickup(x, y, PICKUP_HEALTH, 50))
                    break
        # Weapon pickups
        pickups.append(Pickup(400, 150, PICKUP_WEAPON, WEAPON_SHOTGUN))
        pickups.append(Pickup(400, 450, PICKUP_WEAPON, WEAPON_MACHINEGUN))
        pickups.append(Pickup(200, 300, PICKUP_SHIELD, 50))
        return pickups

    def _point_in_wall(self, x: float, y: float) -> bool:
        for wx, wy, ww, wh in self.walls:
            if wx <= x <= wx + ww and wy <= y <= wy + wh:
                return True
        return False

    def add_player(self, player_id: str) -> bool:
        """Add player, assign spawn. Returns False if lobby full."""
        if len(self.players) >= 2:
            return False
        idx = len(self.players)
        sx, sy = self.spawn_points[idx % len(self.spawn_points)]
        color = (100, 150, 255) if idx == 0 else (255, 100, 100)
        self.players[player_id] = Player(player_id, sx, sy, 0, color=color)
        return True

    def remove_player(self, player_id: str) -> None:
        self.players.pop(player_id, None)

    def start_game(self) -> None:
        """Start match when 2 players connected (only init once)."""
        if len(self.players) == 2 and not self.game_started:
            self.game_started = True
            self.game_over = False
            self.winner_id = None
            self.round_num = 1
            self.round_start_tick = self.tick
            for p in self.players.values():
                p.hp = PLAYER_MAX_HP
                p.weapon = WEAPON_PISTOL
                p.ammo = -1

    def process_input(self, player_id: str, dx: float, dy: float, angle: float, firing: bool, dt: float, sprinting: bool = False) -> None:
        """Process player input."""
        if player_id not in self.players:
            return
        p = self.players[player_id]
        if p.hp <= 0:
            return

        p.angle = angle
        p.move(dx, dy, self.walls, dt, sprinting=sprinting)
        self.check_pickups(player_id)

        if firing and p.can_shoot(self.tick / 60.0):
            log.debug("FIRE player=%s", player_id)
            self._spawn_projectiles(p, self.tick / 60.0)

    def _spawn_projectiles(self, player: Player, current_time: float) -> None:
        """Spawn projectiles based on weapon."""
        data = get_weapon_data(player.weapon)
        count = data["bullet_count"]
        spread = data["spread"]

        for i in range(count):
            off = (i - count / 2) * spread if count > 1 else 0
            angle = player.angle + off
            proj = Projectile(
                x=player.x,
                y=player.y,
                angle=angle,
                speed=data["speed"],
                damage=data["damage"],
                owner_id=player.player_id,
            )
            self.projectiles.append(proj)
            player.consume_ammo()
            player.last_shot = current_time
        log.info("PROJECTILE_SPAWN owner=%s pos=(%.0f,%.0f) angle=%.2f count=%d dmg=%.0f",
                 player.player_id, player.x, player.y, player.angle, count, data["damage"])

    def update(self, dt: float) -> None:
        """Update game state."""
        self.tick += 1
        current_time = self.tick / 60.0

        # Projectiles - store prev pos for swept collision
        new_proj = []
        for proj in self.projectiles:
            prev_x, prev_y = proj.x, proj.y
            if proj.update(dt):
                hit_wall = self._projectile_hit_wall(proj)
                if hit_wall:
                    log.debug("PROJECTILE_HIT_WALL pos=(%.0f,%.0f)", proj.x, proj.y)
                else:
                    hit = self._projectile_hit_player_swept(proj, prev_x, prev_y)
                    if hit:
                        pass  # logged in hit function
                    else:
                        new_proj.append(proj)
            else:
                log.debug("PROJECTILE_EXPIRED")
        self.projectiles = new_proj

        # Pickups
        for pu in self.pickups:
            if not pu.active:
                pu.respawn_time -= dt
                if pu.respawn_time <= 0:
                    pu.active = True
                    pu.respawn_time = 10.0

        # Respawn dead players
        for p in self.players.values():
            if p.hp <= 0:
                p.hp = PLAYER_MAX_HP
                idx = list(self.players.keys()).index(p.player_id)
                sx, sy = self.spawn_points[idx % len(self.spawn_points)]
                p.x, p.y = sx, sy

    def _projectile_hit_wall(self, proj: Projectile) -> bool:
        for wx, wy, ww, wh in self.walls:
            if self._circle_rect_collide(proj.x, proj.y, proj.radius, wx, wy, ww, wh):
                return True
        return False

    def _circle_rect_collide(self, cx: float, cy: float, cr: float, rx: float, ry: float, rw: float, rh: float) -> bool:
        closest_x = max(rx, min(cx, rx + rw))
        closest_y = max(ry, min(cy, ry + rh))
        dist_sq = (cx - closest_x) ** 2 + (cy - closest_y) ** 2
        return dist_sq <= cr ** 2

    def _projectile_hit_player(self, proj: Projectile) -> bool:
        """Point collision - can miss due to tunneling."""
        for pid, p in self.players.items():
            if pid == proj.owner_id or p.hp <= 0:
                continue
            dist = math.hypot(proj.x - p.x, proj.y - p.y)
            if dist < 15 + proj.radius:
                p.take_damage(proj.damage)
                log.info("DAMAGE_HIT target=%s dmg=%.0f hp_after=%.0f dist=%.1f",
                         pid, proj.damage, p.hp, dist)
                if p.hp <= 0:
                    killer = self.players[proj.owner_id]
                    killer.kills += 1
                    if killer.kills >= KILL_LIMIT:
                        self.game_over = True
                        self.winner_id = proj.owner_id
                    log.info("KILL killer=%s victim=%s", proj.owner_id, pid)
                return True
        return False

    def _projectile_hit_player_swept(self, proj: Projectile, prev_x: float, prev_y: float) -> bool:
        """Swept collision: check segment from (prev_x,prev_y) to (proj.x,proj.y) vs player circle."""
        for pid, p in self.players.items():
            if pid == proj.owner_id or p.hp <= 0:
                continue
            # Closest point on segment to circle center
            dx = proj.x - prev_x
            dy = proj.y - prev_y
            seg_len = math.hypot(dx, dy) or 1e-6
            t = max(0, min(1, ((p.x - prev_x) * dx + (p.y - prev_y) * dy) / (seg_len * seg_len)))
            closest_x = prev_x + t * dx
            closest_y = prev_y + t * dy
            dist = math.hypot(closest_x - p.x, closest_y - p.y)
            if dist < 15 + proj.radius:
                p.take_damage(proj.damage)
                log.info("DAMAGE_HIT target=%s dmg=%.0f hp_after=%.0f dist=%.1f (swept)",
                         pid, proj.damage, p.hp, dist)
                if p.hp <= 0:
                    killer = self.players[proj.owner_id]
                    killer.kills += 1
                    if killer.kills >= KILL_LIMIT:
                        self.game_over = True
                        self.winner_id = proj.owner_id
                    log.info("KILL killer=%s victim=%s", proj.owner_id, pid)
                return True
        return False

    def check_pickups(self, player_id: str) -> None:
        """Check if player collects any pickup."""
        if player_id not in self.players:
            return
        p = self.players[player_id]
        for pu in self.pickups:
            if not pu.active:
                continue
            dist = math.hypot(pu.x - p.x, pu.y - p.y)
            if dist < pu.radius + 15:
                self._apply_pickup(p, pu)
                pu.active = False

    def _apply_pickup(self, player: Player, pu: Pickup) -> None:
        if pu.pickup_type == PICKUP_HEALTH:
            player.heal(int(pu.value))
        elif pu.pickup_type == PICKUP_WEAPON:
            player.weapon = str(pu.value)
            data = get_weapon_data(player.weapon)
            player.ammo = data["ammo"] if data["ammo"] > 0 else -1
        elif pu.pickup_type == PICKUP_AMMO:
            player.ammo = min(60, player.ammo + int(pu.value))
        elif pu.pickup_type == PICKUP_SHIELD:
            player.shield = min(PLAYER_MAX_SHIELD, player.shield + int(pu.value))

    def get_state(self) -> dict:
        """Serialize full game state for clients."""
        return {
            "type": "state",
            "tick": self.tick,
            "players": [p.to_dict() for p in self.players.values()],
            "projectiles": [pr.to_dict() for pr in self.projectiles],
            "pickups": [pu.to_dict() for pu in self.pickups],
            "walls": list(self.walls),
            "game_started": self.game_started,
            "game_over": self.game_over,
            "winner_id": self.winner_id,
            "round_num": self.round_num,
            "round_start_tick": self.round_start_tick,
            "kill_limit": KILL_LIMIT,
            "round_phase": "round_start" if self.tick - self.round_start_tick < 120 else ("game_over" if self.game_over else "playing"),
        }
