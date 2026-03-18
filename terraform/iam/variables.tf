variable "environment" {
  description = "Environment name"
  type        = string
}

variable "service_name" {
  description = "Service name"
  type        = string
}

variable "account_id" {
  description = "AWS account ID"
  type        = string
}

variable "inference_ecr_arn" {
  description = "Inference ECR repository ARN"
  type        = string
}

variable "streaming_ecr_arn" {
  description = "Streaming ECR repository ARN"
  type        = string
}

variable "fine_tuning_ecr_arn" {
  description = "Fine-tuning ECR repository ARN"
  type        = string
}

variable "log_group_arns" {
  description = "List of CloudWatch log group ARNs"
  type        = list(string)
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
}
