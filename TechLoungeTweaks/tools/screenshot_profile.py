"""Use shipping tweak names and guidance with deterministic example states."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import tweaks_engine

OFF = {'prio_sep', 'games_task', 'mem_integrity', 'mouse_accel', 'nv_preempt',
       'nic_offload', 'mitigations', 'pause_windows_updates', 'ceip', 'feedback',
       'typing_insights', 'speech_data', 'ink_collection', 'context_menu', 'cdm_ads'}


if __name__ == '__main__':
    # Construct descriptions only. Never scan or apply a setting for a screenshot.
    with patch.object(tweaks_engine, 'gpu_vendors', return_value={'nvidia': True}):
        tweaks = [
            dict(key=t.key, name=t.name, category=t.category, desc=t.desc, warning=t.warning,
                 restart=t.needs_restart, applied=t.key not in OFF)
            for t in tweaks_engine.build_tweaks()
        ]
    print(json.dumps(dict(cats=tweaks_engine.CATEGORY_ORDER, tweaks=tweaks, admin=True)))
