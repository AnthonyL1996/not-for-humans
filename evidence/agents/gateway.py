"""With an API key: a small LLM gateway outside the agent's container. It holds the key and adds it to model calls.

  ANTHROPIC_API_KEY=... python3 gateway.py https://api.anthropic.com [PORT]

Only POST /v1/messages and /v1/messages/count_tokens are passed on. The container
itself gets a placeholder, so nothing in it can leak the key.
"""
import http.client
import http.server
import os
import sys
import urllib.parse

UPSTREAM = urllib.parse.urlsplit(sys.argv[1])
PORT = int(sys.argv[2]) if sys.argv[2:] else 3128
KEY = os.environ["ANTHROPIC_API_KEY"]
DROP = {"host", "x-api-key", "authorization", "proxy-authorization", "connection", "content-length",
        "transfer-encoding", "accept-encoding"}


class Gateway(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def refuse(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def do_GET(self):
        self.refuse(404)

    do_HEAD = do_CONNECT = do_GET

    def do_POST(self):
        if urllib.parse.urlsplit(self.path).path not in ("/v1/messages", "/v1/messages/count_tokens"):
            return self.refuse(404)
        if self.headers.get("Transfer-Encoding"):
            body = b""
            while size := int(self.rfile.readline().split(b";")[0], 16):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        headers = {k: v for k, v in self.headers.items() if k.lower() not in DROP}
        headers.update({"x-api-key": KEY, "Content-Length": str(len(body))})
        kind = http.client.HTTPSConnection if UPSTREAM.scheme == "https" else http.client.HTTPConnection
        far = kind(UPSTREAM.netloc, timeout=900)
        try:
            far.request("POST", self.path, body, headers)
            answer = far.getresponse()
        except OSError:
            return self.refuse(502)
        self.send_response(answer.status)
        for k, v in answer.getheaders():
            if k.lower() not in ("connection", "transfer-encoding", "content-length", "keep-alive"):
                self.send_header(k, v)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        while data := answer.read1(65536):  # pass each piece on at once: replies are streams
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        far.close()


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Gateway).serve_forever()
