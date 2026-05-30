# Jarvis

Jarvis is a family personal assistant that can be reached from a local dashboard, SMS, or WhatsApp. The first version is intentionally small and local-first: one Python server, SQLite storage, and a tool-based assistant core that can grow into a richer AI agent.

## What This MVP Can Do

- Manage a shared grocery list.
- Log chores.
- Remember family events.
- Capture gratitude journal entries.
- Save and search article links or household knowledge.
- Receive inbound SMS or WhatsApp messages through Twilio webhooks.
- Expose a Meta WhatsApp Cloud API webhook shape for a future direct integration.
- Run a simple local dashboard at `http://127.0.0.1:8787`.

## Why SMS and WhatsApp Use a Gateway

Jarvis has a messaging gateway layer so every channel feeds the same agent:

```text
SMS / WhatsApp / Dashboard
          |
          v
Messaging Gateway
          |
          v
Jarvis Agent + Tools
          |
          v
SQLite Household Memory
```

Twilio is the recommended first provider because one webhook style can support both SMS and WhatsApp. Direct Meta WhatsApp Cloud API can be added later behind the same interface.

## Run Locally

```bash
python3 -m jarvis.server
```

Then open:

```text
http://127.0.0.1:8787
```

The SQLite database is created at `data/jarvis.sqlite3`.

## Try Messages

Examples Jarvis understands today:

```text
add milk to grocery list
what is on the grocery list
bought milk
log chore dishes by Mandar
add event soccer practice tomorrow at 5pm
gratitude: family dinner tonight
save article https://example.com/how-to-plan-meals Meal planning ideas
find articles meal
help
```

## Twilio Setup

1. Buy or configure a Twilio number for SMS.
2. Configure a WhatsApp sender in Twilio if you want WhatsApp.
3. Point the inbound webhook to:

```text
https://YOUR_PUBLIC_URL/webhooks/twilio
```

4. For local development, expose the local server with a tunnel such as ngrok:

```bash
ngrok http 8787
```

5. Set these environment variables in production:

```bash
export JARVIS_PUBLIC_BASE_URL="https://YOUR_PUBLIC_URL"
export TWILIO_AUTH_TOKEN="..."
export TWILIO_ACCOUNT_SID="..."
export TWILIO_FROM_NUMBER="+15551234567"
```

Inbound messages can reply immediately via TwiML. `TWILIO_ACCOUNT_SID` and `TWILIO_FROM_NUMBER` are for proactive outbound messages, such as reminders.

## Meta WhatsApp Cloud API Setup

The server includes webhook endpoints for a direct Meta integration:

```text
GET  /webhooks/meta/whatsapp
POST /webhooks/meta/whatsapp
```

Set:

```bash
export META_WHATSAPP_VERIFY_TOKEN="choose-a-shared-secret"
export META_WHATSAPP_ACCESS_TOKEN="..."
export META_WHATSAPP_PHONE_NUMBER_ID="..."
```

The Meta path is scaffolded, but Twilio is the faster path for the first family-contact experience.

## Tests

```bash
python3 -m unittest discover -s tests
```

## Next Useful Milestones

- Add OpenAI tool calling for more natural language understanding.
- Add family member profiles and permissions.
- Add scheduled reminders and proactive outbound texts.
- Add calendar, weather, and traffic providers.
- Add article extraction and summaries.
- Deploy the server to a small always-on host.
