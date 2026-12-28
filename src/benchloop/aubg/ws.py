"""WebSocket frames (RFC 6455) over a socket that is already open, for both ends. Only what the stream needs."""
from __future__ import annotations

import base64
import hashlib
import os
import socket
import struct
import threading

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
TEXT, BINARY, CLOSE, PING, PONG = 1, 2, 8, 9, 10
MOST = 16 * 1024 * 1024


class Closed(Exception):
    """The other side is gone. ``code`` 1006: without a word."""

    def __init__(self, code: int = 1006, reason: str = "") -> None:
        super().__init__(f"{code} {reason}".strip())
        self.code, self.reason = code, reason


def accept_of(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()


def new_key() -> str:
    return base64.b64encode(os.urandom(16)).decode()


class Socket:
    """``client``: whose frames are masked, as the standard wants of a client."""

    def __init__(self, sock: socket.socket, client: bool, already: bytes = b"") -> None:
        self.sock, self.client, self.buffer, self.lock, self.done = sock, client, bytearray(already), threading.Lock(), False

    def _exactly(self, n: int) -> bytes:
        while len(self.buffer) < n:
            try:
                got = self.sock.recv(1 << 16)
            except (OSError, ValueError) as error:
                raise Closed() from error
            if not got:
                raise Closed()
            self.buffer += got
        out = bytes(self.buffer[:n])
        del self.buffer[:n]
        return out

    def send(self, kind: int, payload: bytes) -> None:
        size = len(payload)
        bit = 0x80 if self.client else 0
        head = struct.pack("!BB", 0x80 | kind, bit | (size if size < 126 else 126 if size < 1 << 16 else 127))
        head += b"" if size < 126 else struct.pack("!H", size) if size < 1 << 16 else struct.pack("!Q", size)
        if self.client:
            mask = os.urandom(4)
            head += mask
            whole = int.from_bytes(payload, "big") ^ int.from_bytes((mask * (size // 4 + 1))[:size], "big") if size else 0
            payload = whole.to_bytes(size, "big")
        with self.lock:
            if self.done:
                raise Closed()
            try:
                self.sock.sendall(head + payload)
            except OSError as error:
                raise Closed() from error

    def text(self, message: str) -> None:
        self.send(TEXT, message.encode())

    def receive(self) -> tuple[int, bytes]:
        """The next text or binary message. Pings are answered here; a close ends it as :class:`Closed`."""
        kind, whole = 0, b""
        while True:
            first, second = self._exactly(2)
            size = second & 0x7F
            size = struct.unpack("!H", self._exactly(2))[0] if size == 126 else struct.unpack("!Q", self._exactly(8))[0] if size == 127 else size
            if size > MOST:
                self.close(1009, "too large")
                raise Closed(1009, "too large")
            mask = self._exactly(4) if second & 0x80 else b""
            payload = self._exactly(size)
            if mask and size:
                payload = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (size // 4 + 1))[:size], "big")).to_bytes(size, "big")
            op = first & 0x0F
            if op == PING:
                self.send(PONG, payload)
            elif op == CLOSE:
                code = struct.unpack("!H", payload[:2])[0] if size >= 2 else 1005
                self.close(code)
                raise Closed(code, payload[2:].decode("utf-8", "replace"))
            elif op != PONG:
                kind, whole = kind or op, whole + payload
                if first & 0x80:
                    return kind, whole

    def close(self, code: int = 1000, reason: str = "") -> None:
        try:
            self.send(CLOSE, struct.pack("!H", code if code != 1005 else 1000) + reason.encode()[:120])
        except Closed:
            pass
        self.done = True

    def drop(self) -> None:
        """Without a word, as a network does."""
        self.done = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
