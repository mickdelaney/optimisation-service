# AWS App Runner Deployment Guide

This guide walks through deploying the Marketing Bandit Service to AWS App Runner.

## Prerequisites

1. AWS Account with appropriate permissions
2. AWS CLI installed and configured
3. Docker installed locally
4. PostgreSQL database on AWS RDS (or compatible service)

## Step-by-Step Deployment

### 1. Set Up PostgreSQL Database

#### Option A: AWS RDS

```bash
# Create RDS PostgreSQL instance
aws rds create-db-instance \
    --db-instance-identifier bandit-db \
    --db-instance-class db.t3.micro \
    --engine postgres \
    --engine-version 15.4 \
    --master-username bandit_admin \
    --master-user-password 'YourSecurePassword123!' \
    --allocated-storage 20 \
    --vpc-security-group-ids sg-xxxxx \
    --db-subnet-group-name your-subnet-group \
    --backup-retention-period 7 \
    --publicly-accessible false

# Wait for instance to be available
aws rds wait db-instance-available --db-instance-identifier bandit-db

# Get endpoint
aws rds describe-db-instances \
    --db-instance-identifier bandit-db \
    --query 'DBInstances[0].Endpoint.Address' \
    --output text
```

#### Option B: Neon Postgres (Serverless)

1. Go to https://neon.tech
2. Create new project
3. Get connection string
4. Note: Neon handles backups and scaling automatically

### 2. Initialize Database Schema

```bash
# Connect to your database and run schema
psql "postgresql://bandit_admin:password@your-endpoint:5432/postgres" -f schema.sql

# Or using Docker
docker run -it --rm postgres:15-alpine psql \
    "postgresql://bandit_admin:password@your-endpoint:5432/postgres" \
    -f schema.sql
```

### 3. Create ECR Repository

```bash
# Create repository
aws ecr create-repository \
    --repository-name marketing-bandit-service \
    --region us-east-1

# Get repository URI (save this)
REPO_URI=$(aws ecr describe-repositories \
    --repository-names marketing-bandit-service \
    --query 'repositories[0].repositoryUri' \
    --output text)

echo "Repository URI: $REPO_URI"
```

### 4. Build and Push Docker Image

```bash
# Authenticate Docker to ECR
aws ecr get-login-password --region us-east-1 | \
    docker login --username AWS --password-stdin $REPO_URI

# Build image
docker build -t marketing-bandit-service:latest .

# Tag image
docker tag marketing-bandit-service:latest $REPO_URI:latest

# Push to ECR
docker push $REPO_URI:latest

echo "Image pushed to: $REPO_URI:latest"
```

### 5. Create App Runner Service

#### Create service configuration file

```bash
# Create apprunner-config.json
cat > apprunner-config.json << 'EOF'
{
  "ServiceName": "marketing-bandit-service",
  "SourceConfiguration": {
    "ImageRepository": {
      "ImageIdentifier": "REPLACE_WITH_YOUR_ECR_URI:latest",
      "ImageRepositoryType": "ECR",
      "ImageConfiguration": {
        "Port": "8000",
        "RuntimeEnvironmentVariables": {
          "ENVIRONMENT": "production",
          "LOG_LEVEL": "INFO",
          "DATABASE_URL": "REPLACE_WITH_YOUR_DATABASE_URL",
          "ALLOWED_ORIGINS": "[\"https://yourdomain.com\"]"
        }
      }
    },
    "AutoDeploymentsEnabled": true
  },
  "InstanceConfiguration": {
    "Cpu": "1 vCPU",
    "Memory": "2 GB"
  },
  "HealthCheckConfiguration": {
    "Protocol": "HTTP",
    "Path": "/health/ready",
    "Interval": 10,
    "Timeout": 5,
    "HealthyThreshold": 1,
    "UnhealthyThreshold": 5
  }
}
EOF
```

#### Deploy service

