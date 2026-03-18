"""Phase 9: Start the inference API server."""

import uvicorn
from config.settings import settings


def main():
    uvicorn.run(
        "inference.api.main:app",
        host=settings.inference_host,
        port=settings.inference_port,
        reload=False,
        workers=1,
    )


if __name__ == "__main__":
    main()
