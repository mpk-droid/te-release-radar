.PHONY: install run dry-run build

install:
	pip install -e ".[dev]"

run:
	python -m src.main

dry-run:
	python -m src.main --dry-run

build:
	podman build -t te-release-radar .
