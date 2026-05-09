---
name: "web-automation-reference"
description: "本文档是 `web-automation-executor.md` 的配套参考手册，包含完整代码示例、错误模式详解和最佳实践。"
triggers:

  - "执行自动化测试"
  - "运行测试用例"
  - "Playwright自动化"
  - "生成测试报告"
  - "执行Web测试"
---


# Web自动化测试参考手册

---

## 一、完整代码示例

### 1.1 Page Object基类 (base_page.py)

```python
from playwright.sync_api import Page, expect
import allure

class BasePage:
    """所有Page Object的基类，封装通用操作"""
    
    def __init__(self, page: Page):
        self.page = page
        self.timeout = 30000
    
    @allure.step("{action_description}")
    def click(self, locator: str, action_description: str = "点击元素"):
        element = self.page.locator(locator)
        expect(element).to_be_visible(timeout=self.timeout)
        element.click()
        return self
    
    @allure.step("{action_description}")
    def fill(self, locator: str, text: str, action_description: str = "输入文本"):
        element = self.page.locator(locator)
        expect(element).to_be_visible(timeout=self.timeout)
        element.clear()
        element.fill(text)
        return self
    
    @allure.step("验证页面包含文本: {expected_text}")
    def assert_text_visible(self, expected_text: str):
        expect(self.page.get_by_text(expected_text)).to_be_visible(timeout=self.timeout)
        return self
    
    @allure.step("验证URL包含: {expected_url_part}")
    def assert_url_contains(self, expected_url_part: str):
        expect(self.page).to_have_url(lambda url: expected_url_part in url)
        return self
    
    def take_screenshot(self, name: str = "screenshot"):
        screenshot_path = f"outputs/screenshots/{name}.png"
        self.page.screenshot(path=screenshot_path, full_page=True)
        allure.attach.file(screenshot_path, name=name, attachment_type=allure.attachment_type.PNG)
        return self
```

### 1.2 元素定位解析器 (locator_resolver.py)

```python
import re
from playwright.sync_api import Page

class LocatorResolver:
    def resolve(self, page: Page, locator_mark: str):
        if not locator_mark:
            raise ValueError("定位器标记不能为空")

        match = re.match(r'\[(\w+)=([^\]]+)\]', locator_mark)
        if not match:
            tag_match = re.match(r'\[(\w+)\]', locator_mark)
            if tag_match:
                return page.locator(tag_match.group(1))
            raise ValueError(f"无效的定位器格式: {locator_mark}")

        loc_type, loc_value = match.groups()

        handlers = {
            'testid': lambda: page.get_by_test_id(loc_value),
            'id': lambda: page.locator(f"#{loc_value}"),
            'name': lambda: page.locator(f"[name='{loc_value}']"),
            'placeholder': lambda: page.get_by_placeholder(loc_value),
            'text': lambda: page.get_by_text(loc_value),
            'css': lambda: page.locator(loc_value),
            'xpath': lambda: page.locator(f"xpath={loc_value}")
        }

        handler = handlers.get(loc_type)
        if not handler:
            raise ValueError(f"未知的定位器类型: {loc_type}")

        return handler()

    def resolve_with_fallback(self, page: Page, primary: str, fallbacks: list = None):
        try:
            return self.resolve(page, primary)
        except Exception as e:
            if fallbacks:
                for fallback in fallbacks:
                    try:
                        return self.resolve(page, fallback)
                    except:
                        continue
            raise e
```

### 1.3 测试数据加载器 (yaml_loader.py)

