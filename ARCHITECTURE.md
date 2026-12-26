# Krikbuzz Live – System Architecture

## 1. Project Overview

Krikbuzz Live is a full-stack live cricket match centre that provides real-time match updates, ball-by-ball scores, fan predictions, live chat, AI-generated commentary, and an AI-powered Ask Match feature.

The application follows a frontend-backend architecture. The backend manages match data, business logic, authentication, real-time communication, and AI integrations.

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Real-time communication | WebSockets |
| Message distribution | Redis Pub/Sub |
| Authentication | JWT |
| AI integration | Groq API |
| Development environment | Python 3.13, Node.js |

## 3. High-Level Architecture

```text
             FAN / ADMIN USERS
                    |
                    v
           NEXT.JS FRONTEND
                    |
             REST API / WebSocket
                    |
                    v
             FASTAPI BACKEND
                    |
        +-----------+------------+
        |           |            |
        v           v            v
    PostgreSQL    Redis       Groq API
    Database     Pub/Sub        AI
        |           |
        |           v
        |      WebSocket Events
        |           |
        +-----------+
                    |
             MATCH SERVICES
        +-----------+------------+
        |           |            |
        v           v            v
    Simulator  Predictions   Chat & AI
```

## 4. Backend Architecture

The backend is organized into the following main modules:

- `app/api/routes/` – REST API and WebSocket endpoints.
- `app/core/` – Application configuration and security.
- `app/db/` – Database connection and seed data.
- `app/models/` – SQLAlchemy database models.
- `app/schemas/` – Request and response validation.
- `app/services/` – Match simulation, scoring, predictions, chat, and AI business logic.
- `alembic/` – Database migration management.

FastAPI handles incoming requests and delegates business operations to service modules.

## 5. Frontend Architecture

The frontend is developed using Next.js and React.

Main application pages include:

- Home page – Match centre entry point.
- Signup and Login – User authentication.
- Live Match – Live score, ball-by-ball feed, predictions, chat, commentary, and Ask Match.
- Admin Login – Administrator authentication.
- Admin Dashboard – Match simulation controls.

The frontend communicates with the backend using REST APIs and WebSockets. JWT authentication is used for protected operations.

## 6. Authentication and Authorization

1. Users register through the signup API.
2. Users log in using their credentials.
3. The backend validates credentials and generates a JWT access token.
4. The frontend stores the authentication token for authenticated requests.
5. Protected APIs validate the token.
6. Administrator APIs additionally verify the user's admin role.

Regular fan accounts cannot access administrator-only operations.

## 7. Live Match Data Flow

1. The match simulator generates a delivery.
2. The backend validates and stores the delivery in PostgreSQL.
3. Match score information is updated.
4. The backend publishes match events through Redis Pub/Sub.
5. WebSocket connections receive the events.
6. The frontend updates the live match interface.

### Reconnection and Replay

Each delivery has a sequence number.

When a client reconnects, it sends its last received sequence number. The backend retrieves subsequent deliveries in ascending sequence order using the ball replay API.

This allows the frontend to recover missed match updates after a connection interruption.

## 8. Prediction System

Fans can predict the total runs scored in an upcoming over.

Available prediction buckets:

- 0–5 runs
- 6–10 runs
- 11+ runs

Business rules:

- Predictions require authentication.
- A fan can submit only one prediction per match, innings, and over.
- Predictions are locked once the target over starts.
- Exact bucket prediction earns 10 points.
- An adjacent bucket prediction earns 3 points.
- Other predictions earn 0 points.

Prediction results are stored in PostgreSQL and used to calculate leaderboard scores.

## 9. Live Chat and Moderation

The chat system supports authenticated fan conversations.

Processing flow:

1. The user submits a message.
2. The backend validates the message.
3. Redis enforces the rate limit of five messages per ten seconds.
4. The Groq moderation model checks the message.
5. Rejected messages receive HTTP 422 and are not saved.
6. Approved messages are stored in PostgreSQL.
7. Approved messages are broadcast to connected users through WebSockets.

The moderation system follows a fail-closed approach when the moderation service is unavailable.

## 10. AI Features

### AI Commentary

The commentary service uses match delivery data to generate short cricket commentary through the Groq API.

Commentary is associated with the corresponding delivery and stored for retrieval.

### Ask Match

Fans can ask questions about the current match.

The backend retrieves relevant information from stored match data and uses it as context for the AI response.

The AI is instructed not to invent match statistics. When the required information is unavailable, it should indicate that the answer cannot be determined from the available match data.

## 11. Database Architecture

PostgreSQL stores persistent application data, including:

- Users
- Matches
- Innings
- Balls
- Predictions
- Prediction scores
- Chat messages
- Commentary
- Teams and players
- Match squads

SQLAlchemy handles database operations, while Alembic manages schema migrations.

## 12. Real-Time Communication

WebSockets provide live updates to connected clients.

Redis Pub/Sub distributes match events between backend application instances.

The WebSocket connection supports sequence-based replay after reconnection.

For multi-instance deployment, the match simulator must run on only one designated instance unless distributed simulator coordination is implemented.

## 13. API Overview

| Feature | Endpoint |
|---|---|
| Health check | GET `/api/health` |
| Signup | POST `/api/auth/signup` |
| Login | POST `/api/auth/login` |
| List matches | GET `/api/matches` |
| Match details | GET `/api/matches/{match_id}` |
| Ball history | GET `/api/matches/{match_id}/balls` |
| Submit prediction | POST `/api/matches/{match_id}/predictions` |
| Leaderboard | GET `/api/matches/{match_id}/leaderboard` |
| Send chat | POST `/api/matches/{match_id}/chat` |
| Chat history | GET `/api/matches/{match_id}/chat` |
| AI commentary | GET `/api/matches/{match_id}/commentary` |
| Ask Match | POST `/api/matches/{match_id}/ask` |
| Admin simulation | POST `/api/admin/matches/{match_id}/simulate` |
| Live updates | WebSocket `/ws` |

## 14. Deployment Architecture

The application requires:

- A publicly accessible frontend deployment.
- A publicly accessible FastAPI backend.
- A hosted PostgreSQL database.
- A Redis-compatible service.
- Environment variables for database access, JWT security, Redis, and Groq API credentials.
- Correct frontend/backend CORS configuration.

The demo match uses the match ID `demo`.

The simulator should be enabled only on the designated instance.

## 15. Security Considerations

- Secrets are stored in environment variables.
- Environment files containing credentials must not be committed.
- JWT authentication protects private APIs.
- Admin operations require administrator authorization.
- Chat moderation rejects inappropriate messages.
- Redis enforces chat rate limiting.
- Database operations use SQLAlchemy.
- Public repositories must contain placeholders instead of real credentials.

## 16. Project Status

The implementation includes authentication, live match updates, ball replay, predictions, leaderboard, moderated chat, AI integration, and responsive frontend pages.

Some capabilities, including successful AI operation under available API quotas and multi-process Redis deployment, require additional verification before final submission.