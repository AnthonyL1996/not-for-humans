"""A fake model API for free tests of the real Claude Code. It never leaves the machine.

  python3 mock_api.py PORT TOKENS_PER_CALL STEPS_JSON REQUEST_LOG

Each request gets the next step; the last one repeats. Steps: {"text": ...},
{"bash": ...}, {"tool": NAME, "input": {...}} or {"status": 429, "message": ...}.
"""
import http.server
import json
import sys

PORT, TOKENS, STEPS, LOG = int(sys.argv[1]), int(sys.argv[2]), json.loads(sys.argv[3]), sys.argv[4]
count = 0


class Api(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(200, "application/json", b"{}")

    do_HEAD = do_GET

    def do_POST(self):
        global count
        request = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        with open(LOG, "a") as f:
            f.write(json.dumps(dict(request, _key=self.headers.get("x-api-key"))) + "\n")
        step = STEPS[min(count, len(STEPS) - 1)]
        count += 1
        if "status" in step:
            error = {"type": "error", "error": {"type": "api_error", "message": step["message"]}}
            return self.reply(step["status"], "application/json", json.dumps(error).encode())
        if "bash" in step:
            step = {"tool": "Bash", "input": {"command": step["bash"], "description": "test"}}
        if "tool" in step:
            block = {"type": "tool_use", "id": f"toolu_{count}", "name": step["tool"], "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(step["input"])}
            reason = "tool_use"
        else:
            block, reason = {"type": "text", "text": ""}, "end_turn"
            delta = {"type": "text_delta", "text": step["text"]}
        usage = {"input_tokens": TOKENS, "output_tokens": 1,
                 "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        message = {"id": f"msg_{count}", "type": "message", "role": "assistant", "model": request.get("model"),
                   "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}
        events = [("message_start", {"message": message}),
                  ("content_block_start", {"index": 0, "content_block": block}),
                  ("content_block_delta", {"index": 0, "delta": delta}),
                  ("content_block_stop", {"index": 0}),
                  ("message_delta", {"delta": {"stop_reason": reason, "stop_sequence": None},
                                     "usage": {"output_tokens": TOKENS}}),
                  ("message_stop", {})]
        body = "".join(f"event: {k}\ndata: {json.dumps(dict(v, type=k))}\n\n" for k, v in events)
        self.reply(200, "text/event-stream", body.encode())


http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Api).serve_forever()
