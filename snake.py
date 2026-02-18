#!/usr/bin/env python3
"""Terminal Snake Game — a visually polished snake game using curses."""

import curses
import random
import time

# Rainbow color cycle indices (after init)
RAINBOW = []  # filled in init_colors()
FOOD_CHAR = "●"
SNAKE_CHAR = "█"
BORDER_TL, BORDER_TR = "╔", "╗"
BORDER_BL, BORDER_BR = "╚", "╝"
BORDER_H, BORDER_V = "═", "║"

DIRECTIONS = {
    curses.KEY_UP: (-1, 0), curses.KEY_DOWN: (1, 0),
    curses.KEY_LEFT: (0, -1), curses.KEY_RIGHT: (0, 1),
    ord('w'): (-1, 0), ord('s'): (1, 0),
    ord('a'): (0, -1), ord('d'): (0, 1),
    ord('W'): (-1, 0), ord('S'): (1, 0),
    ord('A'): (0, -1), ord('D'): (0, 1),
}

SPEED_BASE = 120  # ms per tick at level 1
SPEED_STEP = 12   # ms faster per level
MIN_SPEED = 40    # fastest tick


def init_colors():
    """Initialize color pairs for rainbow snake, food, UI, and particles."""
    curses.start_color()
    curses.use_default_colors()
    # 1-6: rainbow body colors
    colors = [curses.COLOR_RED, curses.COLOR_YELLOW, curses.COLOR_GREEN,
              curses.COLOR_CYAN, curses.COLOR_BLUE, curses.COLOR_MAGENTA]
    for i, c in enumerate(colors, 1):
        curses.init_pair(i, c, -1)
        RAINBOW.append(curses.color_pair(i) | curses.A_BOLD)
    # 7: head (bright white)
    curses.init_pair(7, curses.COLOR_WHITE, -1)
    # 8: food
    curses.init_pair(8, curses.COLOR_RED, -1)
    # 9: border
    curses.init_pair(9, curses.COLOR_CYAN, -1)
    # 10: title / UI
    curses.init_pair(10, curses.COLOR_GREEN, -1)
    # 11: particle explosion
    curses.init_pair(11, curses.COLOR_YELLOW, -1)
    # 12: dim text
    curses.init_pair(12, curses.COLOR_WHITE, -1)


def color(pair_id, bold=False):
    attr = curses.color_pair(pair_id)
    if bold:
        attr |= curses.A_BOLD
    return attr


def draw_border(win, top, left, bottom, right):
    """Draw a unicode box-drawing border."""
    bc = color(9, bold=True)
    try:
        win.addstr(top, left, BORDER_TL, bc)
        win.addstr(top, right, BORDER_TR, bc)
        win.addstr(bottom, left, BORDER_BL, bc)
        # bottom-right corner: use insch to avoid curses end-of-screen error
        win.addstr(bottom, right - 1, BORDER_H + BORDER_BR, bc)
    except curses.error:
        pass
    for x in range(left + 1, right):
        try:
            win.addstr(top, x, BORDER_H, bc)
            win.addstr(bottom, x, BORDER_H, bc)
        except curses.error:
            pass
    for y in range(top + 1, bottom):
        try:
            win.addstr(y, left, BORDER_V, bc)
            win.addstr(y, right, BORDER_V, bc)
        except curses.error:
            pass


