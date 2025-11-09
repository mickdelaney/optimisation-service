"""
Service layer for bandit operations
Handles business logic and algorithm orchestration
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any, Optional, List, Tuple
import numpy as np
import logging

from models import database_models as db_models
from models import schemas
from algorithms.bandits import get_algorithm, ArmState
from core.config import settings

logger = logging.getLogger(__name__)


class BanditService:
    """Service for bandit operations"""

    def __init__(self, db: Session, tenant: Optional[db_models.Tenant] = None):
        self.db = db
        self.tenant = tenant

    def create_campaign(
        self,
        campaign_data: schemas.CampaignCreate,
        tenant_id: Optional[int] = None
    ) -> db_models.Campaign:
        """Create a new bandit campaign"""

        # Determine tenant_id
        if tenant_id is None:
            if self.tenant is None:
                raise ValueError("Tenant context is required to create a campaign")
            tenant_id = self.tenant.id

        # Check if campaign name already exists for this tenant
        existing = self.db.query(db_models.Campaign).filter(
            db_models.Campaign.tenant_id == tenant_id,
            db_models.Campaign.name == campaign_data.name
        ).first()

        if existing:
            raise ValueError(f"Campaign with name '{campaign_data.name}' already exists for this tenant")

        # Create campaign
        campaign = db_models.Campaign(
            tenant_id=tenant_id,
            name=campaign_data.name,
            description=campaign_data.description,
            campaign_type=campaign_data.campaign_type.value,
            algorithm=campaign_data.algorithm.value,
            exploration_rate=campaign_data.exploration_rate,
            confidence_level=campaign_data.confidence_level,
            is_active=True
        )

        self.db.add(campaign)
        self.db.flush()

        logger.info(f"Created campaign: {campaign.name} (ID: {campaign.id}) for tenant {tenant_id}")
        return campaign
    
    def create_arm(
        self,
        campaign_id: int,
        arm_data: schemas.ArmCreate
    ) -> db_models.Arm:
        """Create a new arm for a campaign"""

        # Verify campaign exists and belongs to tenant
        query = self.db.query(db_models.Campaign).filter(
            db_models.Campaign.id == campaign_id
        )

        if self.tenant:
            query = query.filter(db_models.Campaign.tenant_id == self.tenant.id)

        campaign = query.first()

        if not campaign:
            raise ValueError(f"Campaign with ID {campaign_id} not found for this tenant")

        # Create arm
        arm = db_models.Arm(
            campaign_id=campaign_id,
            name=arm_data.name,
            content=arm_data.content,
            total_pulls=0,
            total_rewards=0.0,
            mean_reward=0.0,
            alpha=1.0,  # Beta distribution prior
            beta=1.0,
            is_active=True
        )
        
        self.db.add(arm)
        self.db.flush()
        
        logger.info(f"Created arm: {arm.name} (ID: {arm.id}) for campaign {campaign_id}")
        return arm
    
    def select_arm(
        self,
        selection_request: schemas.SelectionRequest
    ) -> Tuple[db_models.Campaign, db_models.Arm, bool, Optional[float]]:
        """
        Select an arm using the campaign's algorithm

        Returns:
            Tuple of (campaign, selected_arm, is_exploration, confidence)
        """

        # Get campaign (filtered by tenant if available)
        query = self.db.query(db_models.Campaign).filter(
            db_models.Campaign.name == selection_request.campaign_name,
            db_models.Campaign.is_active == True
        )

        if self.tenant:
            query = query.filter(db_models.Campaign.tenant_id == self.tenant.id)

        campaign = query.first()

        if not campaign:
            raise ValueError(f"Active campaign '{selection_request.campaign_name}' not found for this tenant")
        
        # Get active arms
        arms = self.db.query(db_models.Arm).filter(
            db_models.Arm.campaign_id == campaign.id,
            db_models.Arm.is_active == True
        ).all()
        
        if not arms:
            raise ValueError(f"No active arms found for campaign '{selection_request.campaign_name}'")
        
        # Convert to ArmState objects
        arm_states = [
            ArmState(
                id=arm.id,
                name=arm.name,
                content=arm.content,
                total_pulls=arm.total_pulls,
                total_rewards=arm.total_rewards,
                mean_reward=arm.mean_reward,
                alpha=arm.alpha,
                beta=arm.beta,
                model_weights=arm.model_weights
            )
            for arm in arms
        ]
        
        # Process context if provided
        context_array = None
        if selection_request.context and campaign.campaign_type == 'contextual':
            context_array = self._process_context(selection_request.context)
        
        # Get algorithm instance
        algorithm = get_algorithm(
            campaign.algorithm,
            epsilon=campaign.exploration_rate,
            confidence_level=campaign.confidence_level
        )
        
        # Select arm
        arm_idx, is_exploration, confidence = algorithm.select_arm(
            arm_states,
            context=context_array
        )
        
        selected_arm = arms[arm_idx]
        
        logger.info(
            f"Selected arm {selected_arm.name} (ID: {selected_arm.id}) "
            f"for campaign {campaign.name} (exploration: {is_exploration})"
        )
        
        return campaign, selected_arm, is_exploration, confidence
    
    def record_reward(
        self,
        reward_request: schemas.RewardRequest
    ) -> Tuple[db_models.Event, db_models.Arm]:
        """
        Record a reward and update arm statistics

        Returns:
            Tuple of (event, updated_arm)
        """

        # Get campaign (filtered by tenant if available)
        query = self.db.query(db_models.Campaign).filter(
            db_models.Campaign.name == reward_request.campaign_name,
            db_models.Campaign.is_active == True
        )

        if self.tenant:
            query = query.filter(db_models.Campaign.tenant_id == self.tenant.id)

        campaign = query.first()

        if not campaign:
            raise ValueError(f"Active campaign '{reward_request.campaign_name}' not found for this tenant")
        
        # Get arm
        arm = self.db.query(db_models.Arm).filter(
            db_models.Arm.id == reward_request.arm_id,
            db_models.Arm.campaign_id == campaign.id
        ).first()
        
        if not arm:
            raise ValueError(f"Arm with ID {reward_request.arm_id} not found in campaign")
        
        # Create event
        event = db_models.Event(
            campaign_id=campaign.id,
            arm_id=arm.id,
            reward=reward_request.reward,
            event_type=reward_request.event_type.value,
            context=reward_request.context,
            user_id=reward_request.user_id,
            session_id=reward_request.session_id,
            metadata=reward_request.metadata
        )
        
        self.db.add(event)
        self.db.flush()
        
        # Update arm statistics using algorithm
        arm_state = ArmState(
            id=arm.id,
            name=arm.name,
            content=arm.content,
            total_pulls=arm.total_pulls,
            total_rewards=arm.total_rewards,
            mean_reward=arm.mean_reward,
            alpha=arm.alpha,
            beta=arm.beta,
            model_weights=arm.model_weights
        )
        
        # Process context if provided
        context_array = None
        if reward_request.context and campaign.campaign_type == 'contextual':
            context_array = self._process_context(reward_request.context)
        
        # Get algorithm and update
        algorithm = get_algorithm(
            campaign.algorithm,
            epsilon=campaign.exploration_rate,
            confidence_level=campaign.confidence_level
        )
        
        updated_state = algorithm.update(arm_state, reward_request.reward, context_array)
        
        # Update database
        arm.total_pulls = updated_state.total_pulls
        arm.total_rewards = updated_state.total_rewards
        arm.mean_reward = updated_state.mean_reward
        arm.alpha = updated_state.alpha
        arm.beta = updated_state.beta
        
        if updated_state.model_weights is not None:
            # Convert numpy arrays to lists for JSON storage
            serializable_weights = {
                k: v.tolist() if isinstance(v, np.ndarray) else v
                for k, v in updated_state.model_weights.items()
            }
            arm.model_weights = serializable_weights
        
        self.db.flush()
        
        logger.info(
            f"Recorded reward {reward_request.reward} for arm {arm.name} "
            f"(new mean: {arm.mean_reward:.4f})"
        )
        
        return event, arm
    
    def get_campaign_analytics(
        self,
        campaign_name: str
    ) -> schemas.CampaignAnalytics:
        """Get comprehensive analytics for a campaign"""

        # Get campaign (filtered by tenant if available)
        query = self.db.query(db_models.Campaign).filter(
            db_models.Campaign.name == campaign_name
        )

        if self.tenant:
            query = query.filter(db_models.Campaign.tenant_id == self.tenant.id)

        campaign = query.first()

        if not campaign:
            raise ValueError(f"Campaign '{campaign_name}' not found for this tenant")
        
        # Get arms with statistics
        arms = self.db.query(db_models.Arm).filter(
            db_models.Arm.campaign_id == campaign.id
        ).all()
        
        arm_statistics = []
        total_pulls = 0
        total_rewards = 0.0
        
        for arm in arms:
            # Calculate confidence interval (95%)
            if arm.total_pulls > 0:
                std_error = np.sqrt(
                    arm.mean_reward * (1 - arm.mean_reward) / arm.total_pulls
                )
                ci = (
                    max(0, arm.mean_reward - 1.96 * std_error),
                    min(1, arm.mean_reward + 1.96 * std_error)
                )
            else:
                ci = None
            
            arm_stat = schemas.ArmStatistics(
                id=arm.id,
                name=arm.name,
                content=arm.content,
                total_pulls=arm.total_pulls,
                total_rewards=arm.total_rewards,
                mean_reward=arm.mean_reward,
                confidence_interval=ci,
                conversion_rate=arm.mean_reward if arm.total_pulls > 0 else None
            )
            arm_statistics.append(arm_stat)
            
            total_pulls += arm.total_pulls
            total_rewards += arm.total_rewards
        
        # Find best arm
        best_arm = max(arm_statistics, key=lambda x: x.mean_reward) if arm_statistics else None
        
        # Calculate overall metrics
        overall_mean = total_rewards / total_pulls if total_pulls > 0 else 0.0
        
        # Estimate regret (difference from best arm)
        if best_arm and total_pulls > 0:
            regret = (best_arm.mean_reward * total_pulls) - total_rewards
        else:
            regret = None
        
        return schemas.CampaignAnalytics(
            campaign_id=campaign.id,
            campaign_name=campaign.name,
            algorithm=campaign.algorithm,
            total_pulls=total_pulls,
            total_rewards=total_rewards,
            overall_mean_reward=overall_mean,
            arm_statistics=arm_statistics,
            best_arm=best_arm,
            exploration_rate=campaign.exploration_rate,
            regret_estimate=regret
        )
    
    def _process_context(self, context: Dict[str, Any]) -> np.ndarray:
        """
        Process context dictionary into feature vector
        This is a simple implementation - customize based on your features
        """
        # Example: extract and normalize features
        features = []
        
        # This is a placeholder - customize based on your actual context features
        feature_keys = sorted(context.keys())
        for key in feature_keys[:10]:  # Limit to 10 features
            value = context[key]
            if isinstance(value, (int, float)):
                features.append(float(value))
            elif isinstance(value, str):
                # Simple hash-based encoding for categorical
                features.append(hash(value) % 100 / 100.0)
            elif isinstance(value, bool):
                features.append(1.0 if value else 0.0)
        
        # Pad to fixed size if needed
        while len(features) < 10:
            features.append(0.0)
        
        return np.array(features[:10])
