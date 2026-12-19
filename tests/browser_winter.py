"""Exercise the extra cases from the UI, without reading the server's answer."""
from threading import Thread
import json
from playwright.sync_api import expect, sync_playwright
from run import listen
from tests.browser_game import click, share_all, link_records, seal_theory, predict, deduce, no_overflow


def winter(browser,origin):
    errors=[]
    page=browser.new_page(viewport={"width":390,"height":850},reduced_motion="reduce")
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.set_default_timeout(9000)
    page.goto(origin)
    for venue in ("express","lodge"):
        click(page,"cases")
        page.locator('[data-venue="'+venue+'"]').click()
        page.wait_for_selector(".cutaway")
        no_overflow(page)
        click(page,"room")
        click(page,"inspect")
        ans="Short" if venue=="express" else "2"
        page.locator(f'[data-action="unlock"][data-value="{ans}"]').click()
        expect(page.locator(".zoom~.tip")).to_be_visible()
        click(page,"close")
        click(page,"power")
        click(page,"offer")
        expect(page.locator('[data-action="offer"]')).to_have_count(0)
        click(page,"close")
        for i in range(3):
            page.wait_for_selector(".clue")
            share_all(page)
            click(page,"interview")
            page.locator(".suggestions button").first.click()
            expect(page.locator(".thread")).to_contain_text("House script")
            page.get_by_text("Tell me more",exact=True).click()
            expect(page.locator(".thread small")).to_have_count(2)
            click(page,"close")
            if page.locator('[data-action="tune"]').count():
                click(page,"tune")
            if i<2:
                link_records(page)
            click(page,"next")
            if i<2:
                predict([page],i)
        seal_theory(page)
        page.locator('[data-action="select"]').nth(deduce(page)).click()
        click(page,"vote")
        click(page,"reveal")
        expect(page.locator(".result")).to_contain_text("You cracked the case")
        no_overflow(page)
        click(page,"exit")
        print("Completed",venue,flush=True)
    assert not errors,errors


def survey(browser,origin):
    """Local simulated responses only. This isolated room is discarded on shutdown."""
    people=[]
    for i in range(4):
        page=browser.new_page(viewport={"width":390,"height":850},reduced_motion="reduce")
        page.set_default_timeout(10000)
        page.goto(origin if not i else origin+"?room="+code)
        if not i:
            click(page,"host")
        page.fill('[name="name"]',f"Test {i}")
        page.click("button[type=submit]")
        code=page.locator(".room-code").inner_text()
        people.append(page)
    host=people[0]
    host.locator('[data-action="venue"][data-venue="express"]').click()
    expect(people[1].locator(".invite")).to_contain_text("Aurora Express")
    click(host,"study")
    expect(people[1].locator(".invite")).to_contain_text("Optional reactions")
    click(host,"start")
    click(host,"react")
    expect(host.locator('[data-action="react"]').first).to_have_attribute("aria-pressed","true")
    for i in range(3):
        for p in people:
            p.wait_for_selector(".clue")
            share_all(p)
        if i<2:
            link_records(host)
        click(host,"next")
        if i<2:
            predict(people,i)
    for p in people:
        seal_theory(p)
        p.locator('[data-action="select"]').nth(deduce(p)).click()
        click(p,"vote")
    click(host,"reveal")
    for p in people[1:]:
        click(p,"feedback")
        p.select_option('[name="fun"]',"4")
        p.select_option('[name="clarity"]',"4")
        p.check('[name="share"]')
        p.click('#feedback-form button')
        expect(p.locator("#feedback-form")).not_to_be_visible()
    with host.expect_download() as report:
        click(host,"report")
    body=json.loads(report.value.path().read_text("utf-8"))
    assert body["responses"]==3 and body["reactions"][0]=={"Surprised":1}
    click(people[1],"withdraw")
    expect(host.locator('[data-action="report"]')).to_have_count(0)
    print("Playtest consent, export and withdrawal passed with simulated participants")


if __name__=="__main__":
    with listen("127.0.0.1",0) as server, sync_playwright() as p:
        Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="chrome",headless=True)
        try:
            winter(browser,f"http://127.0.0.1:{server.socket.getsockname()[1]}/")
            survey(browser,f"http://127.0.0.1:{server.socket.getsockname()[1]}/")
        finally:
            browser.close()
            server.shutdown()
