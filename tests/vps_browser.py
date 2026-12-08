"""Exercise the VPS administration form against the running CI installation."""
import sys
from http.cookiejar import MozillaCookieJar
from pathlib import Path
from selenium.webdriver.common.keys import Keys

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


def check_landing(browser):
    shots = Path('artifacts/landing')
    shots.mkdir(parents=True, exist_ok=True)
    browser.get('https://site.localhost/')
    select = lambda kind: browser.find_element(By.ID, 'choose-' + kind)
    panel = lambda kind: browser.find_element(By.ID, 'bench-' + kind)
    wait = WebDriverWait(browser, 15)
    wait.until(lambda _: select('mobile').get_attribute('aria-selected') == 'true')
    wait.until(lambda _: browser.execute_script('return document.fonts.status === "loaded" && document.querySelector("#bench-mobile .port-socket").offsetWidth > 0'))
    assert browser.execute_script("""
        const title = document.querySelector('#bench-mobile h2');
        const range = document.createRange();
        range.setStart(title.firstChild, 3);
        range.setEnd(title.firstChild, title.textContent.length);
        return range.getClientRects().length === 1 && title.scrollWidth <= title.clientWidth + 1;
    """)
    wait.until(lambda _: browser.execute_script("return document.getAnimations().every(a => !a.effect.target.closest('.bench-panel') || a.playState !== 'running')"))
    browser.save_screenshot(str(shots / 'desktop.png'))
    select('mobile').send_keys(Keys.ARROW_RIGHT)
    assert panel('printing').is_displayed() and not panel('mobile').is_displayed()
    slider = panel('printing').find_element(By.CSS_SELECTOR, 'input[type=range]')
    slider.send_keys(Keys.ARROW_RIGHT)
    assert slider.get_property('value') == '51'
    select('refills').click()
    action = panel('refills').find_element(By.CSS_SELECTOR, '.bench-action')
    assert action.get_attribute('data-price-jump') == 'cartridge'
    action.click()
    assert browser.find_element(By.CSS_SELECTOR, '[data-price-group][data-category="cartridge"]').get_property('open')
    browser.get('https://site.localhost/#devices')
    directory_link = browser.find_element(By.ID, 'showcase-tab-printing')
    browser.execute_script("arguments[0].scrollIntoView({block:'center',behavior:'instant'})", directory_link)
    directory_link.click()
    assert browser.find_element(By.ID, 'showcase-panel-printing').is_displayed()
    assert not browser.find_element(By.ID, 'showcase-panel-computers').is_displayed()
    browser.refresh()
    wait.until(lambda _: browser.find_element(By.ID, 'showcase-tab-printing').get_attribute('aria-current') == 'location')
    browser.execute_script("document.getElementById('devices').scrollIntoView({behavior:'instant'})")
    wait.until(lambda _: browser.find_element(By.CSS_SELECTOR, '#devices .section-heading').get_attribute('class').find('is-visible') >= 0)
    browser.save_screenshot(str(shots / 'services.png'))
    browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width':390, 'height':844, 'deviceScaleFactor':1, 'mobile':True})
    browser.execute_cdp_cmd('Emulation.setTouchEmulationEnabled', {'enabled':True})
    browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features':[{'name':'prefers-reduced-motion','value':'reduce'}]})
    try:
        browser.get('https://site.localhost/')
        target = wait.until(lambda _: select('printing'))
        point = browser.execute_script('const r=arguments[0].getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}', target)
        browser.execute_cdp_cmd('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[point]})
        browser.execute_cdp_cmd('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
        wait.until(lambda _: panel('printing').is_displayed())
        assert browser.execute_script('return document.documentElement.scrollWidth <= innerWidth')
        assert browser.execute_script('return getComputedStyle(document.querySelector("#bench-printing .bench-figure")).animationName') == 'none'
        browser.save_screenshot(str(shots / 'mobile.png'))
    finally:
        browser.execute_cdp_cmd('Emulation.clearDeviceMetricsOverride', {})
        browser.execute_cdp_cmd('Emulation.setTouchEmulationEnabled', {'enabled':False})
        browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features':[]})


def main(cookie_file):
    jar = MozillaCookieJar(cookie_file)
    jar.load(ignore_discard=True, ignore_expires=True)
    session = next(cookie for cookie in jar if cookie.name == 'sc_session')
    options = webdriver.ChromeOptions()
    options.accept_insecure_certs = True
    options.add_argument('--headless=new')
    options.add_argument('--window-size=1280,900')
    with webdriver.Chrome(options=options) as browser:
        check_landing(browser)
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
