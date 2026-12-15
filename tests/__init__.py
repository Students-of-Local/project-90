"""Test package setup.

No test may post to a live webhook. A host that runs the factory keeps a real webhook config
in its home folder, and a Queue built without a progress hook posts to it. Before any test
module loads, point every test at a config path in a fresh empty folder and drop any token
from the environment. Tests that need a webhook set their own fake one.
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

NO_WEBHOOK_DIR = Path(tempfile.mkdtemp(prefix="p90-tests-no-webhook-"))
NO_WEBHOOK = NO_WEBHOOK_DIR / "agent-webhook.json"

os.environ["P90_WEBHOOK_CONFIG"] = str(NO_WEBHOOK)
for _name in ("P90_WEBHOOK_TOKEN", "P90_WEBHOOK_URL"):
    os.environ.pop(_name, None)

# A test that blanks P90_WEBHOOK_CONFIG falls back to the default paths, so move those too.
import p90.webhook as _webhook  # noqa: E402

_webhook.DEFAULT_CONFIG_PATH = NO_WEBHOOK
_webhook.DEFAULT_INVITE_DIR = NO_WEBHOOK_DIR / "invites"