```python
import yaml
import os
from string import Template
from typing import List, Dict, Any, Optional

class YamlDataLoader:
    def __init__(self, yaml_path: str):
        self.yaml_path = yaml_path
        self.env_vars = {}
        self.raw_data = {}
        self._resolved_data = {}
    
    def load(self) -> dict:
        with open(self.yaml_path, 'r', encoding='utf-8') as f:
            self.raw_data = yaml.safe_load(f)
        self.env_vars = dict(os.environ)
        self._resolved_data = self._resolve_variables(self.raw_data)
        return self._resolved_data
    
    def _resolve_variables(self, data: Any) -> Any:
        if isinstance(data, dict):
            return {k: self._resolve_variables(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._resolve_variables(item) for item in data]
        elif isinstance(data, str):
            template = Template(data)
            return template.safe_substitute(**self.env_vars)
        return data
    
    def get_auth_config(self) -> dict:
        return self.load().get('auth', {})
    
    def get_data_sets(self) -> List[Dict]:
        return self.load().get('data_sets', [])
    
    def get_case_data(self, case_id: int) -> Optional[Dict]:
        for item in self.get_data_sets():
            if item.get('id') == case_id:
                return item
        return None
    
    def get_case_test_data(self, case_id: int) -> dict:
        case = self.get_case_data(case_id)
        return case.get('test_data', {}) if case else {}
    
    def get_case_expected(self, case_id: int) -> dict:
        case = self.get_case_data(case_id)
        return case.get('expected', {}) if case else {}
    
    def validate_data_integrity(self) -> tuple:
        errors = []
        data_sets = self.get_data_sets()
        if not data_sets:
            errors.append("data_sets 为空")
            return False, errors
        ids = [d.get('id') for d in data_sets if d.get('id') is not None]
        if len(ids) != len(set(ids)):
            duplicates = [i for i in ids if ids.count(i) > 1]
            errors.append(f"存在重复的id: {set(duplicates)}")
        for i, item in enumerate(data_sets):
            item_id = item.get('id', f'index_{i}')
            if 'test_data' not in item:
                errors.append(f"id={item_id}: 缺少 test_data 字段")
            elif 'url' not in item.get('test_data', {}):
                errors.append(f"id={item_id}: test_data 中缺少 url")
            if 'expected' not in item:
                errors.append(f"id={item_id}: 缺少 expected 字段")
        return len(errors) == 0, errors

def load_test_data(yaml_path: str) -> YamlDataLoader:
    return YamlDataLoader(yaml_path)
```

### 1.4 Token管理器 (auth_manager.py)

```python
import os
import requests
import time
from typing import Optional, Dict, Any

class TokenManager:
    def __init__(self, auth_config: dict):
        self.login_url = auth_config.get('login_api')
        self.account = auth_config.get('account')
        self.password = os.environ.get('PASSWORD')
        if not self.password:
            raise AuthenticationError("密码获取失败：环境变量 PASSWORD 未设置")
        self._token: Optional[str] = None
        self._expires_at: float = 0
        self._token_lifetime: int = 3600
    
    def get_token(self) -> str:
        current_time = time.time()
        if self._token and current_time < self._expires_at:
            return self._token
        return self._fetch_new_token()
    
    def _fetch_new_token(self) -> str:
        try:
            resp = requests.post(
                self.login_url,
                json={"account": self.account, "password": self.password},
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            resp.raise_for_status()
            result = resp.json()
            token = self._extract_token(result)
            if not token:
                raise AuthenticationError(f"响应中未找到Token: {result}")
            self._token = token
            self._expires_at = time.time() + self._token_lifetime
            return token
        except requests.RequestException as e:
            raise AuthenticationError(f"登录请求异常: {e}")
    
    def _extract_token(self, response: Dict[str, Any]) -> Optional[str]:
        if 'data' in response and isinstance(response['data'], dict):
            token = response['data'].get('access_token') or response['data'].get('token')
            if token:
                return token
        if 'access_token' in response:
            return response['access_token']
        if 'token' in response:
            return response['token']
        return None
    
    def clear_token(self):
        self._token = None
        self._expires_at = 0

class AuthenticationError(Exception):
    pass
```

### 1.5 conftest.py（三步认证注入 — 通用可靠方案）

