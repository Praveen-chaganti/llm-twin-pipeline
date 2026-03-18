# Development Environment Configuration for LLM Twin Pipeline

# General Configuration
aws_region  = "us-east-1"
environment = "development"
owner       = "ml-engineering"

# Networking
vpc_cidr           = "10.0.0.0/16"
enable_nat_gateway = true
single_nat_gateway = true  # Cost optimization for dev

# Container Images
# NOTE: Replace with your actual ECR repository URIs
inference_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-inference:latest"
streaming_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-streaming:latest"
fine_tuning_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-fine-tuning:latest"

# ECR ARNs
inference_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-inference"
streaming_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-streaming"
fine_tuning_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-fine-tuning"

# ECS Configuration
container_insights_enabled = true
capacity_providers = ["FARGATE", "FARGATE_SPOT"]

# Scaling Configuration (Dev: Minimal)
inference_min_capacity  = 1
inference_max_capacity  = 2
streaming_min_capacity  = 0
streaming_max_capacity  = 2
cpu_target_utilization  = 70
memory_target_utilization = 80

# Storage Configuration
backup_enabled        = false  # Disabled for dev to reduce costs
daily_backup_schedule = "cron(2 0 * * ? *)"
backup_retention_days = 7

# Monitoring and Alerting
log_retention_days = 7  # Shorter retention for dev
alarm_email = ""  # Leave empty if you don't want email alerts

# Thresholds
inference_alarm_latency_threshold = 5000  # 5 seconds
error_rate_threshold = 5

# Secrets Configuration
create_secrets = true
mongo_uri = "mongodb://mongodb:27017"
qdrant_host = "qdrant"
huggingface_token = ""  # Fill in your HuggingFace token
sqs_queue_url = ""  # Will be created by infrastructure

# Additional Tags
additional_tags = {
  CostCenter = "ml-engineering"
  Team       = "devops"
}
