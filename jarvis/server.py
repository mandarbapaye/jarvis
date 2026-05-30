from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .agent import JarvisAgent, MessageContext
from .config import Settings, load_settings
from .messaging import (
    meta_verify_challenge,
    parse_meta_messages,
    parse_twilio_form,
    send_meta_whatsapp_message,
    twilio_inbound_message,
    twiml_response,
    validate_twilio_signature,
)
from .storage import JarvisStore
from .tools import HouseholdTools


ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = ROOT / "web"


class JarvisHTTPServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        handler_class: type[BaseHTTPRequestHandler],
        settings: Settings,
        store: JarvisStore,
        agent: JarvisAgent,
    ) -> None:
        super().__init__(server_address, handler_class)
        self.settings = settings
        self.store = store
        self.agent = agent


class JarvisHandler(BaseHTTPRequestHandler):
    server: JarvisHTTPServer

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            self.write_json(self.server.store.snapshot())
            return

        if parsed.path == "/webhooks/meta/whatsapp":
            query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
            status, body = meta_verify_challenge(
                query, self.server.settings.meta_whatsapp_verify_token
            )
            self.write_text(body, status=status)
            return

        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/chat":
            self.handle_chat()
            return

        if parsed.path == "/webhooks/twilio":
            self.handle_twilio()
            return

        if parsed.path == "/webhooks/meta/whatsapp":
            self.handle_meta_whatsapp()
            return

        self.write_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def handle_chat(self) -> None:
        data = self.read_json()
        message = str(data.get("message", ""))
        sender = str(data.get("sender", "dashboard"))
        reply = self.server.agent.handle_message(
            message,
            MessageContext(channel="dashboard", sender=sender, display_name=sender),
        )
        self.server.store.add_message(
            channel="dashboard",
            sender=sender,
            body=message,
            direction="inbound",
            response=reply.text,
        )
        self.write_json(
            {
                "reply": reply.text,
                "intent": reply.intent,
                "state": self.server.store.snapshot(),
            }
        )

    def handle_twilio(self) -> None:
        raw = self.read_body()
        params = parse_twilio_form(raw)
        signature = self.headers.get("X-Twilio-Signature", "")
        public_url = self.public_request_url()
        if not validate_twilio_signature(
            public_url,
            params,
            signature,
            self.server.settings.twilio_auth_token,
        ):
            self.write_text("Invalid Twilio signature", status=HTTPStatus.FORBIDDEN)
            return

        inbound = twilio_inbound_message(params)
        reply = self.server.agent.handle_message(
            inbound.body,
            MessageContext(
                channel=inbound.channel,
                sender=inbound.sender,
                display_name=inbound.display_name,
            ),
        )
        self.server.store.add_message(
            channel=inbound.channel,
            sender=inbound.sender,
            body=inbound.body,
            direction="inbound",
            response=reply.text,
            external_id=inbound.external_id,
        )
        self.write_text(twiml_response(reply.text), content_type="application/xml")

    def handle_meta_whatsapp(self) -> None:
        raw = self.read_body()
        replies: list[str] = []
        for inbound in parse_meta_messages(raw):
            reply = self.server.agent.handle_message(
                inbound.body,
                MessageContext(
                    channel=inbound.channel,
                    sender=inbound.sender,
                    display_name=inbound.display_name,
                ),
            )
            self.server.store.add_message(
                channel=inbound.channel,
                sender=inbound.sender,
                body=inbound.body,
                direction="inbound",
                response=reply.text,
                external_id=inbound.external_id,
            )
            replies.append(reply.text)
            try:
                send_meta_whatsapp_message(
                    access_token=self.server.settings.meta_whatsapp_access_token,
                    phone_number_id=self.server.settings.meta_whatsapp_phone_number_id,
                    to_number=inbound.sender,
                    body=reply.text,
                )
            except ValueError:
                pass

        self.write_json({"ok": True, "replies": replies})

    def serve_static(self, path: str) -> None:
        requested = "index.html" if path in {"", "/"} else path.lstrip("/")
        full_path = (WEB_ROOT / requested).resolve()
        if WEB_ROOT not in full_path.parents and full_path != WEB_ROOT:
            self.write_text("Forbidden", status=HTTPStatus.FORBIDDEN)
            return
        if not full_path.exists() or not full_path.is_file():
            self.write_text("Not found", status=HTTPStatus.NOT_FOUND)
            return
        content_type = mimetypes.guess_type(full_path.name)[0] or "text/plain"
        body = full_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length)

    def read_json(self) -> dict[str, object]:
        raw = self.read_body()
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def write_json(self, payload: object, status: int | HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def write_text(
        self,
        body: str,
        status: int | HTTPStatus = HTTPStatus.OK,
        content_type: str = "text/plain",
    ) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def public_request_url(self) -> str:
        settings = self.server.settings
        parsed = urlparse(self.path)
        if settings.public_base_url:
            return settings.public_base_url.rstrip("/") + parsed.path
        scheme = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
        host = self.headers.get("Host", f"{settings.host}:{settings.port}")
        return f"{scheme}://{host}{parsed.path}"

    def log_message(self, format: str, *args: object) -> None:
        if os.environ.get("JARVIS_DEBUG_HTTP"):
            super().log_message(format, *args)


def build_server(settings: Settings) -> JarvisHTTPServer:
    store = JarvisStore(settings.db_path)
    store.initialize()
    tools = HouseholdTools(store, home_location=settings.home_location)
    agent = JarvisAgent(tools)
    return JarvisHTTPServer(
        (settings.host, settings.port),
        JarvisHandler,
        settings=settings,
        store=store,
        agent=agent,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Jarvis assistant server")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()

    settings = load_settings()
    if args.host is not None or args.port is not None:
        settings = Settings(
            **{
                **settings.__dict__,
                "host": args.host or settings.host,
                "port": args.port or settings.port,
            }
        )

    server = build_server(settings)
    print(f"Jarvis is listening on http://{settings.host}:{settings.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
