"""Test package setup.

No test may post to a live webhook. A host that runs the factory keeps a real webhook config
in its home folder, and a Queue built without a progress hook posts to it. Point every test at
a config path that does not exist, and drop any token from the environment, before a test
module loads. Tests that need a webhook set their own fake one.
"""

import os
import tempfile
from pathlib import Path

_NO_WEBHOOK = Path(tempfile.gettempdir()) / "p90-tests-no-webhook" / "agent-webhook.json"

os.environ["P90_WEBHOOK_CONFIG"] = str(_NO_WEBHOOK)
for _name in ("P90_WEBHOOK_TOKEN", "P90_WEBHOOK_URL"):
    os.environ.pop(_name, None)

# A test that blanks P90_WEBHOOK_CONFIG falls back to the default path, so move that too.
import p90.webhook as _webhook  # noqa: E402

_webhook.DEFAULT_CONFIG_PATH = _NO_WEBHOOK
