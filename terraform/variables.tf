/**
 * Terraform Variables for LLM Twin Pipeline AWS Deployment
 */

# ─────────────────────────────────────────────────────────────────────────────
# GENERAL CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

variable "aws_region" {
  description = "AWS region to deploy resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name (development, staging, production)"
  type        = string
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

variable "owner" {
  description = "Owner/team name for resource tagging"
  type        = string
  default     = "ml-engineering"
}

# ─────────────────────────────────────────────────────────────────────────────
# NETWORKING
# ─────────────────────────────────────────────────────────────────────────────

variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "enable_nat_gateway" {
  description = "Enable NAT Gateway for private subnet internet access"
  type        = bool
  default     = true
}

variable "single_nat_gateway" {
  description = "Use single NAT Gateway across all AZs (cost optimization)"
  type        = bool
  default     = false
}

# ─────────────────────────────────────────────────────────────────────────────
# CONTAINER IMAGES
# ─────────────────────────────────────────────────────────────────────────────

variable "inference_image_uri" {
  description = "ECR URI for inference API image"
  type        = string
}

variable "streaming_image_uri" {
  description = "ECR URI for streaming worker image"
  type        = string
}

variable "fine_tuning_image_uri" {
  description = "ECR URI for fine-tuning image"
  type        = string
}

variable "inference_ecr_arn" {
  description = "ARN of inference ECR repository"
  type        = string
}

variable "streaming_ecr_arn" {
  description = "ARN of streaming ECR repository"
  type        = string
}

variable "fine_tuning_ecr_arn" {
  description = "ARN of fine-tuning ECR repository"
  type        = string
}

# ─────────────────────────────────────────────────────────────────────────────
# ECS CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

variable "container_insights_enabled" {
  description = "Enable CloudWatch Container Insights"
  type        = bool
  default     = true
}

variable "capacity_providers" {
  description = "List of capacity providers (FARGATE, FARGATE_SPOT)"
  type        = list(string)
  default     = ["FARGATE", "FARGATE_SPOT"]
}

# ─────────────────────────────────────────────────────────────────────────────
# SCALING CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

variable "inference_min_capacity" {
  description = "Minimum number of inference API tasks"
  type        = number
  default     = 1
  validation {
    condition     = var.inference_min_capacity >= 1 && var.inference_min_capacity <= 10
    error_message = "Minimum capacity must be between 1 and 10."
  }
}

variable "inference_max_capacity" {
  description = "Maximum number of inference API tasks"
  type        = number
  default     = 3
  validation {
    condition     = var.inference_max_capacity >= 1 && var.inference_max_capacity <= 10
    error_message = "Maximum capacity must be between 1 and 10."
  }
}

variable "streaming_min_capacity" {
  description = "Minimum number of streaming tasks"
  type        = number
  default     = 0
  validation {
    condition     = var.streaming_min_capacity >= 0 && var.streaming_min_capacity <= 5
    error_message = "Minimum capacity must be between 0 and 5."
  }
}

variable "streaming_max_capacity" {
  description = "Maximum number of streaming tasks"
  type        = number
  default     = 5
  validation {
    condition     = var.streaming_max_capacity >= 1 && var.streaming_max_capacity <= 10
    error_message = "Maximum capacity must be between 1 and 10."
  }
}

variable "cpu_target_utilization" {
  description = "Target CPU utilization percentage for auto-scaling"
  type        = number
  default     = 70
  validation {
    condition     = var.cpu_target_utilization > 0 && var.cpu_target_utilization < 100
    error_message = "CPU target must be between 0 and 100."
  }
}

variable "memory_target_utilization" {
  description = "Target memory utilization percentage for auto-scaling"
  type        = number
  default     = 80
  validation {
    condition     = var.memory_target_utilization > 0 && var.memory_target_utilization < 100
    error_message = "Memory target must be between 0 and 100."
  }
}

# ─────────────────────────────────────────────────────────────────────────────
# STORAGE CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

variable "backup_enabled" {
  description = "Enable automated backups for EFS"
  type        = bool
  default     = true
}

variable "daily_backup_schedule" {
  description = "Cron expression for daily backups (UTC)"
  type        = string
  default     = "cron(2 0 * * ? *)"  # 2 AM UTC daily
}

variable "backup_retention_days" {
  description = "Number of days to retain backups"
  type        = number
  default     = 7
  validation {
    condition     = var.backup_retention_days >= 1 && var.backup_retention_days <= 35
    error_message = "Backup retention must be between 1 and 35 days."
  }
}

# ─────────────────────────────────────────────────────────────────────────────
# MONITORING AND ALERTING
# ─────────────────────────────────────────────────────────────────────────────

variable "log_retention_days" {
  description = "CloudWatch log retention in days"
  type        = number
  default     = 30
  validation {
    condition     = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.log_retention_days)
    error_message = "Log retention must be a valid CloudWatch retention period."
  }
}

variable "alarm_email" {
  description = "Email address for CloudWatch alarm notifications"
  type        = string
  default     = ""
}

variable "inference_alarm_latency_threshold" {
  description = "Inference API latency alarm threshold in milliseconds"
  type        = number
  default     = 5000
}

variable "error_rate_threshold" {
  description = "Error rate threshold percentage for alarms"
  type        = number
  default     = 5
}

# ─────────────────────────────────────────────────────────────────────────────
# SECRETS CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

variable "create_secrets" {
  description = "Create placeholder secrets in Secrets Manager"
  type        = bool
  default     = false
}

variable "mongo_uri" {
  description = "MongoDB connection URI (for Secrets Manager)"
  type        = string
  sensitive   = true
  default     = "mongodb://mongodb:27017"
}

variable "qdrant_host" {
  description = "Qdrant service host (for Secrets Manager)"
  type        = string
  default     = "qdrant"
}

variable "huggingface_token" {
  description = "HuggingFace API token (for Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "sqs_queue_url" {
  description = "AWS SQS queue URL for streaming ingestion"
  type        = string
  default     = ""
}

# ─────────────────────────────────────────────────────────────────────────────
# TAGS
# ─────────────────────────────────────────────────────────────────────────────

variable "additional_tags" {
  description = "Additional tags to apply to all resources"
  type        = map(string)
  default     = {}
}
