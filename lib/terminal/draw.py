"""Curses palette, scrolling layout and click targets for lookup."""
import curses

TEXT, LINK, VISITED, BORDER, TITLE, DETAIL = range(1, 7)


def palette():
    if not curses.has_colors():
        return
    curses.start_color()
    colors = [252, 203, 215, 16, 231, 114] if curses.COLORS >= 256 else [7, 1, 3, 0, 7, 2]
    for i, fg in enumerate(colors, 1):
        curses.init_pair(i, fg, 236 if curses.COLORS >= 256 else 0)


def paint(win, y, x, text, color, attr=0):
    width = win.getmaxyx()[1] - x - 1
    if width <= 0:
        return
    clean = "".join(c if c.isprintable() else " " for c in text)
    if len(clean) > width:
        clean = clean[:width - 1] + "…"
    try:
        win.addnstr(y, x, clean, width, attr | (curses.color_pair(color) if curses.has_colors() else 0))
    except curses.error:
        # A concurrent resize can invalidate coordinates before KEY_RESIZE.
        pass


def frame(win, browser, rows, top):
    h, w = win.getmaxyx()
    win.erase()
    if h < 10 or w < 32:
        paint(win, 0, 0, "Resize terminal or press q", TEXT)
        win.refresh()
        return {}, 0
    paint(win, 1, 2, "MLC    /    OBJECT BROWSER", TITLE, curses.A_BOLD)
    paint(win, 2, 2, browser.breadcrumb, VISITED)
    heights = [3 if row.action else 1 for row in rows]
    top = min(top, browser.cursor)
    used = sum(heights[top:browser.cursor + 1])
    while used > h - 6:
        used -= heights[top]
        top += 1
    targets = {}
    y = 4
    for index in range(top, len(rows)):
        row = rows[index]
        if y + heights[index] > h - 2:
            break
        active = index == browser.cursor
        x = min(2 + row.depth * 3, w - 23)
        if row.action:
            edge = "─" * (w - x - 4)
            color = VISITED if row.action in browser.visited else LINK
            paint(win, y, x, "╭" + edge + "╮", BORDER)
            paint(win, y + 1, x, "│", BORDER)
            label = ("› " if active else "  ") + row.label
            if len(label) > w - x - 6:
                label = label[:w - x - 7] + "…"
            paint(win, y + 1, x + 2, label, color, curses.A_BOLD if active else 0)
            paint(win, y + 1, w - 3, "│", BORDER)
            paint(win, y + 2, x, "╰" + edge + "╯", BORDER)
            for line in range(y, y + 3):
                targets[line] = (x, index)
        else:
            paint(win, y, x, ("› " if active else "  ") + row.label, DETAIL,
                  curses.A_BOLD if active or row.label == ":ITEMS:" else 0)
        y += heights[index]
    paint(win, h - 1, 2, f"{browser.cursor + 1}/{len(rows)}   ↑↓ Move   Enter Open   ← Back   q Quit", TEXT)
    win.refresh()
    return targets, top
