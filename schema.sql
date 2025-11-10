-- Marketing Bandit Service Database Schema
-- PostgreSQL 13+

-- Enable UUID extension if needed
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Tenants table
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

-- Campaigns table
CREATE TABLE IF NOT EXISTS campaigns (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description VARCHAR(1000),
    campaign_type VARCHAR(50) NOT NULL CHECK (campaign_type IN ('multi_armed', 'contextual')),
    algorithm VARCHAR(50) NOT NULL CHECK (algorithm IN ('epsilon_greedy', 'ucb', 'thompson_sampling', 'linucb')),
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    exploration_rate FLOAT DEFAULT 0.1 CHECK (exploration_rate >= 0 AND exploration_rate <= 1),
    confidence_level FLOAT DEFAULT 2.0 CHECK (confidence_level > 0),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE,
    UNIQUE(tenant_id, name)
);

CREATE INDEX idx_campaign_tenant ON campaigns(tenant_id);
CREATE INDEX idx_campaign_active ON campaigns(is_active, name);
CREATE INDEX idx_campaign_type ON campaigns(campaign_type);
CREATE INDEX idx_campaign_tenant_active ON campaigns(tenant_id, is_active);

-- Arms table
CREATE TABLE IF NOT EXISTS arms (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    content JSONB NOT NULL,
    total_pulls INTEGER DEFAULT 0 NOT NULL CHECK (total_pulls >= 0),
    total_rewards FLOAT DEFAULT 0.0 NOT NULL,
    mean_reward FLOAT DEFAULT 0.0 NOT NULL,
    alpha FLOAT DEFAULT 1.0 NOT NULL CHECK (alpha > 0),
    beta FLOAT DEFAULT 1.0 NOT NULL CHECK (beta > 0),
    model_weights JSONB,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE,
    UNIQUE(campaign_id, name)
);

CREATE INDEX idx_arm_campaign_active ON arms(campaign_id, is_active);
CREATE INDEX idx_arm_mean_reward ON arms(mean_reward DESC);

-- Events table (partitioned by created_at for better performance)
CREATE TABLE IF NOT EXISTS events (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    arm_id INTEGER NOT NULL REFERENCES arms(id) ON DELETE CASCADE,
    context JSONB,
    reward FLOAT NOT NULL,
    user_id VARCHAR(255),
    session_id VARCHAR(255),
    event_type VARCHAR(50) DEFAULT 'impression' CHECK (event_type IN ('impression', 'click', 'conversion')),
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_event_campaign_created ON events(campaign_id, created_at DESC);
CREATE INDEX idx_event_arm_created ON events(arm_id, created_at DESC);
CREATE INDEX idx_event_user ON events(user_id);
CREATE INDEX idx_event_session ON events(session_id);

-- Context features table (optional, for managing contextual feature metadata)
CREATE TABLE IF NOT EXISTS context_features (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    feature_name VARCHAR(255) NOT NULL,
    feature_type VARCHAR(50) NOT NULL CHECK (feature_type IN ('categorical', 'numerical', 'embedding')),
    possible_values JSONB,
    min_value FLOAT,
    max_value FLOAT,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(campaign_id, feature_name)
);

CREATE INDEX idx_context_campaign ON context_features(campaign_id, feature_name);

-- Create a view for quick campaign statistics
CREATE OR REPLACE VIEW campaign_stats AS
SELECT 
    c.id as campaign_id,
    c.name as campaign_name,
    c.algorithm,
    COUNT(DISTINCT a.id) as total_arms,
    COUNT(DISTINCT a.id) FILTER (WHERE a.is_active = true) as active_arms,
    SUM(a.total_pulls) as total_pulls,
    SUM(a.total_rewards) as total_rewards,
    CASE 
        WHEN SUM(a.total_pulls) > 0 THEN SUM(a.total_rewards)::FLOAT / SUM(a.total_pulls)
        ELSE 0 
    END as overall_mean_reward,
    MAX(a.mean_reward) as best_arm_reward,
    c.created_at,
    MAX(e.created_at) as last_event_at
FROM campaigns c
LEFT JOIN arms a ON c.id = a.campaign_id
LEFT JOIN events e ON c.id = e.campaign_id
GROUP BY c.id, c.name, c.algorithm, c.created_at;

-- Function to update campaign updated_at timestamp
CREATE OR REPLACE FUNCTION update_campaign_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for campaigns
CREATE TRIGGER update_campaign_timestamp
    BEFORE UPDATE ON campaigns
    FOR EACH ROW
    EXECUTE FUNCTION update_campaign_timestamp();

-- Trigger for arms
CREATE TRIGGER update_arm_timestamp
    BEFORE UPDATE ON arms
    FOR EACH ROW
    EXECUTE FUNCTION update_campaign_timestamp();

-- Trigger for tenants
CREATE TRIGGER update_tenant_timestamp
    BEFORE UPDATE ON tenants
    FOR EACH ROW
    EXECUTE FUNCTION update_campaign_timestamp();

-- Grant permissions (adjust user as needed)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO bandit_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO bandit_user;

-- Insert sample data (optional)
-- INSERT INTO tenants (name, display_name, api_key)
-- VALUES ('demo_client', 'Demo Client', 'demo_key_12345');

-- INSERT INTO campaigns (tenant_id, name, description, campaign_type, algorithm)
-- VALUES (1, 'sample_campaign', 'Sample multi-armed bandit test', 'multi_armed', 'thompson_sampling');
