"""
Database models for bandit state management
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON, Boolean, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base


class Tenant(Base):
    """
    Tenant represents a 3rd party client using the service
    """
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(255), nullable=False)
    api_key = Column(String(255), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Tenant-specific settings
    settings = Column(JSON, default={})

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    campaigns = relationship("Campaign", back_populates="tenant", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_tenant_api_key', 'api_key'),
        Index('idx_tenant_active', 'is_active'),
    )


class Campaign(Base):
    """
    Campaign represents a bandit experiment (e.g., email subject line test)
    """
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(String(1000))
    campaign_type = Column(String(50), nullable=False)  # 'multi_armed' or 'contextual'
    algorithm = Column(String(50), nullable=False)  # 'epsilon_greedy', 'ucb', 'thompson_sampling', 'linucb'
    is_active = Column(Boolean, default=True, nullable=False)

    # Algorithm parameters
    exploration_rate = Column(Float, default=0.1)  # For epsilon-greedy
    confidence_level = Column(Float, default=2.0)  # For UCB

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    tenant = relationship("Tenant", back_populates="campaigns")
    arms = relationship("Arm", back_populates="campaign", cascade="all, delete-orphan")
    events = relationship("Event", back_populates="campaign", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_campaign_tenant', 'tenant_id'),
        Index('idx_campaign_active', 'is_active', 'name'),
        Index('idx_campaign_tenant_active', 'tenant_id', 'is_active'),
    )


class Arm(Base):
    """
    Arm represents a variant in the bandit (e.g., a specific subject line)
    """
    __tablename__ = "arms"
    
    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    
    # Content
    content = Column(JSON, nullable=False)  # Flexible storage for subject line, body, CTA, etc.
    
    # Statistics (cached for performance)
    total_pulls = Column(Integer, default=0, nullable=False)
    total_rewards = Column(Float, default=0.0, nullable=False)
    mean_reward = Column(Float, default=0.0, nullable=False)
    
    # Thompson Sampling parameters (Beta distribution)
    alpha = Column(Float, default=1.0, nullable=False)  # Success count + 1
    beta = Column(Float, default=1.0, nullable=False)   # Failure count + 1
    
    # Contextual bandit model (for LinUCB)
    model_weights = Column(JSON)  # Stored model parameters
    
    # Metadata
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    campaign = relationship("Campaign", back_populates="arms")
    events = relationship("Event", back_populates="arm", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('idx_arm_campaign_active', 'campaign_id', 'is_active'),
    )


class Event(Base):
    """
    Event represents a single pull/reward observation
    """
    __tablename__ = "events"
    
    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    arm_id = Column(Integer, ForeignKey("arms.id", ondelete="CASCADE"), nullable=False)
    
    # Context for contextual bandits
    context = Column(JSON)  # User features, time, segment, etc.
    
    # Reward
    reward = Column(Float, nullable=False)  # 0/1 for binary, or continuous value
    
    # User/session tracking
    user_id = Column(String(255), index=True)
    session_id = Column(String(255), index=True)
    
    # Metadata
    event_type = Column(String(50), default="impression")  # 'impression', 'click', 'conversion'
    metadata = Column(JSON)  # Additional event data
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    # Relationships
    campaign = relationship("Campaign", back_populates="events")
    arm = relationship("Arm", back_populates="events")
    
    __table_args__ = (
        Index('idx_event_campaign_created', 'campaign_id', 'created_at'),
        Index('idx_event_arm_created', 'arm_id', 'created_at'),
    )


class ContextFeature(Base):
    """
    Context features for contextual bandits (optional pre-computed features)
    """
    __tablename__ = "context_features"
    
    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    
    feature_name = Column(String(255), nullable=False)
    feature_type = Column(String(50), nullable=False)  # 'categorical', 'numerical', 'embedding'
    
    # Feature metadata
    possible_values = Column(JSON)  # For categorical features
    min_value = Column(Float)  # For numerical features
    max_value = Column(Float)
    
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    __table_args__ = (
        Index('idx_context_campaign', 'campaign_id', 'feature_name'),
    )