```bash
# Replace placeholders in config
sed -i "s|REPLACE_WITH_YOUR_ECR_URI|$REPO_URI|g" apprunner-config.json
sed -i "s|REPLACE_WITH_YOUR_DATABASE_URL|your-database-url|g" apprunner-config.json

# Create App Runner service
aws apprunner create-service \
    --cli-input-json file://apprunner-config.json \
    --region us-east-1

# Get service ARN and status
SERVICE_ARN=$(aws apprunner list-services \
    --query "ServiceSummaryList[?ServiceName=='marketing-bandit-service'].ServiceArn" \
    --output text)

echo "Service ARN: $SERVICE_ARN"

# Wait for service to be running (takes 3-5 minutes)
aws apprunner wait service-running --service-arn $SERVICE_ARN

# Get service URL
SERVICE_URL=$(aws apprunner describe-service \
    --service-arn $SERVICE_ARN \
    --query 'Service.ServiceUrl' \
    --output text)

echo "Service is running at: https://$SERVICE_URL"
```

### 6. Configure Auto Scaling

```bash
# Create auto scaling configuration
aws apprunner create-auto-scaling-configuration \
    --auto-scaling-configuration-name bandit-autoscaling \
    --max-concurrency 100 \
    --max-size 10 \
    --min-size 1

# Get auto scaling config ARN
AUTOSCALING_ARN=$(aws apprunner list-auto-scaling-configurations \
    --query "AutoScalingConfigurationSummaryList[?AutoScalingConfigurationName=='bandit-autoscaling'].AutoScalingConfigurationArn" \
    --output text)

# Update service with auto scaling
aws apprunner update-service \
    --service-arn $SERVICE_ARN \
    --auto-scaling-configuration-arn $AUTOSCALING_ARN
```

### 7. Set Up Custom Domain (Optional)

```bash
# Associate custom domain
aws apprunner associate-custom-domain \
    --service-arn $SERVICE_ARN \
    --domain-name api.yourdomain.com

# Get validation records
aws apprunner describe-custom-domains \
    --service-arn $SERVICE_ARN

# Add CNAME records to your DNS provider as shown in output
```

### 8. Configure Secrets (Recommended for Production)

Instead of environment variables, use AWS Secrets Manager:

```bash
# Create secret for database URL
aws secretsmanager create-secret \
    --name bandit/database-url \
    --secret-string "postgresql://user:pass@endpoint:5432/bandit_db"

# Update App Runner service to use secrets
# Note: This requires IAM role configuration
```

## Monitoring Setup

### CloudWatch Logs

App Runner automatically sends logs to CloudWatch:

```bash
# View logs
aws logs tail /aws/apprunner/$SERVICE_NAME/service \
    --follow \
    --format short
```

### CloudWatch Metrics

App Runner provides these metrics automatically:
- `2xxStatusResponses`
- `4xxStatusResponses`
- `5xxStatusResponses`
- `RequestLatency`
- `ActiveInstances`
- `CPUUtilization`
- `MemoryUtilization`

### Create CloudWatch Alarms

```bash
# High error rate alarm
aws cloudwatch put-metric-alarm \
    --alarm-name bandit-high-error-rate \
    --alarm-description "Alert on high 5xx error rate" \
    --metric-name 5xxStatusResponses \
    --namespace AWS/AppRunner \
    --statistic Sum \
    --period 300 \
    --threshold 10 \
    --comparison-operator GreaterThanThreshold \
    --evaluation-periods 2

# High latency alarm
aws cloudwatch put-metric-alarm \
    --alarm-name bandit-high-latency \
    --alarm-description "Alert on high request latency" \
    --metric-name RequestLatency \
    --namespace AWS/AppRunner \
    --statistic Average \
    --period 300 \
    --threshold 1000 \
    --comparison-operator GreaterThanThreshold \
    --evaluation-periods 2
```

## Testing Your Deployment

```bash
# Health check
curl https://$SERVICE_URL/health

# Create test campaign
curl -X POST https://$SERVICE_URL/api/v1/campaigns \
  -H "Content-Type: application/json" \
  -d '{
    "name": "test_campaign",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
  }'

# View API docs (if enabled)
open https://$SERVICE_URL/docs
```

## Updating the Service

