"""Server networking."""

import json
import socket
import threading
from typing import Callable, Optional

from game.constants import DEFAULT_PORT


class ServerNet:
    """TCP server for game connections."""

    def __init__(self, port: int = DEFAULT_PORT):
        self.port = port
        self.sock: socket.socket | None = None
        self.clients: dict[socket.socket, str] = {}  # socket -> player_id
        self.running = False
        self.on_connect: Callable[[str], None] | None = None
        self.on_input: Callable[[str, dict], None] | None = None
        self.on_disconnect: Callable[[str], None] | None = None

    def start(self, local_only: bool = True) -> None:
        """Start server. local_only=True binds to 127.0.0.1 (localhost only)."""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        bind_addr = "127.0.0.1" if local_only else "0.0.0.0"
        self.sock.bind((bind_addr, self.port))
        self.sock.listen(2)
        self.sock.settimeout(0.5)
        self.running = True
        accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        accept_thread.start()

    def _accept_loop(self) -> None:
        player_id = 0
        while self.running and self.sock:
            try:
                conn, addr = self.sock.accept()
                print(f"[Server] Connection from {addr[0]}:{addr[1]}")
                if len(self.clients) >= 2:
                    self._send(conn, {"type": "error", "msg": "Lobby full"})
                    conn.close()
                    continue
                pid = f"p{player_id}"
                player_id += 1
                self.clients[conn] = pid
                self._send(conn, {"type": "join", "player_id": pid})
                if self.on_connect:
                    self.on_connect(pid)
                print(f"[Server] Player {pid} joined")
                t = threading.Thread(target=self._recv_loop, args=(conn, pid), daemon=True)
                t.start()
            except socket.timeout:
                continue
            except OSError:
                break

    def _recv_loop(self, conn: socket.socket, player_id: str) -> None:
        buffer = b""
        while self.running:
            try:
                data = conn.recv(4096)
                if not data:
                    break
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    try:
                        msg = json.loads(line.decode())
                        if self.on_input:
                            self.on_input(player_id, msg)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        pass
            except (ConnectionResetError, BrokenPipeError, OSError):
                break
        conn.close()
        self.clients.pop(conn, None)
        if self.on_disconnect:
            self.on_disconnect(player_id)

    def broadcast(self, msg: dict) -> None:
        data = (json.dumps(msg) + "\n").encode()
        for conn in list(self.clients.keys()):
            try:
                conn.sendall(data)
            except (ConnectionResetError, BrokenPipeError, OSError):
                pass

    def _send(self, conn: socket.socket, msg: dict) -> None:
        try:
            conn.sendall((json.dumps(msg) + "\n").encode())
        except (ConnectionResetError, BrokenPipeError, OSError):
            pass

    def stop(self) -> None:
        self.running = False
        if self.sock:
            self.sock.close()
            self.sock = None
        for conn in list(self.clients.keys()):
            try:
                conn.close()
            except OSError:
                pass
        self.clients.clear()
