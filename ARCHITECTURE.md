# Architecture & Design Decisions Summary

## Executive Summary

This document explains the key architectural decisions made for the Marketing Bandit Optimization Service, providing rationale for technology choices and design patterns.

---

## 1. Software Solution: Python

### Decision: Python 3.11+ with FastAPI

**Why Python over C# .NET:**

✅ **Existing Investment**
- Your bandit algorithms are already written in Python
- No rewrite needed - immediate deployment possible
- Team expertise and existing codebase

✅ **ML Ecosystem Superiority**
- NumPy, SciPy for efficient numerical computing
- Mature ML libraries (scikit-learn, statsmodels)
- Easy integration with future ML enhancements

✅ **Development Velocity**
- Faster iteration for algorithm tweaking
- Dynamic typing speeds development (with type hints for safety)
- Smaller team can maintain codebase

✅ **Performance Adequate**
- Bandit algorithms are lightweight (matrix operations, not heavy ML)
- FastAPI is async and extremely fast for I/O-bound workloads
- Expected latency: <50ms p99 for selections

❌ **When C# .NET Would Make Sense:**
- If you had zero Python code and full .NET organization
- If you needed <5ms latency (not required for email marketing)
- If you were building complex distributed systems

### FastAPI Framework Choice

**Why FastAPI:**
- Modern async Python (better concurrency than Flask/Django)
- Automatic API documentation (OpenAPI/Swagger)
- Built-in validation with Pydantic
- Type hints throughout for IDE support and type safety
- Production-ready with Starlette and Uvicorn

---

## 2. DevOps Solution: AWS App Runner

### Decision: AWS App Runner

**Why App Runner over Kubernetes:**

✅ **Operational Simplicity**
- Zero infrastructure management
- No Kubernetes expertise required
- Auto-scaling built-in
- Integrated with AWS ecosystem

✅ **Perfect for Microservices**
- You have 2-3 services (multi-armed, contextual bandits)
- Not 50+ microservices requiring orchestration
- Simple HTTP APIs, no complex service mesh needs

✅ **Cost Effective**
- Pay only for running containers
- No cluster overhead costs
- Automatic scaling reduces waste

✅ **Fast Deployment**
- Git push → automatic deploy
- No complex CI/CD pipelines needed initially
- Integrated with ECR for containers

**Why App Runner over Modal.com:**

✅ **API-First Design**
- App Runner is optimized for always-on APIs
- Modal is better for batch/ephemeral compute
- Cold starts would hurt user experience

✅ **AWS Integration**
- Already using AWS RDS for Postgres
- Seamless VPC connectivity
- Same billing, security, monitoring

✅ **Production Maturity**
- AWS support and SLAs
- Enterprise-ready compliance
- Proven at scale

❌ **When Kubernetes Makes Sense:**
- 20+ microservices
- Complex service-to-service communication
- Multi-cloud requirements
- Need for service mesh (Istio, Linkerd)

❌ **When Modal Makes Sense:**
- Batch ML training jobs
- Scheduled model retraining
- One-off data processing tasks
- Development/experimentation phase

---

## 3. Persistence: PostgreSQL on AWS

### Decision: Use Existing AWS PostgreSQL

**Why PostgreSQL:**

✅ **Already In Use**
- No new technology to learn
- Existing operational knowledge
- Backup/recovery procedures established
- Security policies in place

✅ **Perfect Fit for Bandit Data**
- JSONB for flexible content storage
- ACID transactions for consistent statistics
- Excellent performance for <1M events/day
- Mature indexing for fast queries

✅ **Rich Feature Set**
- Window functions for analytics
- CTEs for complex queries
- Full-text search if needed
- GiST indexes for JSONB

**Why Not Neon Postgres:**

- You already have RDS running (no additional cost)
- RDS has proven reliability at your scale
- Neon's benefits (branching, autoscaling) not critical for this use case
- Cold starts could affect latency

**Why Not Alternative Stores:**

❌ **DynamoDB**
- Overkill for this scale (thousands, not millions of req/s)
- More expensive for consistent reads
- Harder to run analytics queries
- ACID transactions more complex

