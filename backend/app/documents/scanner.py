"""ClamAV INSTREAM: bounded local IPC, or synthetic nonproduction loopback."""
import re
import socket
import struct
import time

from .policy import MAX_BYTES


class ScannerUnavailable(Exception):
    """Scanning did not produce an unambiguous clean result."""


class MalwareDetected(Exception):
    """Content remains quarantined; never expose scanner signatures."""


class ClamAvScanner:
    def __init__(self, policy, environment):
        self.policy = policy
        self.environment = environment

    def scan(self, raw):
        policy = self.policy
        try:
            if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
                raise ScannerUnavailable()
            deadline = time.monotonic() + policy.scanner_timeout
            if policy.scanner_unix_socket:
                family, address = socket.AF_UNIX, policy.scanner_unix_socket
            elif self.environment != "production" and policy.scanner_host == "127.0.0.1" and policy.scanner_port:
                family, address = socket.AF_INET, ("127.0.0.1", policy.scanner_port)
            else:
                raise ScannerUnavailable()
            with socket.socket(family, socket.SOCK_STREAM) as connection:
                def bounded():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise ScannerUnavailable()
                    connection.settimeout(remaining)
                bounded()
                connection.connect(address)
                bounded()
                connection.sendall(b"zINSTREAM\0")
                for offset in range(0, len(raw), 65536):
                    chunk = raw[offset:offset+65536]
                    bounded()
                    connection.sendall(struct.pack("!I", len(chunk)) + chunk)
                bounded()
                connection.sendall(b"\0\0\0\0")
                response = b""
                # A single INSTREAM command closes after its one response. Read
                # through EOF so fragmented extra replies cannot masquerade as OK.
                while True:
                    bounded()
                    part = connection.recv(257-len(response))
                    if not part:
                        break
                    response += part
                    if len(response) > 256:
                        raise ScannerUnavailable()
                if response == b"stream: OK\0":
                    return
                if re.fullmatch(rb"stream: [ -~]{1,200} FOUND\x00", response):
                    raise MalwareDetected("Document content was blocked.")
                raise ScannerUnavailable()
        except MalwareDetected:
            raise
        except Exception:
            raise ScannerUnavailable("Document scanning is unavailable.") from None
