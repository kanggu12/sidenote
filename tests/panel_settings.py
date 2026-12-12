"""The settings sheet: what its controls look like, whether the dropdowns belong to the panel, and what typing into its
box of words (Skip windows) does.

    .venv-panel/bin/python tests/panel_settings.py [--shots]

Seeds the real settings message (written straight out of server/settings.py into the output folder,
so the fixture is the server's own output: tests/support.py), opens the sheet, and reports every
control in it: what kind it is, its box, and the colours it is actually drawn with. A native
`<select>` is drawn by the operating system, so it ignores the panel's own surfaces and opens a list
in the system's font: this is what says whether any are left.

With --shots it also writes settings-*.png into shots/ of the output folder (SIDENOTE_TEST_OUT).
"""
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import support  # tests/support.py: the output folder, the settings message, a fresh copy of the panel

HERE = Path(__file__).resolve().parent     # tests/
ROOT = HERE.parent                         # the repository
STATIC = support.out("panelstatic")        # the copy of panel/ that is served
OUT = support.out("shots")                 # the screenshots, with --shots
SHOTS = "--shots" in sys.argv
PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ok {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}{(': ' + detail) if detail else ''}")


# The settings sheet at rest: a section's pane slides in when it is shown (index.html, pane-in, 0.18 s), and a list placed
# against a control still moving is closed as soon as anything scrolls (app.js, comboWhere). A fixed wait after a tab was
# too short under load. Its animations are waited for, two seconds at most
SETTLE = """async () => { await Promise.race([new Promise((r) => setTimeout(r, 2000)),
    Promise.all(document.getAnimations().filter((a) => a.effect?.target?.closest?.('#settings'))
      .map((a) => a.finished.catch(() => null)))]); }"""


