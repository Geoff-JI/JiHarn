"""Minimal Feishu (Lark) gateway adapter + HTTP receiver router.

This file provides a lightweight adapter that supports:
- outbound sends via a simple robot webhook URL stored in DeliveryTarget.target_id
- inbound events via a small FastAPI router that accepts POST /api/gateways/feishu

The implementation favors a small, well-tested path rather than full OAuth.
For now it accepts a generic JSON payload with (user_id, channel_id, text).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from loguru import logger
from sqlalchemy.orm import Session

from ..db.models import DeliveryTarget as DeliveryTargetRow
from ..db.session import get_db
from .base import DeliveryTarget, IncomingMessage, MessageGateway, MessageHandler, OutgoingMessage


class FeishuIncomingPayload(BaseModel):
    platform: str = Field(default="feishu")
    channel_id: str = Field(default="feishu")
    user_id: str = Field(default="anonymous")
    message_id: str = Field(default_factory=lambda: f"feishu-{int(datetime.utcnow().timestamp())}")
    text: str = Field(default="")
    reply_target_id: Optional[str] = Field(default=None)
    reply_target_type: str = Field(default="channel")
    reply_target_display_name: str = Field(default="")
    meta: dict[str, Any] = Field(default_factory=dict)


class FeishuGateway(MessageGateway):
    platform = "feishu"
    kind = "webhook"

    def __init__(self, handler: MessageHandler, timeout_seconds: float = 10.0) -> None:
        super().__init__(handler)
        self._timeout = timeout_seconds

    async def start(self) -> None:
        logger.info("feishu gateway ready (POST /api/gateways/feishu)")

    async def stop(self) -> None:
        logger.info("feishu gateway stopped")

    async def send(self, message: OutgoingMessage) -> None:
        webhook_url = message.target.target_id
        if not webhook_url or not webhook_url.startswith(("http://", "https://")):
            raise ValueError(f"invalid feishu webhook url: {webhook_url!r}")

        # Prefer structured rich rendering if available, otherwise fallback to text
        body_text = message.text
        if message.rich is not None:
            try:
                from ..rich.renderers import render_plain_text

                rendered = render_plain_text(message.rich).strip()
            except Exception:
                rendered = ""
            if rendered:
                body_text = rendered

        if not body_text:
            raise ValueError("feishu send: message body empty")

        payload = {"msg_type": "text", "content": {"text": body_text}}

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()

        logger.info("[feishu send] target={} len={} ok", message.target.describe(), len(body_text))


def build_router(gateway: FeishuGateway) -> APIRouter:
    router = APIRouter(prefix="/api/gateways/feishu", tags=["gateway:feishu"])

    def _resolve_reply_target(payload: FeishuIncomingPayload, db: Session) -> Optional[DeliveryTarget]:
        if payload.reply_target_id:
            target_id = payload.reply_target_id.strip()
            if target_id:
                return DeliveryTarget(
                    platform="feishu",
                    target_type=(payload.reply_target_type or "channel").strip() or "channel",
                    target_id=target_id,
                    display_name=(payload.reply_target_display_name or payload.channel_id).strip(),
                )

        meta = payload.meta or {}
        for key in ("reply_target_id", "reply_webhook_url", "webhook_url"):
            candidate = str(meta.get(key) or "").strip()
            if candidate:
                return DeliveryTarget(
                    platform="feishu",
                    target_type=(payload.reply_target_type or "channel").strip() or "channel",
                    target_id=candidate,
                    display_name=(payload.reply_target_display_name or payload.channel_id).strip(),
                )

        row = (
            db.query(DeliveryTargetRow)
            .filter(
                DeliveryTargetRow.platform == "feishu",
                DeliveryTargetRow.enabled.is_(True),
                DeliveryTargetRow.display_name == payload.channel_id,
            )
            .order_by(DeliveryTargetRow.id.asc())
            .first()
        )
        if row is None:
            return None
        return DeliveryTarget(
            platform=row.platform,
            target_type=row.target_type,
            target_id=row.target_id,
            display_name=row.display_name,
        )

    @router.post("")
    async def receive(
        payload: FeishuIncomingPayload,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        if not payload.text and not payload.meta:
            raise HTTPException(status_code=400, detail="empty payload")
        reply_target = _resolve_reply_target(payload, db)
        message = IncomingMessage(
            platform=payload.platform,
            channel_id=payload.channel_id,
            user_id=payload.user_id,
            message_id=payload.message_id,
            text=payload.text,
            timestamp=datetime.utcnow(),
            reply_target=reply_target,
            raw=payload.meta,
        )
        await gateway.emit(message)
        return {"status": "accepted", "message_id": message.message_id}

    return router
