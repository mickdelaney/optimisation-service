# Quick Start Guide

Get the Marketing Bandit Service running in 5 minutes.

## Prerequisites

- Python 3.11+
- Docker and Docker Compose
- PostgreSQL (or use Docker Compose)

## Local Development Setup

### 1. Clone and Install

```bash
# Clone repository
git clone <repo-url>
cd marketing-bandit-service

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
make install
# OR: pip install -r requirements.txt
```

### 2. Start Services with Docker Compose

```bash
# Start PostgreSQL and Redis
make docker-up
# OR: docker-compose up -d

# Wait for services to be healthy (~10 seconds)
```

### 3. Initialize Database

```bash
# Create tables
make db-init
# OR: python -c "from core.database import engine; from models import database_models; database_models.Base.metadata.create_all(bind=engine)"
```

### 4. Start Development Server

```bash
# Run server with auto-reload
make dev
# OR: uvicorn main:app --reload

# Server will start at http://localhost:8000
```

### 5. Test the API

Open your browser to http://localhost:8000/docs for interactive API documentation.

Or use curl:

```bash
# Health check
curl http://localhost:8000/health

# Create a campaign
curl -X POST http://localhost:8000/api/v1/campaigns \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my_first_campaign",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
  }'
```

## Complete Example Workflow

```bash
# 1. Create campaign
CAMPAIGN=$(curl -s -X POST http://localhost:8000/api/v1/campaigns \
  -H "Content-Type: application/json" \
  -d '{
    "name": "email_test",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
  }')

CAMPAIGN_ID=$(echo $CAMPAIGN | jq -r '.id')
echo "Campaign ID: $CAMPAIGN_ID"

# 2. Add arms (variants)
curl -X POST http://localhost:8000/api/v1/campaigns/$CAMPAIGN_ID/arms \
  -H "Content-Type: application/json" \
  -d '{
    "name": "variant_a",
    "content": {"subject": "Get 20% Off Today!"}
  }'

curl -X POST http://localhost:8000/api/v1/campaigns/$CAMPAIGN_ID/arms \
  -H "Content-Type: application/json" \
  -d '{
    "name": "variant_b",
    "content": {"subject": "Limited Time Offer Inside"}
  }'

# 3. Select an arm
SELECTION=$(curl -s -X POST http://localhost:8000/api/v1/select \
  -H "Content-Type: application/json" \
  -d '{
    "campaign_name": "email_test",
    "user_id": "user_123"
  }')

ARM_ID=$(echo $SELECTION | jq -r '.arm_id')
echo "Selected arm ID: $ARM_ID"
echo "Content: $(echo $SELECTION | jq -r '.content')"

# 4. Record a reward (e.g., user clicked)
curl -X POST http://localhost:8000/api/v1/reward \
  -H "Content-Type: application/json" \
  -d "{
    \"campaign_name\": \"email_test\",
    \"arm_id\": $ARM_ID,
    \"reward\": 1.0,
    \"event_type\": \"click\",
    \"user_id\": \"user_123\"
  }"

# 5. View analytics
curl http://localhost:8000/api/v1/campaigns/email_test/analytics | jq .
```

## Python Client Example

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# Create campaign
campaign = requests.post(f"{BASE_URL}/campaigns", json={
    "name": "my_campaign",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
}).json()

# Add variants
for i, subject in enumerate(["Hello!", "Hi there!", "Greetings!"]):
    requests.post(f"{BASE_URL}/campaigns/{campaign['id']}/arms", json={
        "name": f"variant_{i}",
        "content": {"subject": subject}
    })

# Select and reward loop
for user_id in range(100):
    # Select arm for user
    selection = requests.post(f"{BASE_URL}/select", json={
        "campaign_name": "my_campaign",
        "user_id": f"user_{user_id}"
    }).json()
    
    # Simulate user behavior (50% click rate)
    import random
    clicked = random.random() < 0.5
    
    # Record reward
    requests.post(f"{BASE_URL}/reward", json={
        "campaign_name": "my_campaign",
        "arm_id": selection["arm_id"],
        "reward": 1.0 if clicked else 0.0,
        "event_type": "click",
        "user_id": f"user_{user_id}"
    })

# Get analytics
analytics = requests.get(f"{BASE_URL}/campaigns/my_campaign/analytics").json()
print(f"Best arm: {analytics['best_arm']['name']}")
print(f"Mean reward: {analytics['best_arm']['mean_reward']:.3f}")
```

## Running Tests

```bash
# Run all tests
make test

# Run with coverage
make test-cov

# View coverage report
open htmlcov/index.html  # On Mac
# or
xdg-open htmlcov/index.html  # On Linux
```

## Common Tasks

```bash
# Format code
make format

# Lint code
make lint

# View logs
make docker-logs

# Stop services
make docker-down

# Clean up
make clean
```

## Configuration

Edit `.env` file (copy from `.env.example`):

```bash
cp .env.example .env
# Edit .env with your settings
```

Key settings:
- `DATABASE_URL`: PostgreSQL connection string
- `ENVIRONMENT`: development/production
- `DEFAULT_EXPLORATION_RATE`: Epsilon for epsilon-greedy
- `ENABLE_CACHING`: Enable/disable Redis caching

## Next Steps

1. Read the [full documentation](README.md)
2. Check the [deployment guide](docs/AWS_DEPLOYMENT.md)
3. Review the API documentation at http://localhost:8000/docs
4. Customize algorithms in `algorithms/bandits.py`
5. Add your own context features for contextual bandits

## Troubleshooting

**Database connection error?**
```bash
# Check if PostgreSQL is running
docker-compose ps

# View logs
docker-compose logs postgres
```

**Port 8000 already in use?**
```bash
# Change port in command
uvicorn main:app --reload --port 8001
```

**Module import errors?**
```bash
# Ensure virtual environment is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

## Support

For issues or questions:
1. Check the [README](README.md)
2. Review [AWS deployment guide](docs/AWS_DEPLOYMENT.md)
3. Open an issue on GitHub
