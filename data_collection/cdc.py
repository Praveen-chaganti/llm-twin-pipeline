"""Change Data Capture: watch MongoDB changes and push to AWS SQS."""

from __future__ import annotations
import signal
import sys
from data_collection.models import CDCEvent
from utils.db import MongoDBClient
from utils.aws import SQSClient
from utils.logger import get_logger

log = get_logger(__name__)

WATCHED_COLLECTION = "processed_documents"


class CDCWatcher:
    """Watch MongoDB change stream and forward events to SQS."""

    def __init__(self):
        self.mongo = MongoDBClient()
        self.sqs = SQSClient()
        self._running = True
        signal.signal(signal.SIGINT, self._stop)
        signal.signal(signal.SIGTERM, self._stop)

    def _stop(self, *_):
        log.info("CDC watcher shutting down...")
        self._running = False

    def watch(self):
        """Start watching the MongoDB change stream."""
        log.info(f"CDC watcher started on collection: {WATCHED_COLLECTION}")
        pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace"]}}}]

        with self.mongo.watch(WATCHED_COLLECTION, pipeline) as stream:
            while self._running:
                change = stream.try_next()
                if change is None:
                    continue

                event = CDCEvent(
                    operation=change["operationType"],
                    collection=WATCHED_COLLECTION,
                    document_id=str(change.get("documentKey", {}).get("_id", "")),
                    document=change.get("fullDocument"),
                )

                self.sqs.send_message(
                    body=event.model_dump(mode="json"),
                    group_id=WATCHED_COLLECTION,
                )
                log.debug(f"CDC event forwarded: {event.operation} → {event.document_id}")


def run_cdc():
    watcher = CDCWatcher()
    watcher.watch()


if __name__ == "__main__":
    run_cdc()
