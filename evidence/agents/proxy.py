"""The only way out of the agent's container: HTTPS to the hosts named on the command line."""
import select
import socket
import socketserver
import sys

ALLOWED = set(sys.argv[1:]) or {"api.anthropic.com"}


class Proxy(socketserver.StreamRequestHandler):
    def handle(self):
        parts = self.rfile.readline(4096).decode("latin-1").split()
        while self.rfile.readline(8192) not in (b"\r\n", b"\n", b""):
            pass
        host, _, port = (parts[1] if len(parts) > 1 else "").rpartition(":")
        if len(parts) != 3 or parts[0] != "CONNECT" or host not in ALLOWED or port != "443":
            self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        try:
            far = socket.create_connection((host, 443), 30)
        except OSError:
            self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        self.wfile.write(b"HTTP/1.1 200 OK\r\n\r\n")
        with far:
            pair = {self.connection: far, far: self.connection}
            while True:
                for ready in select.select(list(pair), [], [])[0]:
                    data = ready.recv(65536)
                    if not data:
                        return
                    pair[ready].sendall(data)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True


if __name__ == "__main__":
    Server(("0.0.0.0", 3128), Proxy).serve_forever()