def main():
    from playwright.sync_api import sync_playwright
    msg = support.settings_message()           # written by the server's own code, in the server's interpreter (PY)
    OUT.mkdir(parents=True, exist_ok=True)
    support.need_vendor(ROOT / "panel")
    support.panel_copy(STATIC)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(STATIC)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1500, "height": 950}, locale=support.LOCALE)
        # The panel keeps trying to reconnect, and every failure redraws the sheet, which would pull
        # an open dropdown out from under the click this is about. A socket that never finishes
        # connecting leaves the page alone without pretending anything is connected.
        pg.add_init_script("window.WebSocket = function () { this.close = function () {}; "
                           "this.send = function () {}; this.readyState = 0; };")
        pg.goto(url)
        pg.wait_for_timeout(400)
        # the controls are disabled while there is no live connection, and a disabled control says
        # nothing about how it looks when it can be used: tell the page the socket is up, the way
        # the real one does, before the sheet is drawn
        pg.evaluate("() => { wsState = 'up'; }")
        pg.evaluate("(m) => window.handle(m)", msg)
        pg.evaluate("() => document.getElementById('open-settings').click()")
        pg.wait_for_timeout(500)

        # every section, not only the one the sheet opens on: the dropdowns are spread across them
        secs = pg.evaluate("""() => [...document.querySelectorAll('#settings .set-tab')].map(t => t.dataset.sec)""")
        seen = []
        for sec in secs:
            pg.evaluate("(s) => document.querySelector(`#settings [data-sec=\"${s}\"]`).click()", sec)
            pg.wait_for_timeout(120)
            seen += [dict(r, sec=sec) for r in pg.evaluate("""() => [...document.querySelectorAll('#settings select, #settings .combo')]
                .map(e => ({tag: e.tagName.toLowerCase(), key: e.dataset.combo || e.dataset.set || '',
                            n: e.querySelectorAll('li, option').length}))""")]
        print("  dropdowns across the sheet:")
        for r in seen:
            print(f"     {r['sec']:<9} {r['key']:<20} {r['tag']:<7} {r['n']} rows")
        check("none of them is a native dropdown", not [r for r in seen if r["tag"] == "select"],
              ", ".join(r["key"] for r in seen if r["tag"] == "select"))
        # back to the section the sheet opens on, and to the one with the longest list for the shot
        longest = max(seen, key=lambda r: r["n"]) if seen else None
        pg.evaluate("(s) => document.querySelector(`#settings [data-sec=\"${s}\"]`).click()",
                    longest["sec"] if longest else secs[0])
        pg.wait_for_timeout(150)

        rows = pg.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('#settings select, #settings .seg, #settings input, #settings .combo')) {
              const r = el.getBoundingClientRect();
              const cs = getComputedStyle(el);
              out.push({tag: el.tagName.toLowerCase(), cls: el.className?.toString?.().slice(0, 24) || '',
                        key: el.dataset?.set || el.closest('.set-row')?.querySelector('[data-set]')?.dataset?.set || '',
                        w: Math.round(r.width), h: Math.round(r.height),
                        bg: cs.backgroundColor, color: cs.color, border: cs.borderTopWidth + ' ' + cs.borderTopColor,
                        radius: cs.borderTopLeftRadius, font: cs.fontFamily.split(',')[0]});
            }
            return out;
        }""")
        kinds = {}
        for r in rows:
            kinds[r["tag"]] = kinds.get(r["tag"], 0) + 1
        print("  controls in the sheet:", ", ".join(f"{k} x{v}" for k, v in sorted(kinds.items())))
        for r in rows:
            if r["tag"] == "select" or "combo" in r["cls"]:
                print(f"     {r['key']:<20} {r['tag']}.{r['cls']:<10} {r['w']}x{r['h']}  bg {r['bg']}  "
                      f"radius {r['radius']}  font {r['font']}")
        check("no control in the sheet is a native dropdown",
              not [r for r in rows if r["tag"] == "select"],
              f"{len([r for r in rows if r['tag'] == 'select'])} left")

        print("\n[the dropdown opens, moves and picks without a mouse]")
        key = longest["key"] if longest else None
        sel = f"#settings [data-combo='{key}'] .combo-btn"
        aria = pg.evaluate("""(s) => { const b = document.querySelector(s);
            return {role: b.getAttribute('role'), pop: b.getAttribute('aria-haspopup'),
                    controls: b.getAttribute('aria-controls'), exp: b.getAttribute('aria-expanded'),
                    list: document.getElementById(b.getAttribute('aria-controls'))?.getAttribute('role')}; }""", sel)
        check("it says what it is", aria["role"] == "combobox" and aria["pop"] == "listbox"
              and aria["list"] == "listbox", json.dumps(aria, ensure_ascii=False))
        pg.focus(sel)
        pg.keyboard.press("ArrowDown")
        pg.wait_for_timeout(120)
        st = pg.evaluate("""(s) => { const b = document.querySelector(s);
            const l = document.getElementById(b.getAttribute('aria-controls'));
            const on = l.querySelector('li.on');
            return {exp: b.getAttribute('aria-expanded'), hidden: l.hidden,
                    active: b.getAttribute('aria-activedescendant'), onId: on && on.id,
                    onSelected: on && on.getAttribute('aria-selected')}; }""", sel)
        check("a down arrow opens it on the choice it is already on",
              st["exp"] == "true" and not st["hidden"] and st["onSelected"] == "true", json.dumps(st))
        check("and says which row the keyboard is on", st["active"] and st["active"] == st["onId"],
              json.dumps(st))
        pg.keyboard.press("ArrowDown")
        pg.wait_for_timeout(80)
        moved = pg.evaluate("""(s) => { const b = document.querySelector(s);
            const l = document.getElementById(b.getAttribute('aria-controls'));
            return [...l.querySelectorAll('li')].findIndex(o => o.classList.contains('on')); }""", sel)
        check("a second one moves down the list", moved == 1, str(moved))
        # what it would send, caught before it goes anywhere: there is no server behind this
        pg.evaluate("() => { window.__picked = null; window.__setSetting = setSetting; "
                    "setSetting = (k, v) => { window.__picked = [k, v]; }; }")
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(120)
        picked = pg.evaluate("() => window.__picked")
        after = pg.evaluate("(s) => document.querySelector(s).getAttribute('aria-expanded')", sel)
        check("enter picks the row it is on and shuts the list",
              picked and picked[0] == key and after == "false", json.dumps(picked, ensure_ascii=False))
        focus = pg.evaluate("(s) => document.activeElement === document.querySelector(s)", sel)
        check("and the keyboard goes back to the control", focus)
        pg.evaluate("() => { setSetting = window.__setSetting; }")
        pg.keyboard.press("ArrowDown")
        pg.wait_for_timeout(100)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(100)
        esc = pg.evaluate("(s) => ({exp: document.querySelector(s).getAttribute('aria-expanded'), "
                          "sheet: !document.getElementById('settings-overlay').hidden})", sel)
        check("escape shuts the list and leaves the sheet open",
              esc["exp"] == "false" and esc["sheet"], json.dumps(esc))
        # a redraw while one is open must never leave the page holding a node that is no longer in it
        pg.evaluate("(s) => document.querySelector(s).click()", sel)
        pg.wait_for_timeout(80)
        pg.evaluate("() => renderSettings()")
        pg.wait_for_timeout(80)
        redraw = pg.evaluate("""() => {
            if (!comboOpen) return {open: false, live: true, same: true};
            return {open: true,
                    // both ends of it have to still be part of the page
                    live: document.contains(comboOpen.btn) && document.contains(comboOpen.list),
                    same: comboOpen.btn === document.querySelector('#settings .combo-btn[aria-expanded=\"true\"]')}; }""")
        check("nothing is left pointing at a row the redraw threw away",
              redraw["live"] and redraw["same"], json.dumps(redraw))
        pg.evaluate("() => comboClose(false)")

        print("\n[Default code language, first in the Code section]")
        # the language a code answer is written in when the screen says none: Python until chosen, the languages the example
        # check runs, in the panel's own dropdown; a row picked with the mouse is sent as that setting
        pg.evaluate("() => document.querySelector(\"#settings [data-sec='code']\").click()")
        pg.evaluate(SETTLE)
        code = pg.evaluate("""() => { const row = document.querySelector('#settings .set');
            const c = row?.querySelector('[data-combo]');
            return {first: c?.dataset.combo || '', label: row?.querySelector('.lbl')?.textContent || '',
                    value: c?.querySelector('.combo-val')?.textContent || '',
                    rows: [...(c?.querySelectorAll('li') || [])].map((li) => li.textContent.trim())}; }""")
        check("the Code section starts with it: Python, of Python, Java, C++, JavaScript, TypeScript, Kotlin, Go and C",
              code["first"] == "code_lang" and code["label"] and code["value"] == "Python"
              and code["rows"] == ["Python", "Java", "C++", "JavaScript", "TypeScript", "Kotlin", "Go", "C"],
              json.dumps(code, ensure_ascii=False))
        pg.evaluate("() => { window.__picked = null; window.__setSetting = setSetting; "
                    "setSetting = (k, v) => { window.__picked = [k, v]; }; }")
        pg.evaluate("() => document.querySelector(\"#settings [data-combo='code_lang'] .combo-btn\").click()")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => [...document.querySelectorAll('#combo-code_lang li')].find((li) => li.textContent.trim() === 'C++').click()""")
        pg.wait_for_timeout(150)
        picked = pg.evaluate("() => window.__picked")
        check("...and C++ picked with the mouse is sent as code_lang cpp", picked == ["code_lang", "cpp"],
              json.dumps(picked, ensure_ascii=False))
        pg.evaluate("() => { setSetting = window.__setSetting; comboClose(false); }")

        print("\n[the longest list: its help, typed names, Alt+ArrowUp, one row lit, a ring with room, half a row on a phone]")
        sel = "#settings [data-combo='code_lang'] .combo-btn"
        # every control points at its own row's help line, which a screen reader then reads with it, and no id is used twice
        helps = pg.evaluate("""() => { const out = [], ids = [];
            for (const tab of document.querySelectorAll('#settings .set-tab')) {
              tab.click();
              for (const row of document.querySelectorAll('#settings .set')) {
                const c = row.querySelector('.switch, .combo-btn, .seg, textarea.words, [data-act="draw"]');
                if (!c) continue;
                const id = c.getAttribute('aria-describedby'), h = id && document.getElementById(id);
                ids.push(id);
                if (!(h && h.closest('.set') === row && h.textContent.trim())) out.push(tab.dataset.sec + ': ' + (row.querySelector('.lbl')?.textContent || '?'));
              }
            }
            const all = [...document.querySelectorAll('[id]')].map((e) => e.id);
            return {missing: out, rows: ids.length, twice: all.filter((x, i) => all.indexOf(x) !== i)}; }""")
        check("every row's control points at its own help line (aria-describedby), and no id is on the page twice",
              not helps["missing"] and helps["rows"] > 20 and not helps["twice"], json.dumps(helps, ensure_ascii=False))
        # the same rows in the setup guide and the Capture connection, each drawn once and left in the page: still no id twice
        twice = pg.evaluate("""() => { openSetup(); closeSetup(); openCapture(); closeCapture();
            const all = [...document.querySelectorAll('[id]')].map((e) => e.id);
            return {rows: document.querySelectorAll('#setup-body .set, #capture-body .set').length,
                    twice: all.filter((x, i) => all.indexOf(x) !== i)}; }""")
        check("...nor with the setup guide's and the Capture connection's rows drawn too", twice["rows"] > 0 and not twice["twice"],
              json.dumps(twice, ensure_ascii=False))
        pg.evaluate("() => document.getElementById('open-settings').click()")
        pg.evaluate(SETTLE)
        pg.evaluate("() => document.querySelector(\"#settings [data-sec='code']\").click()")
        pg.evaluate(SETTLE)
        # the ring of a control on the pane's first row: 2 px out and 2 px off, inside the pane that scrolls and cuts
        ring = pg.evaluate("""(s) => { const b = document.querySelector(s).getBoundingClientRect();
            const p = document.querySelector('#settings .set-pane').getBoundingClientRect();
            return {top: Math.round(b.top - 4 - p.top), right: Math.round(p.right - b.right - 4)}; }""", sel)
        check("the first row's focus ring has room inside the pane, above and to the right", ring["top"] >= 0 and ring["right"] >= 0,
              json.dumps(ring))
        on = "() => document.querySelector('#combo-code_lang li.on')?.textContent.trim() || ''"
        pg.evaluate("(s) => document.querySelector(s).focus()", sel)
        pg.keyboard.press("ArrowDown")                 # opens it on Python
        pg.wait_for_timeout(120)
        pg.keyboard.type("kot", delay=60)
        typed = [pg.evaluate(on)]
        pg.wait_for_timeout(800)                       # a pause: what comes next is a new name
        pg.keyboard.press("Home")
        pg.keyboard.press("c")
        typed.append(pg.evaluate(on))
        pg.keyboard.press("c")
        typed.append(pg.evaluate(on))
        pg.wait_for_timeout(800)
        pg.keyboard.type("javas", delay=60)
        typed.append(pg.evaluate(on))
        check("letters typed together find a name, and one letter again steps on: kot, c, c, javas",
              typed == ["Kotlin", "C++", "C", "JavaScript"], str(typed))
        pg.evaluate("() => { window.__picked = null; window.__setSetting = setSetting; "
                    "setSetting = (k, v) => { window.__picked = [k, v]; }; }")
        pg.keyboard.press("Alt+ArrowUp")
        pg.wait_for_timeout(120)
        alt = pg.evaluate("(s) => ({exp: document.querySelector(s).getAttribute('aria-expanded'), picked: window.__picked})", sel)
        check("Alt with the up arrow chooses the row and closes the list", alt["exp"] == "false"
              and alt["picked"] == ["code_lang", "javascript"], json.dumps(alt))
        pg.keyboard.press("Alt+ArrowUp")              # on the closed list now: nothing, as a list box does
        pg.wait_for_timeout(120)
        check("...and on a closed list it opens nothing", pg.evaluate(
            "(s) => document.querySelector(s).getAttribute('aria-expanded')", sel) == "false")
        pg.evaluate("() => { setSetting = window.__setSetting; }")
        # one row lit: the pointer's row, until the keys move on, then the keys' row alone
        # read once the rows' colour changes (0.12 s each, index.html) have run: under load one was still running at 250 ms
        lit = """async () => {
            await Promise.all(document.getAnimations().filter((a) => a.effect?.target?.closest?.('#combo-code_lang'))
              .map((a) => a.finished.catch(() => null)));
            return [...document.querySelectorAll('#combo-code_lang li')]
              .filter((li) => getComputedStyle(li).backgroundColor !== 'rgba(0, 0, 0, 0)').map((li) => li.textContent.trim()); }"""
        pg.evaluate("(s) => document.querySelector(s).click()", sel)
        pg.wait_for_timeout(200)
        at = pg.evaluate("""() => { const r = document.querySelectorAll('#combo-code_lang li')[2].getBoundingClientRect();
            return [r.left + r.width / 2, r.top + r.height / 2]; }""")
        pg.mouse.move(at[0], at[1])
        pg.wait_for_timeout(250)
        under = pg.evaluate(lit)
        pg.keyboard.press("ArrowDown")
        pg.wait_for_timeout(250)
        moved = pg.evaluate(lit)
        check("the row under the pointer is the one lit, and after an arrow key only the keys' row is",
              under == ["C++"] and moved == ["JavaScript"], f"{under} then {moved}")
        pg.mouse.move(5, 5)
        pg.evaluate("() => comboClose(false)")
        # on a phone the pane is shorter than the list: it scrolls inside, and ends half way down a row (it showed three
        # quarters of C, which read as a fault); a control at the pane's left edge has room for its ring there too
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)
        pg.evaluate("() => document.querySelector(\"#settings [data-sec='code']\").click()")
        pg.evaluate(SETTLE)
        left = pg.evaluate("""(s) => Math.round(document.querySelector(s).getBoundingClientRect().left - 4
            - document.querySelector('#settings .set-pane').getBoundingClientRect().left)""", sel)
        pg.evaluate("(s) => document.querySelector(s).click()", sel)
        pg.wait_for_timeout(300)
        half = pg.evaluate("""() => { const l = document.getElementById('combo-code_lang');
            const inner = l.getBoundingClientRect().top + l.clientTop + l.clientHeight;
            const part = [...l.querySelectorAll('li')].map((li) => li.getBoundingClientRect()).find((b) => b.bottom > inner + 0.5);
            return {scrolls: l.scrollHeight > l.clientHeight + 1, shown: part ? Math.round((inner - part.top) / part.height * 100) / 100 : 1}; }""")
        check("on a phone the list that scrolls ends half way down a row, and the left edge has room for a ring",
              left >= 0 and (half["shown"] == 1 and not half["scrolls"] or 0.3 <= half["shown"] <= 0.7),
              f"ring room {left} px, {json.dumps(half)}")
        pg.evaluate("() => comboClose(false)")
        pg.set_viewport_size({"width": 1500, "height": 950})
        pg.wait_for_timeout(300)

        print("\n[a list near the bottom of a scrolling pane is not cut off]")
        # the settings pane scrolls, and a scroller clips what sticks out of it: a dropdown low in
        # the pane is exactly where that would show
        low = pg.evaluate("""() => {
            const pane = document.querySelector('#settings .set-pane');
            const combos = [...document.querySelectorAll('#settings .combo-btn:not([disabled])')];
            if (!pane || !combos.length) return null;
            // straight to the bottom, not scrollIntoView: a smooth scroll lands after the click
            // below and the page closes any open list when the pane moves
            pane.scrollTop = pane.scrollHeight;
            const last = combos[combos.length - 1];
            return {key: last.closest('.combo').dataset.combo}; }""")
        print(f"     the lowest usable dropdown in the pane: {low}")
        if low:
            pg.wait_for_timeout(350)
            pg.evaluate("""() => { const c = [...document.querySelectorAll('#settings .combo-btn:not([disabled])')];
                c[c.length - 1].click(); }""")
            pg.wait_for_timeout(200)
            cut = pg.evaluate("""() => {
                const l = document.querySelector('.combo-list:not([hidden])');
                if (!l) return {open: false};
                const pane = document.querySelector('#settings .set-pane');
                const r = l.getBoundingClientRect(), p = pane.getBoundingClientRect();
                // what the pane actually lets through, and what the window does
                return {open: true, listTop: Math.round(r.top), listBottom: Math.round(r.bottom),
                        paneTop: Math.round(p.top), paneBottom: Math.round(p.bottom),
                        win: window.innerHeight,
                        cutByPane: Math.round(Math.max(0, r.bottom - p.bottom) + Math.max(0, p.top - r.top)),
                        cutByWindow: Math.round(Math.max(0, r.bottom - window.innerHeight) + Math.max(0, -r.top)),
                        up: l.classList.contains('up')}; }""")
            print("     " + json.dumps(cut, ensure_ascii=False))
            check("the pane does not cut it", cut.get("open") and cut.get("cutByPane") == 0,
                  f"{cut.get('cutByPane')} px outside the pane")
            check("nor does the window", cut.get("open") and cut.get("cutByWindow") == 0,
                  f"{cut.get('cutByWindow')} px outside the window")
            # escape closes the list wherever the keyboard is, and leaves the sheet open
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(120)
            still = pg.evaluate("""() => ({list: !!document.querySelector('.combo-list:not([hidden])'),
                sheet: !document.getElementById('settings-overlay').hidden})""")
            check("escape there closes the list, not the sheet",
                  not still["list"] and still["sheet"], json.dumps(still))

        print("\n[the panel's own scrolling does not shut the list]")
        # the panel scrolls itself while it works: it follows a streaming answer, keeps the heard
        # words on their last line, brings a new screenshot into view. None of that moves the sheet.
        own = pg.evaluate("""() => {
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            if (!b) return null;
            b.click();
            const before = !!document.querySelector('.combo-list:not([hidden])');
            window.scrollTo(0, 0);                                   // the page behind the sheet
            const hear = document.getElementById('hear-text');
            if (hear) { hear.scrollTop = hear.scrollHeight; hear.dispatchEvent(new Event('scroll', {bubbles: true})); }
            dispatchEvent(new Event('scroll'));
            return {before, after: !!document.querySelector('.combo-list:not([hidden])')}; }""")
        pg.wait_for_timeout(150)
        still = pg.evaluate("() => !!document.querySelector('.combo-list:not([hidden])')")
        print(f"     {json.dumps(own, ensure_ascii=False)} still open: {still}")
        check("a scroll that does not move the control leaves the list alone",
              bool(own and own["before"] and own["after"] and still), json.dumps(own, ensure_ascii=False))
        # and one that does move it still closes it. A short window, so the pane has to scroll at all; not 560 or less, where
        # the whole sheet scrolls in its overlay instead and the pane does not (index.html, max-height: 560px)
        pg.set_viewport_size({"width": 1500, "height": 600})
        pg.wait_for_timeout(250)
        # in the section with a dropdown whose pane has the most to scroll: the one with the longest list (Code language,
        # in the Code section) has three rows and nothing to scroll at all
        roomy = pg.evaluate("""() => { comboClose(false); let best = null;
            for (const tab of document.querySelectorAll('#settings .set-tab')) {
              tab.click();
              const pane = document.querySelector('#settings .set-pane');
              const room = pane ? pane.scrollHeight - pane.clientHeight : 0;
              if (document.querySelector('#settings .combo-btn:not([disabled])') && (!best || room > best.room)) best = {sec: tab.dataset.sec, room};
            }
            if (best) document.querySelector(`#settings [data-sec="${best.sec}"]`).click();
            return best; }""")
        print(f"     the section with a dropdown and the most to scroll: {roomy}")
        pg.evaluate(SETTLE)
        moved_shut = pg.evaluate("""() => {
            comboClose(false);
            const pane = document.querySelector('#settings .set-pane');
            if (!pane) return {no: 'pane'};
            pane.scrollTop = 0;
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            b.click();
            if (!document.querySelector('.combo-list:not([hidden])')) return {no: 'open'};
            const before = b.getBoundingClientRect().top;
            pane.scrollTop = Math.min(80, pane.scrollHeight - pane.clientHeight);
            pane.dispatchEvent(new Event('scroll', {bubbles: true}));
            const after = b.getBoundingClientRect().top;
            return {room: Math.round(pane.scrollHeight - pane.clientHeight),
                    moved: Math.round(before - after), shut: !document.querySelector('.combo-list:not([hidden])')}; }""")
        print(f"     {json.dumps(moved_shut, ensure_ascii=False)}")
        check("a scroll that moves it still closes the list",
              bool(moved_shut.get("moved")) and moved_shut.get("shut") is True,
              json.dumps(moved_shut, ensure_ascii=False))
        pg.set_viewport_size({"width": 1500, "height": 950})
        pg.wait_for_timeout(250)

        print("\n[a redraw of the sheet keeps the list on the same row and choice]")
        again = pg.evaluate("""() => {
            comboClose(false);
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            b.click();
            if (!document.querySelector('.combo-list:not([hidden])')) return {open: false, was: -3, now: -4};
            const l0 = document.querySelector('.combo-list:not([hidden])');
            const was = [...l0.querySelectorAll('li')].findIndex(o => o.classList.contains('on'));
            renderSettings();                                        // what a status message does
            const l1 = document.querySelector('.combo-list:not([hidden])');
            const now = l1 ? [...l1.querySelectorAll('li')].findIndex(o => o.classList.contains('on')) : -2;
            const btn = document.querySelector('#settings .combo-btn[aria-expanded="true"]');
            return {open: !!l1, was, now, key: btn && btn.dataset.set}; }""")
        print(f"     {json.dumps(again, ensure_ascii=False)}")
        check("it is open again after the redraw, on the same choice",
              bool(again["open"]) and again["was"] == again["now"],
              json.dumps(again, ensure_ascii=False))
        pg.evaluate("() => comboClose(false)")

        print("\n[the keys the list uses do not reach the page behind it]")
        keys = pg.evaluate("""() => {
            comboClose(false);
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            b.focus();
            window.__seen = [];
            const spy = (e) => { window.__seen.push(e.key); };
            document.addEventListener('keydown', spy);
            window.__spy = spy;
            return true; }""")
        pg.keyboard.press("ArrowDown")      # opens
        pg.keyboard.press("ArrowDown")      # moves
        pg.keyboard.press("Home")
        pg.wait_for_timeout(120)
        seen = pg.evaluate("() => { document.removeEventListener('keydown', window.__spy); return window.__seen; }")
        print(f"     keys that reached the document: {seen}")
        check("none of them reaches the document's own handler", seen == [], str(seen))
        pg.evaluate("() => comboClose(false)")

        print("\n[a list too tall for its room scrolls inside itself]")
        # back to the section with the longest list, whose first dropdown is that list
        pg.evaluate("(s) => { comboClose(false); document.querySelector(`#settings [data-sec=\"${s}\"]`).click(); }",
                    longest["sec"] if longest else secs[0])
        pg.evaluate(SETTLE)
        # the room is the pane's, so a short window makes even a six-row list scroll
        tall = pg.evaluate("""() => {
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            if (!b) return null;
            b.click();
            const l = document.querySelector('.combo-list:not([hidden])');
            if (!l) return null;
            l.style.maxHeight = '60px';                       // force it, whatever the window is
            const before = l.scrollTop;
            l.scrollTop = 40;
            l.dispatchEvent(new Event('scroll', {bubbles: true}));
            return {scrolls: l.scrollHeight > l.clientHeight + 1, moved: l.scrollTop > before,
                    open: !l.hidden && !!document.querySelector('.combo-list:not([hidden])')}; }""")
        pg.wait_for_timeout(120)
        after = pg.evaluate("() => !!document.querySelector('.combo-list:not([hidden])')")
        print(f"     {json.dumps(tall, ensure_ascii=False)} still open: {after}")
        check("scrolling the list does not close it", bool(tall and tall["scrolls"] and after),
              json.dumps(tall, ensure_ascii=False))
        pg.evaluate("() => comboClose(false)")

        print("\n[the controls in the sheet are one family]")
        # in a section that has both a row of choices and a dropdown, to hold them side by side
        both = pg.evaluate("""() => { comboClose(false);
            for (const tab of document.querySelectorAll('#settings .set-tab')) {
              tab.click();
              if (document.querySelector('#settings .seg:not(.checks) button') && document.querySelector('#settings .combo-btn')) return tab.dataset.sec;
            }
            return null; }""")
        print(f"     the section with both: {both}")
        pg.evaluate(SETTLE)
        fam = pg.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('#settings .combo-btn, #settings .seg button, #settings .switch, #settings .btn')) {
              const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
              out.push({what: el.className.split(' ')[0] || el.tagName.toLowerCase(),
                        h: Math.round(r.height), radius: cs.borderTopLeftRadius, font: cs.fontSize,
                        border: cs.borderTopColor});
            }
            return out; }""")
        by = {}
        for f in fam:
            by.setdefault(f["what"], []).append(f)
        for k, v in by.items():
            hs = sorted({x["h"] for x in v}); rs = sorted({x["radius"] for x in v}); fs = sorted({x["font"] for x in v})
            print(f"     {k:<10} x{len(v):<3} height {hs}  radius {rs}  font {fs}")
        # the row of choices and the dropdown sit next to each other down the same column
        seg = [f for f in fam if f["what"] == "button"]
        combo = [f for f in fam if f["what"] == "combo-btn"]
        if seg and combo:
            check("a dropdown is the same box as a row of choices",
                  {x["h"] for x in seg} == {x["h"] for x in combo}
                  and {x["radius"] for x in seg} == {x["radius"] for x in combo},
                  f"{seg[0]['h']}/{seg[0]['radius']} vs {combo[0]['h']}/{combo[0]['radius']}")

        print("\n[a box of words: Skip windows]")
        # A setting typed into (kind "words": free words, comma-separated), found by its key. Its look beside the
        # dropdown, then what typing does while the server keeps redrawing the sheet, and what a press, Tab and Escape do
        # after typing
        look = """(sel) => { const e = document.querySelector(sel), c = getComputedStyle(e);
            return {h: Math.round(e.getBoundingClientRect().height), radius: c.borderTopLeftRadius, edge: c.borderTopWidth + ' ' + c.borderTopColor,
                    ground: c.backgroundColor, ink: c.color, font: c.fontSize}; }"""
        pg.evaluate("() => { comboClose(false); document.querySelector(\"#settings [data-sec='solve']\").click(); }")
        pg.wait_for_timeout(150)
        combo = pg.evaluate(look, "#settings .combo-btn")
        pg.evaluate("() => document.querySelector(\"#settings [data-sec='screen']\").click()")
        pg.wait_for_timeout(200)
        box = pg.evaluate("""() => { const b = document.querySelector('#settings textarea[data-set=skip_windows]'); if (!b) return null;
            return {key: b.dataset.set, label: b.getAttribute('aria-label'), row: b.closest('.set').querySelector('.lbl').textContent,
                    hint: b.placeholder, value: b.value, all: b.scrollHeight <= b.clientHeight + 1}; }""")
        print(f"     {json.dumps(box, ensure_ascii=False)[:240]}")
        check("Skip windows is a box of words in the Screen section, named for a screen reader as its row is",
              bool(box) and box["key"] == "skip_windows" and box["label"] == box["row"] == "건너뛸 창", json.dumps(box, ensure_ascii=False))
        check("...its hint in Korean", bool(box) and box["hint"] == "쉼표로 구분한 단어", box and box["hint"])
        check("...holding the default list, every word of it in view", bool(box) and box["value"].startswith("1Password, Bitwarden")
              and box["value"].endswith("Private Browsing, 시크릿, 사생활 보호, 개인정보 보호 브라우징") and box["all"], json.dumps(box, ensure_ascii=False))
        pg.evaluate("() => { const b = document.querySelector('#settings textarea[data-set=skip_windows]'); b.value = 'Bitwarden'; fitWords(); }")
        one = pg.evaluate(look, "#settings textarea[data-set=skip_windows]")
        print(f"     one line: {one}  the dropdown: {combo}")
        check("...one line of it is the dropdown's box: its height, corners, edge, ground and words", one == combo, f"{one} vs {combo}")
        pg.evaluate("() => renderSettings()")         # the list as it is kept, back in the box
        pg.wait_for_timeout(100)
        # what the panel sends, caught here: there is no server behind this page
        pg.evaluate("() => { window.__words = []; window.__send = send; send = (m) => { window.__words.push(m); return true; }; }")
        pg.click("#settings textarea[data-set=skip_windows]")
        pg.keyboard.press("Control+End")
        pg.keyboard.type(",  Bank ,, ")
        pg.evaluate("() => { window.__box = document.querySelector('#settings textarea[data-set=skip_windows]'); renderSettings(); }")   # a message from the server meanwhile
        kept = pg.evaluate("""() => { const b = document.querySelector('#settings textarea[data-set=skip_windows]');
            return {same: b === window.__box, focus: document.activeElement === b, caret: b.selectionStart, end: b.value.length,
                    typed: b.value.endsWith('Bank ,, '), sent: window.__words.length}; }""")
        check("a redraw of the sheet while it is typed in keeps the box, the words, the caret and the keyboard",
              kept["same"] and kept["focus"] and kept["typed"] and kept["caret"] == kept["end"] and kept["sent"] == 0, json.dumps(kept))
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(100)
        sent = pg.evaluate("() => window.__words")
        default = msg["values"]["skip_windows"]
        check("Enter sends the words, each trimmed, with the empty ones dropped",
              sent == [{"type": "setting", "key": "skip_windows", "value": default + ["Bank"]}], json.dumps(sent, ensure_ascii=False))
        tidy = pg.evaluate("() => document.querySelector('#settings textarea[data-set=skip_windows]').value")
        check("...and tidies the box to what is kept", tidy == ", ".join(default + ["Bank"]), tidy)
        pg.keyboard.type(", Mail")
        pg.evaluate("() => { window.__words = []; }")
        # a real press on another control right after typing, held as a hand holds it: released at once it beat the redraw
        pg.click("#settings [data-set='face_mask']", delay=120)
        pg.wait_for_timeout(200)
        keys = pg.evaluate("() => window.__words.map((m) => [m.key, m.value])")
        check("a press on another control right after typing lands: the words go, then the switch",
              [k for k, _ in keys] == ["skip_windows", "face_mask"] and keys[0][1][-1] == "Mail", json.dumps(keys, ensure_ascii=False))
        pg.evaluate("() => { settingsValues.face_mask = true; window.__words = []; renderSettings(); }")   # the switch as it was
        pg.click("#settings textarea[data-set=skip_windows]")
        pg.keyboard.press("Control+End")
        pg.keyboard.type(", Vault")
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(200)
        tab = pg.evaluate("() => ({sent: window.__words.map((m) => m.value[m.value.length - 1]), at: document.activeElement.dataset.set})")
        check("Tab out of the box sends the words, and the keyboard is on the next control", tab["sent"] == ["Vault"] and tab["at"] == "dedupe",
              json.dumps(tab))
        pg.click("#settings textarea[data-set=skip_windows]")
        pg.keyboard.type(", Nope")
        pg.evaluate("() => { window.__words = []; }")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        esc = pg.evaluate("() => ({sent: window.__words.length, open: !document.getElementById('settings-overlay').hidden})")
        check("Escape puts back what is kept, sends nothing and closes the sheet", esc == {"sent": 0, "open": False}, json.dumps(esc))
        pg.evaluate("() => { send = window.__send; openSettings(); }")
        pg.wait_for_timeout(200)
        # back on the section with the longest list, where the checks below find their dropdown
        pg.evaluate("(s) => document.querySelector(`#settings [data-sec=\"${s}\"]`).click()", longest["sec"] if longest else secs[0])
        pg.wait_for_timeout(150)

        print("\n[the other things that drop down]")
        # the bar's own menu, which is the other list that opens over the page
        pg.evaluate("() => { comboClose(false); const o = document.getElementById('settings-overlay'); "
                    "if (o && !o.hidden) document.getElementById('settings-close')?.click(); }")
        pg.wait_for_timeout(200)
        menu = pg.evaluate("""() => { const b = document.getElementById('menu-btn') ||
                document.querySelector('[aria-controls=\"menu\"], .bar .btn.icon:last-of-type');
            if (b) b.click();
            const m = document.getElementById('menu') || document.querySelector('.menu');
            if (!m) return null;
            const cs = getComputedStyle(m);
            return {open: !m.hidden, radius: cs.borderTopLeftRadius, bg: cs.backgroundColor,
                    blur: cs.backdropFilter, shadow: cs.boxShadow.slice(0, 28)}; }""")
        print(f"     ⋯ menu: {json.dumps(menu, ensure_ascii=False)}")
        combo = pg.evaluate("""() => { const l = document.querySelector('.combo-list');
            if (!l) return null; const cs = getComputedStyle(l);
            return {radius: cs.borderTopLeftRadius, bg: cs.backgroundColor, blur: cs.backdropFilter,
                    shadow: cs.boxShadow.slice(0, 28)}; }""")
        print(f"     dropdown: {json.dumps(combo, ensure_ascii=False)}")
        if menu and combo:
            # what is read is opaque: a list of words with the page showing through is the one
            # thing the glass is not for
            # the same surface; not the same corners: the gear menu is a sheet hung from the bar, square where it meets it
            check("the menu and the dropdown are made of the same surface",
                  menu["bg"] == combo["bg"] and menu["blur"] == combo["blur"],
                  f"{menu['bg']}/{menu['blur']} vs {combo['bg']}/{combo['blur']}")
            check("...the menu a sheet, square where it meets the bar", menu["radius"] == "0px", menu["radius"])
            check("and it has a surface of its own", combo["bg"] != "rgba(0, 0, 0, 0)", combo["bg"])
        print("\n[a narrow window]")
        # the sheet stacks its tabs above the pane below 760 px; the dropdown has to stay inside it
        pg.set_viewport_size({"width": 420, "height": 820})
        pg.wait_for_timeout(250)
        if not pg.evaluate("() => !document.getElementById('settings-overlay').hidden"):
            pg.evaluate("() => document.getElementById('open-settings').click()")
            pg.wait_for_timeout(250)
        narrow = pg.evaluate("""() => {
            const b = document.querySelector('#settings .combo-btn:not([disabled])');
            if (!b) return null;
            b.click();
            const l = document.querySelector('.combo-list:not([hidden])');
            if (!l) return {open: false};
            const r = l.getBoundingClientRect();
            return {open: true, left: Math.round(r.left), right: Math.round(r.right),
                    win: window.innerWidth, over: Math.round(Math.max(0, -r.left) + Math.max(0, r.right - window.innerWidth))}; }""")
        print(f"     {json.dumps(narrow, ensure_ascii=False)}")
        check("the list stays inside a 420 px window", bool(narrow and narrow.get("open") and narrow.get("over") == 0),
              json.dumps(narrow, ensure_ascii=False))
        pg.evaluate("() => comboClose(false)")
        pg.set_viewport_size({"width": 1500, "height": 950})
        pg.wait_for_timeout(200)

        if SHOTS:
            # the menu check above closed the sheet to get at the bar: open it again, on the section
            # with the longest list, which is the one worth photographing
            pg.keyboard.press("Escape")
            pg.evaluate("() => document.getElementById('open-settings').click()")
            pg.wait_for_timeout(300)
            if longest:
                pg.evaluate("(s) => document.querySelector(`#settings [data-sec=\"${s}\"]`).click()", longest["sec"])
                pg.wait_for_timeout(200)
            # the checks above leave a list open and the pane scrolled: put both back. Not with
            # Escape, which closes the whole sheet when no list is open, and then there is nothing
            # left to photograph.
            pg.evaluate("""() => { comboClose(false);
                const p = document.querySelector('#settings .set-pane');
                if (p) p.scrollTop = 0; }""")
            pg.wait_for_timeout(250)
            vis = pg.evaluate("""() => { const o = document.getElementById('settings-overlay');
                const s = document.getElementById('settings');
                return {overlay: o && !o.hidden, h: s ? Math.round(s.getBoundingClientRect().height) : 0}; }""")
            print(f"     sheet open: {vis}")
            el = pg.query_selector("#settings")
            if el and vis.get("overlay"):
                el.screenshot(path=str(OUT / "settings.png"), timeout=support.WAIT_MS)
                print(f"  shot: {OUT / 'settings.png'}")
            # with one dropdown open, which is the part the system used to draw
            # a disabled control cannot be opened: take the first one that is not
            opener = pg.query_selector(f"#settings [data-combo='{longest['key']}'] .combo-btn") if longest \
                else pg.query_selector("#settings .combo-btn:not([disabled])")
            if opener:
                opener.click()
                pg.wait_for_timeout(300)
                state = pg.evaluate("""() => { const b = document.querySelector('#settings .combo-btn[aria-expanded=\"true\"]');
                    const l = document.querySelector('.combo-list:not([hidden])');
                    return {open: !!b, list: l ? l.getBoundingClientRect().height : null,
                            n: l ? l.querySelectorAll('li').length : 0}; }""")
                more = ", %d rows, %.0f px tall" % (state["n"], state["list"] or 0) if state["open"] else ""
                print("  the list is " + ("open" if state["open"] else "shut") + more)
                pg.screenshot(path=str(OUT / "settings-open.png"))
                print(f"  shot: {OUT / 'settings-open.png'}")
        br.close()
    srv.shutdown()
    print(f"\n==== {PASS} passed, {FAIL} failed ====")
    sys.exit(1 if FAIL else 0)


main()
