# Krikbuzz Live

A full-stack live cricket match centre with real-time scores, ball-by-ball updates, fan predictions, live chat and AI features.

## Technology Stack

**Backend:** Python 3.13, FastAPI, SQLAlchemy, PostgreSQL, Alembic, Redis Pub/Sub, WebSockets, JWT, Groq AI.

**Frontend:** Next.js, React, TypeScript, Tailwind CSS.

## Features

- Fan registration, login and role-based authorization.
- Persistent live scores and ball-by-ball feed.
- WebSocket updates and missed-ball replay.
- Over-based predictions, scoring and leaderboard.
- Live chat with moderation and rate limiting.
- AI commentary and Ask Match.
- Admin-triggered simulated deliveries.
- Responsive user interface.

## Local Setup

### Backend

1. Install Python 3.13, PostgreSQL and Redis.
2. Open the backend directory.
3. Create and activate a virtual environment.
4. Install dependencies using `pip install -r requirements.txt`.
5. Copy `.env.example` to `.env` and configure the database, secret key, Redis and Groq API key.
6. Run database migrations: `alembic upgrade head`.
7. Initialize demo data: `python -m app.db.seed`.
8. Start the API: `uvicorn app.main:app --reload --port 8001`.

Backend: http://127.0.0.1:8001

API documentation: http://127.0.0.1:8001/docs

Health check: http://127.0.0.1:8001/api/health

### Frontend

1. Open the frontend directory.
2. Install dependencies using `npm install`.
3. Create `.env.local` with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8001`.
4. Start using `npm run dev -- --port 3001`.

Frontend: http://localhost:3001

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/signup` | Fan registration |
| POST | `/api/auth/login` | Login |
| GET | `/api/matches` | List matches |
| GET | `/api/matches/{match_id}` | Match details |
| GET | `/api/matches/{match_id}/balls` | Ball history and replay |
| POST | `/api/matches/{match_id}/predictions` | Submit prediction |
| GET | `/api/matches/{match_id}/leaderboard` | Leaderboard |
| POST/GET | `/api/matches/{match_id}/chat` | Live chat |
| GET | `/api/matches/{match_id}/commentary` | Commentary |
| POST | `/api/matches/{match_id}/ask` | Ask Match |
| POST | `/api/admin/matches/{match_id}/simulate` | Admin simulation |
| WebSocket | `/ws?matchId=demo&since=0` | Live events |
| GET | `/api/health` | Health check |

Authenticated endpoints require a bearer JWT token.

## Demo Match

- Match ID: `demo`
- Teams: India vs Australia
- Venue: Krikbuzz Demo Stadium

The demo seed script creates the teams, players, match and first innings when they do not already exist.

Run only one simulator-enabled backend instance for the demo match until distributed simulator coordination is implemented.

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Test Log](TEST_LOG.md)

## Security

Never commit `.env` files, passwords, secret keys or API keys. Administrator routes require administrator authorization.

## Deployment

The public demonstration must remain accessible through 31 January 2027. Deployment URLs will be added after verification.

## License

Developed as a competition project.
