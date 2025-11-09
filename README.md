# Marketing Bandit Optimization Service

A production-ready FastAPI service for multi-armed and contextual bandit algorithms, designed for optimizing marketing communications (email subject lines, content variants, CTAs, etc.).

## Architecture Overview

### Technology Stack
- **Language**: Python 3.11+ with modern type hints
- **Framework**: FastAPI (async, high-performance)
- **Database**: PostgreSQL (AWS RDS)
- **ORM**: SQLAlchemy 2.0
- **Deployment**: AWS App Runner (container-based, auto-scaling)
- **Optional**: Redis for caching hot statistics

### Supported Algorithms

1. **Epsilon-Greedy**: Simple exploration/exploitation with configurable epsilon
2. **UCB (Upper Confidence Bound)**: Optimistic exploration based on uncertainty
3. **Thompson Sampling**: Bayesian approach using Beta distributions
4. **LinUCB**: Linear contextual bandits for personalized recommendations

## Data Model Design

### Database Schema

#### Campaigns Table
Represents a bandit experiment (e.g., "Q4 Email Subject Line Test")

```sql
CREATE TABLE campaigns (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    description VARCHAR(1000),
    campaign_type VARCHAR(50) NOT NULL,  -- 'multi_armed' or 'contextual'
    algorithm VARCHAR(50) NOT NULL,       -- algorithm selection
    is_active BOOLEAN DEFAULT TRUE,
    exploration_rate FLOAT DEFAULT 0.1,
    confidence_level FLOAT DEFAULT 2.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_campaign_active ON campaigns(is_active, name);
```

#### Arms Table
Represents variants/options in the experiment

```sql
CREATE TABLE arms (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    content JSONB NOT NULL,               -- Flexible content storage
    
    -- Cached statistics for fast access
    total_pulls INTEGER DEFAULT 0,
    total_rewards FLOAT DEFAULT 0.0,
    mean_reward FLOAT DEFAULT 0.0,
    
    -- Thompson Sampling parameters
    alpha FLOAT DEFAULT 1.0,              -- Beta distribution alpha
    beta FLOAT DEFAULT 1.0,               -- Beta distribution beta
    
    -- Contextual bandit model
    model_weights JSONB,                  -- LinUCB model parameters
    
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_arm_campaign_active ON arms(campaign_id, is_active);
```

#### Events Table
Records each pull (selection) and reward observation

```sql
CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
    arm_id INTEGER REFERENCES arms(id) ON DELETE CASCADE,
    
    context JSONB,                        -- User/context features
    reward FLOAT NOT NULL,                -- 0/1 for binary, continuous for regression
    
    user_id VARCHAR(255),
    session_id VARCHAR(255),
    event_type VARCHAR(50) DEFAULT 'impression',
    metadata JSONB,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_event_campaign_created ON events(campaign_id, created_at);
CREATE INDEX idx_event_arm_created ON events(arm_id, created_at);
CREATE INDEX idx_event_user ON events(user_id);
```

### Data Model Rationale

**Why JSON for content and context?**
- Flexibility: Each campaign may have different content structures (subject lines, body text, images)
- Schema evolution: Easy to add new fields without migrations
- PostgreSQL's JSONB type supports efficient indexing and queries

**Why cache statistics in arms table?**
- Performance: Avoid aggregation queries on every selection
- Consistency: Atomic updates with proper transactions
- Monitoring: Quick access to arm performance

**Why separate events table?**
- Audit trail: Complete history of all decisions and rewards
- Analytics: Time-series analysis, user behavior patterns
- Debugging: Investigate specific selections and outcomes

## API Design Patterns

### RESTful Endpoints

#### 1. Campaign Management

**Create Campaign**
```http
POST /api/v1/campaigns
Content-Type: application/json

{
  "name": "email_subject_line_q4_2025",
  "description": "Q4 email subject line optimization",
  "campaign_type": "multi_armed",
  "algorithm": "thompson_sampling",
  "exploration_rate": 0.1
}
```

**Add Arm to Campaign**
```http
POST /api/v1/campaigns/{campaign_id}/arms
Content-Type: application/json

{
  "name": "variant_a_urgency",
  "content": {
    "subject": "🔥 Last Chance: 50% Off Ends Tonight!",
    "preview_text": "Don't miss our biggest sale of the year"
  }
}
```

#### 2. Real-time Selection

**Select Arm (Multi-Armed Bandit)**
```http
POST /api/v1/select
Content-Type: application/json

{
  "campaign_name": "email_subject_line_q4_2025",
  "user_id": "user_12345",
  "session_id": "session_abc123"
}

Response:
{
  "campaign_id": 1,
  "arm_id": 3,
  "arm_name": "variant_a_urgency",
  "content": {
    "subject": "🔥 Last Chance: 50% Off Ends Tonight!",
    "preview_text": "Don't miss our biggest sale of the year"
  },
  "algorithm": "thompson_sampling",
  "exploration": false,
  "confidence": 0.87
}
```

