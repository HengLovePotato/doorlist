# Doorlist API — common tasks. Run from the api/ folder with your virtualenv active.
.PHONY: install dev lint format typecheck migrate seed test test-unit test-integration openapi check run

install:
	pip install -r requirements-dev.txt

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

typecheck:
	DJANGO_DEBUG=1 mypy .

migrate:
	python manage.py migrate

seed:
	python manage.py seed_demo --reset

check:
	DJANGO_DEBUG=1 python manage.py check --deploy --fail-level ERROR
	DJANGO_DEBUG=1 python manage.py makemigrations --check --dry-run

test:
	pytest --cov --cov-report=term-missing:skip-covered

test-unit:
	pytest tests/unit

test-integration:
	pytest -m integration

openapi:
	DJANGO_DEBUG=1 python manage.py spectacular --file ../docs/openapi.yaml --validate

run:
	DJANGO_DEBUG=1 python manage.py runserver 0.0.0.0:8000
