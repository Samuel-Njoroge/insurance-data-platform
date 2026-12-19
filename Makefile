# Shortcuts for tools/platform.sh. Run `make up`, then `make status`.
.PHONY: help up up-storage down status logs
.DEFAULT_GOAL := help

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{ printf "  make %-11s %s\n", $$1, $$2 }'

up: ## Start Dagster, Superset and Grafana, and RustFS if the source files are in it
	@tools/platform.sh up

up-storage: ## Start everything and load the source files from RustFS
	@tools/platform.sh up --storage

down: ## Stop everything; data is kept
	@tools/platform.sh down

status: ## Show what is running, where, and its memory
	@tools/platform.sh status

logs: ## Follow the logs of every service
	@tools/platform.sh logs
