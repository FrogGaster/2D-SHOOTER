"""Client-side rendering and input."""

import math
import pygame

from .constants import SCREEN_HEIGHT, SCREEN_WIDTH
from .particles import Particle, create_hit, update_particle
from .weapon import WEAPON_PISTOL


class ClientGame:
    """Client game state and rendering."""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.my_player_id: str | None = None
        self.players: dict[str, dict] = {}
        self.projectiles: list[dict] = []
        self.pickups: list[dict] = []
        self.walls: list = []
        self.game_started: bool = False
        self.game_over: bool = False
        self.winner_id: str | None = None
        self.round_num: int = 1
        self.round_phase: str = "playing"
        self.kill_limit: int = 5
        self.font: pygame.font.Font | None = None
        self._last_my_hp: float = 100
        self._last_proj_count: int = 0
        self.particles: list[Particle] = []
        self.damage_flash: float = 0

    def init_font(self) -> None:
        self.font = pygame.font.Font(None, 36)

    def apply_state(self, state: dict) -> None:
        """Apply server state."""
        self.players = {p["player_id"]: p for p in state.get("players", [])}
        self.projectiles = state.get("projectiles", [])
        self.pickups = state.get("pickups", [])
        self.walls = state.get("walls", [])
        self.game_started = state.get("game_started", False)
        self.game_over = state.get("game_over", False)
        self.winner_id = state.get("winner_id")
        self.round_num = state.get("round_num", 1)
        self.round_phase = state.get("round_phase", "playing")
        self.kill_limit = state.get("kill_limit", 5)
        self._last_proj_count = len(state.get("projectiles", []))
        if self.my_player_id and self.my_player_id in self.players:
            my_hp = self.players[self.my_player_id].get("hp", 100)
            if my_hp < self._last_my_hp:
                self.damage_flash = 0.3
                px = self.players[self.my_player_id].get("x", 400)
                py = self.players[self.my_player_id].get("y", 300)
                self.particles.extend(create_hit(px, py))
            self._last_my_hp = my_hp

    def set_my_id(self, player_id: str) -> None:
        self.my_player_id = player_id

    def get_input(self) -> tuple[float, float, float, bool]:
        """Get current input: (dx, dy, angle, firing)."""
        keys = pygame.key.get_pressed()
        dx = (1 if keys[pygame.K_d] else 0) - (1 if keys[pygame.K_a] else 0)
        dy = (1 if keys[pygame.K_s] else 0) - (1 if keys[pygame.K_w] else 0)
        if dx != 0 and dy != 0:
            norm = math.sqrt(2) / 2
            dx *= norm
            dy *= norm

        mx, my = pygame.mouse.get_pos()
        if self.my_player_id and self.my_player_id in self.players:
            px = self.players[self.my_player_id].get("x", SCREEN_WIDTH / 2)
            py = self.players[self.my_player_id].get("y", SCREEN_HEIGHT / 2)
        else:
            px, py = SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2
        angle = math.atan2(my - py, mx - px)

        firing = pygame.mouse.get_pressed()[0]
        sprinting = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        return dx, dy, angle, firing, sprinting

    def draw(self, dt: float = 0.016) -> None:
        """Render current state."""
        self.screen.fill((30, 30, 40))
        self.damage_flash = max(0, self.damage_flash - dt)
        self.particles = [p for p in self.particles if update_particle(p, dt)]

        # Walls
        for wx, wy, ww, wh in self.walls:
            pygame.draw.rect(self.screen, (80, 80, 90), (int(wx), int(wy), int(ww), int(wh)))
            pygame.draw.rect(self.screen, (60, 60, 70), (int(wx), int(wy), int(ww), int(wh)), 2)

        # Pickups
        for pu in self.pickups:
            if not pu.get("active", True):
                continue
            x, y = int(pu["x"]), int(pu["y"])
            t = pu.get("pickup_type", "health")
            if t == "shield":
                color = (100, 180, 255)
                pygame.draw.rect(self.screen, color, (x - 10, y - 10, 20, 20))
            elif t == "health":
                color = (50, 255, 100)
                pygame.draw.circle(self.screen, color, (x, y), 15)
            elif t == "weapon":
                color = (255, 200, 50)
                pygame.draw.rect(self.screen, color, (x - 12, y - 12, 24, 24))
            else:
                color = (100, 150, 255)
                pygame.draw.polygon(self.screen, color, [(x, y - 15), (x - 10, y + 10), (x + 10, y + 10)])

        # Projectiles
        for proj in self.projectiles:
            px, py = int(proj["x"]), int(proj["y"])
            pygame.draw.circle(self.screen, (255, 255, 100), (px, py), 4)

        # Players
        for pid, p in self.players.items():
            x, y = int(p["x"]), int(p["y"])
            angle = p.get("angle", 0)
            color = tuple(p.get("color", [100, 150, 255]))
            is_me = pid == self.my_player_id
            if is_me and self.damage_flash > 0:
                color = (255, 100, 100)

            pygame.draw.circle(self.screen, color, (x, y), 15)
            if is_me:
                pygame.draw.circle(self.screen, (255, 255, 255), (x, y), 15, 2)

            # Direction indicator
            dx = math.cos(angle) * 25
            dy = math.sin(angle) * 25
            pygame.draw.line(self.screen, (255, 255, 255), (x, y), (int(x + dx), int(y + dy)), 3)

            # Nickname above player
            nick = p.get("nickname", "") or p.get("player_id", "?")
            if self.font:
                nick_surf = self.font.render(nick[:12], True, (255, 255, 255))
                self.screen.blit(nick_surf, (x - nick_surf.get_width() // 2, y - 45))

            # HP bar
            hp = p.get("hp", 100)
            shield = p.get("shield", 0)
            bar_w = 40
            bar_h = 4
            if shield > 0:
                pygame.draw.rect(self.screen, (60, 60, 60), (x - bar_w // 2, y - 32, bar_w, bar_h))
                pygame.draw.rect(self.screen, (100, 180, 255), (x - bar_w // 2, y - 32, int(bar_w * shield / 50), bar_h))
            pygame.draw.rect(self.screen, (60, 60, 60), (x - bar_w // 2, y - 25, bar_w, bar_h))
            pygame.draw.rect(self.screen, (0, 255, 0) if hp > 50 else (255, 200, 0) if hp > 25 else (255, 0, 0),
                            (x - bar_w // 2, y - 25, int(bar_w * hp / 100), bar_h))

        # HUD
        if self.font and self.my_player_id and self.my_player_id in self.players:
            p = self.players[self.my_player_id]
            hp = p.get("hp", 100)
            weapon = p.get("weapon", WEAPON_PISTOL)
            kills = p.get("kills", 0)
            deaths = p.get("deaths", 0)
            ammo = p.get("ammo", -1)
            ammo_str = str(ammo) if ammo >= 0 else "inf"
            nick = p.get("nickname", "") or "Player"
            shield = p.get("shield", 0)
            shield_str = f" [{int(shield)}]" if shield > 0 else ""
            text = self.font.render(f"{nick} | HP: {int(hp)}{shield_str}  {weapon} [{ammo_str}]  K/D: {kills}/{deaths}", True, (255, 255, 255))
            self.screen.blit(text, (10, 10))
            conn_text = self.font.render("Connected", True, (100, 255, 100))
            self.screen.blit(conn_text, (SCREEN_WIDTH - conn_text.get_width() - 10, 10))

        # Overlays: Round start, Win, Defeat
        if self.font and self.round_phase == "round_start":
            msg = f"Round {self.round_num}"
            big = pygame.font.Font(None, 64)
            s = big.render(msg, True, (255, 220, 100))
            rect = s.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
            shadow = big.render(msg, True, (60, 50, 0))
            self.screen.blit(shadow, (rect.x + 2, rect.y + 2))
            self.screen.blit(s, rect)
        elif self.font and self.round_phase == "game_over" and self.winner_id:
            is_winner = self.my_player_id == self.winner_id
            msg = "ПОБЕДА!" if is_winner else "ПОРАЖЕНИЕ"
            color = (100, 255, 100) if is_winner else (255, 100, 100)
            big = pygame.font.Font(None, 72)
            s = big.render(msg, True, color)
            rect = s.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 30))
            shadow = big.render(msg, True, (0, 0, 0))
            self.screen.blit(shadow, (rect.x + 3, rect.y + 3))
            self.screen.blit(s, rect)
            winner_nick = ""
            for p in self.players.values():
                if p.get("player_id") == self.winner_id:
                    winner_nick = p.get("nickname", "") or self.winner_id
                    break
            sub = self.font.render(f"Победитель: {winner_nick}" if winner_nick else "", True, (200, 200, 200))
            self.screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, SCREEN_HEIGHT // 2 + 20))

        # Particles (on top)
        for p in self.particles:
            pygame.draw.circle(self.screen, p.color, (int(p.x), int(p.y)), max(1, int(p.size)))
