# Docker Reference Guide

Quick reference for building, testing, and deploying Docker images.

## Build Commands

### Build all images
```bash
cd /path/to/llm-twin-pipeline

# Inference API
docker build -t llm-twin-inference:latest -f Dockerfile .

# Bytewax Streaming
docker build -t llm-twin-streaming:latest -f streaming/Dockerfile .

# Fine-tuning (CPU)
docker build -t llm-twin-fine-tuning:latest -f fine_tuning/Dockerfile .

# Or with build args for versioning
docker build \
  --build-arg BUILD_DATE=$(date -u +'%Y-%m-%dT%H:%M:%SZ') \
  --build-arg VCS_REF=$(git rev-parse --short HEAD) \
  -t llm-twin-inference:latest \
  -f Dockerfile .
```

## Test Commands

### Test Inference API
```bash
# Test Python environment
docker run --rm llm-twin-inference:latest \
  python -c "from config.settings import settings; print(settings.environment)"

# Test FastAPI import
docker run --rm llm-twin-inference:latest \
  python -c "import fastapi; print(f'FastAPI {fastapi.__version__}')"

# Run interactive shell
docker run -it --rm llm-twin-inference:latest /bin/bash
```

### Test Bytewax Streaming
```bash
# Test Bytewax import
docker run --rm llm-twin-streaming:latest \
  python -c "import bytewax; print('Bytewax OK')"

# Test with environment variables
docker run -e BYTEWAX_WORKER_INDEX=0 -e BYTEWAX_WORKER_COUNT=2 \
  --rm llm-twin-streaming:latest \
  python -c "from config.settings import settings; \
    print(f'Worker: {settings.bytewax_worker_index}/{settings.bytewax_worker_count}')"
```

### Test Fine-tuning
```bash
# Note: PyTorch image is linux/amd64, may need --platform flag on ARM64

# Test PyTorch
docker run --platform linux/amd64 --rm llm-twin-fine-tuning:latest \
  python -c "import torch; print(f'PyTorch {torch.__version__}')"

# Test transformers
docker run --platform linux/amd64 --rm llm-twin-fine-tuning:latest \
  python -c "import transformers; print(f'Transformers {transformers.__version__}')"
```

## Local Development with Docker Compose

### Start local services only (no application containers)
```bash
docker-compose up -d mongodb qdrant localstack prometheus
```

### Build and run all services
```bash
docker-compose build
docker-compose up
```

### View logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f inference
```

## Image Inspection

### List images
```bash
docker images | grep llm-twin
```

### Inspect image details
```bash
docker inspect llm-twin-inference:latest | jq '.[] | {Os, Arch, Size, Config}'
```

### Check image layers
```bash
docker history llm-twin-inference:latest
```

### Check image contents
```bash
docker run --rm -it llm-twin-inference:latest ls -la /app
```

## ECR Operations

### Login to ECR
```bash
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export AWS_REGION=us-east-1

aws ecr get-login-password --region $AWS_REGION | \
  docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
```

### Create ECR repositories
```bash
aws ecr create-repository --repository-name llm-twin-inference --region $AWS_REGION
aws ecr create-repository --repository-name llm-twin-streaming --region $AWS_REGION
aws ecr create-repository --repository-name llm-twin-fine-tuning --region $AWS_REGION
```

### Tag images for ECR
```bash
export ECR_REGISTRY=$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

docker tag llm-twin-inference:latest $ECR_REGISTRY/llm-twin-inference:latest
docker tag llm-twin-streaming:latest $ECR_REGISTRY/llm-twin-streaming:latest
docker tag llm-twin-fine-tuning:latest $ECR_REGISTRY/llm-twin-fine-tuning:latest
```

### Push to ECR
```bash
docker push $ECR_REGISTRY/llm-twin-inference:latest
docker push $ECR_REGISTRY/llm-twin-streaming:latest
docker push $ECR_REGISTRY/llm-twin-fine-tuning:latest
```

### Pull from ECR
```bash
docker pull $ECR_REGISTRY/llm-twin-inference:latest
```

### View ECR images
```bash
aws ecr describe-images --repository-name llm-twin-inference --region $AWS_REGION
```

## Cleanup

### Remove images
```bash
docker rmi llm-twin-inference:latest
docker rmi llm-twin-streaming:latest
docker rmi llm-twin-fine-tuning:latest
```

### Remove all llm-twin images
```bash
docker rmi $(docker images -q "llm-twin*")
```

### Clean up all Docker resources
```bash
docker system prune -a --volumes
```

### Clean Docker build cache
```bash
docker builder prune
```

## Environment Variables

### Inference API
```bash
INFERENCE_HOST=0.0.0.0
INFERENCE_PORT=8000
MONGO_URI=mongodb://localhost:27017
QDRANT_HOST=localhost
QDRANT_PORT=6333
ENVIRONMENT=development
```

### Streaming Worker
```bash
AWS_REGION=us-east-1
AWS_SQS_QUEUE_URL=https://sqs.us-east-1.amazonaws.com/.../queue
MONGO_URI=mongodb://localhost:27017
QDRANT_HOST=localhost
BYTEWAX_WORKER_INDEX=0
BYTEWAX_WORKER_COUNT=1
```

### Fine-tuning
```bash
MONGO_URI=mongodb://localhost:27017
HUGGINGFACE_TOKEN=hf_xxxxx
FINE_TUNE_OUTPUT_DIR=/models/fine_tuned
```

## Debugging

### Run container with bash shell
```bash
docker run -it --rm llm-twin-inference:latest /bin/bash
```

### Check container health
```bash
docker inspect --format='{{.State.Health.Status}}' <container_id>
```

### View container logs
```bash
docker logs <container_id>
docker logs -f <container_id>  # Follow logs
```

### Run command in running container
```bash
docker exec -it <container_id> python -c "print('test')"
```

### Check disk usage
```bash
docker system df
```

## Production Recommendations

### Use specific tags instead of latest
```bash
docker tag llm-twin-inference:latest llm-twin-inference:v1.0.0
docker push $ECR_REGISTRY/llm-twin-inference:v1.0.0
```

### Use commit hash for traceability
```bash
GIT_HASH=$(git rev-parse --short HEAD)
docker tag llm-twin-inference:latest llm-twin-inference:$GIT_HASH
```

### Scan for vulnerabilities
```bash
aws ecr start-image-scan --repository-name llm-twin-inference \
  --image-id imageTag=latest --region $AWS_REGION
```

### Enable image pull through cache (private ECR)
```bash
aws ecr create-pull-through-cache-rule \
  --ecr-repository-prefix docker.io \
  --upstream-repository-url https://registry-1.docker.io \
  --region $AWS_REGION
```

## Tips & Tricks

### Build with no cache
```bash
docker build --no-cache -t llm-twin-inference:latest -f Dockerfile .
```

### Build for multiple platforms
```bash
docker buildx build --platform linux/amd64,linux/arm64 -t llm-twin-inference:latest -f Dockerfile .
```

### Monitor build progress
```bash
docker build --progress=plain -t llm-twin-inference:latest -f Dockerfile .
```

### Check image size breakdown
```bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  wagoodman/dive llm-twin-inference:latest
```

---

For more information, see `DEPLOYMENT_GUIDE.md`
