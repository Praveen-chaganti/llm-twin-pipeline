/**
 * LLM Twin Pipeline - AWS ECS/Fargate Deployment
 * Main Terraform Configuration
 *
 * This module orchestrates the complete AWS infrastructure for the LLM Twin Pipeline
 * including networking, compute, storage, monitoring, and security.
 */

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # Uncomment for remote state storage (recommended for production)
  # backend "s3" {
  #   bucket         = "llm-twin-terraform-state"
  #   key            = "terraform/state"
  #   region         = "us-east-1"
  #   encrypt        = true
  #   dynamodb_table = "llm-twin-terraform-locks"
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "llm-twin"
      Environment = var.environment
      ManagedBy   = "Terraform"
      CreatedAt   = timestamp()
    }
  }
}

# ─────────────────────────────────────────────────────────────────────────────
# LOCAL VALUES
# ─────────────────────────────────────────────────────────────────────────────

locals {
  service_name = "llm-twin"

  # Common tags applied to all resources
  common_tags = {
    Service     = local.service_name
    Environment = var.environment
    Owner       = var.owner
  }

  # VPC and networking
  vpc_cidr = var.vpc_cidr

  # Availability zones
  azs = data.aws_availability_zones.available.names

  # ECS cluster configuration
  ecs_cluster_name = "${local.service_name}-${var.environment}"

  # Container image URIs
  inference_image  = var.inference_image_uri
  streaming_image  = var.streaming_image_uri
  fine_tuning_image = var.fine_tuning_image_uri
}

# ─────────────────────────────────────────────────────────────────────────────
# DATA SOURCES
# ─────────────────────────────────────────────────────────────────────────────

data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

# ─────────────────────────────────────────────────────────────────────────────
# NETWORKING MODULE
# ─────────────────────────────────────────────────────────────────────────────

module "networking" {
  source = "./networking"

  vpc_cidr              = local.vpc_cidr
  environment           = var.environment
  service_name          = local.service_name
  availability_zones    = local.azs
  enable_nat_gateway    = var.enable_nat_gateway
  single_nat_gateway    = var.single_nat_gateway

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# SECURITY MODULE (Security Groups)
# ─────────────────────────────────────────────────────────────────────────────

module "security_groups" {
  source = "./security"

  vpc_id           = module.networking.vpc_id
  environment      = var.environment
  service_name     = local.service_name

  # Allow access from ALB
  alb_sg_id        = module.alb.alb_security_group_id

  # Database ports
  mongodb_port     = 27017
  qdrant_port      = 6333

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# IAM MODULE
# ─────────────────────────────────────────────────────────────────────────────

module "iam" {
  source = "./iam"

  environment   = var.environment
  service_name  = local.service_name
  account_id    = data.aws_caller_identity.current.account_id

  # ECR repositories
  inference_ecr_arn     = var.inference_ecr_arn
  streaming_ecr_arn     = var.streaming_ecr_arn
  fine_tuning_ecr_arn   = var.fine_tuning_ecr_arn

  # CloudWatch logs
  log_group_arns = [
    module.monitoring.inference_log_group_arn,
    module.monitoring.streaming_log_group_arn,
    module.monitoring.mongodb_log_group_arn,
    module.monitoring.qdrant_log_group_arn,
  ]

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# STORAGE MODULE (EFS for Database Persistence)
# ─────────────────────────────────────────────────────────────────────────────

module "storage" {
  source = "./storage"

  vpc_id                = module.networking.vpc_id
  private_subnet_ids    = module.networking.private_subnet_ids
  efs_security_group_id = module.security_groups.efs_security_group_id
  environment           = var.environment
  service_name          = local.service_name

  # Backup configuration
  backup_enabled          = var.backup_enabled
  daily_backup_schedule   = var.daily_backup_schedule
  backup_retention_days   = var.backup_retention_days

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# SECRETS MANAGER
# ─────────────────────────────────────────────────────────────────────────────

module "secrets" {
  source = "./secrets"

  environment  = var.environment
  service_name = local.service_name

  # Secrets configuration
  create_secrets = var.create_secrets

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# MONITORING MODULE (CloudWatch, Prometheus)
# ─────────────────────────────────────────────────────────────────────────────

module "monitoring" {
  source = "./monitoring"

  environment           = var.environment
  service_name          = local.service_name
  log_retention_days    = var.log_retention_days
  alarm_email           = var.alarm_email

  # Metrics configuration
  inference_alarm_threshold = var.inference_alarm_latency_threshold
  error_rate_threshold      = var.error_rate_threshold

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# ALB MODULE (Application Load Balancer)
# ─────────────────────────────────────────────────────────────────────────────

module "alb" {
  source = "./alb"

