"""Play through ten independent browser sessions. Run python -m tests.browser_game."""

import os
import re
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from run import listen


def click(page, name):
    page.locator(f'[data-action="{name}"]').first.click()


def no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def link_answer(page):
    """Answer using the two visible records only, just as a player would."""
    page.wait_for_selector(".choices")
    first, second = page.locator(".pair article p").all_text_contents()
    choices = page.locator(".choices button").all_text_contents()
    if "Amber" in choices:
        first_light=next(v for v in choices if v in first)
        answer=choices[(choices.index(first_light)+int(second[-1]))%3]
    elif "HLH" in choices:
        answer=next(v for v in choices if v[0]==first[-2] and
                    sum(a!=b for a,b in zip(v,v[1:]))==int(second[-1]))
    elif "6 kg" in choices:
        answer=str(int(re.search(r"\d+",first).group())-int(re.search(r"\d+",second).group()))+" kg"
    elif "Bar 2" in choices:
        answer=first.split()[-1]+" "+second[-1]
    elif "Violet" in choices:
        dyes={first.split()[-1],second.split()[-1]}
        answer="Orange" if "Blue" not in dyes else "Green" if "Red" not in dyes else "Violet"
    elif "Pine" in choices:
        answer=next(v for v in choices if v in first and v in second)
    elif "Fox" in choices:
        patterns = re.findall("Fox|Owl|Stag", second)
        left = "left" in first
        if "right to left" in second:
            patterns.reverse()
        answer = patterns[-1 if left else 0]
    elif "Sun" in choices:
        door = re.search("Library|Atrium|Gallery", first).group()
        answer = re.search(door + " = (Sun|Moon|Star)", second).group(1)
    else:
        mins = re.search(r"(\d+) minutes slow", second)
        offset = int(mins.group(1)) if mins else 60 - int(re.search(r"11:(\d+)",second).group(1))
        answer = f"23:{(59 if '23:59' in first else 60) - offset}"
    return answer


def link_records(page):
    answer = link_answer(page)
    page.locator(f'[data-action="deduce"][data-value="{answer}"]').click()
    page.wait_for_selector(".matched")


def deduce(page):
    rows = page.locator("tbody tr").all()
    target = [s.removesuffix(" ?") for s in rows[0].locator("td").all_text_contents()[1:]]
    matches = []
    for i, row in enumerate(rows[1:]):
        values = row.locator("td").all_text_contents()[1:]
        if all((any(not photo.endswith(v[2:]) for photo in options.split(" / ")) if v.startswith("≠ ")
                else v in options.split(" / ")) for v, options in zip(target, values)):
            matches.append(i)
    assert len(matches) == 1
    return matches[0]


def synchronize(pages):
    holders = [p for p in pages if p.locator(".clock-lock").count()]
    if not holders:
        return
    assert len(holders) == 2
    notes = [p.locator(".clue:has(.clock-lock) .enclosure").inner_text() for p in holders]
    for page, other in zip(holders, reversed(notes)):
        if "23:59" in other or "00:00" in other:
            setting = re.search("23:59|00:00",other).group()
        else:
            setting = "2 min" if "2 minutes" in other or "11:58" in other else "3 min"
        page.locator(f'[data-setting="{setting}"]').click()
        expect(page.locator(".clock-lock")).to_have_count(0)


def share_all(page):
    while page.locator(".clue").count():
        before = page.locator(".clue").count()
        click(page, "share")
        expect(page.locator(".clue")).to_have_count(before - 1)


def predict(pages, act, screen=None):
    host = pages[0]
    for i, page in enumerate(pages):
        page.wait_for_selector(".poll")
        page.locator('[data-action="predict"]').nth((act + i%2) % 3).click()
        no_overflow(page)
    host.wait_for_selector(".debate-grid")
    click(host,"floor")
    expect(host.locator("#floor-time")).to_contain_text("s")
    click(pages[-1],"challenge-menu")
    click(pages[-1],"challenge")
    expect(host.locator(".chair .tip")).to_contain_text("Challenge")
    if screen:
        expect(screen.locator(".chair .tip")).to_contain_text("Challenge")
        no_overflow(screen)
    for page in pages:
        no_overflow(page)
    click(host,"continue")


