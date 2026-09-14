import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

spec = importlib.util.spec_from_file_location('screenshot_main', Path(__file__).with_name('main.py'))
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


@pytest.mark.parametrize('change', [
    {'state': 'error'}, {'report_date': '2026-09-12'}, {'run_id': 'wrong'}, {'row_count': 0},
])
def test_guard_blocks_invalid_report(change):
    req = module.ScreenshotRequest(url='https://example.com', expected_report_date='2026-09-13', expected_run_id='run')
    with pytest.raises(HTTPException):
        module.validate_report_state({'state': 'ready', 'report_date': '2026-09-13', 'run_id': 'run', 'row_count': 39} | change, req)


def test_guard_accepts_matching_snapshot():
    req = module.ScreenshotRequest(url='https://example.com', expected_report_date='2026-09-13', expected_run_id='run')
    module.validate_report_state({'state': 'ready', 'report_date': '2026-09-13', 'run_id': 'run', 'row_count': 39}, req)
