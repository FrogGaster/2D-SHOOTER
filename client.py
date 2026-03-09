"""Game client - connect to server and play."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pygame

from game.client_game import ClientGame
from game.sound import init_sounds, play_hit, play_shot
from game.constants import DEFAULT_PORT, FPS, SCREEN_HEIGHT, SCREEN_WIDTH
from network.client_net import ClientNet
from network.discovery import discover_servers


# Menu theme
COLOR_BG = (18, 20, 28)
COLOR_PANEL = (28, 32, 44)
COLOR_PANEL_LIGHT = (38, 44, 58)
COLOR_BORDER = (60, 70, 90)
COLOR_ACCENT = (0, 200, 220)
COLOR_ACCENT_DIM = (0, 150, 170)
COLOR_QUICK = (0, 180, 140)
COLOR_QUICK_DIM = (0, 140, 110)
COLOR_TEXT = (230, 235, 245)
COLOR_TEXT_DIM = (140, 150, 170)
COLOR_HIGHLIGHT = (0, 220, 255)


def draw_rounded_panel(surf, rect, color, border_color, border=2):
    """Draw panel with inner highlight for depth."""
    x, y, w, h = rect
    pygame.draw.rect(surf, border_color, rect)
    pygame.draw.rect(surf, color, (x + border, y + border, w - border * 2, h - border * 2))


def draw_button(surf, rect, text, font, color_fill, color_text):
    x, y, w, h = rect
    pygame.draw.rect(surf, COLOR_BORDER, rect)
    pygame.draw.rect(surf, color_fill, (x + 2, y + 2, w - 4, h - 4))
    txt = font.render(text, True, color_text)
    surf.blit(txt, (x + (w - txt.get_width()) // 2, y + (h - txt.get_height()) // 2 - 1))


def main():
    pygame.init()
    init_sounds()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("2D Shooter")
    clock = pygame.time.Clock()

    font = pygame.font.Font(None, 32)
    font_small = pygame.font.Font(None, 26)
    font_title = pygame.font.Font(None, 56)

    my_player_id = None
    net: ClientNet | None = None
    game = ClientGame(screen)
    game.init_font()
    connected = False
    in_lobby = True
    status = "Нажмите Сканировать для поиска серверов"
    nickname = "Player"
    server_list: list[dict] = []
    selected_idx = -1
    input_add_host = ""
    input_add_port = str(DEFAULT_PORT)
    adding_server = False
    add_focus = 0  # 0=host, 1=port
    nickname_focus = False
    scanning = False
    last_shot_sound = 0  # ms
    hover_btn = -1  # 0=scan, 1=add, 2=quick, 3=connect

    def try_connect(host: str, port: int):
        nonlocal net, connected, status
        net = ClientNet()
        ok, err = net.connect(host, port)
        if ok:
            connected = True
            status = "Подключение..."
        else:
            status = err or "Ошибка подключения"

    def run_scan():
        nonlocal server_list, status, scanning
        scanning = True
        status = "Сканирование..."
        pygame.display.flip()
        try:
            server_list = discover_servers(timeout=2.0)
            status = f"Найдено: {len(server_list)} серверов" if server_list else "Серверы не найдены"
        except Exception as e:
            status = str(e)[:50]
        scanning = False

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        # Process server messages
        if net and connected:
            for msg in net.get_pending():
                if msg.get("type") == "join":
                    my_player_id = msg.get("player_id")
                    game.set_my_id(my_player_id)
                    net.send({"type": "nick", "name": nickname})
                    status = f"Подключен. Ждём противника..."
                elif msg.get("type") == "error":
                    status = msg.get("msg", "Ошибка")
                elif msg.get("type") == "lobby":
                    in_lobby = True
                    plist = msg.get("players", [])
                    if isinstance(plist, list):
                        n = len(plist)
                        if plist:
                            game.players = {p["player_id"]: p for p in plist}
                        game.walls = msg.get("walls", [])
                    else:
                        n = plist
                    status = f"Лобби: {n}/2 игроков"
                    if msg.get("game_started"):
                        in_lobby = False
                elif msg.get("type") == "state":
                    old_hp = game.players.get(my_player_id, {}).get("hp", 100) if my_player_id else 100
                    game.apply_state(msg)
                    in_lobby = False
                    if my_player_id and my_player_id in game.players:
                        new_hp = game.players[my_player_id].get("hp", 100)
                        if new_hp < old_hp:
                            play_hit()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if nickname_focus:
                        nickname_focus = False
                    elif adding_server:
                        adding_server = False
                    else:
                        running = False
                if not connected:
                    if nickname_focus:
                        if event.key == pygame.K_RETURN or event.key == pygame.K_TAB:
                            nickname_focus = False
                        elif event.key == pygame.K_BACKSPACE:
                            nickname = nickname[:-1]
                        elif event.unicode and event.unicode.isprintable() and len(nickname) < 16:
                            nickname += event.unicode
                    elif adding_server:
                        if event.key == pygame.K_RETURN:
                            try:
                                p = int(input_add_port or DEFAULT_PORT)
                                h = input_add_host.strip() or "127.0.0.1"
                                server_list.append({"host": h, "port": p, "players": -1})
                                adding_server = False
                            except ValueError:
                                pass
                        elif event.key == pygame.K_TAB:
                            add_focus = 1 - add_focus
                        elif event.key == pygame.K_BACKSPACE:
                            if add_focus == 0:
                                input_add_host = input_add_host[:-1]
                            else:
                                input_add_port = input_add_port[:-1]
                        elif event.unicode:
                            if add_focus == 0 and event.unicode.isprintable():
                                input_add_host += event.unicode
                            elif add_focus == 1 and event.unicode.isdigit():
                                input_add_port = (input_add_port + event.unicode)[:5]
                    else:
                        if event.key == pygame.K_RETURN and selected_idx >= 0 and server_list:
                            s = server_list[selected_idx]
                            if s["players"] < 2:
                                try_connect(s["host"], s["port"])
                        elif event.key == pygame.K_DOWN:
                            selected_idx = min(selected_idx + 1, len(server_list) - 1)
                        elif event.key == pygame.K_UP:
                            selected_idx = max(selected_idx - 1, 0)
            elif event.type == pygame.MOUSEBUTTONDOWN and not connected:
                mx, my = event.pos
                if 170 <= mx <= 370 and 102 <= my <= 126:
                    nickname_focus = True
                    adding_server = False
                elif adding_server:
                    if 260 <= mx <= 590 and 232 <= my <= 265:
                        add_focus = 0
                    elif 260 <= mx <= 350 and 272 <= my <= 305:
                        add_focus = 1
                elif 80 <= mx <= 230 and 485 <= my <= 527 and not scanning:
                    run_scan()
                elif 250 <= mx <= 400 and 485 <= my <= 527:
                    adding_server = True
                    add_focus = 0
                elif 420 <= mx <= 570 and 485 <= my <= 527 and not scanning:
                    run_scan()
                    for s in server_list:
                        if s["players"] < 2:
                            try_connect(s["host"], s["port"])
                            break
                    else:
                        status = "Нет свободных серверов" if not server_list else "Все серверы заняты"
                elif 590 <= mx <= 720 and 485 <= my <= 527 and selected_idx >= 0 and server_list:
                    s = server_list[selected_idx]
                    if s["players"] < 2:
                        try_connect(s["host"], s["port"])
                elif 80 <= mx <= 720 and 183 <= my <= 450:
                    row = (my - 183) // 36
                    if 0 <= row < len(server_list):
                        selected_idx = row

        # Button hover
        if not connected and not adding_server:
            mx, my = pygame.mouse.get_pos()
            by, bh = 485, 42
            if by <= my <= by + bh:
                if 80 <= mx <= 230:
                    hover_btn = 0
                elif 250 <= mx <= 400:
                    hover_btn = 1
                elif 420 <= mx <= 570:
                    hover_btn = 2
                elif 590 <= mx <= 720:
                    hover_btn = 3
                else:
                    hover_btn = -1
            else:
                hover_btn = -1

        # Send input when in game
        if net and connected and my_player_id and not in_lobby and game.game_started:
            dx, dy, angle, firing, sprinting = game.get_input()
            if firing:
                now = pygame.time.get_ticks()
                if now - last_shot_sound > 80:
                    play_shot(game.players.get(my_player_id, {}).get("weapon", "pistol"))
                    last_shot_sound = now
            net.send({"type": "input", "dx": dx, "dy": dy, "angle": angle, "firing": firing, "sprinting": sprinting})

        # Draw
        if connected and not in_lobby and game.game_started:
            game.draw(dt)
            pygame.display.set_caption("2D Shooter")
        else:
            screen.fill(COLOR_BG)

            # Title with glow
            title_surf = font_title.render("2D SHOOTER", True, COLOR_ACCENT)
            title_rect = title_surf.get_rect(center=(SCREEN_WIDTH // 2, 55))
            shadow = font_title.render("2D SHOOTER", True, (0, 80, 90))
            screen.blit(shadow, (title_rect.x + 2, title_rect.y + 2))
            screen.blit(title_surf, title_rect)

            sub = font_small.render("выбор сервера", True, COLOR_TEXT_DIM)
            screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 88))

            # Nickname
            screen.blit(font_small.render("Никнейм:", True, COLOR_TEXT_DIM), (80, 106))
            nick_rect = pygame.Rect(170, 102, 200, 24)
            fill_color = COLOR_PANEL_LIGHT if nickname_focus else COLOR_PANEL
            pygame.draw.rect(screen, fill_color, nick_rect)
            pygame.draw.rect(screen, COLOR_ACCENT if nickname_focus else COLOR_BORDER, nick_rect, 1)
            screen.blit(font_small.render((nickname + ("_" if nickname_focus else ""))[:20], True, COLOR_TEXT), (175, 105))

            # Server list panel
            panel = (80, 135, 640, 325)
            draw_rounded_panel(screen, panel, COLOR_PANEL, COLOR_BORDER)
            pygame.draw.rect(screen, COLOR_ACCENT_DIM, (80, 135, 640, 3))
            header = font_small.render("Сервер                     Порт    Игроки", True, COLOR_TEXT_DIM)
            screen.blit(header, (100, 147))

            # List items
            if not server_list:
                empty = font_small.render("Нажмите «Сканировать» или «Добавить»", True, COLOR_TEXT_DIM)
                screen.blit(empty, (SCREEN_WIDTH // 2 - empty.get_width() // 2, 270))
            for i, s in enumerate(server_list):
                y = 183 + i * 36
                if 183 <= y < 450:
                    if i == selected_idx:
                        pygame.draw.rect(screen, COLOR_PANEL_LIGHT, (92, y - 4, 616, 34))
                        pygame.draw.rect(screen, COLOR_ACCENT_DIM, (92, y - 4, 4, 34))
                    color = COLOR_HIGHLIGHT if i == selected_idx else COLOR_TEXT
                    players_str = f"{s['players']}/2" if s["players"] >= 0 else "?"
                    txt = font_small.render(f"{s['host']:22} {s['port']:<6} {players_str}", True, color)
                    screen.blit(txt, (100, y))

            # Buttons
            btn_y, btn_h = 485, 42
            btns = [
                (80, "Сканировать" if not scanning else "Поиск...", COLOR_ACCENT_DIM, 0),
                (250, "Добавить", COLOR_ACCENT_DIM, 1),
                (420, "Быстрый поиск", COLOR_QUICK_DIM, 2),
                (590, "Подключиться", COLOR_ACCENT_DIM, 3),
            ]
            for x, label, col, idx in btns:
                is_quick = idx == 2
                hov = hover_btn == idx
                c = (COLOR_QUICK if hov else COLOR_QUICK_DIM) if is_quick else (COLOR_ACCENT if hov else col)
                draw_button(screen, (x, btn_y, 150, btn_h), label, font_small, c, COLOR_TEXT)

            # Add server popup
            if adding_server:
                overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
                overlay.set_alpha(180)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, 0))
                popup = (180, 180, 440, 200)
                draw_rounded_panel(screen, popup, COLOR_PANEL, COLOR_ACCENT_DIM, 2)
                screen.blit(font_small.render("Добавить сервер", True, COLOR_ACCENT), (220, 198))
                screen.blit(font_small.render("IP", True, COLOR_TEXT_DIM), (200, 238))
                screen.blit(font_small.render(input_add_host or "127.0.0.1", True, COLOR_TEXT), (260, 235))
                if add_focus == 0:
                    pygame.draw.rect(screen, COLOR_ACCENT, (258, 262, 330, 2))
                screen.blit(font_small.render("Порт", True, COLOR_TEXT_DIM), (200, 278))
                screen.blit(font_small.render(input_add_port, True, COLOR_TEXT), (260, 275))
                if add_focus == 1:
                    pygame.draw.rect(screen, COLOR_ACCENT, (258, 302, 80, 2))
                hint = font_small.render("Enter — добавить    Esc — отмена", True, COLOR_TEXT_DIM)
                screen.blit(hint, (280, 340))

            status_text = font_small.render(status, True, COLOR_QUICK)
            screen.blit(status_text, (SCREEN_WIDTH // 2 - status_text.get_width() // 2, 545))

        pygame.display.flip()

    if net:
        net.disconnect()
    pygame.quit()


if __name__ == "__main__":
    main()
