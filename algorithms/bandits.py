"""
Bandit algorithm implementations
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ArmState:
    """State information for a single arm"""
    id: int
    name: str
    content: Dict[str, Any]
    total_pulls: int
    total_rewards: float
    mean_reward: float
    alpha: float  # For Thompson Sampling
    beta: float   # For Thompson Sampling
    model_weights: Optional[np.ndarray] = None  # For LinUCB


class BanditAlgorithm(ABC):
    """Abstract base class for bandit algorithms"""
    
    @abstractmethod
    def select_arm(
        self,
        arms: List[ArmState],
        context: Optional[np.ndarray] = None
    ) -> Tuple[int, bool, Optional[float]]:
        """
        Select an arm to pull
        
        Returns:
            Tuple of (arm_index, is_exploration, confidence_score)
        """
        pass
    
    @abstractmethod
    def update(
        self,
        arm: ArmState,
        reward: float,
        context: Optional[np.ndarray] = None
    ) -> ArmState:
        """
        Update arm statistics after observing reward
        
        Returns:
            Updated ArmState
        """
        pass


class EpsilonGreedy(BanditAlgorithm):
    """
    Epsilon-Greedy algorithm
    Explores with probability epsilon, exploits otherwise
    """
    
    def __init__(self, epsilon: float = 0.1):
        self.epsilon = epsilon
    
    def select_arm(
        self,
        arms: List[ArmState],
        context: Optional[np.ndarray] = None
    ) -> Tuple[int, bool, Optional[float]]:
        """Select arm using epsilon-greedy strategy"""
        
        # Ensure minimum pulls for each arm
        for idx, arm in enumerate(arms):
            if arm.total_pulls < 10:  # Minimum exploration
                return idx, True, None
        
        # Epsilon-greedy selection
        if np.random.random() < self.epsilon:
            # Explore: random selection
            idx = np.random.randint(len(arms))
            return idx, True, None
        else:
            # Exploit: select best arm
            best_idx = max(range(len(arms)), key=lambda i: arms[i].mean_reward)
            confidence = arms[best_idx].mean_reward
            return best_idx, False, confidence
    
    def update(
        self,
        arm: ArmState,
        reward: float,
        context: Optional[np.ndarray] = None
    ) -> ArmState:
        """Update arm statistics with new reward"""
        
        new_total_pulls = arm.total_pulls + 1
        new_total_rewards = arm.total_rewards + reward
        new_mean_reward = new_total_rewards / new_total_pulls
        
        return ArmState(
            id=arm.id,
            name=arm.name,
            content=arm.content,
            total_pulls=new_total_pulls,
            total_rewards=new_total_rewards,
            mean_reward=new_mean_reward,
            alpha=arm.alpha,
            beta=arm.beta,
            model_weights=arm.model_weights
        )


class UCB(BanditAlgorithm):
    """
    Upper Confidence Bound (UCB1) algorithm
    Balances exploration and exploitation using confidence bounds
    """
    
    def __init__(self, confidence_level: float = 2.0):
        self.confidence_level = confidence_level
    
    def select_arm(
        self,
        arms: List[ArmState],
        context: Optional[np.ndarray] = None
    ) -> Tuple[int, bool, Optional[float]]:
        """Select arm using UCB strategy"""
        
        # Ensure each arm is pulled at least once
        for idx, arm in enumerate(arms):
            if arm.total_pulls == 0:
                return idx, True, None
        
        # Calculate total pulls across all arms
        total_pulls = sum(arm.total_pulls for arm in arms)
        
        # Calculate UCB scores
        ucb_scores = []
        for arm in arms:
            exploration_bonus = np.sqrt(
                (self.confidence_level * np.log(total_pulls)) / arm.total_pulls
            )
            ucb_score = arm.mean_reward + exploration_bonus
            ucb_scores.append(ucb_score)
        
        # Select arm with highest UCB score
        best_idx = int(np.argmax(ucb_scores))
        confidence = ucb_scores[best_idx]
        
        # Consider it exploration if exploration bonus is significant
        exploration_bonus = confidence - arms[best_idx].mean_reward
        is_exploration = exploration_bonus > 0.1
        
        return best_idx, is_exploration, confidence
    
    def update(
        self,
        arm: ArmState,
        reward: float,
        context: Optional[np.ndarray] = None
    ) -> ArmState:
        """Update arm statistics with new reward"""
        
        new_total_pulls = arm.total_pulls + 1
        new_total_rewards = arm.total_rewards + reward
        new_mean_reward = new_total_rewards / new_total_pulls
        
        return ArmState(
            id=arm.id,
            name=arm.name,
            content=arm.content,
            total_pulls=new_total_pulls,
            total_rewards=new_total_rewards,
            mean_reward=new_mean_reward,
            alpha=arm.alpha,
            beta=arm.beta,
            model_weights=arm.model_weights
        )


class ThompsonSampling(BanditAlgorithm):
    """
    Thompson Sampling algorithm using Beta distribution
    Probabilistic approach that naturally balances exploration/exploitation
    """
    
    def select_arm(
        self,
        arms: List[ArmState],
        context: Optional[np.ndarray] = None
    ) -> Tuple[int, bool, Optional[float]]:
        """Select arm using Thompson Sampling"""
        
        # Sample from Beta distribution for each arm
        samples = []
        for arm in arms:
            sample = np.random.beta(arm.alpha, arm.beta)
            samples.append(sample)
        
        # Select arm with highest sample
        best_idx = int(np.argmax(samples))
        confidence = samples[best_idx]
        
        # Consider it exploration if not the arm with highest mean
        best_mean_idx = max(range(len(arms)), key=lambda i: arms[i].mean_reward)
        is_exploration = (best_idx != best_mean_idx)
        
        return best_idx, is_exploration, confidence
    
    def update(
        self,
        arm: ArmState,
        reward: float,
        context: Optional[np.ndarray] = None
    ) -> ArmState:
        """Update Beta distribution parameters"""
        
        # Update Beta parameters (assuming binary rewards 0/1)
        new_alpha = arm.alpha + reward
        new_beta = arm.beta + (1 - reward)
        
        # Update standard statistics
        new_total_pulls = arm.total_pulls + 1
        new_total_rewards = arm.total_rewards + reward
        new_mean_reward = new_total_rewards / new_total_pulls
        
        return ArmState(
            id=arm.id,
            name=arm.name,
            content=arm.content,
            total_pulls=new_total_pulls,
            total_rewards=new_total_rewards,
            mean_reward=new_mean_reward,
            alpha=new_alpha,
            beta=new_beta,
            model_weights=arm.model_weights
        )


class LinUCB(BanditAlgorithm):
    """
    Linear Upper Confidence Bound for contextual bandits
    Uses linear regression with confidence bounds
    """
    
    def __init__(self, alpha: float = 1.0, context_dim: int = 10):
        self.alpha = alpha  # Exploration parameter
        self.context_dim = context_dim
    
    def select_arm(
        self,
        arms: List[ArmState],
        context: Optional[np.ndarray] = None
    ) -> Tuple[int, bool, Optional[float]]:
        """Select arm using LinUCB strategy"""
        
        if context is None:
            raise ValueError("LinUCB requires context features")
        
        # Ensure context has correct dimensions
        if len(context) != self.context_dim:
            context = self._pad_or_truncate_context(context)
        
        ucb_scores = []
        for arm in arms:
            # Initialize model if needed
            if arm.model_weights is None:
                # Return this arm for initial exploration
                return arms.index(arm), True, None
            
            # Calculate UCB score
            A_inv = np.linalg.inv(arm.model_weights['A'])
            theta = arm.model_weights['theta']
            
            predicted_reward = np.dot(theta, context)
            uncertainty = np.sqrt(np.dot(context.T, np.dot(A_inv, context)))
            ucb_score = predicted_reward + self.alpha * uncertainty
            
            ucb_scores.append(ucb_score)
        
        # Select arm with highest UCB score
        best_idx = int(np.argmax(ucb_scores))
        confidence = ucb_scores[best_idx]
        
        # Check if exploration is significant
        if len(ucb_scores) > 0:
            predicted_rewards = [
                np.dot(arm.model_weights['theta'], context) 
                for arm in arms if arm.model_weights is not None
            ]
            is_exploration = abs(confidence - max(predicted_rewards)) > 0.1
        else:
            is_exploration = True
        
        return best_idx, is_exploration, confidence
    
    def update(
        self,
        arm: ArmState,
        reward: float,
        context: Optional[np.ndarray] = None
    ) -> ArmState:
        """Update LinUCB model with new observation"""
        
        if context is None:
            raise ValueError("LinUCB requires context for updates")
        
        if len(context) != self.context_dim:
            context = self._pad_or_truncate_context(context)
        
        # Initialize model if needed
        if arm.model_weights is None:
            A = np.identity(self.context_dim)
            b = np.zeros(self.context_dim)
        else:
            A = arm.model_weights['A']
            b = arm.model_weights['b']
        
        # Update A and b
        A = A + np.outer(context, context)
        b = b + reward * context
        
        # Calculate theta (parameter estimates)
        theta = np.linalg.solve(A, b)
        
        # Update standard statistics
        new_total_pulls = arm.total_pulls + 1
        new_total_rewards = arm.total_rewards + reward
        new_mean_reward = new_total_rewards / new_total_pulls
        
        return ArmState(
            id=arm.id,
            name=arm.name,
            content=arm.content,
            total_pulls=new_total_pulls,
            total_rewards=new_total_rewards,
            mean_reward=new_mean_reward,
            alpha=arm.alpha,
            beta=arm.beta,
            model_weights={'A': A, 'b': b, 'theta': theta}
        )
    
    def _pad_or_truncate_context(self, context: np.ndarray) -> np.ndarray:
        """Ensure context has correct dimensions"""
        if len(context) > self.context_dim:
            return context[:self.context_dim]
        elif len(context) < self.context_dim:
            return np.pad(context, (0, self.context_dim - len(context)))
        return context


def get_algorithm(algorithm_type: str, **kwargs) -> BanditAlgorithm:
    """Factory function to create bandit algorithm instances"""
    
    algorithms = {
        'epsilon_greedy': EpsilonGreedy,
        'ucb': UCB,
        'thompson_sampling': ThompsonSampling,
        'linucb': LinUCB
    }
    
    algorithm_class = algorithms.get(algorithm_type.lower())
    if algorithm_class is None:
        raise ValueError(f"Unknown algorithm type: {algorithm_type}")
    
    return algorithm_class(**kwargs)
