# Multi-Tenancy Implementation Guide

## Overview

The bandit service now supports multi-tenancy, allowing multiple 3rd party clients to use the service independently with complete data isolation.

## Architecture Changes

### Database Schema

**New Table: `tenants`**
```sql
CREATE TABLE tenants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,           -- e.g., 'acme_corp'
    display_name VARCHAR(255) NOT NULL,          -- e.g., 'ACME Corporation'
    api_key VARCHAR(255) UNIQUE NOT NULL,        -- Authentication key
    is_active BOOLEAN DEFAULT TRUE,
    settings JSONB DEFAULT '{}',                 -- Tenant-specific config
    created_at TIMESTAMP WITH TIME ZONE,
    updated_at TIMESTAMP WITH TIME ZONE
);
```

**Modified Table: `campaigns`**
- Added `tenant_id` foreign key reference to `tenants` table
- Changed `name` unique constraint to `UNIQUE(tenant_id, name)` (campaign names are now unique per tenant)
- Added indexes on `tenant_id` for performance

### Authentication

All bandit operations now require authentication via API key:

**Header Required:**
```
X-API-Key: your_tenant_api_key_here
```

The API key identifies the tenant and ensures data isolation.

## API Changes

### New Endpoints

#### Tenant Management

**Create Tenant**
```http
POST /api/v1/tenants
Content-Type: application/json

{
  "name": "acme_corp",
  "display_name": "ACME Corporation",
  "api_key": "sk_live_abc123xyz",
  "settings": {
    "rate_limit": 1000,
    "webhooks_enabled": true
  }
}
```

**List Tenants**
```http
GET /api/v1/tenants?active_only=true
```

**Get Tenant**
```http
GET /api/v1/tenants/{tenant_id}
```

**Update Tenant**
```http
PATCH /api/v1/tenants/{tenant_id}
Content-Type: application/json

{
  "display_name": "ACME Corp Updated",
  "is_active": true
}
```

**Delete Tenant**
```http
DELETE /api/v1/tenants/{tenant_id}
```

### Modified Endpoints

All bandit endpoints now require the `X-API-Key` header:

