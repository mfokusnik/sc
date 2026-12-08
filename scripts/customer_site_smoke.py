"""Validate real customer journeys at port 9233 on desktop, phone and without JavaScript."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL='http://127.0.0.1:9233/'
def main():
    target=Path('artifacts/customer-site')
    target.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in (320,375,768,1440):
            page=browser.new_page(viewport={'width':width,'height':900},reduced_motion='reduce')
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(URL,wait_until='networkidle')
            expect(page.locator('h1')).to_be_visible()
            assert page.locator('.service-chapter').count()>=6
            expect(page.locator('[data-showcase-tab="printing"]')).to_be_visible()
            expect(page.locator('[data-showcase-tab="refills"]')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),width
            assert page.evaluate("document.querySelector('main').scrollWidth <= window.innerWidth"),width
            expect(page.locator('[data-price-group][open]')).to_have_count(0)
            page.screenshot(path=str(target/f'landing-{width}.png'),full_page=True)
            page.locator('[data-showcase-tab="printing"]').click()
            expect(page.locator('[data-showcase-panel="printing"]')).to_be_visible()
            page.locator('[data-price-jump="printer"]').click()
            expect(page.locator('[data-price-group][data-category="printer"][open]')).to_be_visible()
            expect(page.locator('[data-price-group][data-category="cartridge"]')).to_be_hidden()
            page.locator('[data-price-filter="cartridge"]').click()
            expect(page.locator('[data-price-group][data-category="cartridge"][open]')).to_be_visible()
            page.locator('#price-search').fill('CE 285-A')
            expect(page.locator('[data-price-row]:visible')).to_have_count(1)
            expect(page.locator('[data-price-row]:visible')).to_contain_text('CE285A')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),width
            assert not errors,errors
            page.screenshot(path=str(target/f'prices-{width}.png'),full_page=True)
            page.locator('[data-price-reset]').click()
            expect(page.locator('#price-search')).to_have_value('')
            expect(page.locator('[data-price-group][open]')).to_have_count(0)
            page.close()
        # Also exercise real motion, not just the reduced-motion layout.
        page=browser.new_page(viewport={'width':1440,'height':900},reduced_motion='no-preference')
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(URL,wait_until='networkidle')
        page.locator('[data-showcase-panel="printing"] .chapter-visual').scroll_into_view_if_needed()
        expect(page.locator('[data-showcase-panel="printing"] [data-scene]')).to_have_class('chapter-visual scene-in-view')
        page.wait_for_function("document.querySelector('[data-reading-progress]').style.transform !== 'scaleX(0)'")
        assert not errors,errors
        page.screenshot(path=str(target/'motion-printing.png'))
        page.close()
        page=browser.new_page(viewport={'width':375,'height':900},java_script_enabled=False)
        page.goto(URL)
        expect(page.locator('[data-showcase-panel="printing"]')).to_be_visible()
        expect(page.locator('[data-showcase-panel="refills"]')).to_be_visible()
        page.locator('[data-price-group][data-category="cartridge"] summary').click()
        expect(page.locator('[data-price-group][data-category="cartridge"] [data-price-row]').first).to_be_visible()
        page.close()
        browser.close()

if __name__=='__main__':main()
