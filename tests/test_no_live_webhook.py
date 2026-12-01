"""Guard: the test run never sees a real webhook config, so no test can post to the live feed."""

import os
import unittest
from pathlib import Path
from unittest import mock

import p90.webhook as webhook
from p90.webhook import load_webhook_config, resolve_config_path
from tests import NO_WEBHOOK

BLANK = {"P90_WEBHOOK_TOKEN": "", "P90_WEBHOOK_URL": "", "P90_WEBHOOK_CONFIG": ""}


class NoLiveWebhookTest(unittest.TestCase):
    def assert_isolated(self):
        target = resolve_config_path()
        self.assertEqual(target, NO_WEBHOOK)
        self.assertFalse(target.is_relative_to(Path.home() / ".config"))
        self.assertIsNone(load_webhook_config())

    def test_the_test_environment_has_no_webhook(self):
        self.assert_isolated()

    def test_a_blank_config_env_still_finds_no_webhook(self):
        with mock.patch.dict(os.environ, BLANK):
            self.assert_isolated()

    def test_invites_stay_out_of_the_home_folder(self):
        self.assertFalse(webhook.DEFAULT_INVITE_DIR.is_relative_to(Path.home() / ".config"))


if __name__ == "__main__":
    unittest.main()
