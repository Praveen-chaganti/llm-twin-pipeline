# Production Environment Configuration for LLM Twin Pipeline

# General Configuration
aws_region  = "us-east-1"
environment = "production"
owner       = "ml-engineering"

# Networking
vpc_cidr           = "10.0.0.0/16"
enable_nat_gateway = true
single_nat_gateway = false  # Multi-AZ NAT for high availability

# Container Images
# NOTE: Replace with your actual ECR repository URIs
inference_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-inference:v1.0.0"
streaming_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-streaming:v1.0.0"
fine_tuning_image_uri = "ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-fine-tuning:v1.0.0"

# ECR ARNs
inference_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-inference"
streaming_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-streaming"
fine_tuning_ecr_arn = "arn:aws:ecr:us-east-1:ACCOUNT_ID:repository/llm-twin-fine-tuning"

# ECS Configuration
container_insights_enabled = true
capacity_providers = ["FARGATE", "FARGATE_SPOT"]

# Scaling Configuration (Production: High availability)
inference_min_capacity  = 2       # Always keep 2 tasks running
inference_max_capacity  = 5       # Scale up to 5 during peak
streaming_min_capacity  = 1       # Minimum 1 streaming task
streaming_max_capacity  = 5       # Scale up to 5 as needed
cpu_target_utilization  = 70      # Conservative scaling threshold
memory_target_utilization = 80

# Storage Configuration
backup_enabled        = true      # Daily backups mandatory
daily_backup_schedule = "cron(2 0 * * ? *)"  # 2 AM UTC
backup_retention_days = 30        # 30 days for production

# Monitoring and Alerting
log_retention_days = 30             # 30 days logs retention
alarm_email = "ops-alert@example.com"

# Stricter Thresholds for Production
inference_alarm_latency_threshold = 3000  # 3 seconds (stricter)
error_rate_threshold = 2                  # 2% (stricter)

# Secrets Configuration
create_secrets = true
mongo_uri = "mongodb://mongodb:27017"
qdrant_host = "qdrant"
huggingface_token = ""  # Fill in your HuggingFace token
sqs_queue_url = ""  # Will be created by infrastructure

# Additional Tags - Production Specific
additional_tags = {
  CostCenter       = "ml-engineering"
  Team             = "devops"
  Environment      = "production"
  BackupRequired   = "true"
  CriticalServices = "true"
  SLA              = "99.9%"
}
