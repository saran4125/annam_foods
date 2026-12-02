"""Check real booking form markup with either PHP/Python booking scripts, locally."""
import os,re,json
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
html=Path(os.environ['BOOKING_TEST_HTML']).read_text()
html=re.sub(r'<script[^>]+src=[^>]+></script>','',html)
assets=Path(os.environ.get('BOOKING_ASSETS',root/'static/js'))
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    for width,height in [(1280,900),(390,844)]:
        page=browser.new_page(viewport={'width':width,'height':height})
        page.route('**/*',lambda route:route.abort())
        page.set_content(html,wait_until='domcontentloaded')
        page.add_style_tag(path=str(root/'static/css/billing.css'))
        page.add_script_tag(path=str(assets/'billing-selects.js'))
        page.add_script_tag(path=str(assets/'billing.js'))
        catalog=json.loads(page.locator('#billing-catalog').text_content())
        dishId,shopId=catalog[0]['id'],catalog[1]['id']
        rows=page.locator('[data-line]')
        def choose(row,meal,item):
            picker=row.locator('details.b-picker');picker.locator('summary').click()
            picker.locator(f'button[data-item-id="{item}"][data-meal="{meal}"]').click()
        # Existing templates start with one line; use the actual add-row control.
        if rows.count()<2:page.locator('#add-line').click()
        choose(rows.nth(0),'dinner',dishId);choose(rows.nth(1),'snacks',shopId)
        assert page.locator('[name=postal_code]').input_value()=='600005'
        assert page.locator('#summary-delivery').inner_text()=='₹10.00'
        assert page.locator('#summary-total').inner_text()=='₹300.00'
        assert page.locator('#minimum-note').inner_text()==''
        assert page.locator('#id_zone').evaluate('(el)=>el.validationMessage')==''
        page.evaluate("document.getElementById('booking-form').addEventListener('submit',e=>{window.bookingAccepted=!e.defaultPrevented;e.preventDefault();})")
        page.get_by_role('button',name='Save order & review total',exact=False).click()
        assert page.evaluate('window.bookingAccepted') is True
        choose(rows.nth(1),'lunch',dishId)
        page.get_by_role('button',name='Save order & review total',exact=False).click()
        assert page.evaluate('window.bookingAccepted') is False
        assert page.evaluate('document.activeElement.id')=='minimum-note'
        assert page.locator('#id_zone').evaluate('(el)=>el.validationMessage')==''
        assert 'Breakfast or Lunch' in page.locator('#minimum-note').inner_text()
        choose(rows.nth(1),'snacks',shopId)
        page.get_by_role('button',name='Save order & review total',exact=False).click()
        assert page.evaluate('window.bookingAccepted') is True
        page.close()
    browser.close()
print('PASS desktop/mobile Dinner+shop submits with pincode fee; Dinner+Lunch focuses combination message; correction clears error')