def seal_theory(page):
    answer = link_answer(page)
    page.locator(f'[data-action="theory"][data-value="{answer}"]').click()
    expect(page.locator(".target")).to_contain_text(answer)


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
    click(host,"display")
    with host.context.expect_page() as popup:
        host.locator(".launch").click()
    screen = popup.value
    screen.on("pageerror", lambda err: errors.append(err))
    expect(screen.locator(".big-code")).to_have_text(code)
    assert "#" not in screen.url
    click(host,"close")
    host.locator('[data-mode="deception"]').click()
    expect(pages[1].locator(".modes")).to_contain_text("Deception")
    click(host, "clock")
    click(host, "practice")
    expect(pages[1].locator(".clock-bar")).to_be_visible()
    click(host, "start")
    roles = [p.locator(".dossier h3").inner_text() for p in pages]
    expect(screen.locator(".ledger")).to_be_visible()
    expect(screen.locator(".dossier")).to_have_count(0)
    screen.reload()
    expect(screen.locator(".ledger")).to_be_visible()
    assert len(set(roles)) == 10
    click(host, "secret")
    click(host, "mission")
    expect(host.locator('[data-action="mission"]')).to_contain_text("completed")
    click(host, "intro")
    click(host, "introduce")
    expect(host.locator("#modal")).not_to_be_visible()
    click(host, "interview")
    host.fill('[name="question"]', 'Can I have a hint?')
    host.click('#interview-form button')
    expect(host.locator(".thread")).to_contain_text("House script")
    click(host, "close")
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
            click(host, "understudy")
            expect(host.locator(".witness-sub")).to_contain_text("Understudy")
            click(host, "close")
        for page in pages:
            page.wait_for_selector(".clue")
        synchronize(pages)
        for page in pages:
            no_overflow(page)
            share_all(page)
        if act == 0:
            for page in pages:
                if not page.locator(".directive").count():
                    click(page,"secret")
            killers = [page for page in pages if page.locator(".villain").count()]
            assert len(killers) == 1
            click(killers[0],"tip-menu")
            click(killers[0],"tip")
            expect(host.locator(".tip")).to_contain_text("Anonymous tip")
        if act < 2:
            link_records(host)
        click(host, "next")
        if act < 2:
            expect(screen.locator(".waiting")).to_be_visible()
            predict(pages, act, screen)
    host.wait_for_selector(".voting")
    seal_theory(host)
    answer = deduce(host)
    host.locator(".honours summary").click()
    host.select_option('[data-award="0"]', '1')
    for page in pages:
        page.wait_for_selector(".voting")
        if page != host:
            seal_theory(page)
        no_overflow(page)
        page.locator('[data-action="select"]').nth(answer).click()
        click(page, "vote")
    host.wait_for_selector(".curtain")
    expect(screen.locator(".curtain")).to_be_visible()
    click(host,"reveal")
    expect(screen.locator(".finale h2")).to_have_text(host.locator(".result h2").inner_text())
    expect(screen.locator(".trend")).to_be_visible()
    no_overflow(screen)
    click(host,"guests")
    click(host,"display")
    click(host,"resetScreen")
    expect(screen.locator("h2")).to_contain_text("disconnected")
    screen.close()
    for page in pages:
        expect(page.locator(".result")).to_contain_text("9 of 9")
        no_overflow(page)
    expect(host.locator(".trophies")).to_contain_text("Master of Deception")
    host.locator(".link-test summary").first.click()
    host.locator("[data-proof='0L0']").uncheck()
    assert not host.locator(".survivors").inner_text().startswith("1 possible")
    click(host,"all-clues")
    expect(host.locator(".survivors")).to_contain_text("1 possible")
    click(host, "wish")
    host.fill('[name="wish"]', "Another mystery!")
    host.click('#wish-form button')
    expect(pages[1].locator(".wishes")).to_contain_text("Another mystery!")
    with host.expect_download() as dl:
        click(host, "postcard")
    assert dl.value.path().stat().st_size > 50000
    click(host, "exit")
    click(host, "demo")
    click(host, "simulate")
    click(host, "cover")
    expect(host.locator(".clue")).to_have_count(2)
    for _ in range(3):
        host.wait_for_selector(".clue")
        share_all(host)
        if _ < 2:
            link_records(host)
        click(host, "next")
        if _ < 2:
            predict([host], _)
    host.wait_for_selector(".voting")
    seal_theory(host)
    host.locator('[data-action="select"]').nth(deduce(host)).click()
    click(host, "vote")
    expect(host.locator(".result")).to_contain_text("You cracked the case", timeout=12000)
    click(host, "exit")
    click(host, "bluff-demo")
    click(host, "secret")
    expect(host.locator(".villain")).to_contain_text("You killed Vale")
    assert not errors, errors
    print("Passed ten players, read-only display, reconnect, two-phone clock, dropout, tip, "
          "two debates, private deduction, reveal, revocation and both solo modes.")


if __name__ == "__main__":
    with listen("127.0.0.1", 0) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"), headless=True)
            play(browser, f"http://127.0.0.1:{server.socket.getsockname()[1]}/")
            browser.close()
        finally:
            server.shutdown()
