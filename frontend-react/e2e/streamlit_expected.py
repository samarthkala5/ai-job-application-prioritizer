"""Print what the real Streamlit wizard shows for one sample resume.

Used by e2e/parity.spec.ts as the expected result for the React UI.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[2]
os.environ["PRIORITIZER_FEED"] = "snapshot"

sample = sys.argv[1]
app = AppTest.from_file(str(ROOT / "frontend" / "app.py"), default_timeout=300)
app.run()
app.selectbox(key="sample_choice").select(sample).run()
for key in ("analyze", "wz_next1", "wz_next2", "rank"):
    app.button(key=key).click().run()
assert not app.exception, app.exception
shortlist = app.session_state["shortlist"]
sys.__stdout__.write(
    "\nEXPECTED "
    + json.dumps(
        {
            "views": [
                [v["title"], v["tier"], v["skill_overlap"], v["score"], v["missing_count"]]
                for v in shortlist["views"]
            ],
            "other": [o["title"] for o in shortlist["other"]],
        }
    )
    + "\n"
)