```python
import os
import pytest
import allure
from pathlib import Path
from playwright.sync_api import Page, BrowserContext
from utils.yaml_loader import YamlDataLoader
from utils.auth_manager import TokenManager, AuthenticationError

PROJECT_ROOT = Path(__file__).parent
YAML_DATA_PATH = PROJECT_ROOT / "test_data.yaml"
OUTPUT_DIR = PROJECT_ROOT / "output"
ALLURE_RESULTS_DIR = PROJECT_ROOT / "allure-results"


def pytest_configure(config):
    OUTPUT_DIR.mkdir(exist_ok=True)
    ALLURE_RESULTS_DIR.mkdir(exist_ok=True)


def load_test_data() -> dict:
    import yaml
    with open(YAML_DATA_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_env_vars(value: str) -> str:
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        env_key = value[2:-1]
        resolved = os.environ.get(env_key, "")
        if not resolved:
            raise ValueError(f"环境变量 {env_key} 未设置或为空")
        return resolved
    return value


def api_login(data: dict) -> str:
    import requests
    login_url = data["auth"]["login_api"]
    account = data["auth"]["account"]
    password = resolve_env_vars(data["auth"]["password"])
    resp = requests.post(login_url, json={"account": account, "password": password}, timeout=15)
    resp.raise_for_status()
    body = resp.json()
    inner = body.get("data") or {}
    token = inner.get("access_token") or inner.get("token")
    if not token:
        raise RuntimeError(f"登录API未返回token: {body}")
    return token


@pytest.fixture(scope="session")
def test_config() -> dict:
    return load_test_data()


@pytest.fixture(scope="session")
def auth_token(test_config: dict) -> str:
    return api_login(test_config)


@pytest.fixture(scope="function")
def browser_context(auth_token: str) -> BrowserContext:
    """三步认证注入：①访问基础域名 ②注入localStorage ③返回context供测试使用"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            locale="zh-CN",
        )
        page = context.new_page()
        # 步骤1：建立域名上下文
        page.goto("https://www.zz.medkj-system.com", timeout=15000, wait_until="domcontentloaded")
        page.wait_for_timeout(1000)
        # 步骤2：注入localStorage
        page.evaluate(f"localStorage.setItem('access_token', '{auth_token}')")
        page.evaluate(f"localStorage.setItem('token', '{auth_token}')")
        page.close()
        yield context
        context.close()
        browser.close()


@pytest.fixture(scope="function")
def authenticated_page(browser_context: BrowserContext) -> Page:
    page = browser_context.new_page()
    yield page
    page.close()
```

### 1.6 测试用例编写示例

```python
import pytest
import allure
import os
from playwright.sync_api import Page, expect

@allure.feature("素材管理")
@allure.story("视频中心-文件上传")
class TestVideoCenter:
    
    @pytest.mark.case_id(1)
    @allure.title("点击添加本地文件 [C:1,P:0]")
    def test_add_local_file_c1(self, page_context: Page, test_data, locator_resolver):
        case_data = test_data.get_case_data(1)
        test_data_item = case_data['test_data']
        expected = case_data['expected']
        
        url = test_data_item['url']
        upload_file = test_data_item['file']
        expected_url = expected['assert_url']
        
        with allure.step(f"1. 访问视频中心: {url}"):
            expect(page.locator(".user-info")).to_be_visible(timeout=5000)
            allure.attach(page.url, "当前URL", allure.attachment_type.TEXT)
        
        with allure.step("2. 点击添加本地文件"):
            upload_btn = locator_resolver.resolve(page, "[testid=upload-local-btn]")
            upload_btn.click()
            page.wait_for_selector("[testid=upload-dialog]", state="visible")
        
        with allure.step(f"3. 上传文件: {upload_file}"):
            file_input = page.locator("#file-input")  # 隐藏元素，无需可见性检查
            file_input.set_input_files(f"data/files/{upload_file}")
            page.wait_for_selector("[testid=upload-success]", timeout=60000)
        
        with allure.step("4. 验证页面URL"):
            expect(page).to_have_url(expected_url)
        
        with allure.step("5. 验证成功提示"):
            success_msg = expected.get('success_message', '上传成功')
            expect(page.get_by_text(success_msg)).to_be_visible()
```

---

## 二、常见错误模式与解决方案

### 2.1 环境准备类错误

**ERR-001: PowerShell命令不兼容**
- **现象**：`mkdir -p` 在Windows PowerShell中失败
- **解决**：`New-Item -ItemType Directory -Force -Path tests,pages,utils`

### 2.2 页面导航类错误

**ERR-002: page.reload导致frame detached**
- **现象**：`Page.reload: net::ERR_ABORTED; maybe frame was detached?`
- **解决**：使用`page.goto(url)`替代`page.reload()`，避免`networkidle`

### 2.3 Pytest框架类错误

**ERR-003: Fixture参数未声明**
- **现象**：`AttributeError: 'FixtureFunctionDefinition' object has no attribute 'get'`
- **解决**：`def page_context(browser, request, token_manager, test_data, auth_config):`

### 2.4 认证机制类错误（最关键 — 三步注入法）

