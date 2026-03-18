# Terraform Infrastructure as Code - LLM Twin Pipeline

Complete Infrastructure as Code using Terraform for deploying the LLM Twin Pipeline to AWS ECS/Fargate.

## Overview

This Terraform configuration creates a production-ready AWS infrastructure including:

- **VPC & Networking** - Multi-AZ VPC with public and private subnets
- **ECS Cluster** - Fargate-based container orchestration
- **Load Balancer** - Application Load Balancer for traffic distribution
- **Auto-Scaling** - Dynamic capacity management
- **Storage** - EFS for database persistence
- **IAM** - Least-privilege access control
- **Monitoring** - CloudWatch logs and metrics
- **Secrets Management** - AWS Secrets Manager integration

## Directory Structure

```
terraform/
├── main.tf                 # Root module
├── variables.tf            # Input variables
├── outputs.tf              # Output values
├── terraform.tfvars        # (Git-ignored) Local variables
│
├── networking/             # VPC, subnets, route tables, NAT
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── security/               # Security groups
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── ecs/                    # ECS cluster, services, task definitions
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── iam/                    # IAM roles and policies
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── alb/                    # Application Load Balancer
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── storage/                # EFS for persistence
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── monitoring/             # CloudWatch, SNS
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── autoscaling/            # Auto-scaling policies
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
├── secrets/                # Secrets Manager
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
│
└── environments/           # Environment-specific configs
    ├── dev.tfvars         # Development
    ├── staging.tfvars     # Staging
    └── prod.tfvars        # Production
```

## Prerequisites

### AWS Account Setup

1. **AWS CLI configured**
   ```bash
   aws configure
   ```

2. **IAM permissions** - Ensure your AWS user/role has:
   - EC2 (VPC, subnets, security groups)
   - ECS (cluster, services, task definitions)
   - IAM (roles, policies)
   - CloudWatch (logs, metrics)
   - Secrets Manager
   - EFS
   - ALB/ELB
   - Auto Scaling

3. **Terraform installed** (v1.5+)
   ```bash
   terraform version
   ```

### ECR Repositories

Create ECR repositories for your container images:

```bash
# Set your AWS account ID
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export AWS_REGION=us-east-1

# Create repositories
aws ecr create-repository \
  --repository-name llm-twin-inference \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name llm-twin-streaming \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name llm-twin-fine-tuning \
  --region $AWS_REGION
```

## Getting Started

### 1. Prepare Environment Configuration

Copy a template and customize for your environment:

```bash
cd terraform

# For development
cp environments/dev.tfvars terraform.tfvars

# For staging
cp environments/staging.tfvars terraform.tfvars

# For production
cp environments/prod.tfvars terraform.tfvars
```

### 2. Update terraform.tfvars

Edit `terraform.tfvars` with your values:

```hcl
# Update container image URIs
inference_image_uri = "YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-inference:latest"
streaming_image_uri = "YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-streaming:latest"
fine_tuning_image_uri = "YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-fine-tuning:latest"

# Update ECR ARNs
inference_ecr_arn = "arn:aws:ecr:us-east-1:YOUR_ACCOUNT_ID:repository/llm-twin-inference"
streaming_ecr_arn = "arn:aws:ecr:us-east-1:YOUR_ACCOUNT_ID:repository/llm-twin-streaming"
fine_tuning_ecr_arn = "arn:aws:ecr:us-east-1:YOUR_ACCOUNT_ID:repository/llm-twin-fine-tuning"

# Update secrets
huggingface_token = "your-hf-token-here"
```

### 3. Initialize Terraform

```bash
terraform init
```

### 4. Review Plan

```bash
terraform plan -out=tfplan
```

This shows all resources that will be created. Review carefully!

### 5. Apply Configuration

```bash
terraform apply tfplan
```

### 6. Get Outputs

After successful apply:

```bash
# Get ALB DNS name
terraform output alb_dns_name

# Get all outputs
terraform output
```

## Usage Examples

### Development Deployment

```bash
# Plan development infrastructure
terraform plan -var-file=environments/dev.tfvars -out=dev.plan

# Apply development infrastructure
terraform apply dev.plan
```

### Staging Deployment

```bash
# Plan staging infrastructure
terraform plan -var-file=environments/staging.tfvars -out=staging.plan

# Apply staging infrastructure
terraform apply staging.plan
```

### Production Deployment

```bash
# Plan production infrastructure
terraform plan -var-file=environments/prod.tfvars -out=prod.plan

# Review carefully!
terraform apply prod.plan
```

## Key Configuration Variables

### Scaling

Control the number of tasks running:

