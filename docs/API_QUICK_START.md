# Multi-Tenant Bandit Service - Quick Start Guide

## Authentication

All API requests (except tenant creation) require authentication via API key:

```bash
X-API-Key: your_tenant_api_key_here
```

## Step-by-Step Usage

### 1. Create a Tenant (Admin Operation)

```bash
curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "acme_corp",
    "display_name": "ACME Corporation",
    "api_key": "sk_live_acme_12345",
    "settings": {
      "rate_limit": 1000,
      "webhooks_enabled": true
    }
  }'
```

**Response:**
```json
{
  "id": 1,
  "name": "acme_corp",
  "display_name": "ACME Corporation",
  "is_active": true,
  "settings": {
    "rate_limit": 1000,
    "webhooks_enabled": true
  },
  "created_at": "2025-01-15T10:00:00Z",
  "updated_at": null
}
```

### 2. Create a Campaign

```bash
curl -X POST http://localhost:8000/api/v1/campaigns \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "email_subject_test_q1_2025",
    "description": "Q1 email subject line optimization",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling",
    "exploration_rate": 0.1
  }'
```

**Response:**
```json
{
  "id": 1,
  "tenant_id": 1,
  "name": "email_subject_test_q1_2025",
  "description": "Q1 email subject line optimization",
  "campaign_type": "multi_armed",
  "algorithm": "thompson_sampling",
  "is_active": true,
  "exploration_rate": 0.1,
  "confidence_level": 2.0,
  "created_at": "2025-01-15T10:05:00Z",
  "updated_at": null
}
```

### 3. Add Variants (Arms)

Add multiple variants to test:

```bash
# Variant A - Urgency
curl -X POST http://localhost:8000/api/v1/campaigns/1/arms \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "urgency_variant",
    "content": {
      "subject": "⏰ Last Chance: 50% Off Ends Tonight!",
      "preview_text": "Don'\''t miss our biggest sale of the year"
    }
  }'

# Variant B - Discount Focus
curl -X POST http://localhost:8000/api/v1/campaigns/1/arms \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "discount_variant",
    "content": {
      "subject": "💰 Save 50% on Everything",
      "preview_text": "Biggest savings of the season"
    }
  }'

# Variant C - Personalized
curl -X POST http://localhost:8000/api/v1/campaigns/1/arms \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "personalized_variant",
    "content": {
      "subject": "{{name}}, Your Exclusive 50% Off",
      "preview_text": "Just for you - special discount inside"
    }
  }'
```

### 4. Select an Arm (Real-time)

When you need to show content to a user:

```bash
curl -X POST http://localhost:8000/api/v1/select \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "campaign_name": "email_subject_test_q1_2025",
    "user_id": "user_12345",
    "session_id": "session_abc123"
  }'
```

**Response:**
```json
{
  "campaign_id": 1,
  "arm_id": 2,
  "arm_name": "discount_variant",
  "content": {
    "subject": "💰 Save 50% on Everything",
    "preview_text": "Biggest savings of the season"
  },
  "algorithm": "thompson_sampling",
  "exploration": false,
  "confidence": 0.87
}
```

Use the returned `content` to populate your email/message.

### 5. Record Reward (Conversion Tracking)

When the user clicks/converts:

```bash
curl -X POST http://localhost:8000/api/v1/reward \
  -H "X-API-Key: sk_live_acme_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "campaign_name": "email_subject_test_q1_2025",
    "arm_id": 2,
    "reward": 1.0,
    "event_type": "click",
    "user_id": "user_12345",
    "metadata": {
      "email_client": "gmail",
      "device": "mobile",
      "time_to_click_seconds": 45
    }
  }'
```

**Response:**
```json
{
  "event_id": 12345,
  "campaign_id": 1,
  "arm_id": 2,
  "reward": 1.0,
  "updated_statistics": {
    "total_pulls": 150,
    "total_rewards": 45.0,
    "mean_reward": 0.3
  }
}
```

