# Complete File Guide

## 📁 Project Structure & File Descriptions

### 🚀 Getting Started Files

| File | Purpose | When to Use |
|------|---------|-------------|
| **START_HERE.md** | Project overview and quick reference | Read this first! |
| **QUICKSTART.md** | 5-minute setup guide | To get running locally |
| **README.md** | Complete technical documentation | For in-depth understanding |
| **ARCHITECTURE.md** | Design decisions and rationale | To understand why things are built this way |

### 📋 Configuration Files

| File | Purpose | Action Needed |
|------|---------|---------------|
| **.env.example** | Environment variables template | Copy to `.env` and customize |
| **requirements.txt** | Python dependencies | `pip install -r requirements.txt` |
| **Dockerfile** | Container definition | Used for Docker builds |
| **docker-compose.yml** | Local development setup | `docker-compose up -d` |
| **apprunner.yaml** | AWS App Runner config | Used during AWS deployment |
| **.gitignore** | Git ignore patterns | Prevents committing secrets |
| **Makefile** | Common task automation | Run `make help` |

### 🗄️ Database Files

| File | Purpose | When to Use |
|------|---------|-------------|
| **schema.sql** | PostgreSQL schema definition | Database initialization |

### 🐍 Python Application Files

#### Main Application
```
main.py                  # FastAPI app entry point - START HERE
```

#### API Layer (`api/`)
```
api/routes.py           # Main API endpoints (campaigns, selection, rewards)
api/health.py           # Health check endpoints (/health, /health/ready)
api/__init__.py         # Package marker
```

#### Core Infrastructure (`core/`)
```
core/config.py          # Configuration management (environment variables)
core/database.py        # Database connection and session management
core/monitoring.py      # Metrics collection and logging
core/__init__.py        # Package marker
```

#### Data Models (`models/`)
```
models/database_models.py   # SQLAlchemy ORM models (tables)
models/schemas.py           # Pydantic models (API validation)
models/__init__.py          # Package marker
```

#### Business Logic (`services/`)
```
services/bandit_service.py  # Core bandit operations (select, reward, analytics)
services/__init__.py        # Package marker
```

#### Algorithms (`algorithms/`)
```
algorithms/bandits.py       # Bandit algorithm implementations
                           # - EpsilonGreedy
                           # - UCB
                           # - ThompsonSampling
                           # - LinUCB
algorithms/__init__.py      # Package marker
```

#### Tests (`tests/`)
```
tests/test_api.py          # API endpoint tests
tests/__init__.py          # Package marker
```

### 📚 Documentation (`docs/`)

| File | Purpose | Who Should Read |
|------|---------|-----------------|
| **AWS_DEPLOYMENT.md** | Complete AWS deployment guide | DevOps, deployment team |

### 📊 Reference Files

| File | Purpose |
|------|---------|
| **PROJECT_STRUCTURE.txt** | Visual directory tree |
| **FILE_GUIDE.md** | This file - comprehensive file reference |

---

## 🎯 Quick Navigation by Task

### "I want to run the service locally"
1. Read **QUICKSTART.md**
2. Use **docker-compose.yml**
3. Configure **.env** from **.env.example**

### "I want to understand the architecture"
1. Read **START_HERE.md**
2. Review **ARCHITECTURE.md**
3. Check **README.md** for details

### "I want to deploy to AWS"
1. Read **docs/AWS_DEPLOYMENT.md**
2. Use **Dockerfile** and **apprunner.yaml**
3. Run **schema.sql** for database setup

### "I want to understand the code"
1. Start with **main.py**
2. Review **api/routes.py** for endpoints
3. Check **algorithms/bandits.py** for algorithm logic
4. See **services/bandit_service.py** for business logic

### "I want to customize the algorithms"
1. Edit **algorithms/bandits.py**
2. Update **models/schemas.py** if adding parameters
3. Modify **core/config.py** for new settings

### "I want to add features"
1. Add routes in **api/routes.py**
2. Add business logic in **services/bandit_service.py**
3. Add models in **models/** if needed
4. Write tests in **tests/**

### "I want to deploy/maintain"
1. Use **Makefile** for common tasks
2. Follow **docs/AWS_DEPLOYMENT.md**
3. Monitor using **core/monitoring.py** metrics

---

## 📖 Code Reading Order for Understanding

If you're new to the codebase, read files in this order:

1. **START_HERE.md** - Overview
2. **main.py** - Application setup
3. **models/schemas.py** - API contracts
4. **api/routes.py** - API endpoints
5. **algorithms/bandits.py** - Core algorithms
6. **services/bandit_service.py** - Business logic
7. **models/database_models.py** - Database schema
8. **tests/test_api.py** - Usage examples

---

## 🔧 File Modification Guide

### Frequently Modified Files

| File | When to Modify | Common Changes |
|------|----------------|----------------|
| **core/config.py** | Add new configuration | New environment variables |
| **api/routes.py** | Add new endpoints | New API features |
| **algorithms/bandits.py** | Change algorithm behavior | Tweak parameters, add algorithms |
| **services/bandit_service.py** | Change business logic | New campaign types, validation rules |
| **.env** | Configure deployment | Database URLs, secrets |

### Rarely Modified Files

| File | When to Modify |
|------|----------------|
| **main.py** | Major application changes |
| **models/database_models.py** | Database schema changes |
| **core/database.py** | Database connection changes |
| **Dockerfile** | Container configuration changes |

---

## 🎨 File Type Summary

```
Documentation (*.md)        → Read for understanding
Python Code (*.py)          → Application logic
Configuration (*.yaml, .env) → Deployment settings
SQL (*.sql)                 → Database setup
Docker (Dockerfile, docker-compose.yml) → Container setup
Build (Makefile, requirements.txt) → Development tools
```

---

## 💡 Pro Tips

### For Developers
- Use `make help` to see all available commands
- Check `tests/test_api.py` for API usage examples
- Use `/docs` endpoint for interactive API documentation

### For DevOps
- All config in `.env` for easy deployment
- `Makefile` has deployment helpers
- CloudWatch logs automatically configured

### For Data Scientists
- `algorithms/bandits.py` is where magic happens
- Easy to add new algorithms
- Context processing in `services/bandit_service.py`

---

## 📝 Essential Files Checklist

Before deployment, ensure you have:

- ✅ Customized **.env** from **.env.example**
- ✅ Reviewed **core/config.py** settings
- ✅ Set up database using **schema.sql**
- ✅ Built container with **Dockerfile**
- ✅ Read **docs/AWS_DEPLOYMENT.md**

---

## 🆘 Troubleshooting File Reference

| Problem | Check This File |
|---------|-----------------|
| Import errors | Check `__init__.py` files exist |
| Configuration issues | Review **core/config.py** and **.env** |
| Database connection | Check **core/database.py** |
| API not working | Review **api/routes.py** |
| Algorithm issues | Debug **algorithms/bandits.py** |
| Test failures | Check **tests/test_api.py** |

---

## 🎓 Learning Path

### Beginner
1. START_HERE.md
2. QUICKSTART.md
3. Run `docker-compose up`
4. Explore `/docs` API interface

### Intermediate
1. README.md
2. ARCHITECTURE.md
3. Review main.py and api/routes.py
4. Run tests with `make test`

### Advanced
1. Deep dive into algorithms/bandits.py
2. Customize services/bandit_service.py
3. Add features and tests
4. Deploy to AWS following AWS_DEPLOYMENT.md

---

This guide should help you navigate the codebase efficiently! 🚀
