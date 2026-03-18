# LLM Twin - Quick Start Guide

## What is LLM Twin? (30 seconds)

A pipeline to **build your own AI twin** trained on your personal data (Medium, GitHub, LinkedIn, etc.). Deploy it to AWS and chat with a personalized LLM.

---

## Local Development (30 minutes)

### 1. Setup
```bash
git clone <repo>
cd llm-twin-pipeline
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 2. Start Services
```bash
docker-compose up -d
# MongoDB, Qdrant, LocalStack, Prometheus ready
```

### 3. Collect Data
```bash
python -m scripts.run_collection --source medium --username your_username
```

### 4. Fine-tune Model
```bash
python -m scripts.run_fine_tuning
# Takes 2-4 hours (with GPU)
```

### 5. Start Inference
```bash
python -m scripts.run_inference_server
curl http://localhost:8000/health
```

---

## Production Deployment (4-5 hours)

### Quick Steps
```bash
# 1. Build Docker images
docker build -f Dockerfile -t llm-twin-inference:latest .

# 2. Push to AWS ECR
aws ecr get-login-password | docker login ...
docker push $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/llm-twin-inference:latest

# 3. Deploy with Terraform
cd terraform
terraform init
terraform apply -var-file=environments/dev.tfvars

# 4. Test
curl http://$ALB_DNS/health
```

### Follow Detailed Guide
👉 [Deployment Guide](./deployment/GETTING_STARTED.md)

---

## Complete Feature List

| Feature | Status | Local | Prod |
|---------|--------|-------|------|
| Data Collection (Medium, GitHub, LinkedIn) | ✅ | Yes | Yes |
| Vector Database (Qdrant) | ✅ | Yes | Yes |
| Document Storage (MongoDB) | ✅ | Yes | Yes |
| Fine-tuning (LoRA, Mistral-7B) | ✅ | Yes | Yes |
| Inference API (FastAPI) | ✅ | Yes | Yes |
| Chat System | ✅ | Yes | Yes |
| WebSocket Streaming | ✅ | Yes | Yes |
| Monitoring (Prometheus) | ✅ | Yes | Yes |
| Auto-scaling | ✅ | No | Yes |
| Multi-AZ HA | ✅ | No | Yes |

---

## Key Commands

### Local
```bash
# Start everything
docker-compose up -d

# Collect data
python -m scripts.run_collection --all

# Train model
python -m scripts.run_fine_tuning

# Run inference
python -m scripts.run_inference_server

# Chat
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello!"}'
```

### Production
```bash
# Build images
docker build -f Dockerfile -t llm-twin-inference:latest .

# Push to ECR
docker push $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/llm-twin-inference:latest

# Deploy
cd terraform && terraform apply

# Monitor
aws logs tail /ecs/llm-twin-inference --follow
```

---

## Architecture (Simple)

```
Data Sources (Medium, GitHub, etc.)
         ↓
    Data Collection
         ↓
  Vector Database (Qdrant)
  Document Storage (MongoDB)
         ↓
   Fine-tuning (LoRA)
         ↓
  Inference API (FastAPI)
         ↓
   Chat Interface
         ↓
   Monitoring (Prometheus)
```

---

## Costs

| Environment | Monthly | When to Use |
|-------------|---------|------------|
| **Development** | $70 | Testing & dev |
| **Staging** | $140 | QA testing |
| **Production** | $220 | Live users |

---

## Common Issues

**Problem:** MongoDB connection refused
```bash
Solution: docker-compose up -d
```

**Problem:** Out of memory during training
```bash
Solution: Reduce batch size in .env
FINE_TUNE_BATCH_SIZE=2
```

**Problem:** Slow inference
```bash
Solution: Check vector DB query time, increase task count
```

---

## Documentation Map

| Document | Purpose | Time |
|----------|---------|------|
| [COMPLETE_GUIDE.md](./COMPLETE_GUIDE.md) | Full explanation | 30 min |
| [QUICK_REFERENCE.md](./QUICK_REFERENCE.md) | Find docs fast | 5 min |
| [GETTING_STARTED.md](./deployment/GETTING_STARTED.md) | Deploy to AWS | 5 min |
| [IMPLEMENTATION_GUIDE.md](./deployment/IMPLEMENTATION_GUIDE.md) | Detailed deployment | 4-5 hours |

---

## Next Steps

1. **Local:** Follow [COMPLETE_GUIDE.md](./COMPLETE_GUIDE.md) "Running Locally"
2. **Production:** Follow [GETTING_STARTED.md](./deployment/GETTING_STARTED.md)
3. **Lost?** Check [QUICK_REFERENCE.md](./QUICK_REFERENCE.md)

---

**Estimated Timeline:**
- Setup: 30 minutes
- Data collection: 30 minutes
- Fine-tuning: 2-4 hours
- Testing: 1 hour
- **Total (local):** 4-6 hours

- AWS deployment: 1-2 hours

**Total time to production:** 6-8 hours

---

*For complete details, see [COMPLETE_GUIDE.md](./COMPLETE_GUIDE.md)*
