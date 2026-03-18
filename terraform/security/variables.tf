variable "vpc_id" {
  description = "VPC ID"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "service_name" {
  description = "Service name for resource naming"
  type        = string
}

variable "alb_sg_id" {
  description = "ALB security group ID"
  type        = string
  default     = ""
}

variable "mongodb_port" {
  description = "MongoDB port"
  type        = number
  default     = 27017
}

variable "qdrant_port" {
  description = "Qdrant port"
  type        = number
  default     = 6333
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
}