**Select Arm (Contextual Bandit)**
```http
POST /api/v1/select
Content-Type: application/json

{
  "campaign_name": "personalized_content_test",
  "context": {
    "user_segment": "high_value",
    "time_of_day": "morning",
    "day_of_week": "monday",
    "device_type": "mobile",
    "past_engagement": 0.75
  },
  "user_id": "user_12345"
}
```

#### 3. Reward Tracking

**Record Reward**
```http
POST /api/v1/reward
Content-Type: application/json

{
  "campaign_name": "email_subject_line_q4_2025",
  "arm_id": 3,
  "reward": 1.0,
  "event_type": "click",
  "user_id": "user_12345",
  "metadata": {
    "email_client": "gmail",
    "device": "mobile",
    "time_to_click_seconds": 45
  }
}
```

#### 4. Analytics & Monitoring

**Get Campaign Analytics**
```http
GET /api/v1/campaigns/email_subject_line_q4_2025/analytics

Response:
{
  "campaign_id": 1,
  "campaign_name": "email_subject_line_q4_2025",
  "algorithm": "thompson_sampling",
  "total_pulls": 10000,
  "total_rewards": 2850,
  "overall_mean_reward": 0.285,
  "arm_statistics": [
    {
      "id": 1,
      "name": "variant_a_urgency",
      "total_pulls": 3500,
      "mean_reward": 0.31,
      "confidence_interval": [0.295, 0.325]
    },
    {
      "id": 2,
      "name": "variant_b_discount",
      "total_pulls": 3200,
      "mean_reward": 0.28,
      "confidence_interval": [0.265, 0.295]
    }
  ],
  "best_arm": {...},
  "regret_estimate": 50.5
}
```

### API Design Principles

1. **Idempotency**: Selection requests are stateless; reward requests are recorded exactly once
2. **Validation**: Pydantic models enforce type safety and validation at API boundaries
3. **Error Handling**: Structured error responses with appropriate HTTP status codes
4. **Async Support**: FastAPI's async capabilities for high concurrency
5. **Versioning**: API versioned at `/api/v1` for future compatibility

## Monitoring Strategy

### Key Metrics to Track

#### 1. Algorithm Performance Metrics

```python
# Track per campaign
- Selection rate by algorithm
- Exploration vs exploitation ratio
- Mean reward per arm
- Cumulative regret
- Convergence speed

# Example implementation
metrics.record_gauge(f"campaign_{campaign.id}.mean_reward", overall_mean)
metrics.record_gauge(f"campaign_{campaign.id}.exploration_rate", exploration_ratio)
metrics.increment_counter(f"selections.{algorithm_type}")
```

#### 2. Service Health Metrics

```python
# Request metrics
- Request latency (p50, p95, p99)
- Request rate
- Error rate by endpoint
- Success rate

# Database metrics
- Connection pool usage
- Query latency
- Failed transactions

# System metrics
- Memory usage
- CPU utilization
- Container restarts
```

#### 3. Business Metrics

```python
# Campaign effectiveness
- Total conversions per campaign
- Revenue impact (if tracked)
- Time to convergence
- A/B test conclusions

# Arm performance
- Click-through rate per arm
- Conversion rate per arm
- Statistical significance
```

### Monitoring Implementation

#### Built-in Metrics Endpoint

```python
# Add to main.py
@app.get("/metrics")
async def get_metrics():
    return metrics.get_metrics()
```

#### Health Checks

```python
# Liveness probe - is service running?
GET /health/live

# Readiness probe - can service handle traffic?
GET /health/ready
```

#### Logging Strategy

```python
# Structured logging with context
logger.info(
    "Arm selected",
    extra={
        "campaign_id": campaign.id,
        "arm_id": selected_arm.id,
        "algorithm": algorithm,
        "is_exploration": is_exploration,
        "user_id": user_id
    }
)
```

### CloudWatch Integration (AWS App Runner)

App Runner automatically sends logs to CloudWatch. Key queries:

```
# Error rate
fields @timestamp, @message
| filter @message like /ERROR/
| stats count() by bin(5m)

# Slow requests
fields @timestamp, @message
| filter X-Process-Time > 1.0
| sort @timestamp desc

# Algorithm selection patterns
fields @timestamp, @message
| filter @message like /Selected arm/
| stats count() by algorithm
```

## Deployment Guide

### AWS App Runner Deployment

#### Prerequisites

1. AWS CLI configured
2. Docker installed
3. PostgreSQL database on AWS RDS
4. ECR repository created

#### Step 1: Build and Push Docker Image

```bash
# Authenticate to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build image
docker build -t bandit-service .

# Tag image
docker tag bandit-service:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/bandit-service:latest

# Push to ECR
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/bandit-service:latest
```

#### Step 2: Create App Runner Service

