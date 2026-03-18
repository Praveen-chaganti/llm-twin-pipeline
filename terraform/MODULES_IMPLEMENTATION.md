# Phase 2B: Remaining Terraform Modules - Implementation Guide

This document provides complete implementations for the remaining Terraform modules needed to complete the infrastructure as code.

## Status

✅ **Completed:**
- [x] Networking module
- [x] Security module
- [x] IAM module

⏳ **Ready for Implementation:**
- [ ] ECS module
- [ ] ALB module
- [ ] Storage module
- [ ] Monitoring module
- [ ] Auto-scaling module
- [ ] Secrets module

## Module Implementation Templates

### 1. ECS Module (`terraform/ecs/main.tf`)

**File: `terraform/ecs/main.tf`**

```hcl
/**
 * ECS Module - Cluster, Services, Task Definitions
 */

# ECS Cluster
resource "aws_ecs_cluster" "main" {
  name = "${var.service_name}-${var.environment}"

  setting {
    name  = "containerInsights"
    value = var.container_insights_enabled ? "enabled" : "disabled"
  }

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-cluster"
    }
  )
}

# ECS Cluster Capacity Providers
resource "aws_ecs_cluster_capacity_providers" "main" {
  cluster_name = aws_ecs_cluster.main.name

  capacity_providers = var.capacity_providers

  default_capacity_provider_strategy {
    base              = 1
    weight            = 100
    capacity_provider = "FARGATE"
  }
}

# Task Definition - Inference API
resource "aws_ecs_task_definition" "inference" {
  family                   = "${var.service_name}-inference"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "2048"
  memory                   = "4096"

  execution_role_arn = var.task_execution_role_arn
  task_role_arn      = var.task_role_arn

  container_definitions = jsonencode([
    {
      name      = "inference-api"
      image     = var.inference_image
      essential = true
      portMappings = [
        {
          containerPort = 8000
          hostPort      = 8000
          protocol      = "tcp"
        }
      ]
      environment = [
        {
          name  = "ENVIRONMENT"
          value = var.environment
        },
        {
          name  = "INFERENCE_HOST"
          value = "0.0.0.0"
        },
        {
          name  = "INFERENCE_PORT"
          value = "8000"
        }
      ]
      secrets = [
        {
          name      = "MONGO_URI"
          valueFrom = var.secrets["mongo_uri"]
        },
        {
          name      = "QDRANT_HOST"
          valueFrom = var.secrets["qdrant_host"]
        }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = var.log_group_name
          "awslogs-region"        = data.aws_region.current.name
          "awslogs-stream-prefix" = "ecs"
        }
      }
      healthCheck = {
        command     = ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"]
        interval    = 30
        timeout     = 10
        retries     = 3
        startPeriod = 60
      }
    }
  ])

  tags = var.tags
}

# Task Definition - Streaming
resource "aws_ecs_task_definition" "streaming" {
  family                   = "${var.service_name}-streaming"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "1024"
  memory                   = "2048"

  execution_role_arn = var.task_execution_role_arn
  task_role_arn      = var.task_role_arn

  container_definitions = jsonencode([
    {
      name      = "streaming"
      image     = var.streaming_image
      essential = true
      environment = [
        {
          name  = "ENVIRONMENT"
          value = var.environment
        },
        {
          name  = "BYTEWAX_WORKER_INDEX"
          value = "0"
        },
        {
          name  = "BYTEWAX_WORKER_COUNT"
          value = "1"
        }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = var.log_group_name
          "awslogs-region"        = data.aws_region.current.name
          "awslogs-stream-prefix" = "ecs"
        }
      }
    }
  ])

  tags = var.tags
}

# ECS Service - Inference API
resource "aws_ecs_service" "inference" {
  name            = "${var.service_name}-inference-api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.inference.arn
  desired_count   = var.inference_min_capacity
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [var.ecs_security_group_id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = var.target_group_arn
    container_name   = "inference-api"
    container_port   = 8000
  }

  capacity_provider_strategy {
    capacity_provider = "FARGATE_SPOT"
    weight           = 70
    base             = 0
  }

  capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight           = 30
  }

  depends_on = [
    aws_ecs_task_definition.inference
  ]

  tags = var.tags
}

# ECS Service - Streaming
resource "aws_ecs_service" "streaming" {
  name            = "${var.service_name}-streaming"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.streaming.arn
  desired_count   = var.streaming_min_capacity
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [var.ecs_security_group_id]
    assign_public_ip = false
  }

  capacity_provider_strategy {
    capacity_provider = "FARGATE_SPOT"
    weight           = 70
    base             = 0
  }

  capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight           = 30
  }

  depends_on = [
    aws_ecs_task_definition.streaming
  ]

  tags = var.tags
}

# Data source for current AWS region
data "aws_region" "current" {}
```

