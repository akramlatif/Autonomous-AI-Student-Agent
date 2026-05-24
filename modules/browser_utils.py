"""
browser_utils.py
─────────────────────────────────────────────────────────────
Shared browser launcher for all Selenium modules.
Supports Microsoft Edge and Google Chrome.
Set "browser" in config.json to "edge" or "chrome".
"""

import logging
from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from webdriver_manager.microsoft import EdgeChromiumDriverManager

logger = logging.getLogger(__name__)


def build_driver(config: dict, headless: bool = False):
    """
    Return a configured Selenium WebDriver.

    Parameters
    ──────────
    config   : loaded config.json dict
    headless : override to run browser invisibly

    Reads config["meeting"]["browser"] → "edge" (default) | "chrome"
    """
    browser = config.get("meeting", {}).get("browser", "edge").lower()

    if browser == "edge":
        return _build_edge(config, headless)
    elif browser == "chrome":
        return _build_chrome(config, headless)
    else:
        logger.warning(f"Unknown browser '{browser}', falling back to Edge.")
        return _build_edge(config, headless)


# ─── Edge ─────────────────────────────────────────────────────────

def _build_edge(config: dict, headless: bool) -> webdriver.Edge:
    options = EdgeOptions()
    # Allow mic/camera access without popup
    options.add_argument("--use-fake-ui-for-media-stream")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-notifications")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    if headless:
        options.add_argument("--headless=new")

    # Apply any additional Edge args from config
    for arg in config.get("meeting", {}).get("browser_args", []):
        options.add_argument(arg)

    # Let Selenium Manager handle the driver installation automatically
    driver  = webdriver.Edge(options=options)

    # Remove navigator.webdriver flag (anti-detection)
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )

    logger.info("Microsoft Edge browser launched.")
    return driver


# ─── Chrome ───────────────────────────────────────────────────────

def _build_chrome(config: dict, headless: bool) -> webdriver.Chrome:
    try:
        import undetected_chromedriver as uc
        options = uc.ChromeOptions()
        options.add_argument("--use-fake-ui-for-media-stream")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        if headless:
            options.add_argument("--headless=new")
        for arg in config.get("meeting", {}).get("browser_args", []):
            options.add_argument(arg)
        driver = uc.Chrome(options=options)
        logger.info("Google Chrome (undetected) browser launched.")
        return driver
    except ImportError:
        logger.warning("undetected-chromedriver not installed, using standard Chrome.")
        from selenium.webdriver.chrome.service import Service as ChromeService
        from webdriver_manager.chrome import ChromeDriverManager
        from selenium.webdriver.chrome.options import Options as ChromeOptions
        opts = ChromeOptions()
        opts.add_argument("--use-fake-ui-for-media-stream")
        opts.add_argument("--start-maximized")
        if headless:
            opts.add_argument("--headless=new")
        svc = ChromeService(ChromeDriverManager().install())
        return webdriver.Chrome(service=svc, options=opts)


def build_edge_with_profile(profile_dir: str, headless: bool = False) -> webdriver.Edge:
    """
    Build an Edge driver with a persistent user profile directory.
    Used by WhatsAppMonitor so QR scan is remembered between runs.
    """
    options = EdgeOptions()
    options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument("--profile-directory=Default")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-notifications")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    if headless:
        options.add_argument("--headless=new")

    driver  = webdriver.Edge(options=options)
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    logger.info(f"Edge launched with profile: {profile_dir}")
    return driver


def build_chrome_with_profile(profile_dir: str, headless: bool = False):
    """
    Build a Chrome (undetected) driver with a persistent profile.
    Used by WhatsAppMonitor as the Chrome fallback.
    """
    try:
        import undetected_chromedriver as uc
        options = uc.ChromeOptions()
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        if headless:
            options.add_argument("--headless=new")
        return uc.Chrome(options=options)
    except ImportError:
        from selenium.webdriver.chrome.service import Service as ChromeService
        from webdriver_manager.chrome import ChromeDriverManager
        from selenium.webdriver.chrome.options import Options as ChromeOptions
        opts = ChromeOptions()
        opts.add_argument(f"--user-data-dir={profile_dir}")
        opts.add_argument("--profile-directory=Default")
        opts.add_argument("--start-maximized")
        if headless:
            opts.add_argument("--headless=new")
        svc = ChromeService(ChromeDriverManager().install())
        return webdriver.Chrome(service=svc, options=opts)
