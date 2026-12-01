"""Guard: the test run never sees a real webhook config, so no test can post to the live feed."""

import os
import unittest
from unittest import mock

from p90.webhook import load_webhook_config, resolve_config_path

BLANK = {"P90_WEBHOOK_TOKEN": "", "P90_WEBHOOK_URL": "", "P90_WEBHOOK_CONFIG": ""}


class NoLiveWebhookTest(unittest.TestCase):
    def test_the_test_environment_has_no_webhook(self):
        self.assertIsNone(load_webhook_config())

    def test_a_blank_config_env_still_finds_no_webhook(self):
        with mock.patch.dict(os.environ, BLANK):
            self.assertFalse(resolve_config_path().exists())
            self.assertIsNone(load_webhook_config())


if __name__ == "__main__":
    unittest.main()