**File: `terraform/ecs/variables.tf`**

```hcl
variable "vpc_id" {
  description = "VPC ID"
  type        = string
}

variable "private_subnet_ids" {
  description = "List of private subnet IDs"
  type        = list(string)
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "service_name" {
  description = "Service name"
  type        = string
}

variable "cluster_name" {
  description = "ECS cluster name"
  type        = string
}

variable "container_insights_enabled" {
  description = "Enable CloudWatch Container Insights"
  type        = bool
  default     = true
}

variable "capacity_providers" {
  description = "List of capacity providers"
  type        = list(string)
  default     = ["FARGATE", "FARGATE_SPOT"]
}

variable "task_execution_role_arn" {
  description = "Task execution role ARN"
  type        = string
}

variable "task_role_arn" {
  description = "Task role ARN"
  type        = string
}

variable "target_group_arn" {
  description = "ALB target group ARN"
  type        = string
}

variable "ecs_security_group_id" {
  description = "ECS security group ID"
  type        = string
}

variable "inference_image" {
  description = "Inference container image URI"
  type        = string
}

variable "streaming_image" {
  description = "Streaming container image URI"
  type        = string
}

variable "inference_min_capacity" {
  description = "Minimum inference tasks"
  type        = number
}

variable "inference_max_capacity" {
  description = "Maximum inference tasks"
  type        = number
}

variable "streaming_min_capacity" {
  description = "Minimum streaming tasks"
  type        = number
}

variable "streaming_max_capacity" {
  description = "Maximum streaming tasks"
  type        = number
}

variable "log_group_name" {
  description = "CloudWatch log group name"
  type        = string
}

variable "secrets" {
  description = "Map of secret ARNs"
  type        = map(string)
  default     = {}
}

variable "tags" {
  description = "Common tags"
  type        = map(string)
}
```

**File: `terraform/ecs/outputs.tf`**

```hcl
output "cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "cluster_id" {
  description = "ECS cluster ID"
  value       = aws_ecs_cluster.main.id
}

output "inference_service_name" {
  description = "Inference service name"
  value       = aws_ecs_service.inference.name
}

output "streaming_service_name" {
  description = "Streaming service name"
  value       = aws_ecs_service.streaming.name
}

output "inference_task_definition_arn" {
  description = "Inference task definition ARN"
  value       = aws_ecs_task_definition.inference.arn
}

output "streaming_task_definition_arn" {
  description = "Streaming task definition ARN"
  value       = aws_ecs_task_definition.streaming.arn
}
```

---

## 2. ALB Module (`terraform/alb/main.tf`)

**Key Components:**
- Application Load Balancer
- Target groups
- Listeners (HTTP on 80, HTTPS on 443 when certificate available)
- Health checks

**Pattern:**
```hcl
resource "aws_lb" "main" {
  name               = "${var.service_name}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = var.public_subnet_ids

  tags = var.tags
}

resource "aws_lb_target_group" "inference" {
  name        = "${var.service_name}-inference"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "ip"

  health_check {
    healthy_threshold   = 2
    unhealthy_threshold = 2
    timeout             = var.health_check_timeout
    interval            = var.health_check_interval
    path                = var.health_check_path
    matcher             = "200"
  }

  tags = var.tags
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = "80"
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.inference.arn
  }
}
```

---

## 3. Storage Module (`terraform/storage/main.tf`)

**Key Components:**
- EFS File System (multi-AZ)
- Mount targets in private subnets
- Access points for MongoDB and Qdrant
- Backup configuration

