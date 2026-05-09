import json
import pytest
import yaml
import requests
from pathlib import Path
from playwright.sync_api import BrowserContext, Page

TEST_DIR = Path(__file__).parent
DATA_FILE = TEST_DIR.parent / "smoke_test_data.yaml"
STORAGE_STATE = TEST_DIR.parent / "storageState.json"
FILES_DIR = TEST_DIR / "test_files"


def load_test_data():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="session")
def test_data():
    return load_test_data()


def _generate_storage_state():
    """Standalone function to generate storageState.json.

    Must be called OUTSIDE pytest (no running event loop).
    """
    from playwright.sync_api import sync_playwright

    data = load_test_data()
    auth = data["auth"]
    resp = requests.post(
        auth["login_api"],
        json={"mobilePhone": auth["mobilePhone"]},
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    assert resp.status_code == 200, f"Login API failed: {resp.status_code}"
    result = resp.json()
    assert result.get("success"), f"API returned failure: {result}"
    token_data = result["data"]
    token = token_data["accessToken"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        context.add_init_script(f"""
            (function() {{
                var token = '{token}';
                var userInfo = {json.dumps(token_data, ensure_ascii=False)};
                localStorage.setItem('accessToken', token);
                localStorage.setItem('token', token);
                localStorage.setItem('access_token', token);
                localStorage.setItem('Admin-Token', token);
                localStorage.setItem('userInfo', JSON.stringify(userInfo));
                localStorage.setItem('userId', String(userInfo.userId));
                localStorage.setItem('userName', userInfo.userName);
            }})()
        """)

        page = context.new_page()
        base_url = data["data_sets"][0]["test_data"]["url"]
        page.goto(base_url, wait_until="domcontentloaded", timeout=15000)
        page.wait_for_timeout(3000)

        assert "login.dingtalk.com" not in page.url, (
            "Auth injection failed - redirected to OAuth"
        )

        context.storage_state(path=str(STORAGE_STATE))
        context.close()
        browser.close()

    return str(STORAGE_STATE)


@pytest.fixture(scope="session")
def session_storage_state(test_data):
    """Return path to storageState.json, regenerating if needed.

    Validation/regeneration uses the browser fixture (not sync_playwright)
    to avoid event loop conflicts with pytest-playwright.
    """
    if not STORAGE_STATE.exists():
        raise FileNotFoundError(
            f"{STORAGE_STATE} not found. Run: python gen_storage_state.py"
        )
    # Quick sanity: check if file is recent and readable
    try:
        with open(STORAGE_STATE, "r") as f:
            state = json.load(f)
        if not state.get("cookies") and not state.get("origins"):
            raise ValueError("storageState is empty")
    except (json.JSONDecodeError, ValueError):
        raise RuntimeError(
            f"{STORAGE_STATE} is invalid. Run: python gen_storage_state.py"
        )
    return str(STORAGE_STATE)


@pytest.fixture(scope="function")
def context(browser, session_storage_state) -> BrowserContext:
    """Create a BrowserContext with saved authentication state."""
    ctx = browser.new_context(storage_state=session_storage_state)
    yield ctx
    ctx.close()


@pytest.fixture(scope="function")
def authenticated_page(context: BrowserContext, test_data) -> Page:
    """Create an authenticated page and navigate to upload material page."""
    page = context.new_page()
    base_url = test_data["data_sets"][0]["test_data"]["url"]
    page.goto(base_url, wait_until="domcontentloaded", timeout=30000)
    yield page
    page.close()


@pytest.fixture(scope="function")
def upload_files():
    """Ensure test files exist for upload."""
    FILES_DIR.mkdir(parents=True, exist_ok=True)

    image_file = FILES_DIR / "picture.jpg"
    if not image_file.exists():
        image_file.write_bytes(
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            b"\xff\xdb\x00C\x00\x03\x02\x02\x02\x02\x02\x03\x02\x02\x02\x03\x03\x03"
            b"\x03\x04\x06\x04\x04\x04\x04\x04\x08\x06\x06\x05\x06\t\x08\n\n\t\x08"
            b"\t\t\n\x0c\x0f\x0c\n\x0b\x0e\x0b\t\t\r\x11\r\x0e\x0f\x10\x10\x11\x10"
            b"\n\x0c\x12\x13\x12\x10\x13\x0f\x10\x10\x10\xff\xc9\x00\x0b\x08\x00\x01"
            b"\x00\x01\x01\x01\x11\x00\xff\xcc\x00\x06\x00\x10\x10\x05\xff\xda\x00"
            b"\x08\x01\x01\x00\x00?\x00\xd2\xcf \xff\xd9"
        )

    video_file = FILES_DIR / "101494-video-720.mp4"
    if not video_file.exists():
        video_file.write_bytes(
            b"\x00\x00\x00\x1cftypmp42\x00\x00\x00\x00mp42mp41"
            b"\x00\x00\x00\x00\x00\x00\x00\x18mdat"
        )

    return {"image": str(image_file), "video": str(video_file)}
