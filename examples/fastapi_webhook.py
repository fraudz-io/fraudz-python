"""FastAPI: receive and verify Fraudz webhooks."""

import os

from fastapi import FastAPI, HTTPException, Request

from fraudz import SignatureVerificationError, verify_webhook

app = FastAPI()
SECRET = os.environ["FRAUDZ_WEBHOOK_SECRET"]  # whsec_..., under Settings → Webhook in the dashboard


@app.post("/webhooks/fraudz")
async def fraudz_webhook(request: Request) -> dict:
    body = await request.body()  # the raw bytes, exactly as sent
    try:
        event = verify_webhook(body, request.headers.get("Fraudz-Signature"), SECRET)
    except SignatureVerificationError:
        raise HTTPException(400, "invalid signature")
    if event.type == "session.high_risk":
        print("high-risk visit", event.data["session_id"], event.data["score"])
    return {"ok": True}
