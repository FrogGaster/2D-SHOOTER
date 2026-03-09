"""Client networking."""

import json
import socket
import threading
from queue import Queue
from typing import Callable, Optional


class ClientNet:
    """TCP client for game connection."""

    def __init__(self):
        self.sock: socket.socket | None = None
        self.running = False
        self.inbox: Queue = Queue()
        self.on_disconnect: Callable[[], None] | None = None

    def connect(self, host: str, port: int, timeout: float = 5.0) -> tuple[bool, str]:
        """Connect to server. Returns (success, error_message)."""
        self.last_error = ""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(timeout)
            self.sock.connect((host, port))
            self.sock.settimeout(None)
            self.running = True
            t = threading.Thread(target=self._recv_loop, daemon=True)
            t.start()
            return True, ""
        except ConnectionRefusedError:
            self.last_error = "Connection refused (сервер не запущен или порт неверный)"
            return False, self.last_error
        except TimeoutError:
            self.last_error = "Connection timeout (сервер недоступен)"
            return False, self.last_error
        except OSError as e:
            self.last_error = str(e) if e.strerror else repr(e)
            return False, self.last_error
        except Exception as e:
            self.last_error = repr(e)
            return False, self.last_error

    def _recv_loop(self) -> None:
        buffer = b""
        while self.running and self.sock:
            try:
                data = self.sock.recv(4096)
                if not data:
                    break
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    try:
                        msg = json.loads(line.decode())
                        self.inbox.put(msg)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        pass
            except (ConnectionResetError, BrokenPipeError, OSError):
                break
        self.running = False
        if self.on_disconnect:
            self.on_disconnect()

    def send(self, msg: dict) -> None:
        if self.sock and self.running:
            try:
                self.sock.sendall((json.dumps(msg) + "\n").encode())
            except (ConnectionResetError, BrokenPipeError, OSError):
                pass

    def get_pending(self) -> list:
        """Get all pending messages."""
        msgs = []
        while not self.inbox.empty():
            try:
                msgs.append(self.inbox.get_nowait())
            except Exception:
                break
        return msgs

    def disconnect(self) -> None:
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
