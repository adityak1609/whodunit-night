"""Play through ten independent browser sessions. Run python -m tests.browser_game."""

import os
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from run import listen


def click(page, name):
    page.locator(f'[data-action="{name}"]').first.click()


def no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def deduce(page):
    rows = page.locator("tbody tr").all()
    target = rows[0].locator("td").all_text_contents()[1:]
    matches = []
    for i, row in enumerate(rows[1:]):
        values = row.locator("td").all_text_contents()[1:]
        if all(v in options.split(" / ") for v, options in zip(target, values)):
            matches.append(i)
    assert len(matches) == 1
    return matches[0]


def share_all(page):
    while page.locator(".clue").count():
        before = page.locator(".clue").count()
        click(page, "share")
        expect(page.locator(".clue")).to_have_count(before - 1)


def play(browser, origin):
    errors, pages = [], []
    for i in range(10):
        page = browser.new_page(viewport={"width": 1366 if i == 0 else 390, "height": 844},
                                reduced_motion="reduce")
        page.on("pageerror", lambda err: errors.append(err))
        page.set_default_timeout(8000)
        page.goto(origin + ("" if i == 0 else "?room=" + code))
        if not i:
            click(page, "host")
        page.fill('[name="name"]', "Guest " + str(i))
        page.fill('[name="city"]', ["Delhi", "London", "Mumbai", "Pune"][i % 4])
        page.click('button[type="submit"]')
        code = page.locator(".room-code").inner_text()
        no_overflow(page)
        pages.append(page)

    host = pages[0]
    expect(host.locator(".list li")).to_have_count(10)
    click(host, "start")
    roles = [p.locator(".dossier h3").inner_text() for p in pages]
    assert len(set(roles)) == 10
    pages[2].reload()
    expect(pages[2].locator(".dossier h3")).to_have_text(roles[2])
    for act in range(3):
        if act == 1:
            click(host, "guests")
            host.locator('[data-action="confirm-cover"][data-seat="5"]').click()
            click(host, "cover")
            expect(pages.pop(5).locator(".hero")).to_be_visible()
            for page in pages:
                expect(page.locator(".notice")).to_be_visible()
        for page in pages:
            page.wait_for_selector(".clue")
            no_overflow(page)
            share_all(page)
        click(host, "next")
    host.wait_for_selector(".voting")
    answer = deduce(host)
    for page in pages:
        page.wait_for_selector(".voting")
        no_overflow(page)
        page.locator('[data-action="select"]').nth(answer).click()
        click(page, "vote")
    for page in pages:
        expect(page.locator(".result")).to_contain_text("9 of 9")
        no_overflow(page)
    click(host, "exit")
    click(host, "demo")
    click(host, "simulate")
    click(host, "cover")
    expect(host.locator(".clue")).to_have_count(2)
    for _ in range(3):
        host.wait_for_selector(".clue")
        share_all(host)
        click(host, "next")
    host.wait_for_selector(".voting")
    host.locator('[data-action="select"]').nth(deduce(host)).click()
    click(host, "vote")
    expect(host.locator(".result")).to_contain_text("You cracked the case")
    assert not errors, errors
    print("Passed ten browsers, reconnect, dropout, public deduction, vote, verdict and solo demo.")


if __name__ == "__main__":
    with listen("127.0.0.1", 0) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"), headless=True)
            play(browser, f"http://127.0.0.1:{server.socket.getsockname()[1]}/")
            browser.close()
        finally:
            server.shutdown()
