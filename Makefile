PYTHON = python3
PIP = pip3

PROJECT_NAME = laplacelab-fortune-backend
VERSION = 1.0.0

install:
	$(PIP) install -r requirements.txt

build:
	uv pip compile pyproject.toml -o requirements.txt

run:
	${PYTHON} main.py

dev:
	uv run main.py

.PHONY: install test run clean