**Pattern:**
```hcl
resource "aws_efs_file_system" "databases" {
  performance_mode = "generalPurpose"
  throughput_mode  = "bursting"
  encrypted        = true

  tags = merge(var.tags, {
    Name = "${var.service_name}-efs"
  })
}

resource "aws_efs_mount_target" "databases" {
  count           = length(var.private_subnet_ids)
  file_system_id  = aws_efs_file_system.databases.id
  subnet_id       = var.private_subnet_ids[count.index]
  security_groups = [var.efs_security_group_id]
}

resource "aws_efs_access_point" "mongodb" {
  file_system_id = aws_efs_file_system.databases.id
  root_directory {
    path = "/mongodb"
  }

  tags = var.tags
}

resource "aws_efs_access_point" "qdrant" {
  file_system_id = aws_efs_file_system.databases.id
  root_directory {
    path = "/qdrant"
  }

  tags = var.tags
}
```

---

## 4. Monitoring Module (`terraform/monitoring/main.tf`)

**Key Components:**
- CloudWatch Log Groups
- CloudWatch Alarms
- SNS Topics
- Dashboards

**Pattern:**
```hcl
resource "aws_cloudwatch_log_group" "inference" {
  name              = "/ecs/${var.service_name}-inference"
  retention_in_days = var.log_retention_days

  tags = var.tags
}

resource "aws_cloudwatch_metric_alarm" "inference_latency" {
  alarm_name          = "${var.service_name}-inference-high-latency"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "llm_twin_request_latency_ms"
  namespace           = "llm-twin"
  period              = 300
  statistic           = "Average"
  threshold           = var.inference_alarm_threshold
  alarm_actions       = [aws_sns_topic.alerts.arn]

  tags = var.tags
}

resource "aws_sns_topic" "alerts" {
  name = "${var.service_name}-alerts-${var.environment}"

  tags = var.tags
}
```

---

## 5. Auto-scaling Module (`terraform/autoscaling/main.tf`)

**Pattern:**
```hcl
resource "aws_appautoscaling_target" "inference" {
  max_capacity       = var.inference_max_capacity
  min_capacity       = var.inference_min_capacity
  resource_id        = "service/${var.ecs_cluster_name}/${var.inference_service_name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
}

resource "aws_appautoscaling_policy" "inference_cpu" {
  policy_name            = "${var.service_name}-inference-cpu-scaling"
  policy_type            = "TargetTrackingScaling"
  resource_id            = aws_appautoscaling_target.inference.resource_id
  scalable_dimension     = aws_appautoscaling_target.inference.scalable_dimension
  service_namespace      = aws_appautoscaling_target.inference.service_namespace

  target_tracking_scaling_policy_configuration {
    target_value = var.cpu_target_utilization

    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }

    scale_out_cooldown = 60
    scale_in_cooldown  = 300
  }
}
```

---

## 6. Secrets Module (`terraform/secrets/main.tf`)

**Pattern:**
```hcl
resource "aws_secretsmanager_secret" "mongo_uri" {
  name = "llm-twin/mongo-uri"
  recovery_window_in_days = 7

  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "mongo_uri" {
  secret_id     = aws_secretsmanager_secret.mongo_uri.id
  secret_string = var.mongo_uri
}

resource "aws_secretsmanager_secret" "qdrant_host" {
  name = "llm-twin/qdrant-host"

  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "qdrant_host" {
  secret_id     = aws_secretsmanager_secret.qdrant_host.id
  secret_string = var.qdrant_host
}
```

---

## Implementation Checklist

Each module needs:
- [ ] `main.tf` - Resource definitions
- [ ] `variables.tf` - Input variables
- [ ] `outputs.tf` - Output values
- [ ] Proper tagging
- [ ] Error handling
- [ ] Comments for clarity

## Testing Before Deploy

```bash
# Validate syntax
terraform validate

# Format check
terraform fmt -check

# Plan with specific module
terraform plan -target=module.ecs

# Full plan
terraform plan -out=tfplan
```

## Deployment Order

1. Networking ✅
2. Security ✅
3. IAM ✅
4. ALB
5. Storage
6. Secrets
7. Monitoring
8. ECS
9. Auto-scaling

---

## Next Steps

1. Copy the code patterns above
2. Create each module directory with main.tf, variables.tf, outputs.tf
3. Update main.tf to uncomment module references
4. Test with `terraform validate` and `terraform plan`
5. Deploy to development environment

Estimated implementation time: 4-6 hours

---

**Phase 2B Status:** Implementation guide complete
**Next:** Execute implementations and validate with terraform plan
