/**
 * Security Groups Module - Network access control
 */

# ─────────────────────────────────────────────────────────────────────────────
# ALB SECURITY GROUP
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_security_group" "alb" {
  name        = "${var.service_name}-alb-sg"
  description = "Security group for Application Load Balancer"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow HTTP from internet"
  }

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow HTTPS from internet"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound traffic"
  }

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-alb-sg"
    }
  )
}

# ─────────────────────────────────────────────────────────────────────────────
# ECS TASKS SECURITY GROUP
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_security_group" "ecs_tasks" {
  name        = "${var.service_name}-ecs-tasks-sg"
  description = "Security group for ECS tasks"
  vpc_id      = var.vpc_id

  # Inference API traffic from ALB
  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
    description     = "Allow inference API traffic from ALB"
  }

  # MongoDB communication
  ingress {
    from_port   = var.mongodb_port
    to_port     = var.mongodb_port
    protocol    = "tcp"
    self        = true
    description = "Allow MongoDB communication between tasks"
  }

  # Qdrant communication
  ingress {
    from_port   = var.qdrant_port
    to_port     = var.qdrant_port
    protocol    = "tcp"
    self        = true
    description = "Allow Qdrant communication between tasks"
  }

  # Qdrant gRPC
  ingress {
    from_port   = 6334
    to_port     = 6334
    protocol    = "tcp"
    self        = true
    description = "Allow Qdrant gRPC communication"
  }

  # Prometheus metrics (internal)
  ingress {
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    self        = true
    description = "Allow Prometheus metrics from internal services"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound traffic"
  }

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-ecs-tasks-sg"
    }
  )
}

# ─────────────────────────────────────────────────────────────────────────────
# EFS SECURITY GROUP
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_security_group" "efs" {
  name        = "${var.service_name}-efs-sg"
  description = "Security group for EFS mounts"
  vpc_id      = var.vpc_id

  # NFS traffic from ECS tasks
  ingress {
    from_port       = 2049
    to_port         = 2049
    protocol        = "tcp"
    security_groups = [aws_security_group.ecs_tasks.id]
    description     = "Allow NFS traffic from ECS tasks"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound traffic"
  }

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-efs-sg"
    }
  )
}

# ─────────────────────────────────────────────────────────────────────────────
# VPC ENDPOINT SECURITY GROUP (for private AWS API access)
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_security_group" "vpc_endpoints" {
  name        = "${var.service_name}-vpc-endpoints-sg"
  description = "Security group for VPC endpoints"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/16"]  # Allow from VPC CIDR
    description = "Allow HTTPS from VPC"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound traffic"
  }

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-vpc-endpoints-sg"
    }
  )
}