- `POST /api/v1/campaigns` - Create campaign (scoped to tenant)
- `POST /api/v1/campaigns/{campaign_id}/arms` - Add arm (verified against tenant)
- `POST /api/v1/select` - Select arm (scoped to tenant)
- `POST /api/v1/reward` - Record reward (scoped to tenant)
- `GET /api/v1/campaigns/{campaign_name}/analytics` - Get analytics (scoped to tenant)
- `GET /api/v1/campaigns` - List campaigns (returns only tenant's campaigns)

## Migration Steps

### 1. Update Database Schema

Run the updated `schema.sql` or apply the following migration:

```sql
-- Add tenants table
CREATE TABLE IF NOT EXISTS tenants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    api_key VARCHAR(255) UNIQUE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_tenant_api_key ON tenants(api_key);
CREATE INDEX idx_tenant_active ON tenants(is_active);

-- Add tenant_id to campaigns
ALTER TABLE campaigns ADD COLUMN tenant_id INTEGER;
ALTER TABLE campaigns ADD CONSTRAINT fk_campaign_tenant
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE;

-- Drop old unique constraint on campaign name
ALTER TABLE campaigns DROP CONSTRAINT IF EXISTS campaigns_name_key;

-- Add new unique constraint (tenant_id, name)
ALTER TABLE campaigns ADD CONSTRAINT campaigns_tenant_name_unique
    UNIQUE(tenant_id, name);

-- Add indexes
CREATE INDEX idx_campaign_tenant ON campaigns(tenant_id);
CREATE INDEX idx_campaign_tenant_active ON campaigns(tenant_id, is_active);

-- Add trigger for tenants
CREATE TRIGGER update_tenant_timestamp
    BEFORE UPDATE ON tenants
    FOR EACH ROW
    EXECUTE FUNCTION update_campaign_timestamp();
```

### 2. Create Default Tenant (Optional)

If you have existing data, create a default tenant:

```sql
INSERT INTO tenants (name, display_name, api_key, is_active)
VALUES ('default', 'Default Tenant', 'default_api_key_change_me', true);

-- Assign existing campaigns to default tenant
UPDATE campaigns SET tenant_id = (SELECT id FROM tenants WHERE name = 'default')
WHERE tenant_id IS NULL;
```

### 3. Update Application Code

The service code has been updated to:
- Require `X-API-Key` header for all bandit operations
- Filter all queries by tenant_id automatically
- Prevent cross-tenant data access

### 4. Update Client Applications

**Before (no authentication):**
```python
import requests

response = requests.post("http://api.example.com/api/v1/campaigns", json={
    "name": "email_test",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
})
```

**After (with API key):**
```python
import requests

headers = {
    "X-API-Key": "your_tenant_api_key"
}

response = requests.post(
    "http://api.example.com/api/v1/campaigns",
    headers=headers,
    json={
        "name": "email_test",
        "campaign_type": "multi_armed",
        "algorithm": "thompson_sampling"
    }
)
```

## Security Considerations

### API Key Management

1. **Generate Secure Keys**: Use cryptographically secure random strings
   ```python
   import secrets
   api_key = f"sk_live_{secrets.token_urlsafe(32)}"
   ```

2. **Store Securely**: Never commit API keys to version control
   - Use environment variables
   - Use secrets management services (AWS Secrets Manager, HashiCorp Vault)

3. **Rotate Keys**: Implement key rotation policies
   - Create new key
   - Update client applications
   - Deactivate old key

### Data Isolation

- All database queries are automatically filtered by `tenant_id`
- Cross-tenant access is prevented at the service layer
- Cascading deletes ensure no orphaned data

### Rate Limiting (Future)

Consider implementing per-tenant rate limiting:
```python
# In tenant settings
{
    "rate_limit": 1000,  # requests per minute
    "burst_limit": 100
}
```

## Testing Multi-Tenancy

### Test Tenant Isolation

1. Create two test tenants:
```bash
curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "tenant_a",
    "display_name": "Tenant A",
    "api_key": "test_key_a"
  }'

curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "tenant_b",
    "display_name": "Tenant B",
    "api_key": "test_key_b"
  }'
```

2. Create campaigns for each tenant:
```bash
# Tenant A campaign
curl -X POST http://localhost:8000/api/v1/campaigns \
  -H "X-API-Key: test_key_a" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "campaign_1",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
  }'

# Tenant B campaign (same name, different tenant)
curl -X POST http://localhost:8000/api/v1/campaigns \
  -H "X-API-Key: test_key_b" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "campaign_1",
    "campaign_type": "multi_armed",
    "algorithm": "thompson_sampling"
  }'
```

3. Verify isolation:
```bash
# Tenant A can only see their campaign
curl http://localhost:8000/api/v1/campaigns \
  -H "X-API-Key: test_key_a"

# Tenant B can only see their campaign
curl http://localhost:8000/api/v1/campaigns \
  -H "X-API-Key: test_key_b"
```

## Monitoring & Metrics

### Tenant-Specific Metrics

The service now tracks metrics per tenant:

- `tenant_{id}.campaigns_created` - Campaigns created by tenant
- `tenant_{id}.arms_created` - Arms created by tenant
- `tenant_{id}.selections` - Arm selections for tenant
- `tenant_{id}.rewards` - Rewards recorded for tenant

### CloudWatch Queries

```
# Tenant activity
fields @timestamp, @message
| filter @message like /tenant/
| stats count() by tenant_id

# Top tenants by requests
fields @timestamp
| stats count() by tenant_id
| sort count desc
| limit 10
```

## Troubleshooting

### Error: "Invalid API key"

- Verify the API key is correct
- Check that the tenant is active (`is_active = true`)
- Ensure the `X-API-Key` header is being sent

### Error: "Campaign not found for this tenant"

- The campaign belongs to a different tenant
- Verify you're using the correct API key
- Check campaign name is correct (case-sensitive)

### Existing Data Not Visible

- Ensure existing campaigns have been migrated to a tenant
- Run the migration SQL to assign `tenant_id`

## Best Practices

1. **One API Key per Environment**: Use different keys for dev/staging/production
2. **Monitor API Key Usage**: Track which keys are being used and from where
3. **Implement Key Rotation**: Rotate keys periodically
4. **Set Resource Limits**: Use tenant settings to enforce limits
5. **Audit Logs**: Enable logging of tenant actions for compliance

## Future Enhancements

- [ ] API key rotation mechanism
- [ ] Per-tenant rate limiting
- [ ] Tenant usage dashboards
- [ ] Webhook notifications per tenant
- [ ] Custom domain support per tenant
- [ ] Tenant-specific algorithm configurations
- [ ] Billing/usage tracking per tenant
