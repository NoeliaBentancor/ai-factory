.PHONY: install test doctor demo clean

install: ## Instala deps de dev (pytest) con uv
	uv sync --extra dev

test: ## Tests (mock: no necesita Ollama)
	uv run --extra dev pytest -q

doctor: ## Chequea Ollama, modelo y herramientas
	uv run factory doctor

demo: ## Loop completo en modo mock (sin GPU)
	rm -rf examples/demo-project
	uv run factory new demo-project --type python --dir examples
	uv run factory build "una app CLI que convierte Celsius a Fahrenheit, con tests" \
		--project examples/demo-project --mock --max-iterations 3
	uv run factory status --project examples/demo-project

clean:
	rm -rf examples/demo-project .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
