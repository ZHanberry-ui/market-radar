# market radar (track a)

## run
cp .env.example .env
docker compose up --build

## migrate (optional; worker also auto-creates tables for mvp)
docker compose exec api alembic upgrade head

## endpoints
- http://localhost:8000/health
- http://localhost:8000/markets/new?minutes=120
- http://localhost:8000/markets/movers?minutes=120&limit=50
- http://localhost:8000/markets/kalshi/<ticker>
- http://localhost:8000/markets/polymarket/<id>
