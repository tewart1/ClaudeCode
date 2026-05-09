import pytest
from playwright.sync_api import Page, expect


class TestImageUpload:
    """【P0】上传图文素材完整流程"""

    @pytest.fixture(autouse=True)
    def setup(self, test_data, upload_files):
        self.td = test_data["data_sets"][0]  # id=1: image upload
        self.image_path = upload_files["image"]

    def test_upload_image_flow(self, authenticated_page: Page):
        page = authenticated_page

        # Step 1: click "图文" button
        page.click(self.td["test_data"]["upload_image_btn"])
        page.wait_for_timeout(500)

        # Step 2: upload file to the hidden file input (not the visible div)
        page.locator("input[type=\"file\"]").set_input_files(self.image_path)
        page.wait_for_timeout(1000)

        # Step 3: select channel "小红书"
        page.click(self.td["test_data"]["channel_radio"])
        page.wait_for_timeout(300)

        # Step 4: select brand/product dropdown
        page.click(self.td["test_data"]["brand_select"])
        page.wait_for_timeout(500)
        page.keyboard.type(self.td["test_data"]["brand_input"])
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        page.wait_for_timeout(500)

        # Step 5: select title dropdown
        page.click(self.td["test_data"]["title_select"])
        page.wait_for_timeout(500)
        page.keyboard.type(self.td["test_data"]["title_input"])
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        page.wait_for_timeout(500)

        # Step 6: click submit
        page.click(self.td["test_data"]["submit_btn"])
        page.wait_for_timeout(3000)

        # Verify: redirect to material list
        expected_url = self.td["expected"]["success_redirect"]
        try:
            page.wait_for_url(f"**{expected_url}**", timeout=10000)
        except Exception:
            pass
        current_url = page.url
        assert expected_url in current_url, (
            f"未跳转到素材库列表页。期望: {expected_url}, 实际: {current_url}"
        )


class TestVideoUpload:
    """【P0】上传视频素材完整流程"""

    @pytest.fixture(autouse=True)
    def setup(self, test_data, upload_files):
        self.td = test_data["data_sets"][1]  # id=2: video upload
        self.video_path = upload_files["video"]

    def test_upload_video_flow(self, authenticated_page: Page):
        page = authenticated_page

        # Step 1: click "视频" button
        page.click(self.td["test_data"]["upload_video_btn"])
        page.wait_for_timeout(500)

        # Step 2: upload video file to hidden file input
        page.locator("input[type=\"file\"]").set_input_files(self.video_path)
        page.wait_for_timeout(2000)

        # Step 3: select channel "小红书"
        page.click(self.td["test_data"]["channel_radio"])
        page.wait_for_timeout(300)

        # Step 4: select brand/product dropdown
        page.click(self.td["test_data"]["brand_select"])
        page.wait_for_timeout(500)
        page.keyboard.type(self.td["test_data"]["brand_input"])
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        page.wait_for_timeout(500)

        # Step 5: select title dropdown
        page.click(self.td["test_data"]["title_select"])
        page.wait_for_timeout(500)
        page.keyboard.type(self.td["test_data"]["title_input"])
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        page.wait_for_timeout(500)

        # Step 6: click submit
        page.click(self.td["test_data"]["submit_btn"])
        page.wait_for_timeout(3000)

        # Verify: redirect to material list
        expected_url = self.td["expected"]["success_redirect"]
        try:
            page.wait_for_url(f"**{expected_url}**", timeout=10000)
        except Exception:
            pass
        current_url = page.url
        assert expected_url in current_url, (
            f"未跳转到素材库列表页。期望: {expected_url}, 实际: {current_url}"
        )


class TestRequiredValidation:
    """【P1】必填项校验失败"""

    @pytest.fixture(autouse=True)
    def setup(self, test_data):
        self.td = test_data["data_sets"][2]  # id=3: validation

    def test_empty_submit_shows_error(self, authenticated_page: Page):
        page = authenticated_page

        # Step 1: click submit without uploading any file
        page.click(self.td["test_data"]["submit_btn"])
        page.wait_for_timeout(2000)

        # Verify: toast error appears
        expected_error = self.td["expected"]["error_no_material"]
        toast = page.locator(f"text={expected_error}")
        try:
            toast.wait_for(state="visible", timeout=5000)
        except Exception:
            # Try alternative: check page content includes the error
            page_content = page.content()
            assert expected_error in page_content, (
                f"未出现预期错误提示。期望: '{expected_error}'"
            )