```hcl
inference_min_capacity  = 1   # Minimum inference tasks
inference_max_capacity  = 3   # Maximum inference tasks
streaming_min_capacity  = 0   # Can scale to zero
streaming_max_capacity  = 5   # Maximum streaming tasks
```

### Capacity Providers

Mix of Spot and On-Demand:

```hcl
capacity_providers = ["FARGATE", "FARGATE_SPOT"]

# In ECS service definition:
# - 70% FARGATE_SPOT (cost-optimized)
# - 30% FARGATE (stability)
```

### Monitoring

```hcl
log_retention_days = 30              # CloudWatch log retention
inference_alarm_latency_threshold = 5000  # 5 seconds
error_rate_threshold = 5             # 5% error rate
```

### Storage

```hcl
backup_enabled        = true
daily_backup_schedule = "cron(2 0 * * ? *)"  # 2 AM UTC
backup_retention_days = 7
```

## Common Commands

### View Infrastructure

```bash
# Show all resources
terraform show

# Show specific output
terraform output alb_dns_name

# List all resources
terraform state list
```

### Update Scaling

```bash
# Modify max capacity for inference
terraform apply -var="inference_max_capacity=5"
```

### Destroy Infrastructure

⚠️ **Warning**: This deletes all AWS resources!

```bash
# Plan destruction
terraform plan -destroy -out=destroy.plan

# Apply destruction
terraform apply destroy.plan
```

## Cost Optimization

### Fargate Spot Savings

- 70% Fargate Spot + 30% Fargate = ~65% cost savings
- Suitable for fault-tolerant workloads
- ECS handles automatic replacement of interrupted tasks

### Single NAT Gateway (Dev)

```hcl
single_nat_gateway = true  # Saves ~$32/month per additional NAT
```

### Log Retention

```hcl
log_retention_days = 7  # Dev: 7 days
log_retention_days = 30 # Prod: 30 days
```

## Monitoring

### CloudWatch Dashboards

Access CloudWatch in AWS Console:
- Navigate to CloudWatch → Dashboards
- View metrics for inference API, streaming, databases

### Prometheus

Prometheus is deployed as an ECS task:
- Access: http://ALB_DNS_NAME/prometheus (when configured)
- Scrapes metrics from inference API and streaming services

### Alarms

CloudWatch alarms configured for:
- High latency (> 5 seconds)
- High error rate (> 5%)
- High CPU/memory utilization
- Auto-scaling triggers

## Troubleshooting

### Terraform Init Fails

```bash
# Clear Terraform cache
rm -rf .terraform
rm -rf .terraform.lock.hcl

# Reinitialize
terraform init
```

### Services Not Starting

Check ECS logs:

```bash
# Get log group name
terraform output cloudwatch_log_group

# View logs
aws logs tail /ecs/llm-twin-inference --follow
```

### ALB Health Checks Failing

```bash
# Check service health
aws ecs describe-services \
  --cluster llm-twin-dev \
  --services inference-api
```

### Out of Memory

Increase task memory in ECS module:

```hcl
memory = 4096  # Increase to 8192
```

## Security Best Practices

✅ **Implemented in this configuration:**

- Non-root user in containers
- Private subnets for ECS tasks
- Security groups with least-privilege rules
- IAM roles with minimal required permissions
- Encrypted EFS volumes
- Secrets stored in Secrets Manager
- VPC Flow Logs (production only)

## Production Checklist

Before deploying to production:

- [ ] Review all variable values in prod.tfvars
- [ ] Enable CloudTrail and Config
- [ ] Set up SNS topics for alerts
- [ ] Configure backup retention (minimum 7 days)
- [ ] Enable CloudWatch Container Insights
- [ ] Review security group rules
- [ ] Test disaster recovery procedures
- [ ] Set up budget alerts
- [ ] Document runbooks for common operations

## Additional Resources

- [AWS Terraform Provider Docs](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [AWS ECS Best Practices](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/best_practices.html)
- [Terraform Best Practices](https://www.terraform.io/docs/cloud/guides/recommended-practices.html)

## Support

For issues or questions:

1. Check CloudWatch logs
2. Review Terraform state: `terraform show`
3. Consult AWS documentation
4. Review the deployment plan file

## Next Steps

After successful deployment:

1. **Push container images to ECR**
   ```bash
   docker push YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/llm-twin-inference:latest
   ```

2. **Update ECS task definitions with image URIs**
   - Already configured in Terraform

3. **Test inference API**
   ```bash
   curl http://$(terraform output -raw alb_dns_name)/health
   ```

4. **Monitor services**
   - CloudWatch dashboard
   - ECS service console
   - ALB target health

---

**Phase 2 Status:** Infrastructure as Code templates created and ready to deploy.
**Next:** Push Docker images to ECR and apply Terraform configuration.
