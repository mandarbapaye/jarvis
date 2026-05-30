from __future__ import annotations

import base64
from dataclasses import dataclass
from hashlib import sha1
import hmac
from html import escape
import json
from typing import Any
from urllib.parse import parse_qs, urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class InboundMessage:
    channel: str
    sender: str
    body: str
    external_id: str | None = None
    display_name: str | None = None


def parse_twilio_form(body: bytes) -> dict[str, str]:
    parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def twilio_inbound_message(params: dict[str, str]) -> InboundMessage:
    sender = params.get("From", "")
    channel = "whatsapp" if sender.startswith("whatsapp:") else "sms"
    return InboundMessage(
        channel=channel,
        sender=sender,
        body=params.get("Body", ""),
        external_id=params.get("MessageSid") or params.get("SmsSid"),
        display_name=params.get("ProfileName") or None,
    )


def twiml_response(message: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Message>{escape(message)}</Message></Response>"
    )


def validate_twilio_signature(
    url: str,
    params: dict[str, str],
    signature: str,
    auth_token: str,
) -> bool:
    if not auth_token:
        return True
    if not signature:
        return False
    payload = url + "".join(key + params[key] for key in sorted(params))
    digest = hmac.new(auth_token.encode(), payload.encode(), sha1).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature)


def meta_verify_challenge(
    query: dict[str, str], verify_token: str
) -> tuple[int, str]:
    mode = query.get("hub.mode")
    token = query.get("hub.verify_token")
    challenge = query.get("hub.challenge", "")
    if mode == "subscribe" and token and token == verify_token:
        return 200, challenge
    return 403, "Forbidden"


def parse_meta_messages(payload: bytes) -> list[InboundMessage]:
    try:
        data = json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError:
        return []

    messages: list[InboundMessage] = []
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts = {
                contact.get("wa_id"): contact.get("profile", {}).get("name")
                for contact in value.get("contacts", [])
            }
            for item in value.get("messages", []):
                sender = item.get("from", "")
                text = item.get("text", {}).get("body", "")
                if not text:
                    continue
                messages.append(
                    InboundMessage(
                        channel="whatsapp",
                        sender=sender,
                        body=text,
                        external_id=item.get("id"),
                        display_name=contacts.get(sender),
                    )
                )
    return messages


def send_twilio_message(
    account_sid: str,
    auth_token: str,
    from_number: str,
    to_number: str,
    body: str,
) -> None:
    if not all([account_sid, auth_token, from_number, to_number, body]):
        raise ValueError("Twilio outbound messaging is not fully configured")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    payload = urlencode({"From": from_number, "To": to_number, "Body": body}).encode()
    credentials = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()
    request = Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urlopen(request, timeout=10):
        return


def send_meta_whatsapp_message(
    access_token: str,
    phone_number_id: str,
    to_number: str,
    body: str,
) -> None:
    if not all([access_token, phone_number_id, to_number, body]):
        raise ValueError("Meta WhatsApp outbound messaging is not fully configured")

    url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"
    payload: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=10):
        return