### 6. Get Analytics

View performance of all variants:

```bash
curl -X GET "http://localhost:8000/api/v1/campaigns/email_subject_test_q1_2025/analytics" \
  -H "X-API-Key: sk_live_acme_12345"
```

**Response:**
```json
{
  "campaign_id": 1,
  "campaign_name": "email_subject_test_q1_2025",
  "algorithm": "thompson_sampling",
  "total_pulls": 500,
  "total_rewards": 145.0,
  "overall_mean_reward": 0.29,
  "arm_statistics": [
    {
      "id": 1,
      "name": "urgency_variant",
      "content": {...},
      "total_pulls": 180,
      "total_rewards": 56.0,
      "mean_reward": 0.311,
      "confidence_interval": [0.295, 0.327],
      "conversion_rate": 0.311
    },
    {
      "id": 2,
      "name": "discount_variant",
      "content": {...},
      "total_pulls": 170,
      "total_rewards": 48.0,
      "mean_reward": 0.282,
      "confidence_interval": [0.265, 0.299],
      "conversion_rate": 0.282
    },
    {
      "id": 3,
      "name": "personalized_variant",
      "content": {...},
      "total_pulls": 150,
      "total_rewards": 41.0,
      "mean_reward": 0.273,
      "confidence_interval": [0.256, 0.290],
      "conversion_rate": 0.273
    }
  ],
  "best_arm": {
    "id": 1,
    "name": "urgency_variant",
    "mean_reward": 0.311,
    ...
  },
  "exploration_rate": 0.1,
  "regret_estimate": 9.5
}
```

## Python Client Example

```python
import requests

class BanditClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url
        self.headers = {
            "X-API-Key": api_key,
            "Content-Type": "application/json"
        }

    def create_campaign(self, name: str, campaign_type: str, algorithm: str):
        """Create a new campaign"""
        response = requests.post(
            f"{self.base_url}/api/v1/campaigns",
            headers=self.headers,
            json={
                "name": name,
                "campaign_type": campaign_type,
                "algorithm": algorithm
            }
        )
        response.raise_for_status()
        return response.json()

    def add_arm(self, campaign_id: int, name: str, content: dict):
        """Add a variant to a campaign"""
        response = requests.post(
            f"{self.base_url}/api/v1/campaigns/{campaign_id}/arms",
            headers=self.headers,
            json={"name": name, "content": content}
        )
        response.raise_for_status()
        return response.json()

    def select_arm(self, campaign_name: str, user_id: str = None):
        """Select the best arm for a user"""
        response = requests.post(
            f"{self.base_url}/api/v1/select",
            headers=self.headers,
            json={
                "campaign_name": campaign_name,
                "user_id": user_id
            }
        )
        response.raise_for_status()
        return response.json()

    def record_reward(self, campaign_name: str, arm_id: int, reward: float, event_type: str = "click"):
        """Record a conversion/reward"""
        response = requests.post(
            f"{self.base_url}/api/v1/reward",
            headers=self.headers,
            json={
                "campaign_name": campaign_name,
                "arm_id": arm_id,
                "reward": reward,
                "event_type": event_type
            }
        )
        response.raise_for_status()
        return response.json()

    def get_analytics(self, campaign_name: str):
        """Get campaign performance analytics"""
        response = requests.get(
            f"{self.base_url}/api/v1/campaigns/{campaign_name}/analytics",
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()


# Usage
client = BanditClient(
    base_url="http://localhost:8000",
    api_key="sk_live_acme_12345"
)

# Create campaign
campaign = client.create_campaign(
    name="email_test",
    campaign_type="multi_armed",
    algorithm="thompson_sampling"
)

# Add variants
client.add_arm(
    campaign["id"],
    "variant_a",
    {"subject": "50% Off Today Only!"}
)
client.add_arm(
    campaign["id"],
    "variant_b",
    {"subject": "Huge Savings Inside"}
)

# Select and show to user
selection = client.select_arm("email_test", user_id="user_123")
print(f"Show this: {selection['content']['subject']}")

# User clicked? Record it
client.record_reward(
    campaign_name="email_test",
    arm_id=selection["arm_id"],
    reward=1.0,
    event_type="click"
)

# Check performance
analytics = client.get_analytics("email_test")
print(f"Best variant: {analytics['best_arm']['name']}")
```