```bash
aws apprunner create-service \
  --service-name marketing-bandit-service \
  --source-configuration '{
    "ImageRepository": {
      "ImageIdentifier": "<account-id>.dkr.ecr.us-east-1.amazonaws.com/bandit-service:latest",
      "ImageRepositoryType": "ECR",
      "ImageConfiguration": {
        "Port": "8000",
        "RuntimeEnvironmentVariables": {
          "ENVIRONMENT": "production",
          "DATABASE_URL": "postgresql://user:pass@your-rds-endpoint:5432/bandit_db"
        }
      }
    },
    "AutoDeploymentsEnabled": true
  }' \
  --instance-configuration '{
    "Cpu": "1 vCPU",
    "Memory": "2 GB"
  }' \
  --health-check-configuration '{
    "Protocol": "HTTP",
    "Path": "/health/ready",
    "Interval": 10,
    "Timeout": 5,
    "HealthyThreshold": 1,
    "UnhealthyThreshold": 5
  }'
```

#### Step 3: Configure Auto Scaling

```bash
aws apprunner update-service \
  --service-arn <your-service-arn> \
  --auto-scaling-configuration-arn <auto-scaling-config-arn>
```

Recommended auto-scaling configuration:
- Min instances: 1
- Max instances: 10
- Target CPU: 70%
- Target memory: 80%
- Scale-up: 30 seconds
- Scale-down: 300 seconds

### Environment Variables

Set these in App Runner configuration:

```bash
DATABASE_URL=postgresql://user:pass@rds-endpoint:5432/bandit_db
ENVIRONMENT=production
LOG_LEVEL=INFO
ALLOWED_ORIGINS=["https://yourdomain.com"]
DEFAULT_EXPLORATION_RATE=0.1
ENABLE_CACHING=true
REDIS_URL=redis://your-redis-endpoint:6379/0
```

### Database Setup

```bash
# Run migrations (add Alembic later)
docker exec -it bandit-api python -c "from core.database import engine; from models import database_models; database_models.Base.metadata.create_all(bind=engine)"
```

## Local Development

### Setup

```bash
# Clone repository
git clone <repo-url>
cd marketing-bandit-service

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
# Edit .env with your settings

# Start services with Docker Compose
docker-compose up -d

# Run migrations
python -c "from core.database import engine; from models import database_models; database_models.Base.metadata.create_all(bind=engine)"

# Start development server
uvicorn main:app --reload
```

### Testing

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Lint code
black .
isort .
mypy .
```

### API Documentation

Once running, access interactive API docs at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Usage Examples

### Complete Workflow Example

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# 1. Create campaign
campaign = requests.post(f"{BASE_URL}/campaigns", json={
    "name": "email_subject_test_2025",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
}).json()

campaign_id = campaign["id"]

# 2. Add arms (variants)
variants = [
    {"name": "control", "content": {"subject": "Monthly Newsletter"}},
    {"name": "urgency", "content": {"subject": "⏰ Last Chance: Read Now!"}},
    {"name": "personalized", "content": {"subject": "{{name}}, This Week's Updates"}}
]

for variant in variants:
    requests.post(f"{BASE_URL}/campaigns/{campaign_id}/arms", json=variant)

# 3. Select arm for a user
selection = requests.post(f"{BASE_URL}/select", json={
    "campaign_name": "email_subject_test_2025",
    "user_id": "user_123"
}).json()

print(f"Selected: {selection['content']['subject']}")

# 4. User clicks - record reward
requests.post(f"{BASE_URL}/reward", json={
    "campaign_name": "email_subject_test_2025",
    "arm_id": selection["arm_id"],
    "reward": 1.0,  # 1 = click, 0 = no click
    "event_type": "click",
    "user_id": "user_123"
})

# 5. Get analytics
analytics = requests.get(
    f"{BASE_URL}/campaigns/email_subject_test_2025/analytics"
).json()

print(f"Best performing arm: {analytics['best_arm']['name']}")
print(f"Mean reward: {analytics['best_arm']['mean_reward']:.3f}")
```

## Performance Characteristics

### Latency Targets
- Selection endpoint: < 50ms p99
- Reward endpoint: < 100ms p99
- Analytics endpoint: < 500ms p99

### Throughput
- Expected: 1000-5000 req/s per instance
- Tested: Up to 10,000 req/s with horizontal scaling

### Database Queries
- Selection: 2 queries (campaign + arms)
- Reward: 3 queries (campaign, arm, insert event)
- Analytics: 1-2 queries with aggregations

## Security Considerations

1. **Database**: Use AWS RDS with SSL, encrypted at rest
2. **Secrets**: Store DATABASE_URL in AWS Secrets Manager
3. **API**: Add API key authentication for production
4. **CORS**: Configure allowed origins restrictively
5. **Rate Limiting**: Add per-user/IP rate limits
6. **Input Validation**: Pydantic models prevent injection attacks

## Future Enhancements

- [ ] Add Alembic for database migrations
- [ ] Implement Redis caching for hot arms
- [ ] Add GraphQL endpoint for complex queries
- [ ] Implement A/B test statistical significance testing
- [ ] Add webhook notifications for campaign milestones
- [ ] Build dashboard for real-time monitoring
- [ ] Add support for multi-objective optimization
- [ ] Implement reinforcement learning algorithms (DQN, PPO)

## Support & Contributing

For issues or questions, please open a GitHub issue or contact the team.

## License

MIT License - See LICENSE file for details
