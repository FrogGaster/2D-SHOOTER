"""Game server - run first, then connect with clients."""

import os
import sys
import logging

# Game damage/projectile logging
logging.getLogger("game").setLevel(logging.INFO)
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from game.constants import DEFAULT_PORT, TICK_RATE
from game.server_game import ServerGame
from network.discovery import ServerBeacon
from network.server_net import ServerNet


def main():
    port = int(os.environ.get("PORT", DEFAULT_PORT))
    local_only = os.environ.get("LISTEN", "local").lower() != "public"
    map_name = "arena"
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--map" and i + 1 < len(args):
            map_name = args[i + 1]
            i += 2
            continue
        if args[i].isdigit():
            port = int(args[i])
        i += 1
    map_path = Path(__file__).parent / "maps" / f"{map_name}.json"

    game = ServerGame(str(map_path))
    net = ServerNet(port)

    def on_input(player_id: str, msg: dict):
        if msg.get("type") == "nick":
            if player_id in game.players:
                game.players[player_id].nickname = str(msg.get("name", ""))[:16]
            return
        if msg.get("type") != "input":
            return
        dx = msg.get("dx", 0)
        dy = msg.get("dy", 0)
        angle = msg.get("angle", 0)
        firing = msg.get("firing", False)
        sprinting = msg.get("sprinting", False)
        game.process_input(player_id, dx, dy, angle, firing, 1.0 / TICK_RATE, sprinting)

    def on_connect(player_id: str):
        game.add_player(player_id)

    def on_disconnect(player_id: str):
        game.remove_player(player_id)

    net.on_connect = on_connect
    net.on_input = on_input
    net.on_disconnect = on_disconnect

    net.start(local_only=local_only)
    beacon = ServerBeacon(port, lambda: len(game.players))
    beacon.start()
    addr = "127.0.0.1" if local_only else "0.0.0.0"
    print(f"Server listening on {addr}:{port}" + (" (local only)" if local_only else " (public)"))
    print("Damage logging: PROJECTILE_SPAWN, DAMAGE_HIT, KILL")
    print(f"Map: {map_name}")
    print("Waiting for 2 players...")

    import time
    try:
        clock = __import__("time").time
        tick_interval = 1.0 / TICK_RATE
        last_tick = clock()
        while True:
            time.sleep(0.001)
            now = clock()
            if now - last_tick >= tick_interval:
                game.update(1.0 / TICK_RATE)
                game.start_game()
                if game.game_started:
                    net.broadcast(game.get_state())
                else:
                    net.broadcast({
                        "type": "lobby",
                        "players": [p.to_dict() for p in game.players.values()],
                        "walls": list(game.walls),
                        "game_started": False,
                    })
                last_tick = now
    except KeyboardInterrupt:
        pass
    finally:
        beacon.stop()
        net.stop()


if __name__ == "__main__":
    main()
