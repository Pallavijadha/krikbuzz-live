
import asyncio
import json
import logging
from collections import defaultdict

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

REDIS_CHANNEL = "krikbuzz:match:events"


class ConnectionManager:
    def __init__(self):
        # Match ID -> connected fan queues
        self.connections: dict[str, set[asyncio.Queue]] = defaultdict(set)

        self.redis: Redis | None = None
        self.pubsub = None
        self.listener_task: asyncio.Task | None = None

    async def start(self):
        """
        Connect to Redis and start the Pub/Sub listener.
        """
        if self.listener_task and not self.listener_task.done():
            return

        self.redis = Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )

        await self.redis.ping()

        self.pubsub = self.redis.pubsub()

        await self.pubsub.subscribe(REDIS_CHANNEL)

        self.listener_task = asyncio.create_task(
            self._listen_for_events()
        )

        logger.info("Redis Pub/Sub connection established.")

    async def stop(self):
        """
        Stop the listener and close Redis connections.
        """
        if self.listener_task:
            self.listener_task.cancel()

            try:
                await self.listener_task
            except asyncio.CancelledError:
                pass

            self.listener_task = None

        if self.pubsub:
            await self.pubsub.aclose()
            self.pubsub = None

        if self.redis:
            await self.redis.aclose()
            self.redis = None

        logger.info("Redis Pub/Sub connection closed.")

    async def connect(self, match_id: str) -> asyncio.Queue:
        """
        Register a fan and return their private message queue.
        """
        queue = asyncio.Queue(maxsize=1000)

        self.connections[match_id].add(queue)

        logger.info(
            "Fan connected to match %s. Total connections: %s",
            match_id,
            len(self.connections[match_id]),
        )

        return queue

    async def disconnect(
        self,
        match_id: str,
        queue: asyncio.Queue,
    ):
        """
        Remove a disconnected fan.
        """
        match_connections = self.connections.get(match_id)

        if match_connections is None:
            return

        match_connections.discard(queue)

        if not match_connections:
            self.connections.pop(match_id, None)

        logger.info(
            "Fan disconnected from match %s.",
            match_id,
        )

    async def broadcast(
        self,
        match_id: str,
        message: dict,
    ):
        """
        Publish an event to Redis.
        All connected FastAPI instances receive it.
        """
        if not self.redis:
            raise RuntimeError("Redis Pub/Sub is not started.")

        event = message.copy()
        event["match_id"] = match_id

        await self.redis.publish(
            REDIS_CHANNEL,
            json.dumps(event),
        )

    async def _listen_for_events(self):
        """
        Receive Redis events and distribute them
        to fans connected to this FastAPI instance.
        """
        try:
            while True:
                message = await self.pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )

                if message is None:
                    await asyncio.sleep(0.01)
                    continue

                try:
                    event = json.loads(message["data"])

                    match_id = event.get("match_id")

                    if not match_id:
                        logger.warning(
                            "Received Redis event without match_id."
                        )
                        continue

                    await self._broadcast_local(
                        match_id,
                        event,
                    )

                except (json.JSONDecodeError, TypeError, KeyError):
                    logger.exception("Invalid Redis event received.")

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Redis Pub/Sub listener stopped unexpectedly.")
            raise

    async def _broadcast_local(
        self,
        match_id: str,
        message: dict,
    ):
        """
        Deliver an event to fans connected to this instance.
        """
        queues = list(self.connections.get(match_id, set()))

        if not queues:
            return

        disconnected_queues = []

        for queue in queues:
            try:
                queue.put_nowait(message.copy())

            except asyncio.QueueFull:
                logger.warning(
                    "Fan queue full for match %s. "
                    "Disconnecting slow consumer.",
                    match_id,
                )
                disconnected_queues.append(queue)

        for queue in disconnected_queues:
            await self.disconnect(match_id, queue)

        logger.debug(
            "Broadcast message to %s local fans for match %s.",
            len(queues) - len(disconnected_queues),
            match_id,
        )


manager = ConnectionManager()
