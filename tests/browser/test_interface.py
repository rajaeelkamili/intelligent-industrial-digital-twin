import re

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect


def open_plant(page, server, screen=""):
    page.request.post(f"{server}/api/reset")
    page.goto(f"{server}/{screen}")
    expect(page.locator("#link")).to_contain_text("Live")


def wait_for_estimates(page):
    """After a reset, the models need 30 readings: half a minute."""
    expect(page.locator(".rotor .left", has_text=re.compile(r"\d (h|days) left"))).to_have_count(4, timeout=45_000)


def test_dragging_a_rotor_asks_what_if_and_leaves_the_plant_alone(page, server):
    open_plant(page, server)
    rotor = page.locator(".rotor", has_text="Generator-D")
    box = rotor.locator("svg").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 150, y - 150, steps=8)
    page.mouse.up()
    expect(page.locator("#machine")).to_have_text("Generator-D, what if")
    expect(rotor).to_have_class(re.compile("touching"))
    expect(page.locator("#advice")).to_contain_text("Operating limit exceeded")
    live = page.request.get(f"{server}/api/snapshot").json()["Generator-D"]
    assert live["reading"]["vibration"] < 6
    page.get_by_role("button", name="Back to live").click()
    expect(page.locator("#machine")).to_have_text("Generator-D")
    expect(page.locator("#dtOut")).to_have_text("0.0 °C")


def test_the_keyboard_does_the_same(page, server):
    open_plant(page, server)
    page.locator(".rotor", has_text="Pump-A").press("Enter")
    page.get_by_label("Temperature").press("End")
    expect(page.locator("#machine")).to_have_text("Pump-A, what if")
    expect(page.locator(".rotor", has_text="Pump-A")).to_have_class(re.compile("touching"))
    page.get_by_role("button", name="Overload").click()
    expect(page.locator("#facts")).to_contain_text(re.compile(r"power 2\d"))


def test_going_back_in_time_and_stops(page, server):
    open_plant(page, server)
    wait_for_estimates(page)

    past = page.get_by_label("Go back in time")
    past.focus()
    for _ in range(5):
        past.press("ArrowLeft")
    expect(page.locator("#headline")).to_have_text(re.compile(r"^\d+ h ago$"))
    page.get_by_role("button", name="Back to live").click()
    expect(page.locator("#headline")).not_to_contain_text("ago")

    page.get_by_role("link", name="Stops").click()
    expect(page.locator("#stopsHeadline")).to_have_text("No stop is planned")
    page.get_by_role("button", name="Place every stop").click()
    expect(page.locator(".stop:visible")).to_have_count(4)

    stop = page.get_by_role("slider", name="Stop of Compressor-C")
    stop.press("End")
    expect(stop).to_have_attribute("aria-valuetext", re.compile("too late"))
    expect(page.locator("#stopsHeadline")).to_contain_text("too late")
    page.get_by_role("button", name="Cancel the stop of Compressor-C").click()
    expect(stop).to_be_hidden()

    # stopping now repairs the simulated machine: its life starts again
    page.get_by_role("slider", name="Stop of Turbine-B").press("Home")
    expect(page.locator(".stripRow", has_text="Turbine-B")).to_contain_text("measuring")
    page.get_by_role("button", name="Plant").click()
    expect(page.locator("#journal")).to_contain_text("Turbine-B: maintenance done")


def test_dragging_a_stop_saves_it(page, server):
    open_plant(page, server, "#stops")
    page.request.put(f"{server}/api/stops/Pump-A", data={"in_hours": 100})
    stop = page.get_by_role("slider", name="Stop of Pump-A")
    expect(stop).to_be_visible()
    box = stop.bounding_box()
    page.mouse.move(box["x"] + 5, box["y"] + 20)
    page.mouse.down()
    page.mouse.move(box["x"] + 305, box["y"] + 20, steps=6)
    page.wait_for_timeout(1500)  # the live feed must not take the stop back
    page.mouse.up()
    expect(page.locator("#stopsSaid")).to_contain_text("Pump-A stops in")
    page.wait_for_function("fetch('/api/stops').then(r => r.json()).then(s => s.stops['Pump-A'] > 120)")


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_accessible_and_nothing_cut_off(page, server, width, height):
    page.set_viewport_size({"width": width, "height": height})
    open_plant(page, server)
    page.request.post(f"{server}/api/stops/suggest")
    for screen in ("Clearance", "Stops"):
        page.get_by_role("link", name=screen).click()
        assert Axe().run(page).response["violations"] == []
        assert page.evaluate("document.documentElement.scrollWidth") <= width
    page.get_by_role("button", name="Plant").click()
    expect(page.locator("#plant")).to_be_visible()
    assert Axe().run(page).response["violations"] == []


def test_motion_can_be_stopped(page, server):
    open_plant(page, server)
    spin = page.locator(".rotor .spin").first
    expect(spin).to_have_attribute("transform", re.compile("rotate"))
    expect(spin).not_to_have_attribute("transform", spin.get_attribute("transform"))
    page.get_by_role("button", name="Freeze motion").click()
    # let the frame being drawn finish, then watch several more
    frames = "n => new Promise(done => { const next = () => n-- ? requestAnimationFrame(next) : done(); next(); })"
    page.evaluate(frames, 2)
    before = spin.get_attribute("transform")
    page.evaluate(frames, 10)
    assert spin.get_attribute("transform") == before


def test_a_viewer_opens_with_a_key_and_can_only_look(page, locked_server):
    page.goto(locked_server)
    key = page.get_by_label("Access key")
    key.fill("wrong")
    key.press("Enter")
    expect(page.get_by_role("alert")).to_have_text("This key is not recognised.")
    key.fill("viewer-key-for-tests")
    key.press("Enter")
    expect(page.locator("#link")).to_contain_text("Live")
    expect(page.get_by_label("Temperature")).to_be_disabled()
    page.get_by_role("link", name="Stops").click()
    expect(page.get_by_role("button", name="Place every stop")).to_be_hidden()
    expect(page.get_by_role("button", name="Plan", exact=True)).to_have_count(0)
