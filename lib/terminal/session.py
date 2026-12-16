"""Own the terminal for exactly one interactive session."""
import curses
import sys

from lib.terminal.browser import Browser
from lib.terminal.draw import frame, palette


def session(window, browser):
    palette()
    if curses.has_colors():
        window.bkgd(" ", curses.color_pair(1))
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    window.keypad(True)
    curses.mousemask(curses.ALL_MOUSE_EVENTS)
    top = 0
    while True:
        h, w = window.getmaxyx()
        rows = browser.rows(w)
        browser.cursor = min(browser.cursor, len(rows) - 1)
        targets, top = frame(window, browser, rows, top)
        key = window.getch()
        if key in (ord("q"), ord("Q")):
            break
        if key == curses.KEY_MOUSE:
            try:
                _, x, y, _, flags = curses.getmouse()
            except curses.error:
                continue
            if flags & curses.BUTTON4_PRESSED:
                key = curses.KEY_UP
            elif flags & getattr(curses, "BUTTON5_PRESSED", 0):
                key = curses.KEY_DOWN
            elif (flags & (curses.BUTTON1_CLICKED | curses.BUTTON1_PRESSED)
                  and y in targets and targets[y][0] <= x <= w - 3):
                browser.cursor = targets[y][1]
                key = 10
        if key in (curses.KEY_BACKSPACE, curses.KEY_LEFT, 127, 8, 27, ord("h")):
            browser.back()
            top = 0
        elif key in (curses.KEY_DOWN, ord("j")):
            browser.cursor += 1
        elif key in (curses.KEY_UP, ord("k")):
            browser.cursor -= 1
        elif key in (curses.KEY_NPAGE, curses.KEY_PPAGE):
            browser.cursor += max(1, (h - 6) // 3) * (1 if key == curses.KEY_NPAGE else -1)
        elif key == curses.KEY_HOME:
            browser.cursor = 0
        elif key == curses.KEY_END:
            browser.cursor = len(rows) - 1
        elif key in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT, 32, ord("l")):
            browser.activate(rows[browser.cursor])
            top = min(top, browser.cursor)
        browser.cursor = max(0, browser.cursor)


def browse(store):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("Interactive lookup requires a terminal")
    try:
        curses.wrapper(session, Browser(store))
    except curses.error as exc:
        raise RuntimeError(f"Cannot use this terminal: {exc}") from exc
