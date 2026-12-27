.PHONY: demo test dashboard docker clean
demo:        ## offline end-to-end demo (no token)
	python3 demo.py
test:        ## run the test suite
	python3 -m pytest -q
dashboard:   ## web admin dashboard with demo data on :8090
	SEED_DEMO=1 DATABASE_PATH=/tmp/shopbot-demo.db python3 -m app.main dashboard
docker:      ## containerized bot (needs BOT_TOKEN in .env)
	docker compose up -d --build
clean:
	rm -rf .pytest_cache __pycache__ app/__pycache__ tests/__pycache__