❌ **MongoDB**
- No advantage over PostgreSQL JSONB
- Less mature analytics capabilities
- Another technology to maintain

❌ **Redis Primary Store**
- Not durable enough for critical business data
- Would still need PostgreSQL for persistence
- Adds complexity without major benefit

**Redis as Cache:**
✅ **Use Redis for Caching:**
- Cache hot arm statistics (most selected arms)
- Reduce database load during peak campaigns
- 5-minute TTL for freshness
- Optional - enable when traffic increases

---

## 4. Data Model Design

### Key Design Decisions

**1. Denormalized Arm Statistics**

```sql
-- Instead of computing on every read:
SELECT arm_id, AVG(reward) FROM events GROUP BY arm_id

-- We cache in arms table:
total_pulls, total_rewards, mean_reward
```

**Rationale:**
- Selection happens 100-1000x more than updates
- Sub-millisecond reads vs. aggregation queries
- Atomic updates in single transaction
- Easy monitoring of arm performance

**2. JSONB for Content**

```sql
content JSONB NOT NULL  -- Instead of rigid columns
```

**Rationale:**
- Different campaigns have different content types
- Email: subject, preview, body
- Push notifications: title, message, icon
- Schema evolution without migrations
- PostgreSQL JSONB is fast and queryable

**3. Separate Events Table**

```sql
-- Not just updating arms, but recording every event
CREATE TABLE events (...)
```

**Rationale:**
- Complete audit trail
- Time-series analysis
- User behavior patterns
- Debugging specific selections
- Regulatory compliance (if needed)

**4. Beta Distribution Parameters in Database**

```sql
alpha FLOAT, beta FLOAT  -- Thompson Sampling
```

**Rationale:**
- Stateless API - algorithm state in database
- Survives container restarts
- Consistent across multiple instances
- Can rollback to previous state

---

## 5. API Design Patterns

### RESTful with Pragmatic Extensions

**1. Resource-Based URLs**
```
POST   /api/v1/campaigns          # Create campaign
POST   /api/v1/campaigns/{id}/arms  # Add arm
POST   /api/v1/select             # Select arm (action)
POST   /api/v1/reward             # Record reward (action)
GET    /api/v1/campaigns/{name}/analytics
```

**Rationale:**
- Clear resource hierarchy
- Predictable URL structure
- POST for state-changing operations
- Query parameters for filtering

**2. Request/Response Validation**

Using Pydantic for automatic validation:

```python
class SelectionRequest(BaseModel):
    campaign_name: str
    context: Optional[Dict[str, Any]] = None
    user_id: Optional[str] = None
```

**Rationale:**
- Type safety at API boundaries
- Automatic error messages
- Self-documenting with examples
- Runtime validation

**3. Idempotency Considerations**

- Selection: Stateless, can retry safely
- Reward: Not idempotent by design (each event counts)
- Future: Add idempotency keys for critical operations

---

## 6. Algorithm Implementation

### Pluggable Algorithm Design

```python
class BanditAlgorithm(ABC):
    def select_arm(...) -> Tuple[int, bool, float]
    def update(...) -> ArmState
```

**Rationale:**
- Easy to add new algorithms
- Swap algorithms without code changes
- A/B test algorithms themselves
- Algorithm-specific parameters in database

### Algorithms Included

1. **Epsilon-Greedy** - Simple, interpretable baseline
2. **UCB** - Optimistic exploration, deterministic
3. **Thompson Sampling** - Bayesian, best for most cases
4. **LinUCB** - Contextual, for personalization

**Why These Four:**
- Cover 95% of practical use cases
- Well-studied, proven effective
- Different trade-offs (exploration vs. exploitation)
- Easy to explain to stakeholders

---

## 7. Monitoring Strategy

### Three-Level Monitoring

**Level 1: Infrastructure (AWS CloudWatch)**
- Container health
- Memory/CPU usage
- Request rate and latency
- Error rates

**Level 2: Application (Custom Metrics)**
```python
metrics.increment_counter("selections.thompson_sampling")
metrics.record_histogram("request_duration", duration)
```

