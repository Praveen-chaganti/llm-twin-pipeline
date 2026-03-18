/**
 * IAM Module - Task Execution Role and Task Role with Policies
 */

# ─────────────────────────────────────────────────────────────────────────────
# TASK EXECUTION ROLE - Allows ECS to manage tasks
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_iam_role" "ecs_task_execution_role" {
  name               = "${var.service_name}-ecs-task-execution-role-${var.environment}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-ecs-task-execution-role"
    }
  )
}

# ─────────────────────────────────────────────────────────────────────────────
# TASK EXECUTION ROLE POLICIES
# ─────────────────────────────────────────────────────────────────────────────

# Allow pulling images from ECR
resource "aws_iam_role_policy" "ecs_task_execution_ecr_policy" {
  name   = "${var.service_name}-ecs-task-execution-ecr"
  role   = aws_iam_role.ecs_task_execution_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken",
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchCheckLayerAvailability"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage"
        ]
        Resource = [
          var.inference_ecr_arn,
          var.streaming_ecr_arn,
          var.fine_tuning_ecr_arn
        ]
      }
    ]
  })
}

# Allow CloudWatch Logs
resource "aws_iam_role_policy" "ecs_task_execution_logs_policy" {
  name   = "${var.service_name}-ecs-task-execution-logs"
  role   = aws_iam_role.ecs_task_execution_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = var.log_group_arns
      }
    ]
  })
}

# Allow reading secrets from Secrets Manager
resource "aws_iam_role_policy" "ecs_task_execution_secrets_policy" {
  name   = "${var.service_name}-ecs-task-execution-secrets"
  role   = aws_iam_role.ecs_task_execution_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]
        Resource = "arn:aws:secretsmanager:*:${var.account_id}:secret:llm-twin/*"
      }
    ]
  })
}

# ─────────────────────────────────────────────────────────────────────────────
# TASK ROLE - Allows containers to access AWS services
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_iam_role" "ecs_task_role" {
  name               = "${var.service_name}-ecs-task-role-${var.environment}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = merge(
    var.tags,
    {
      Name = "${var.service_name}-ecs-task-role"
    }
  )
}

# ─────────────────────────────────────────────────────────────────────────────
# TASK ROLE POLICIES
# ─────────────────────────────────────────────────────────────────────────────

# Allow SQS access for streaming ingestion
resource "aws_iam_role_policy" "task_role_sqs_policy" {
  name   = "${var.service_name}-task-role-sqs"
  role   = aws_iam_role.ecs_task_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ChangeMessageVisibility"
        ]
        Resource = "arn:aws:sqs:*:${var.account_id}:llm-twin-*"
      }
    ]
  })
}

# Allow Secrets Manager access
resource "aws_iam_role_policy" "task_role_secrets_policy" {
  name   = "${var.service_name}-task-role-secrets"
  role   = aws_iam_role.ecs_task_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]
        Resource = "arn:aws:secretsmanager:*:${var.account_id}:secret:llm-twin/*"
      }
    ]
  })
}

# Allow CloudWatch metrics
resource "aws_iam_role_policy" "task_role_cloudwatch_metrics_policy" {
  name   = "${var.service_name}-task-role-cloudwatch-metrics"
  role   = aws_iam_role.ecs_task_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "cloudwatch:PutMetricData"
        ]
        Resource = "*"
        Condition = {
          StringEquals = {
            "cloudwatch:namespace" = "llm-twin"
          }
        }
      }
    ]
  })
}

# Allow S3 access for model artifacts (optional, for future use)
resource "aws_iam_role_policy" "task_role_s3_policy" {
  name   = "${var.service_name}-task-role-s3"
  role   = aws_iam_role.ecs_task_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:ListBucket"
        ]
        Resource = [
          "arn:aws:s3:::llm-twin-*",
          "arn:aws:s3:::llm-twin-*/*"
        ]
      }
    ]
  })
}

# Allow ECS Exec for debugging (production only, with restrictions)
resource "aws_iam_role_policy" "task_role_ecs_exec_policy" {
  count  = var.environment == "production" ? 0 : 1
  name   = "${var.service_name}-task-role-ecs-exec"
  role   = aws_iam_role.ecs_task_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ssmmessages:CreateControlChannel",
          "ssmmessages:CreateDataChannel",
          "ssmmessages:OpenControlChannel",
          "ssmmessages:OpenDataChannel"
        ]
        Resource = "*"
      }
    ]
  })
}

# ─────────────────────────────────────────────────────────────────────────────
# INSTANCE PROFILE FOR EC2 (if needed)
# ─────────────────────────────────────────────────────────────────────────────

resource "aws_iam_instance_profile" "ecs_instance_profile" {
  name = "${var.service_name}-ecs-instance-profile"
  role = aws_iam_role.ecs_task_execution_role.name
}