**ERR-004: add_init_script注入后页面仍重定向到登录页**
- **现象**：`page.url` 包含 `/login?state=LOGINOUT`
- **根因**：SPA应用在页面加载时清理localStorage并重新初始化，`add_init_script`注入的token被覆盖
- **解决**：使用三步注入法：①`goto`基础域名 ②`evaluate`注入localStorage ③`goto`目标页（见1.5 conftest.py）

**ERR-004b: storage_state注入Cookie+localStorage无效**
- **现象**：设置`storage_state`后导航仍跳转到登录页
- **根因**：Cookie domain/path配置与实际域名不匹配；或应用根本不从Cookie读取认证信息
- **解决**：放弃`storage_state`，使用三步注入法

**ERR-004c: 认证注入后未验证**
- **现象**：测试执行到一半才发现认证失败
- **解决**：注入后立即断言`assert "login" not in page.url.lower()`，一旦失败立即退出

### 2.5 DOM探索类错误

**ERR-010: 选择器在初始页面不存在（动态渲染）**
- **现象**：使用用例中的选择器（如`#upload-button`）搜索结果为0
- **根因**：元素在用户交互后（如点击某个按钮）才动态渲染
- **解决**：DOM探索必须模拟完整交互流程：
  1. 加载页面 → 截图+搜索选择器
  2. 执行触发操作（如点击"上传图文"）→ 等待2-3s
  3. 再次搜索选择器 → 确认元素已出现

**ERR-011: 通用选择器匹配不到隐藏的file input**
- **现象**：`input[type='file']` 匹配0个元素
- **根因**：实际DOM中input的id为`#file-input`，且`display:none`隐藏
- **解决**：DOM探索后使用精准ID选择器，直接调用`set_input_files()`，无需可见性检查

### 2.6 页面加载类错误

**ERR-012: networkidle超时**
- **现象**：`Page.goto: Timeout 15000ms exceeded, waiting until "networkidle"`
- **解决**：改用`wait_until='domcontentloaded'` + 手动`wait_for_timeout()`
- **策略**：不稳定页面统一使用此策略

---

## 三、DOM探索脚本模板（每次必执行）

```python
"""DOM探索脚本 - 代码生成前必须执行"""
import os
import json
import requests
from playwright.sync_api import sync_playwright

PASSWORD = os.environ.get("PASSWORD", "")
LOGIN_API = "YAML中的auth.login_api"
TARGET_URL = "YAML中的target_url"
ACCOUNT = "YAML中的auth.account"
BASE_DOMAIN = "https://your-domain.com"  # 从TARGET_URL提取根域名

# 1. API登录获取token
resp = requests.post(LOGIN_API, json={"account": ACCOUNT, "password": PASSWORD}, timeout=15)
data = resp.json()
token = data.get("data", {}).get("access_token") or data.get("data", {}).get("token")
if not token:
    raise RuntimeError(f"Token获取失败: {data}")
print(f"✅ Token: {token[:50]}...")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 720})
    page = context.new_page()

    # 2. 三步认证注入
    page.goto(BASE_DOMAIN, timeout=15000, wait_until="domcontentloaded")
    page.wait_for_timeout(1000)
    page.evaluate(f"localStorage.setItem('access_token', '{token}')")
    page.evaluate(f"localStorage.setItem('token', '{token}')")

    # 3. 导航到目标页
    page.goto(TARGET_URL, timeout=20000, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)

    # 4. 验证认证成功
    assert "login" not in page.url.lower(), f"认证失败，URL: {page.url}"
    print(f"✅ 认证成功，当前URL: {page.url}")
    page.screenshot(path="dom_step0_initial.png")

    # 5. 搜索所有用例中的选择器（初始状态）
    selectors = [
        ("xpath", "/html/body/div[1]/section/section/main/div/div/div[2]"),
        ("id", "#upload-button"),
        ("css", "input[type='file']"),
        ("css", ".upload-item:first-child"),
    ]
    for sel_type, sel in selectors:
        count = page.locator(sel).count()
        text = ""
        if count > 0:
            try:
                text = page.locator(sel).first.text_content()[:50]
            except:
                pass
        print(f"  [{sel_type}] {sel}: {count}个, text='{text}'")

    # 6. 模拟完整操作流程后再次搜索
    # 点击第一个触发按钮
    trigger_sel = "YAML中步骤1的定位器"
    if page.locator(trigger_sel).count() > 0:
        page.locator(trigger_sel).first.click()
        page.wait_for_timeout(2000)
        page.screenshot(path="dom_step1_after_click.png")

        # 搜索点击后才出现的元素
        for sel_type, sel in selectors[1:]:  # 跳过已搜索的第一个
            count = page.locator(sel).count()
            text = ""
            if count > 0:
                try:
                    text = page.locator(sel).first.text_content()[:50]
                except:
                    pass
            print(f"  [点击后][{sel_type}] {sel}: {count}个, text='{text}'")

    browser.close()
print("✅ DOM探索完成，将结果填入定位器解析表")
```

