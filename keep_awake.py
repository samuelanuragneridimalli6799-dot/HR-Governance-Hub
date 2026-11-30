"""Open the Streamlit app in headless Chrome, click the wake-up button if it is shown,
and stay long enough for the app to load (so it counts as real traffic)."""
import os
import sys
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

URL = os.environ["APP_URL"]

opts = Options()
for a in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,900"):
    opts.add_argument(a)
driver = webdriver.Chrome(options=opts)
try:
    driver.get(URL)
    time.sleep(15)
    buttons = driver.find_elements(By.XPATH, "//button[contains(., 'get this app back up')]")
    if buttons:
        print("App was asleep: clicking the wake-up button")
        buttons[0].click()
        time.sleep(60)
    else:
        print("App was already awake")
    # the app renders inside the page; confirm something loaded and keep the session open briefly
    time.sleep(20)
    print("Page title:", driver.title)
    body = driver.find_element(By.TAG_NAME, "body").text
    if "gone to sleep" in body.lower():
        print("App still showing the sleep screen")
        sys.exit(1)
    print("Done")
finally:
    driver.quit()
