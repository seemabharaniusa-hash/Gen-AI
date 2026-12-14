import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from insurance_agent import answer_question


ROOT = Path(__file__).parent
MAX_REQUEST_SIZE = 64 * 1024
MAX_MESSAGES = 20
MAX_MESSAGE_LENGTH = 4000


class ChatbotHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        }
        file_info = files.get(self.path)
        if not file_info:
            self.send_error(404)
            return

        filename, content_type = file_info
        body = (ROOT / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/chat":
            self.send_error(404)
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request size."})
            return

        if content_length <= 0 or content_length > MAX_REQUEST_SIZE:
            self.send_json(413, {"error": "Request is empty or too large."})
            return

        try:
            body = json.loads(self.rfile.read(content_length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Request must contain valid JSON."})
            return

        messages = body.get("messages") if isinstance(body, dict) else None
        if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
            self.send_json(400, {"error": "Send between 1 and 20 messages."})
            return

        validated_messages = []
        for message in messages:
            if not isinstance(message, dict):
                self.send_json(400, {"error": "Each message must be an object."})
                return

            role = message.get("role")
            content = message.get("content")
            if role not in ("user", "assistant") or not isinstance(content, str):
                self.send_json(400, {"error": "Messages need a valid role and text."})
                return
            if not content.strip() or len(content) > MAX_MESSAGE_LENGTH:
                self.send_json(400, {"error": "Messages must be 1 to 4000 characters."})
                return

            validated_messages.append({"role": role, "content": content})

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            self.send_json(
                503,
                {"error": "Add your OPENAI_API_KEY environment variable, then restart the app."},
            )
            return

        try:
            result = answer_question(validated_messages)
            self.send_json(200, result)
        except (OSError, ValueError) as error:
            print("Insurance assistant error: {}".format(error))
            self.send_json(502, {"error": str(error)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    server = HTTPServer(("127.0.0.1", port), ChatbotHandler)
    print("Chatbot running at http://127.0.0.1:{}/".format(port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping chatbot.")
    finally:
        server.server_close()
