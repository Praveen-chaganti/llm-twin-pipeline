"""Bytewax dataflow: consume SQS → embed → upsert to Qdrant."""

from __future__ import annotations
import json
import uuid
from datetime import timedelta

from bytewax.dataflow import Dataflow
from bytewax.inputs import StatelessSourcePartition, DynamicSource
from bytewax.outputs import StatelessSinkPartition, DynamicSink

from qdrant_client.models import PointStruct

from config.settings import settings
from utils.aws import SQSClient
from utils.db import QdrantDB
from utils.embeddings import EmbeddingService
from utils.logger import get_logger

log = get_logger(__name__)


# ── Input Source: SQS ────────────────────────────────────────

class SQSPartition(StatelessSourcePartition):
    def __init__(self):
        self.sqs = SQSClient()

    def next_batch(self) -> list:
        messages = self.sqs.receive_messages(max_messages=10, wait_seconds=5)
        items = []
        for msg in messages:
            items.append(("sqs", msg["body"]))
            self.sqs.delete_message(msg["receipt_handle"])
        return items


class SQSSource(DynamicSource):
    def build(self, step_id, worker_index, worker_count):
        return SQSPartition()


# ── Output Sink: Qdrant ──────────────────────────────────────

class QdrantPartition(StatelessSinkPartition):
    def __init__(self):
        self.qdrant = QdrantDB()
        self.qdrant.ensure_collection()
        self.embedder = EmbeddingService()

    def write_batch(self, items: list) -> None:
        points = []
        for _key, doc in items:
            if not doc or not doc.get("content"):
                continue
            embedding = self.embedder.embed_single(doc["content"][:8000])
            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={
                    "document_id": doc.get("_id", doc.get("id", "")),
                    "source": doc.get("source", ""),
                    "content_type": doc.get("content_type", "article"),
                    "title": doc.get("title", ""),
                    "content": doc.get("content", "")[:5000],
                    "author": doc.get("author", ""),
                    "url": doc.get("url", ""),
                    "tags": doc.get("tags", []),
                },
            )
            points.append(point)

        if points:
            self.qdrant.upsert(points)
            log.info(f"Ingested {len(points)} vectors into Qdrant")


class QdrantSink(DynamicSink):
    def build(self, step_id, worker_index, worker_count):
        return QdrantPartition()


# ── Dataflow Definition ──────────────────────────────────────

def parse_cdc_event(key_event):
    key, event = key_event
    doc = event.get("document") if isinstance(event, dict) else {}
    return (key, doc)


def build_dataflow() -> Dataflow:
    flow = Dataflow("llm-twin-ingestion")
    flow.input("sqs_source", SQSSource())
    flow.map(parse_cdc_event)
    flow.output("qdrant_sink", QdrantSink())
    return flow


if __name__ == "__main__":
    from bytewax.run import cli_main
    flow = build_dataflow()
    cli_main(flow)