```bash
# Build and push new image
docker build -t marketing-bandit-service:latest .
docker tag marketing-bandit-service:latest $REPO_URI:latest
docker push $REPO_URI:latest

# App Runner will auto-deploy if AutoDeploymentsEnabled is true
# Or manually trigger deployment:
aws apprunner start-deployment --service-arn $SERVICE_ARN

# Wait for deployment
aws apprunner wait service-running --service-arn $SERVICE_ARN
```

## Cost Optimization

### Pricing Model
App Runner charges for:
1. **Compute**: $0.064/vCPU-hour + $0.007/GB-hour (active instances)
2. **Memory**: Included in compute pricing
3. **Provisioned instances**: $0.007/vCPU-hour (idle instances)
4. **Build**: $0.005/build minute (if using App Runner build)

### Example Monthly Cost
- 1 instance, 1 vCPU, 2 GB RAM
- Running 24/7
- Assume 50% utilization
- **Cost**: ~$30-40/month

### Optimization Tips

```bash
# Use min_size=1 for development
# Scale to 0 when not in use (requires pause/resume)

# For production with moderate traffic:
--min-size 1 --max-size 5 --max-concurrency 100

# For high traffic:
--min-size 2 --max-size 10 --max-concurrency 200
```

## Troubleshooting

### Check Service Status

```bash
aws apprunner describe-service --service-arn $SERVICE_ARN
```

### View Logs

```bash
# Recent logs
aws logs tail /aws/apprunner/marketing-bandit-service/service --since 1h

# Application logs
aws logs tail /aws/apprunner/marketing-bandit-service/application --follow
```

### Common Issues

1. **Health check failing**: Verify `/health/ready` endpoint and database connectivity
2. **Image pull errors**: Check ECR permissions and image exists
3. **High latency**: Check database connection pooling and query performance
4. **Out of memory**: Increase instance memory or optimize code

### Database Connection Issues

```bash
# Test database connectivity from local machine
psql "postgresql://user:pass@endpoint:5432/bandit_db" -c "SELECT 1;"

# Check security groups allow App Runner IP ranges
# App Runner uses NAT Gateway IPs from your VPC
```

## Security Best Practices

1. **Use VPC Connector**: Connect App Runner to VPC for private RDS access
2. **Secrets Manager**: Store sensitive data (database credentials)
3. **IAM Roles**: Use least-privilege IAM roles
4. **HTTPS Only**: App Runner provides automatic HTTPS
5. **API Authentication**: Add API key or JWT authentication
6. **Rate Limiting**: Implement rate limiting at application level
7. **Input Validation**: Pydantic models handle this automatically

## Rollback Procedure

```bash
# List previous deployments
aws apprunner list-operations --service-arn $SERVICE_ARN

# Rollback to previous image
docker pull $REPO_URI:previous-tag
docker tag $REPO_URI:previous-tag $REPO_URI:latest
docker push $REPO_URI:latest

# Trigger deployment
aws apprunner start-deployment --service-arn $SERVICE_ARN
```

## Cleanup

```bash
# Delete App Runner service
aws apprunner delete-service --service-arn $SERVICE_ARN

# Delete ECR repository
aws ecr delete-repository \
    --repository-name marketing-bandit-service \
    --force

# Delete RDS instance (creates final snapshot)
aws rds delete-db-instance \
    --db-instance-identifier bandit-db \
    --final-db-snapshot-identifier bandit-db-final-snapshot

# Delete auto scaling configuration
aws apprunner delete-auto-scaling-configuration \
    --auto-scaling-configuration-arn $AUTOSCALING_ARN
```

## Next Steps

1. Set up CI/CD pipeline (GitHub Actions, GitLab CI)
2. Configure custom domain with SSL
3. Implement API authentication
4. Set up monitoring dashboards
5. Add integration tests
6. Configure backup strategy for database

## Support Resources

- [App Runner Documentation](https://docs.aws.amazon.com/apprunner/)
- [App Runner Pricing](https://aws.amazon.com/apprunner/pricing/)
- [RDS Documentation](https://docs.aws.amazon.com/rds/)