**Level 3: Business (Analytics Endpoint)**
- Campaign performance
- Arm win rates
- Convergence speed
- Estimated regret

**Rationale:**
- Different stakeholders need different views
- Infrastructure issues vs. algorithm issues
- Real-time alerts vs. batch reports

---

## 8. Security & Compliance

### Security Layers

1. **Network:** VPC with private subnets for RDS
2. **Secrets:** AWS Secrets Manager for credentials
3. **HTTPS:** Automatic with App Runner
4. **Validation:** Pydantic prevents injection
5. **Authentication:** Ready to add (JWT, API keys)

### Future Enhancements

- Rate limiting per user/IP
- API key authentication
- Webhook signatures
- Row-level security for multi-tenant

---

## 9. Scalability Characteristics

### Current Design Handles

- **Campaigns:** Thousands
- **Arms per Campaign:** Hundreds
- **Selections/sec:** 1,000-5,000 per instance
- **Events/day:** Millions
- **Horizontal Scaling:** Auto with App Runner

### Scale Bottlenecks (Future)

1. **Database:** Single RDS instance
   - Solution: Read replicas for analytics
   
2. **Events Table:** Growth over time
   - Solution: Partition by date, archive old data
   
3. **Hot Arms:** Contention on popular campaigns
   - Solution: Redis caching layer

---

## 10. Testing Strategy

### Test Pyramid

1. **Unit Tests:** Algorithm correctness
2. **Integration Tests:** API with test database
3. **Load Tests:** Performance characteristics
4. **E2E Tests:** Full workflow

### CI/CD Pipeline (Recommended)

```
GitHub Push → Tests → Build → Push ECR → App Runner Deploy
```

**Tools:**
- GitHub Actions for CI
- pytest for testing
- Docker for consistency
- Automated rollback on failure

---

## 11. Cost Analysis

### Monthly Costs (Estimated)

**AWS App Runner:**
- 1 instance, 1 vCPU, 2 GB: ~$35/month base
- Auto-scale to 5 instances during campaigns: ~$175/month peak
- Average: ~$80-100/month

**RDS PostgreSQL:**
- db.t3.small: ~$50/month
- 100 GB storage: ~$10/month
- Backups: ~$5/month
- Total: ~$65/month

**Redis (Optional):**
- ElastiCache t3.micro: ~$15/month

**Total: ~$160-180/month** for production-ready service

**Scaling Costs:**
- 10x traffic: ~$500/month
- 100x traffic: ~$2,000/month + larger RDS

---

## 12. Alternative Architectures Considered

### Why Not Serverless (Lambda)?

❌ **Cold Starts:** 1-2 second cold starts unacceptable
❌ **Complexity:** VPC Lambda configuration tricky
❌ **Cost:** More expensive for steady-state traffic
✅ **Could Use For:** Batch jobs, scheduled tasks

### Why Not ECS/Fargate?

❌ **Complexity:** More moving parts than App Runner
❌ **Operations:** Need to manage task definitions
✅ **Could Use When:** Need more control, sidecars

### Why Not Kubernetes?

❌ **Over-Engineering:** Too complex for 2-3 services
❌ **Cost:** Cluster overhead significant
❌ **Expertise:** Steep learning curve
✅ **Could Use When:** 20+ microservices, complex routing

---

## Conclusion

The architecture prioritizes:

1. **Pragmatism:** Use what you have (Python, Postgres, AWS)
2. **Simplicity:** Minimize operational complexity
3. **Performance:** Fast enough for real-time marketing
4. **Flexibility:** Easy to extend algorithms and features
5. **Cost-Effective:** ~$200/month for production deployment

This architecture will serve you well from MVP through significant scale (millions of events/day). When you reach bottlenecks, the design makes it clear where to optimize (add caching, read replicas, or scale horizontally).

**Next Steps:**
1. Deploy to staging environment
2. Run load tests with realistic traffic
3. Integrate with your email/marketing platform
4. Monitor for 2-4 weeks
5. Optimize based on real-world usage patterns