## Common Use Cases

### Email Subject Line Testing

```python
# Create campaign
campaign = client.create_campaign(
    name="newsletter_subjects",
    campaign_type="multi_armed",
    algorithm="thompson_sampling"
)

# Add subject line variants
subjects = [
    "Your Weekly Newsletter 📧",
    "🎉 This Week's Top Stories",
    "Don't Miss: Week's Best Content"
]

for i, subject in enumerate(subjects):
    client.add_arm(campaign["id"], f"subject_{i}", {"subject": subject})

# For each email send
user_id = "user_xyz"
selection = client.select_arm("newsletter_subjects", user_id)

# Send email with selection['content']['subject']
# ...

# If user opens/clicks
client.record_reward("newsletter_subjects", selection["arm_id"], 1.0, "click")
```

### Contextual Bandits (Personalization)

```python
# Create contextual campaign
campaign = client.create_campaign(
    name="personalized_offers",
    campaign_type="contextual",
    algorithm="linucb"
)

# Select with user context
selection = client.select_arm(
    campaign_name="personalized_offers",
    user_id="user_123",
    context={
        "user_segment": "high_value",
        "time_of_day": "morning",
        "day_of_week": "monday",
        "device_type": "mobile",
        "past_engagement": 0.75
    }
)
```

## List All Campaigns

```bash
curl -X GET "http://localhost:8000/api/v1/campaigns?active_only=true" \
  -H "X-API-Key: sk_live_acme_12345"
```

## Interactive API Documentation

Once the service is running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These provide interactive documentation where you can test all endpoints directly in your browser.

## Tenant Management

### List All Tenants

```bash
curl -X GET "http://localhost:8000/api/v1/tenants"
```

### Update Tenant

```bash
curl -X PATCH "http://localhost:8000/api/v1/tenants/1" \
  -H "Content-Type: application/json" \
  -d '{
    "display_name": "ACME Corp (Updated)",
    "settings": {
      "rate_limit": 2000
    }
  }'
```

### Deactivate Tenant

```bash
curl -X PATCH "http://localhost:8000/api/v1/tenants/1" \
  -H "Content-Type: application/json" \
  -d '{"is_active": false}'
```

## Error Handling

### 401 Unauthorized
```json
{"detail": "Invalid API key"}
```
**Solution**: Check your API key is correct and matches a tenant in the database.

### 403 Forbidden
```json
{"detail": "Tenant account is inactive"}
```
**Solution**: The tenant has been deactivated. Contact your administrator.

### 404 Not Found
```json
{"detail": "Campaign 'xyz' not found for this tenant"}
```
**Solution**:
- Campaign name is incorrect
- Campaign belongs to a different tenant
- Using wrong API key

### 400 Bad Request
```json
{"detail": "Campaign with name 'xyz' already exists for this tenant"}
```
**Solution**: Choose a different campaign name (names must be unique per tenant).

## Best Practices

1. **Store API keys securely**: Never commit keys to version control
2. **Always record rewards**: The algorithm learns from reward feedback
3. **Start with Thompson Sampling**: Best general-purpose algorithm
4. **Monitor analytics regularly**: Check which variants are winning
5. **Test with sufficient data**: Allow at least 100+ pulls per arm before drawing conclusions
6. **Use meaningful names**: Campaign and arm names should be descriptive
7. **Include metadata**: Add useful tracking information in reward metadata

## Support

For issues or questions:
- Check the `/docs` endpoint for full API documentation
- Review the `MULTI_TENANCY.md` guide for detailed implementation info
- Check CloudWatch logs for error details