  vpc_id             = module.networking.vpc_id
  public_subnet_ids  = module.networking.public_subnet_ids
  environment        = var.environment
  service_name       = local.service_name

  # Health check configuration
  health_check_path     = "/health"
  health_check_interval = 30
  health_check_timeout  = 10

  tags = local.common_tags
}

# ─────────────────────────────────────────────────────────────────────────────
# ECS MODULE (Elastic Container Service)
# ─────────────────────────────────────────────────────────────────────────────

module "ecs" {
  source = "./ecs"

  vpc_id               = module.networking.vpc_id
  private_subnet_ids   = module.networking.private_subnet_ids
  environment          = var.environment
  service_name         = local.service_name

  # ECS cluster configuration
  cluster_name                = local.ecs_cluster_name
  container_insights_enabled  = var.container_insights_enabled
  capacity_providers          = var.capacity_providers

  # IAM configuration
  task_execution_role_arn = module.iam.task_execution_role_arn
  task_role_arn          = module.iam.task_role_arn

  # ALB configuration
  target_group_arn = module.alb.target_group_arn

  # Security groups
  ecs_security_group_id = module.security_groups.ecs_security_group_id

  # Images
  inference_image  = local.inference_image
  streaming_image  = local.streaming_image
  fine_tuning_image = local.fine_tuning_image

  # Database
  efs_file_system_id = module.storage.efs_file_system_id
  mongodb_port       = 27017
  qdrant_port        = 6333

  # CloudWatch logging
  log_group_name = module.monitoring.inference_log_group_name

  # Scaling configuration
  inference_min_capacity  = var.inference_min_capacity
  inference_max_capacity  = var.inference_max_capacity
  streaming_min_capacity  = var.streaming_min_capacity
  streaming_max_capacity  = var.streaming_max_capacity

  # Secrets Manager
  secrets = module.secrets.secret_arns

  tags = local.common_tags

  depends_on = [
    module.networking,
    module.security_groups,
    module.iam,
    module.storage,
    module.monitoring,
    module.alb,
  ]
}

# ─────────────────────────────────────────────────────────────────────────────
# AUTO-SCALING
# ─────────────────────────────────────────────────────────────────────────────

module "autoscaling" {
  source = "./autoscaling"

  environment      = var.environment
  service_name     = local.service_name
  ecs_cluster_name = module.ecs.cluster_name

  # Service scaling
  inference_service_name = module.ecs.inference_service_name
  streaming_service_name = module.ecs.streaming_service_name

  # Scaling targets
  inference_min_capacity  = var.inference_min_capacity
  inference_max_capacity  = var.inference_max_capacity
  streaming_min_capacity  = var.streaming_min_capacity
  streaming_max_capacity  = var.streaming_max_capacity

  # Scaling policies
  cpu_target_utilization    = var.cpu_target_utilization
  memory_target_utilization = var.memory_target_utilization

  tags = local.common_tags

  depends_on = [
    module.ecs,
  ]
}

# ─────────────────────────────────────────────────────────────────────────────
# OUTPUTS
# ─────────────────────────────────────────────────────────────────────────────

output "alb_dns_name" {
  description = "DNS name of the load balancer"
  value       = module.alb.alb_dns_name
}

output "alb_arn" {
  description = "ARN of the load balancer"
  value       = module.alb.alb_arn
}

output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = module.ecs.cluster_name
}

output "efs_file_system_id" {
  description = "EFS file system ID for database persistence"
  value       = module.storage.efs_file_system_id
}

output "inference_service_name" {
  description = "Name of the inference service"
  value       = module.ecs.inference_service_name
}

output "streaming_service_name" {
  description = "Name of the streaming service"
  value       = module.ecs.streaming_service_name
}

output "mongodb_endpoint" {
  description = "MongoDB endpoint (internal)"
  value       = "mongodb://mongodb.internal:27017"
}

output "qdrant_endpoint" {
  description = "Qdrant endpoint (internal)"
  value       = "http://qdrant.internal:6333"
}

output "cloudwatch_log_group" {
  description = "CloudWatch log group for inference service"
  value       = module.monitoring.inference_log_group_name
}

output "deployment_status" {
  description = "Current deployment status"
  value = {
    alb_ready           = module.alb.alb_dns_name != null
    ecs_ready           = module.ecs.cluster_name != null
    storage_ready       = module.storage.efs_file_system_id != null
    monitoring_ready    = module.monitoring.inference_log_group_name != null
  }
}