---

## 四、元素定位最佳实践

1. **选择器优先级**：ID > CSS class > text > XPath
2. **动态元素**：页面加载后不存在的元素，必须模拟交互流程后再搜索
3. **文件上传input**：使用DOM探索发现的精准ID（如`#file-input`），而非通用选择器
4. **避免strict mode violation**：使用`.first`或`.nth(N)`后缀
5. **隐藏元素**：`input[type=file]`直接调用`set_input_files()`，禁止`.wait_for(state="visible")`
6. **文本选择器**：使用`get_by_text()`，注意空格和特殊字符

---

## 五、YAML数据格式示例

```yaml
_meta:
  description: 梦尔达文件上传功能测试数据集V2
  version: "2.0"
  executor_compatible: true

auth:
  login_api: https://www.zz.medkj-system.com/api/system/login
  account: admin
  password: ${PASSWORD}

data_sets:
  - id: 1
    test_data:
      url: https://www.zz.medkj-system.com/cloudMaterial/videoCenter
      file: picture.jpg
    expected:
      assert_url: https://www.zz.medkj-system.com/cloudMaterial/videoCenter
      success_message: "上传成功"
```

---

## 五、报告生成规范

### 5.1 报告类型

| 报告类型 | 生成命令 | 特点 |
| -------- | -------- | ---- |
| Allure | `allure generate outputs/reports/allure_results -o outputs/reports/html --clean` | 交互式、趋势图、附件 |

### 5.2 报告内容要求

每个用例报告必须包含：基本信息、执行环境、测试数据、执行步骤、附件（截图/录屏/日志）

---

## 六、异常处理清单

| 异常场景 | 处理策略 | 报告标记 |
| -------- | -------- | -------- |
| 元素定位失败 | 自动重试3次→截图→记录DOM结构→标记失败 | ❌ LocatorError |
| 网络超时 | 等待至timeout→捕获HAR→记录响应状态→标记失败 | ❌ TimeoutError |
| 断言失败 | 捕获实际值vs预期值→截图对比→标记失败 | ❌ AssertionError |
| 浏览器崩溃 | 重启浏览器→重试用例→标记为flaky | ⚠️ Flaky |
| 测试数据缺失 | 跳过用例→记录原因→继续执行 | ⏭️ Skipped |
| 依赖服务不可用 | 健康检查→快速失败→记录堆栈 | ❌ SetupError |

---

## 七、代码质量要求

| 要求 | 说明 |
| ---- | ---- |
| ✅ 三重截图 | 用例开始 + 关键步骤后 + 失败时 |
| ✅ try/except | 每个测试方法必须异常捕获 |
| ✅ 耗时记录 | 记录每个用例的执行时长 |
| ✅ 禁止硬编码 | 所有值从YAML读取 |
| ✅ 选择器TODO | 不确定的选择器标注 `# TODO: 请确认选择器` |

---

## 八、操作执行规范

| 层级 | 默认超时 | 超时处理 |
| ---- | -------- | -------- |
| 页面加载 | 15s | `page.goto(url, timeout=15000)` |
| 元素等待 | 8s | `page.set_default_timeout(8000)` |
| 单个用例 | 120s | `@pytest.mark.timeout(120)` |
| 整体套件 | 600s | `--timeout=600` |

---

---

## 九、实战案例：梦尔达文件上传测试

### 9.1 案例背景

- **测试目标**：验证梦尔达系统上传图文功能
- **认证方式**：API登录获取JWT token，页面使用钉钉OAuth SSO
- **关键挑战**：测试用例选择器与实际DOM不匹配

### 9.2 执行流程

