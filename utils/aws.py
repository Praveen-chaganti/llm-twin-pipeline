"""AWS SQS wrapper for CDC message queue."""

from __future__ import annotations

import json
from typing import Any, Optional

import boto3
from botocore.config import Config

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class SQSClient:
    """Publish and consume messages from AWS SQS."""

    _instance: Optional[SQSClient] = None

    def __new__(cls) -> SQSClient:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._sqs = boto3.client(
                "sqs",
                region_name=settings.aws_region,
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                config=Config(retries={"max_attempts": 3, "mode": "adaptive"}),
            )
            cls._instance._queue_url = settings.aws_sqs_queue_url
            log.info(f"SQS client ready → {settings.aws_sqs_queue_url}")
        return cls._instance

    # ── Publish ──────────────────────────────────────────────

    def send_message(self, body: dict, group_id: str = "default") -> str:
        """Send a single message to the queue."""
        response = self._sqs.send_message(
            QueueUrl=self._queue_url,
            MessageBody=json.dumps(body, default=str),
            MessageGroupId=group_id,
        )
        msg_id = response["MessageId"]
        log.debug(f"Sent SQS message: {msg_id}")
        return msg_id

    def send_batch(self, messages: list[dict], group_id: str = "default") -> int:
        """Send up to 10 messages in a single batch."""
        entries = [
            {
                "Id": str(i),
                "MessageBody": json.dumps(msg, default=str),
                "MessageGroupId": group_id,
            }
            for i, msg in enumerate(messages[:10])
        ]
        response = self._sqs.send_message_batch(
            QueueUrl=self._queue_url,
            Entries=entries,
        )
        successful = len(response.get("Successful", []))
        log.debug(f"Sent batch of {successful} messages")
        return successful

    # ── Consume ──────────────────────────────────────────────

    def receive_messages(
        self,
        max_messages: int = 10,
        wait_seconds: int = 5,
    ) -> list[dict[str, Any]]:
        """Long-poll messages from the queue."""
        response = self._sqs.receive_message(
            QueueUrl=self._queue_url,
            MaxNumberOfMessages=min(max_messages, 10),
            WaitTimeSeconds=wait_seconds,
        )
        raw = response.get("Messages", [])
        messages = []
        for msg in raw:
            messages.append(
                {
                    "message_id": msg["MessageId"],
                    "receipt_handle": msg["ReceiptHandle"],
                    "body": json.loads(msg["Body"]),
                }
            )
        return messages

    def delete_message(self, receipt_handle: str):
        """Acknowledge and delete a processed message."""
        self._sqs.delete_message(
            QueueUrl=self._queue_url,
            ReceiptHandle=receipt_handle,
        )

    def purge(self):
        """Purge all messages (use with caution)."""
        self._sqs.purge_queue(QueueUrl=self._queue_url)
        log.warning("SQS queue purged")