def center_text(win, y, text, attr=0):
    """Draw text centered horizontally."""
    _, w = win.getmaxyx()
    x = max(0, (w - len(text)) // 2)
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def welcome_screen(stdscr):
    """Show a start/welcome screen."""
    stdscr.clear()
    h, w = stdscr.getmaxyx()
    if h < 10 or w < 40:
        center_text(stdscr, h // 2, "Terminal too small!", color(8, True))
        stdscr.refresh()
        stdscr.nodelay(False)
        stdscr.getch()
        return False

    title = color(10, True)
    sub = color(12)
    bright = color(7, True)

    art = [
        "  ____              _        ",
        " / ___| _ __   __ _| | _____ ",
        " \\___ \\| '_ \\ / _` | |/ / _ \\",
        "  ___) | | | | (_| |   <  __/",
        " |____/|_| |_|\\__,_|_|\\_\\___|",
    ]
    start_y = max(1, h // 2 - 8)
    for i, line in enumerate(art):
        rainbow_attr = RAINBOW[i % len(RAINBOW)]
        center_text(stdscr, start_y + i, line, rainbow_attr)

    cy = start_y + len(art) + 2
    center_text(stdscr, cy, "🐍  TERMINAL SNAKE  🐍", title)
    cy += 2
    center_text(stdscr, cy, "Controls:", bright)
    cy += 1
    center_text(stdscr, cy, "Arrow Keys / WASD — Move", sub)
    cy += 1
    center_text(stdscr, cy, "P — Pause    Q — Quit", sub)
    cy += 2
    center_text(stdscr, cy, "Eat ● to grow. Don't hit walls or yourself!", sub)
    cy += 2

    # Blinking prompt
    stdscr.nodelay(True)
    blink = True
    while True:
        attr = title if blink else curses.A_DIM | curses.color_pair(10)
        center_text(stdscr, cy, "   Press any key to start   ", attr)
        stdscr.refresh()
        time.sleep(0.4)
        blink = not blink
        key = stdscr.getch()
        if key != -1:
            if key == ord('q') or key == ord('Q'):
                return False
            return True


def game_over_screen(stdscr, score, length, high_score):
    """Show game over screen. Returns True to restart, False to quit."""
    stdscr.nodelay(False)
    h, w = stdscr.getmaxyx()
    cy = max(1, h // 2 - 5)

    overlay_attr = color(8, True)
    center_text(stdscr, cy, "╔══════════════════════════╗", overlay_attr)
    center_text(stdscr, cy+1, "║       GAME  OVER         ║", overlay_attr)
    center_text(stdscr, cy+2, "╠══════════════════════════╣", overlay_attr)
    center_text(stdscr, cy+3, f"║  Score:  {score:<17}║", overlay_attr)
    center_text(stdscr, cy+4, f"║  Length: {length:<17}║", overlay_attr)
    center_text(stdscr, cy+5, f"║  Best:   {high_score:<17}║", overlay_attr)
    center_text(stdscr, cy+6, "╠══════════════════════════╣", overlay_attr)
    center_text(stdscr, cy+7, "║  R = Restart   Q = Quit  ║", overlay_attr)
    center_text(stdscr, cy+8, "╚══════════════════════════╝", overlay_attr)
    stdscr.refresh()

    while True:
        key = stdscr.getch()
        if key in (ord('r'), ord('R')):
            return True
        if key in (ord('q'), ord('Q'), 27):
            return False


def death_animation(stdscr, snake, area_top, area_left, area_bottom, area_right):
    """Brief sparkle/particle explosion on death (~0.5s)."""
    particles = "✦✧★☆·*+×"
    head = snake[0]
    stdscr.nodelay(True)
    frames = 5
    for frame in range(frames):
        for _ in range(8):
            dy = random.randint(-3, 3)
            dx = random.randint(-6, 6)
            py, px = head[0] + dy, head[1] + dx
            if area_top < py < area_bottom and area_left < px < area_right:
                ch = random.choice(particles)
                c = RAINBOW[random.randint(0, len(RAINBOW) - 1)]
                try:
                    stdscr.addstr(py, px, ch, c)
                except curses.error:
                    pass
        stdscr.refresh()
        time.sleep(0.1)
        stdscr.getch()  # drain input


def spawn_food(snake_set, top, left, bottom, right):
    """Spawn food at a random empty cell."""
    attempts = 0
    while attempts < 1000:
        fy = random.randint(top + 1, bottom - 1)
        fx = random.randint(left + 1, right - 1)
        if (fy, fx) not in snake_set:
            return (fy, fx)
        attempts += 1
    # Fallback: find any open cell
    for y in range(top + 1, bottom):
        for x in range(left + 1, right):
            if (y, x) not in snake_set:
                return (y, x)
    return None


def run_game(stdscr, high_score):
    """Main game loop. Returns (score, length, high_score)."""
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(SPEED_BASE)

    h, w = stdscr.getmaxyx()
    if h < 12 or w < 30:
        return 0, 3, high_score

    # Play area (inside border)
    title_row = 0
    area_top = 1
    area_left = 0
    area_bottom = h - 2
    area_right = w - 1

    # Snake starts in center, moving right, length 3
    cy, cx = (area_top + area_bottom) // 2, (area_left + area_right) // 2
    snake = [(cy, cx), (cy, cx - 1), (cy, cx - 2)]
    snake_set = set(snake)
    direction = (0, 1)  # right

    score = 0
    level = 1
    paused = False

    food = spawn_food(snake_set, area_top, area_left, area_bottom, area_right)
    food_blink = True
    last_blink = time.time()

    while True:
        # Handle resize
        new_h, new_w = stdscr.getmaxyx()
        if new_h != h or new_w != w:
            h, w = new_h, new_w
            area_bottom = h - 2
            area_right = w - 1
            stdscr.clear()

        # -- Draw everything --
        stdscr.erase()

        # Title bar
        title_str = f" 🐍 SNAKE"
        score_str = f"Score: {score}  ◆ Level: {level}  ◇ Length: {len(snake)}  ★ Best: {high_score} "
        try:
            stdscr.addstr(title_row, 0, " " * (w - 1), color(10, True))
            stdscr.addstr(title_row, 1, title_str, color(10, True))
            rx = max(0, w - len(score_str) - 1)
            stdscr.addstr(title_row, rx, score_str, color(10, True))
        except curses.error:
            pass

        # Status bar (bottom)
        status = " Arrow Keys/WASD: Move │ P: Pause │ Q: Quit "
        try:
            stdscr.addstr(h - 1, 0, " " * (w - 1), color(12))
            stdscr.addstr(h - 1, max(0, (w - len(status)) // 2), status, color(12))
        except curses.error:
            pass

        # Border
        draw_border(stdscr, area_top, area_left, area_bottom, area_right)

        # Food (blinking)
        if food:
            now = time.time()
            if now - last_blink > 0.35:
                food_blink = not food_blink
                last_blink = now
            if food_blink:
                try:
                    stdscr.addstr(food[0], food[1], FOOD_CHAR, color(8, True))
                except curses.error:
                    pass
            else:
                try:
                    stdscr.addstr(food[0], food[1], FOOD_CHAR, color(8, False) | curses.A_DIM)
                except curses.error:
                    pass

        # Snake body (rainbow)
        for i, (sy, sx) in enumerate(snake):
            if i == 0:
                # Head: bright white
                try:
                    stdscr.addstr(sy, sx, SNAKE_CHAR, color(7, True))
                except curses.error:
                    pass
            else:
                rc = RAINBOW[i % len(RAINBOW)]
                try:
                    stdscr.addstr(sy, sx, SNAKE_CHAR, rc)
                except curses.error:
                    pass

        # Pause overlay
        if paused:
            center_text(stdscr, h // 2, "  ⏸  PAUSED — Press P to resume  ", color(10, True))
            stdscr.refresh()
            stdscr.timeout(-1)  # block until key
            key = stdscr.getch()
            if key in (ord('p'), ord('P')):
                paused = False
                stdscr.nodelay(True)
                tick = max(MIN_SPEED, SPEED_BASE - (level - 1) * SPEED_STEP)
                stdscr.timeout(tick)
            elif key in (ord('q'), ord('Q')):
                return score, len(snake), max(score, high_score)
            continue

        stdscr.refresh()

        # -- Input --
        key = stdscr.getch()
        # Drain extra keys to prevent input lag, keep last directional
        while True:
            nk = stdscr.getch()
            if nk == -1:
                break
            key = nk

        if key in (ord('q'), ord('Q')):
            return score, len(snake), max(score, high_score)
        if key in (ord('p'), ord('P')):
            paused = True
            continue

        if key in DIRECTIONS:
            new_dir = DIRECTIONS[key]
            # Prevent 180-degree reversal
            if (new_dir[0] + direction[0], new_dir[1] + direction[1]) != (0, 0):
                direction = new_dir

        # -- Move --
        head = snake[0]
        new_head = (head[0] + direction[0], head[1] + direction[1])

        # Wall collision
        if (new_head[0] <= area_top or new_head[0] >= area_bottom or
                new_head[1] <= area_left or new_head[1] >= area_right):
            death_animation(stdscr, snake, area_top, area_left, area_bottom, area_right)
            return score, len(snake), max(score, high_score)

        # Self collision
        if new_head in snake_set:
            death_animation(stdscr, snake, area_top, area_left, area_bottom, area_right)
            return score, len(snake), max(score, high_score)

        # Move snake
        snake.insert(0, new_head)
        snake_set.add(new_head)

        # Eat food?
        if food and new_head == food:
            score += 10
            new_level = 1 + score // 50
            if new_level != level:
                level = new_level
                tick = max(MIN_SPEED, SPEED_BASE - (level - 1) * SPEED_STEP)
                stdscr.timeout(tick)
            food = spawn_food(snake_set, area_top, area_left, area_bottom, area_right)
            food_blink = True
            last_blink = time.time()
        else:
            tail = snake.pop()
            snake_set.discard(tail)


def main(stdscr):
    init_colors()
    high_score = 0

    while True:
        if not welcome_screen(stdscr):
            break
        score, length, high_score = run_game(stdscr, high_score)
        if score > high_score:
            high_score = score
        if not game_over_screen(stdscr, score, length, high_score):
            break


if __name__ == "__main__":
    curses.wrapper(main)
