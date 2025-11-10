.PHONY: help install dev test lint format clean docker-build docker-up docker-down deploy

help:
	@echo "Marketing Bandit Service - Available Commands"
	@echo "=============================================="
	@echo "install       - Install dependencies"
	@echo "dev           - Run development server"
	@echo "test          - Run tests"
	@echo "test-cov      - Run tests with coverage"
	@echo "lint          - Run linters (mypy)"
	@echo "format        - Format code (black, isort)"
	@echo "clean         - Clean up generated files"
	@echo "docker-build  - Build Docker image"
	@echo "docker-up     - Start Docker Compose services"
	@echo "docker-down   - Stop Docker Compose services"
	@echo "db-init       - Initialize database schema"
	@echo "deploy-build  - Build and push to ECR"

install:
	pip install -r requirements.txt

dev:
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=. --cov-report=html --cov-report=term

lint:
	mypy . --ignore-missing-imports

format:
	black .
	isort .

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache htmlcov .coverage

docker-build:
	docker build -t marketing-bandit-service:latest .

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f bandit-api

db-init:
	@echo "Initializing database..."
	python -c "from core.database import engine; from models import database_models; database_models.Base.metadata.create_all(bind=engine)"
	@echo "Database initialized successfully"

# AWS Deployment
deploy-build:
	@echo "Building and pushing to ECR..."
	@read -p "Enter ECR Repository URI: " ECR_URI; \
	aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $$ECR_URI; \
	docker build -t marketing-bandit-service:latest .; \
	docker tag marketing-bandit-service:latest $$ECR_URI:latest; \
	docker push $$ECR_URI:latest; \
	echo "Image pushed to $$ECR_URI:latest"
