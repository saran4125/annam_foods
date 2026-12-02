"""Exercise category-only booking validation with the real form and either JS bundle."""
import json
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
html = Path(os.environ['BOOKING_TEST_HTML']).read_text()
html = re.sub(r'<script[^>]+src=[^>]+></script>', '', html)
assets = Path(os.environ.get('BOOKING_ASSETS', root / 'static/js'))
pattern = r'(<script[^>]+id="billing-catalog"[^>]*>)(.*?)(</script>)'
original = json.loads(re.search(pattern, html, re.S).group(2))

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
    for width, height in [(1280, 900), (390, 844)]:
        for same_category in [False, True]:
            catalog = json.loads(json.dumps(original))
            group = {'id': 901, 'name': 'Festival Specials'}
            catalog[0]['separate_order_groups'] = [group] if same_category else []
            catalog[1]['separate_order_groups'] = [group]
            fixture = re.sub(pattern, lambda m: m.group(1) + json.dumps(catalog) + m.group(3), html, flags=re.S)
            page = browser.new_page(viewport={'width': width, 'height': height})
            page.route('**/*', lambda route: route.abort())
            page.set_content(fixture, wait_until='domcontentloaded')
            page.add_style_tag(path=str(root / 'static/css/billing.css'))
            for script in ['billing-selects.js', 'billing.js']:
                page.add_script_tag(path=str(assets / script))
            rows = page.locator('[data-line]')
            if rows.count() < 2:
                page.locator('#add-line').click()
            for index, meal in [(0, 'dinner'), (1, 'snacks')]:
                picker = rows.nth(index).locator('details.b-picker')
                picker.locator('summary').click()
                picker.locator(f'button[data-item-id="{catalog[index]["id"]}"][data-meal="{meal}"]').click()
            page.evaluate("document.getElementById('booking-form').addEventListener('submit',e=>{window.bookingAccepted=!e.defaultPrevented;e.preventDefault();})")
            page.get_by_role('button', name='Save order & review total', exact=False).click()
            assert page.evaluate('window.bookingAccepted') is same_category
            assert page.locator('#id_zone').evaluate('(el)=>el.validationMessage') == ''
            assert page.locator('#summary-delivery').inner_text() == '₹10.00'
            if not same_category:
                assert 'Festival Specials' in page.locator('#minimum-note').inner_text()
                assert page.evaluate('document.activeElement.id') == 'minimum-note'
                # Removing the outside line clears the restriction without changing delivery.
                rows.nth(0).get_by_role('button', name='Remove this item').click()
                page.get_by_role('button', name='Save order & review total', exact=False).click()
                assert page.evaluate('window.bookingAccepted') is True
            page.close()
    browser.close()
print('PASS desktop/mobile: category-only booking allowed, mixed category blocked, removal clears error, delivery unchanged')
