"""Phase 2: Run Bytewax streaming ingestion."""

from streaming.ingestion.bytewax_flow import build_dataflow
from utils.logger import get_logger

log = get_logger(__name__)


def main():
    log.info("Starting Bytewax streaming ingestion...")
    flow = build_dataflow()
    # In production: bytewax.run.cli_main(flow)
    # For development, use:
    from bytewax.run import cli_main
    cli_main(flow)


if __name__ == "__main__":
    main()
