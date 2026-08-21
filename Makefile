.PHONY: install run dry-run build web

install:
	pip install -e ".[dev]"

run:
	python -m src.main

dry-run:
	python -m src.main --dry-run

web:
	python -m src.web_app

build:
	podman build -t te-release-radar .
