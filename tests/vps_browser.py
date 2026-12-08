"""Exercise the VPS administration form against the running CI installation."""
import sys
from http.cookiejar import MozillaCookieJar

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


def main(cookie_file):
    jar = MozillaCookieJar(cookie_file)
    jar.load(ignore_discard=True, ignore_expires=True)
    session = next(cookie for cookie in jar if cookie.name == 'sc_session')
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--window-size=1280,900')
    with webdriver.Chrome(options=options) as browser:
        browser.get('http://127.0.0.1:9232/healthz')
        browser.add_cookie({'name': session.name, 'value': session.value, 'path': '/'})
        browser.get('http://127.0.0.1:9232/?view=website')
        wait = WebDriverWait(browser, 30)
        label = (By.XPATH, "//label[normalize-space()='Публичный IPv4 сервера']")
        def address(driver):
            return driver.find_element(By.ID, driver.find_element(*label).get_attribute('for'))
        field = wait.until(address)
        field.clear()
        field.send_keys('8.8.8.8')
        apply = browser.find_element(By.XPATH, "//button[normalize-space()='Применить маршруты']")
        apply.click()
        wait.until(lambda driver: 'Маршруты сохранены' in driver.find_element(By.TAG_NAME, 'body').text)
        browser.refresh()
        wait.until(lambda driver: address(driver).get_attribute('value') == '8.8.8.8')
        wait.until(lambda driver: driver.find_element(By.XPATH, "//*[text()='Сайт не опубликован']").is_displayed())
        assert not browser.find_elements(By.LINK_TEXT, 'Открыть сайт ↗')


if __name__ == '__main__':
    main(sys.argv[1])