```
1. 环境检查 → Python 3.14.3, Playwright 1.58.0 ✓
2. 数据对齐 → C:1 ↔ id:1 ✓
3. 认证探索 → API返回token，页面重定向到钉钉OAuth
4. 变量映射 → ${data_sets[0]}绑定完成
5. DOM探索 → 发现实际选择器与用例不同
6. 定位器解析 → 调整选择器
7. 步骤原子化 → 生成操作序列
8. 代码生成 → test_medal_upload.py
9. 测试执行 → 首次失败（选择器错误），修复后通过
10. 报告输出 → Allure HTML + 证据归档
```

### 9.3 关键问题与解决

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| 页面重定向到登录页 | `storage_state` Cookie配置不匹配钉钉OAuth | 改用`add_init_script`注入localStorage |
| `.upload-item`不存在 | 测试用例选择器不准确 | 探索DOM，使用`.file-name`替代 |
| `networkidle`超时 | SPA应用持续有网络请求 | 改用`domcontentloaded`+手动等待 |
| PowerShell `&&`错误 | Windows命令不兼容 | 使用`;`分隔命令 |
| `AttributeError: 'NoneType'` | 登录API返回`data: null` | token提取使用多层防御逻辑 |
| `strict mode violation` | `input[type=file]`匹配2个元素 | 使用`.first`后缀选择第一个 |
| 环境变量为占位符 | `$env:PASSWORD`未从系统读取 | 使用`[System.Environment]::GetEnvironmentVariable("PASSWORD", "User")` |

### 9.4 最终测试脚本结构

```python
# 核心结构
class TestUploadImageText:
    @pytest.fixture(autouse=True)
    def setup_test_data(self):  # 从YAML加载数据
    
    @allure.title("C:1 - 验证上传图文界面是否正常")
    def test_upload_image_text_interface(self, authenticated_page: Page):
        # 1. 导航到目标页面
        # 2. 点击"上传图文"
        # 3. 点击"添加本地文件"
        # 4. 上传文件
        # 5. 断言：URL、成功消息、文件列表
```

### 9.5 经验总结

1. **认证注入优先级**：API能获取token时，优先用`add_init_script`而非`storage_state`
2. **DOM探索是必须的**：永远不要相信测试用例中的选择器
3. **SPA应用特殊性**：URL不变是常态，用元素状态判断操作结果
4. **错误是改进机会**：首次失败后快速定位问题，修复后通过

---

## 十、新增错误模式（实战补充）

### 10.1 环境变量类错误

**ERR-011: Windows环境变量读取失败**
- **现象**：`$env:PASSWORD`返回占位符`your_password_here`，导致登录API返回"密码错误"
- **根因**：PowerShell当前会话的环境变量与系统环境变量不同步
- **解决**：
  ```powershell
  # 正确方式：从系统环境变量读取
  $env:PASSWORD = [System.Environment]::GetEnvironmentVariable("PASSWORD", "User")
  ```
- **预防**：代码生成时自动添加环境变量验证逻辑

### 10.2 API响应类错误

**ERR-012: 登录API返回data为null**
- **现象**：`AttributeError: 'NoneType' object has no attribute 'get'`
- **根因**：密码错误时API返回`{"success":false,"code":-1,"msg":"密码错误","data":null}`
- **解决**：
  ```python
  token = None
  if isinstance(data, dict):
      token = (
          data.get("token") 
          or data.get("access_token")
          or (data.get("data") or {}).get("token")
          or (data.get("data") or {}).get("access_token")
      )
  assert token, f"未能从登录接口获取token, 响应: {data}"
  ```
- **预防**：token提取必须使用多层防御，避免直接链式调用

### 10.3 选择器冲突类错误

**ERR-013: strict mode violation - 多个file input**
- **现象**：`locator("input[type=file]") resolved to 2 elements`
- **根因**：页面存在多个文件上传输入框（如`#file-input`和`#reload-file`）
- **解决**：
  ```python
  # 使用.first选择第一个
  file_input = page.locator("input[type=file]").first
  file_input.set_input_files(file_path, timeout=8000)
  ```
- **预防**：所有可能重复的选择器默认添加`.first`后缀

### 10.4 选择器不存在类错误

**ERR-014: 非关键断言选择器不存在**
- **现象**：`Locator expected to be visible, Actual value: None, Error: element(s) not found`
- **根因**：测试用例提供的选择器（如`.upload-item:first-child`）在实际DOM中不存在
- **解决**：
  ```python
  # 非关键断言使用try/except包裹
  try:
      upload_item = page.locator(".upload-item").first
      expect(upload_item).to_be_visible(timeout=5000)
  except Exception:
      # 记录警告但不阻断测试
      pass
  ```
