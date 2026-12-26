# Krikbuzz Live – Test Log

**Testing date:** 26 December 2026

## 1. Authentication and Authorization
- [x] Fan signup and login tested.
- [x] Admin login tested.
- [x] JWT-protected routes tested.
- [x] Fan access to admin-only endpoint rejected with HTTP 403.
- [x] Logged-out users cannot access protected live pages.

## 2. Live Match and Ball-by-Ball Updates
- [x] Match simulator generates deliveries.
- [x] Ball data persists in PostgreSQL.
- [x] Score and over information update.
- [x] Ball replay API returns deliveries in ascending sequence order.
- [x] Reconnection recovers missed score updates without manual refresh.
- [ ] Verify recovery across separate backend instances.

## 3. Predictions and Leaderboard
- [x] Prediction submission tested.
- [x] Exact and adjacent bucket scoring logic checked.
- [x] Prediction scoring stored in the database.
- [x] Duplicate prediction prevention implemented.
- [ ] Complete final end-to-end UI verification.

## 4. Live Chat and Moderation
- [x] Messages delivered to another connected fan without refreshing.
- [x] Five-message-per-ten-second rate limit tested.
- [x] Inappropriate message rejected with HTTP 422.
- [x] Rejected message not persisted in PostgreSQL.
- [x] Rejected message not broadcast to other users.

## 5. AI Features
- [x] Groq integration configured.
- [x] AI commentary and Ask Match backend flows implemented.
- [ ] Verify successful AI responses after API quota availability.
- [ ] Verify commentary accuracy against the corresponding delivery.
- [ ] Complete final Ask Match accuracy testing.

## 6. Responsive UI
- [x] Mobile viewport tested (394px).
- [x] Tablet viewport tested (712px).
- [x] No horizontal overflow observed in mobile and tablet tests.
- [x] User confirmed responsive layout.

## 7. Redis and Multi-Instance Support
- [x] Redis Pub/Sub functionality tested between two connection managers in one process.
- [ ] Verify communication between separate FastAPI processes.
- [ ] Verify single-simulator coordination for multi-instance deployment.

## 8. Additional Features
- [ ] Verify innings summary functionality.
- [ ] Push notifications not verified.
- [ ] Offline PWA not verified.
- [ ] Voice Ask Match not verified.

## 9. Final Deployment Checks
- [ ] Production frontend build.
- [ ] Backend deployment.
- [ ] Frontend deployment.
- [ ] Hosted PostgreSQL and Redis connectivity.
- [ ] Public URL tested in an incognito browser.
- [ ] Public application availability verified through 31 January 2027.