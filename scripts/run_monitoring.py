"""Phase 10: Start monitoring dashboard / feedback collection."""

from monitoring.feedback import FeedbackCollector
from monitoring.prompt_monitor import PromptMonitor
from utils.logger import get_logger

log = get_logger(__name__)


def main():
    log.info("Phase 10: Monitoring active")
    log.info("Prometheus metrics available at http://localhost:8000/metrics")
    log.info("Comet dashboard: https://www.comet.com")

    # Print feedback summary
    collector = FeedbackCollector()
    summary = collector.get_feedback_summary()
    log.info(f"Feedback summary: {summary}")

    # Check for low-quality samples for retraining
    low_quality = collector.get_low_quality_samples(threshold=2, limit=50)
    if low_quality:
        log.info(f"Found {len(low_quality)} low-quality samples for retraining")
    else:
        log.info("No low-quality samples flagged")


if __name__ == "__main__":
    main()