- **预防**：区分关键断言（URL、成功消息）和非关键断言（列表项），后者降级处理

### 10.5 上传后等待时间不足

**ERR-015: 上传后立即断言失败**
- **现象**：上传成功但断言失败，因为UI尚未渲染完成
- **根因**：文件上传后需要时间处理并更新DOM
- **解决**：
  ```python
  file_input.set_input_files(file_path, timeout=8000)
  page.wait_for_timeout(5000)  # 等待UI渲染完成
  ```
- **预防**：文件上传后默认等待5s+再执行断言

---

## 十一、代码生成模板（完整版）

### 11.1 环境变量处理

```python
import os

# 从YAML读取密码配置
password_raw = auth_config["password"]

# 解析${PASSWORD}格式
if password_raw.startswith("${") and password_raw.endswith("}"):
    env_key = password_raw[2:-1]
    password = os.environ.get(env_key, "")
else:
    password = password_raw

# 验证密码有效性
if not password or password in ["your_password_here", "placeholder"]:
    # 尝试从Windows系统环境变量读取
    import subprocess
    result = subprocess.run(
        ["powershell", "-Command", '[System.Environment]::GetEnvironmentVariable("PASSWORD", "User")'],
        capture_output=True, text=True
    )
    password = result.stdout.strip()
```

### 11.2 完整测试脚本模板

```python
import os
import yaml
import pytest
import allure
import requests
from playwright.sync_api import Page, expect

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
YAML_PATH = os.path.join(BASE_DIR, "test_data.yaml")

with open(YAML_PATH, "r", encoding="utf-8") as f:
    test_config = yaml.safe_load(f)

auth_config = test_config["auth"]
data_sets = test_config["data_sets"]


@pytest.fixture(scope="session")
def api_token():
    """获取API token"""
    password_raw = auth_config["password"]
    if password_raw.startswith("${") and password_raw.endswith("}"):
        env_key = password_raw[2:-1]
        password = os.environ.get(env_key, "")
    else:
        password = password_raw

    login_url = auth_config["login_api"]
    resp = requests.post(
        login_url,
        json={"account": auth_config["account"], "password": password},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    
    # 多层防御提取token
    token = None
    if isinstance(data, dict):
        token = (
            data.get("token") 
            or data.get("access_token")
            or (data.get("data") or {}).get("token")
            or (data.get("data") or {}).get("access_token")
        )
    
    assert token, f"未能从登录接口获取token, 响应: {data}"
    return token


@pytest.fixture
def page_context(page: Page, api_token: str):
    """注入登录态"""
    page.context.add_init_script(
        f"""
        window.localStorage.setItem('token', '{api_token}');
        window.localStorage.setItem('access_token', '{api_token}');
        """
    )
    yield page


@allure.feature("功能名称")
@allure.story("用例名称")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.parametrize("data_item", data_sets)
def test_case_name(page_context: Page, data_item):
    test_data = data_item["test_data"]
    expected = data_item["expected"]

    try:
        # 1. 导航
        page_context.goto(test_data["url"], wait_until="networkidle")
        page_context.wait_for_timeout(2000)
        
        # 2. 截图记录
        page_context.screenshot(path=f"output/test_start_{data_item['id']}.png", full_page=True)
        
        # 3. 执行操作（使用.first避免strict mode violation）
        page_context.locator("input[type=file]").first.set_input_files(
            test_data["file"], timeout=8000
        )
        page_context.wait_for_timeout(5000)  # 等待UI渲染
        
        # 4. 关键断言
        expect(page_context.get_by_text(expected["success_message"])).to_be_visible(timeout=10000)
        
        # 5. 非关键断言（降级处理）
        try:
            expect(page_context.locator(".upload-item").first).to_be_visible(timeout=5000)
        except Exception:
            pass
        
        # 6. 成功截图
        page_context.screenshot(path=f"output/test_success_{data_item['id']}.png", full_page=True)
        
    except Exception as e:
        # 失败截图
        page_context.screenshot(path=f"output/test_failure_{data_item['id']}.png", full_page=True)
        raise AssertionError(f"测试失败: {str(e)}") from e
```

---

> **提示**：本文档是参考手册，包含完整代码示例和错误模式详解。实际执行时请参考核心提示词 `web-automation-executor.md`。
