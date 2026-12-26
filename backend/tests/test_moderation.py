import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from groq import RateLimitError

from app.core.config import settings
from app.services import moderation


class ModerationModelTests(unittest.TestCase):
    def test_moderation_uses_its_dedicated_groq_model(self):
        client = Mock()
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content='{"violation": 0}')
                )
            ]
        )

        with (
            patch.object(moderation, "client", client),
            patch.object(
                settings,
                "GROQ_MODERATION_MODEL",
                "moderation-test-model",
            ),
        ):
            self.assertTrue(moderation.moderate_chat_message("Great shot!"))

        request = client.chat.completions.create.call_args.kwargs
        self.assertEqual(request["model"], "moderation-test-model")
        self.assertEqual(
            request["response_format"],
            {"type": "json_object"},
        )
        self.assertEqual(request["reasoning_effort"], "low")

    def test_moderation_blocks_policy_violations(self):
        client = Mock()
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content='{"violation": 1}')
                )
            ]
        )

        with patch.object(moderation, "client", client):
            self.assertFalse(
                moderation.moderate_chat_message("A harmful chat message")
            )

    def test_rate_limit_error_preserves_retry_after(self):
        client = Mock()
        client.chat.completions.create.side_effect = RateLimitError(
            "rate limit",
            response=httpx.Response(
                429,
                headers={"retry-after": "60"},
                request=httpx.Request("POST", "https://api.groq.com"),
            ),
            body=None,
        )

        with (
            patch.object(moderation, "client", client),
            self.assertRaises(moderation.ModerationRateLimitError) as raised,
        ):
            moderation.moderate_chat_message("Great shot!")

        self.assertEqual(raised.exception.retry_after, "60")


if __name__ == "__main__":
    unittest.main()
