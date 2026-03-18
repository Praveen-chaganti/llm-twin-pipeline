# Stage 1: Builder - using PyTorch base for fine-tuning support
FROM pytorch/pytorch:2.2.0-cuda11.8-cudnn8-runtime as builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    gcc \
    g++ \
    make \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from parent directory
COPY requirements.txt .

# Install Python dependencies
# Note: PyTorch is already in the base image, so we skip it
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt


# Stage 2: Runtime
FROM pytorch/pytorch:2.2.0-cuda11.8-cudnn8-runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy application code
COPY . .

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Model output directory (can be mounted as volume)
ENV FINE_TUNE_OUTPUT_DIR=/models/fine_tuned

# Create output directory and non-root user
RUN mkdir -p /models && \
    useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app /models

USER appuser

# Health check - verify Python is accessible
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import torch; print(f'PyTorch version: {torch.__version__}')" || exit 1

# Run fine-tuning script
# This is typically a one-off task triggered by scheduler or manual invocation
CMD ["python", "scripts/run_fine_tuning.py"]
