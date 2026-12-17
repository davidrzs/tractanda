.PHONY: setup fetch catalog build test lint server frontend

setup:
	uv sync
	uv run tractanda init-db

fetch:
	uv run tractanda fetch

catalog:
	uv run tractanda catalog

build:
	uv run tractanda build

test:
	uv run pytest -q

lint:
	uv run pre-commit run --all-files

server:
	cd server && cargo build --release

frontend:
	cd frontend && npm ci && npm run build
