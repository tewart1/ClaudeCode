"""Standalone script to generate storageState.json for automated tests.

Usage:
    cd 测试用例及数据
    python gen_storage_state.py

This calls the login API, injects the accessToken into browser localStorage
before the SPA boots, then saves the browser state for reuse in tests.
"""

import json
import sys
from pathlib import Path

TEST_DIR = Path(__file__).parent
DATA_FILE = TEST_DIR / "smoke_test_data.yaml"
STORAGE_STATE = TEST_DIR / "storageState.json"

# Add requests import
import requests
import yaml

# Hack sys.path to allow running standalone
sys.path.insert(0, str(TEST_DIR))

from tests.conftest import load_test_data, _generate_storage_state  # noqa: E402


if __name__ == "__main__":
    print("Generating storageState.json...")
    path = _generate_storage_state()
    print(f"Done: {path}")

    # Verify by loading and printing summary
    with open(STORAGE_STATE, "r") as f:
        state = json.load(f)
    ncookies = len(state.get("cookies", []))
    norigins = len(state.get("origins", []))
    print(f"  Cookies: {ncookies}, Origins: {norigins}")
