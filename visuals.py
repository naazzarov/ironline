"""Orthographic vehicles, industrial arenas, and the on-screen controls."""

from functools import lru_cache
from math import degrees, hypot, pi, sin
from random import Random

import pygame as pg

from battle import (
    ARENA, BOOST_COOLDOWN, CAR_WIDTH, HEIGHT, LEVELS, OVERCHARGE_DURATION, RAIL_HEIGHT,
    RAIL_Y, SALVAGE_KINDS, SUPPLY_EXPIRES_AT, TRAIN_CARS, UNITS, UPGRADES, V, WIDTH, aim_vector,
)

BG = "#10171E"
INK = "#18222A"
PAPER = "#E7EEEE"
MUTED = "#9BAEB5"
LINE = "#31424D"
CYAN = "#91DBF4"
ORANGE = "#F3B56E"
RED = "#FF9382"
BRIGHT = "#F9E1B2"
COVER = pg.Rect(535, 120, 615, 522)
MENU_BUTTON = pg.Rect(72, 521, 244, 54)
MODAL_BUTTON = pg.Rect(363, 470, 260, 50)
SECOND_BUTTON = pg.Rect(642, 470, 193, 50)
BRIEF_DEPLOY = pg.Rect(315, 519, 229, 49)
BRIEF_BACK = pg.Rect(560, 519, 160, 49)
CLEAR_BUTTON = pg.Rect(942, 125, 211, 46)
DISPLAY_BUTTON = pg.Rect(916, 686, 155, 35)
QUIT_BUTTON = pg.Rect(1081, 686, 86, 35)
MODULE_COLORS = {"loader": "#8CDCFF", "plating": "#F6C884",
                 "core": "#CFABFF", "repair": "#A2E5B7",
                 "decoy": "#A2E5B7", "twin": "#F6C884", "overcharge": "#FFDA84"}
ARENA_ACCENTS = (ORANGE, "#ABC5FF", "#FFAA78")


@lru_cache(maxsize=50)
def font(size, bold):
    name = "avenirnextcondensed,arial,dejavusans" if bold else "avenirnext,arial,dejavusans"
    return pg.font.Font(pg.font.match_font(name, bold=bold), size)


def text(surface, value, x, y, size=19, color=PAPER, *, bold=False, anchor="topleft"):
    label = font(size, bold).render(str(value), True, color)
    dest = label.get_rect(**{anchor: (round(x), round(y))})
    surface.blit(label, dest)


def pane(surface, bounds, fill=INK, edge=LINE, radius=10):
    pg.draw.rect(surface, fill, bounds, border_radius=radius)
    if edge:
        pg.draw.rect(surface, edge, bounds, 1, border_radius=radius)


def meter(surface, bounds, ratio, color):
    bounds = pg.Rect(bounds)
    pg.draw.rect(surface, "#273641", bounds, border_radius=3)
    scale = bounds.copy()
    scale.w = round(bounds.w * max(0.0, min(1.0, ratio)))
    if scale.w:
        pg.draw.rect(surface, color, scale, border_radius=3)


def cover_fit(image, rect):
    width, height = image.get_size()
    ratio = max(rect.w / width, rect.h / height)
    img = pg.transform.smoothscale(image, (round(width * ratio), round(height * ratio)))
    left = (img.get_width() - rect.w) // 2
    top = (img.get_height() - rect.h) // 2
    return img.subsurface((left, top, rect.w, rect.h)).copy()


def polygon_vehicle(kind):
    colors = {"player": ("#485F6B", "#8EB8C9"), "scout": ("#595D51", "#D1A16D"),
              "guard": ("#5A604F", "#E9A877"), "sentry": ("#595564", "#DE9784"),
              "boss": ("#3C4C57", "#E5A056")}
    base, edge = colors[kind]
    image = pg.Surface((76, 96), pg.SRCALPHA)
    for x in (8, 56):
        pg.draw.rect(image, "#1A2126", (x, 4, 13, 88), border_radius=4)
        for y in range(8, 91, 5):
            pg.draw.line(image, "#53636A", (x + 2, y), (x + 10, y), 1)
    pg.draw.polygon(image, "#1B2930", ((17, 20), (28, 6), (48, 6), (58, 20), (58, 88), (17, 88)))
    pg.draw.polygon(image, base, ((20, 22), (29, 9), (47, 9), (55, 22), (55, 83), (20, 83)))
    pg.draw.polygon(image, edge, ((23, 20), (31, 12), (45, 12), (52, 20), (52, 25), (23, 25)), 3)
    for y in range(63, 81, 4):
        pg.draw.line(image, "#243944", (24, y), (50, y), 2)
    pg.draw.circle(image, "#263641", (38, 43), 17)
    pg.draw.circle(image, edge, (38, 43), 17, 2)
    return image.subsurface(image.get_bounding_rect()).copy()


def polygon_turret():
    image = pg.Surface((47, 73), pg.SRCALPHA)
    pg.draw.rect(image, "#0A141B", (19, 4, 9, 53), border_radius=2)
    pg.draw.rect(image, "#5F7A88", (21, 6, 5, 47), border_radius=1)
    pg.draw.rect(image, "#8AAAB3", (20, 4, 7, 10), border_radius=1)
    pg.draw.polygon(image, "#182730", ((8, 50), (16, 42), (31, 42), (39, 50), (37, 68), (10, 68)))
    pg.draw.polygon(image, "#617987", ((12, 51), (17, 45), (30, 45), (35, 51), (33, 65), (14, 65)))
    pg.draw.rect(image, "#AFC5C6", (18, 49, 12, 7), border_radius=2)
    return image.subsurface(image.get_bounding_rect()).copy()


@lru_cache(maxsize=20)
def glow(radius, tone):
    light = pg.Surface((radius * 2, radius * 2))
    for y in range(radius * 2):
        for x in range(radius * 2):
            strength = max(0, 1 - hypot(x - radius, y - radius) / radius) ** 2
            if strength:
                light.set_at((x, y), tuple(round(base * strength) for base in tone))
    return light


def cast_light(surface, point, radius, tone):
    light = glow(radius, tone)
    surface.blit(light, (point[0] - radius, point[1] - radius), special_flags=pg.BLEND_RGB_ADD)


def extract_atlas(path):
    try:
        sheet = pg.image.load(str(path)).convert_alpha()
    except (pg.error, OSError):
        return None
    if sheet.get_bounding_rect().size == sheet.get_size():
        return None
    w, h = sheet.get_width() // 2, sheet.get_height() // 2
    sprites = []
    for x, y in ((0, 0), (w, 0), (0, h), (w, h)):
        cell = sheet.subsurface((x, y, w, h))
        rect = cell.get_bounding_rect(64)
        if rect.w < 60 or rect.h < 60 or rect.w > w * .95 or rect.h > h * .95:
            return None
        sprites.append(cell.subsurface(rect).copy())
    return sprites


def centered(source, size, pivot):
    asset = pg.transform.smoothscale(source, size)
    dimension = max(size) * 2 + 4
    result = pg.Surface((dimension, dimension), pg.SRCALPHA)
    center = dimension // 2
    result.blit(asset, (center - size[0] // 2, center - round(size[1] * pivot)))
    return result


@lru_cache(maxsize=6)
def floor(stage, texture=None):
    scene = pg.Surface((WIDTH, HEIGHT))
    rng = Random(89 + stage * 15)
    hues = ((74, 55, 39), (31, 37, 66), (39, 42, 46))
    r, g, b = hues[stage]
    scene.fill(BG)
    for y in range(ARENA.top, ARENA.bottom):
        shading = round(6 * sin((y - ARENA.top) / ARENA.h * pi))
        pg.draw.line(scene, (r + shading, g + shading, b + shading),
                     (ARENA.left, y), (ARENA.right - 1, y))
    for _ in range(9700):
        x, y = rng.randrange(ARENA.left, ARENA.right), rng.randrange(ARENA.top, ARENA.bottom)
        shade = rng.choice((-5, -4, -3, 0, 4, 5))
        scene.set_at((x, y), (r + 3 + shade, g + 3 + shade, b + 3 + shade))
    if texture is not None:
        ground = texture.copy()
        ground.set_alpha((210, 214, 169)[stage])
        scene.blit(ground, ARENA.topleft)
    for x in range(ARENA.left + 56, ARENA.right, 87):
        pg.draw.line(scene, (r + 9, g + 9, b + 9), (x, ARENA.top + 18), (x, ARENA.bottom - 17))
    for y in range(ARENA.top + 57, ARENA.bottom, 72):
        pg.draw.line(scene, (r + 9, g + 9, b + 9), (ARENA.left + 16, y), (ARENA.right - 16, y))
    pg.draw.rect(scene, (r - 7, g - 7, b - 7), ARENA.inflate(-17, -17), 8, border_radius=10)

    if stage == 0:
        for y in (260, RAIL_Y - 36, RAIL_Y + 36, 624):
            for x in range(ARENA.left + 26, ARENA.right - 44, 67):
                pg.draw.line(scene, "#BA9F76", (x, y), (x + 29, y), 2)
        lights = (((126, 183), 136, (54, 37, 16)), ((909, 189), 130, (37, 28, 14)),
                  ((570, 632), 110, (23, 32, 31)), ((1110, 587), 138, (40, 22, 12)))
        grates = ((176, 323, 62, 22), (667, 560, 58, 21), (903, 280, 70, 19))
    elif stage == 1:
        for y in (146, 643):
            pg.draw.line(scene, "#51598B", (75, y), (1131, y), 5)
            pg.draw.line(scene, "#98AEEC", (75, y), (1131, y))
        lights = (((173, 331), 156, (17, 43, 55)), ((778, 565), 128, (12, 28, 50)),
                  ((1055, 274), 140, (20, 34, 57)))
        grates = ((152, 535, 62, 19), (578, 224, 55, 17), (999, 380, 73, 20))
    else:
        center = ARENA.center
        for radius in (138, 218):
            pg.draw.circle(scene, "#514E42", center, radius, 7)
            pg.draw.circle(scene, "#826849", center, radius, 1)
        for x in range(90, 1140, 77):
            pg.draw.line(scene, "#6F5842", (x, 144), (x + 24, 161), 4)
            pg.draw.line(scene, "#6F5842", (x, 634), (x + 24, 651), 4)
        lights = (((600, 396), 219, (39, 24, 12)), ((162, 402), 121, (41, 19, 9)),
                  ((1043, 401), 117, (38, 21, 12)))
        grates = ((154, 389, 76, 23), (970, 392, 76, 23))
    scene.set_clip(ARENA.inflate(-3, -3))
    for point, radius, tone in lights:
        cast_light(scene, point, radius, tone)
    for x, y, w, h in grates:
        pg.draw.rect(scene, "#33424A", (x, y, w, h), border_radius=4)
        for x2 in range(x + 6, x + w - 4, 6):
            pg.draw.line(scene, "#233038", (x2, y + 4), (x2, y + h - 4), 2)
    if stage == 0:
        pg.draw.rect(scene, "#4D3C32", (ARENA.x, RAIL_Y - 30, ARENA.w, 60))
        for x in range(ARENA.left, ARENA.right, 21):
            pg.draw.rect(scene, "#695044", (x, RAIL_Y - 26, 9, 52), border_radius=2)
        for y in (RAIL_Y - 18, RAIL_Y + 18):
            pg.draw.line(scene, "#312D2B", (ARENA.left, y + 2), (ARENA.right, y + 2), 6)
            pg.draw.line(scene, "#ADAAA0", (ARENA.left, y), (ARENA.right, y), 2)
    scene.set_clip(None)
    pg.draw.rect(scene, "#50626D", ARENA, 2, border_radius=8)
    return scene


def module_mark(surface, kind, point, color, scale=1):
    x, y = point
    if kind == "loader":
        for shift in (-4, 4):
            pg.draw.lines(surface, color, False,
                          ((x + (shift - 3) * scale, y - 4 * scale),
                           (x + (shift + 1) * scale, y),
                           (x + (shift - 3) * scale, y + 4 * scale)), max(1, round(2 * scale)))
    elif kind == "plating":
        pg.draw.polygon(surface, color, ((x - 6 * scale, y - 5 * scale), (x + 6 * scale, y - 5 * scale),
                                         (x + 5 * scale, y + 2 * scale), (x, y + 7 * scale),
                                         (x - 5 * scale, y + 2 * scale)), max(1, round(2 * scale)))
    elif kind == "core":
        pg.draw.polygon(surface, color, ((x, y - 7 * scale), (x + 6 * scale, y),
                                         (x, y + 7 * scale), (x - 6 * scale, y)), max(1, round(2 * scale)))
        pg.draw.circle(surface, color, (x, y), max(1, round(2 * scale)))
    elif kind == "decoy":
        for shift in (-3, 3):
            pg.draw.circle(surface, color, (x + shift * scale, y), round(5 * scale), 1)
    elif kind == "twin":
        pg.draw.lines(surface, color, False, ((x - 7 * scale, y + 4 * scale), (x - 2 * scale, y - 4 * scale),
                                             (x + 2 * scale, y + 4 * scale), (x + 7 * scale, y - 4 * scale)), 2)
    elif kind == "overcharge":
        pg.draw.polygon(surface, color, (
            (x + 2 * scale, y - 8 * scale), (x - 5 * scale, y + scale),
            (x - scale, y + scale), (x - 2 * scale, y + 8 * scale),
            (x + 5 * scale, y - scale), (x + scale, y - scale),
        ))
    else:
        width = max(2, round(3 * scale))
        pg.draw.line(surface, color, (x - 6 * scale, y), (x + 6 * scale, y), width)
        pg.draw.line(surface, color, (x, y - 6 * scale), (x, y + 6 * scale), width)


@lru_cache(maxsize=64)
def cover_tile(width, height, destructible, stage):
    rng = Random(width * 87 + height)
    tile = pg.Surface((width + 10, height + 11), pg.SRCALPHA)
    rect = pg.Rect(0, 0, width, height)
    pg.draw.rect(tile, (9, 16, 21, 156), rect.move(7, 9), border_radius=4)
    shades = (("#65574A", "#A68E73"), ("#434C71", "#7084A8"), ("#4B4D4F", "#82807A"))
    body, seam = ("#654F42", "#AA8865") if destructible else shades[stage]
    pane(tile, rect, body, seam, 4)
    inset = rect.inflate(-10, -10)
    pg.draw.rect(tile, "#222E36" if not destructible else "#47352E", inset, 1, border_radius=3)
    if width > height:
        for x in range(10, width - 6, 7):
            pg.draw.line(tile, seam, (x, 8), (x, height - 9), 1)
    else:
        for y in range(10, height - 6, 7):
            pg.draw.line(tile, seam, (8, y), (width - 9, y), 1)
    for _ in range(width * height // 35):
        x, y = rng.randrange(3, width - 3), rng.randrange(3, height - 3)
        pg.draw.circle(tile, body if rng.random() < .65 else "#39434B", (x, y), 1)
    if destructible:
        pg.draw.line(tile, "#B3885C", (7, 7), (width - 7, height - 7), 3)
        pg.draw.line(tile, "#B3885C", (width - 7, 7), (7, height - 7), 3)
    return tile


@lru_cache(maxsize=4)
def train_car(engine):
    car = pg.Surface((CAR_WIDTH, RAIL_HEIGHT), pg.SRCALPHA)
    roof = pg.Rect(4, 2, CAR_WIDTH - 8, RAIL_HEIGHT - 4)
    pg.draw.rect(car, "#2A2424", (0, 24, CAR_WIDTH, 10), border_radius=2)
    body, seam = ("#B27A45", "#E3B982") if engine else ("#76523C", "#B38B6D")
    pane(car, roof, body, seam, 5)
    for y in (roof.top + 7, roof.bottom - 8):
        pg.draw.line(car, "#352B28", (roof.left + 6, y), (roof.right - 7, y), 3)
    if engine:
        pane(car, (82, 15, 29, 28), "#282E32", "#D3AA78", 3)
        for y in (15, RAIL_HEIGHT - 15):
            pg.draw.circle(car, BRIGHT, (CAR_WIDTH - 6, y), 3)
    for x in range(14, 72 if engine else CAR_WIDTH - 12, 8):
        pg.draw.line(car, seam, (x, 15), (x, RAIL_HEIGHT - 15))
    return car


class Artwork:
    def __init__(self, folder):
        self.config = {"player": ((46, 61), (24, 49), 1.0), "scout": ((34, 45), (20, 35), .89),
                       "guard": ((46, 58), (26, 47), .88), "sentry": ((41, 52), (23, 44), .91),
                       "mirror": ((49, 62), (26, 47), 1.0), "boss": ((102, 113), (58, 103), .96)}
        atlas = extract_atlas(folder / "vehicles.png")
        self.has_atlas = atlas is not None
        self.hulls, self.turrets = {}, {}
        for kind, (body_size, turret_size, tint) in self.config.items():
            source = atlas[0 if kind == "player" else 2 if kind == "boss" else 1] if atlas else polygon_vehicle(kind)
            self.hulls[kind] = centered(source, body_size, .50)
            source = (atlas[3] if atlas else polygon_turret()).copy()
            if tint < 1:
                value = round(tint * 255)
                source.fill((255, value, value - 10, 255), special_flags=pg.BLEND_RGBA_MULT)
            self.turrets[kind] = centered(source, turret_size, .73)
        try:
            self.cover = cover_fit(pg.image.load(str(folder / "cover.jpg")).convert(), COVER)
        except (pg.error, OSError):
            self.cover = None
        self.terrain = []
        for name in ("yard-crossing", "relay-night", "foundry"):
            try:
                image = cover_fit(pg.image.load(str(folder / f"{name}.jpg")).convert(), ARENA)
            except (pg.error, OSError):
                image = None
            self.terrain.append(image)
        self.dim = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        self.dim.fill((9, 14, 19, 174))

    @staticmethod
    def button(surface, app, rect, label, action, strong=True):
        hovered = rect.collidepoint(app.cursor)
        color = "#C6EBF5" if hovered and strong else CYAN if strong else "#334852" if hovered else INK
        pane(surface, rect, color, None if strong else LINE, 7)
        text(surface, label, rect.centerx, rect.centery, 23 if strong else 19,
             "#172430" if strong else PAPER, bold=True, anchor="center")
        app.buttons.append((rect, action))

    def paint(self, surface, app):
        app.buttons.clear()
        if app.mode == "menu":
            self.menu(surface, app)
            return
        battle = app.battle
        dx = round(sin(battle.elapsed * 78) * battle.shake * .64)
        dy = round(sin(battle.elapsed * 101) * battle.shake * .49)
        layer = self.arena(battle)
        surface.fill(BG)
        surface.blit(layer, (ARENA.x + dx, ARENA.y + dy), ARENA)
        self.hud(surface, app, battle)
        if app.mode == "clear":
            self.secured(surface, app, battle)
        elif app.mode != "play":
            self.overlay(surface, app, battle)

    def menu(self, surface, app):
        surface.fill(BG)
        pane(surface, (30, 105, 1140, 552), INK, LINE, 12)
        if self.cover:
            surface.blit(self.cover, COVER)
        else:
            surface.blit(floor(0), COVER, pg.Rect(340, 123, COVER.w, COVER.h))
            for i, (kind, pos) in enumerate((("player", (843, 397)), ("guard", (1017, 237)), ("boss", (783, 209)))):
                self.vehicle(surface, kind, V(pos), -pi * .31, -pi * .41 + .15 * i)
        text(surface, "IRONLINE", 68, 164, 70, PAPER, bold=True)
        text(surface, "Clear two arenas and defeat Atlas.", 72, 258, 25, CYAN, bold=True)
        for i, (name, *_rest) in enumerate(LEVELS):
            y = 334 + 39 * i
            text(surface, f"0{i + 1}", 73, y, 16, ORANGE if i == 2 else MUTED, bold=True)
            text(surface, name, 112, y - 4, 22, PAPER, bold=True)
        self.button(surface, app, MENU_BUTTON, "Start campaign", "start")
        text(surface, "or press Enter", 331, 547, 17, MUTED, anchor="midleft")
        text(surface, "Drive over field modules to upgrade your tank.", 73, 470, 16, MUTED)
        text(surface, "WASD or arrows   Drive    Mouse   Aim    Hold left click   Fire    Space   Boost", 31, 693, 16, MUTED)
        text(surface, "M   Sound " + ("on" if app.audio.enabled else "off"), 842, 693, 15, MUTED, anchor="topright")
        self.button(surface, app, DISPLAY_BUTTON, "Windowed" if app.fullscreen else "Fullscreen", "display", False)
        self.button(surface, app, QUIT_BUTTON, "Quit", "quit", False)

    def arena(self, battle):
        view = floor(battle.stage, self.terrain[battle.stage]).copy()
        view.set_clip(ARENA.inflate(-3, -3))
        for point, heading, moment in battle.tracks:
            fade = max(0, 1 - (battle.elapsed - moment) / 6.5)
            tone = (round(39 - fade * 13), round(49 - fade * 15), round(58 - fade * 18))
            sideways = aim_vector(heading + pi / 2)
            for side in (-1, 1):
                mark = point + sideways * (side * 15)
                pg.draw.line(view, tone, mark - sideways * 3, mark + sideways * 3, 2)
        if battle.stage == 0:
            train = battle.train
            if train:
                pg.draw.rect(view, "#302720", train.move(4, 7), border_radius=5)
                for index in range(TRAIN_CARS):
                    view.blit(train_car(index == TRAIN_CARS - 1), (train.left + index * CAR_WIDTH, train.top))
                cast_light(view, (train.right + 5, train.centery), 64, (43, 29, 11))
            signal = ORANGE if battle.train_warning and sin(battle.elapsed * 16) > 0 else (
                RED if train else "#627269"
            )
            for x in (59, WIDTH - 59):
                for y in (RAIL_Y - 45, RAIL_Y + 45):
                    pg.draw.circle(view, "#282A28", (x, y), 11)
                    pg.draw.circle(view, signal, (x, y), 6)
        for barrier in battle.barriers:
            box = barrier.rect
            source = cover_tile(box.w, box.h, barrier.breakable, battle.stage)
            view.blit(source, box)
            if barrier.breakable and barrier.hp <= 2:
                pg.draw.line(view, "#E0AC73", (box.x + 5, box.y + 14), (box.right - 8, box.bottom - 9), 2)

        for pickup in battle.pickups:
            x, y = pickup.pos
            color = MODULE_COLORS[pickup.kind]
            halo = 21 + round(3 * sin(battle.elapsed * 5 + x))
            if pickup.kind == "overcharge":
                cast_light(view, pickup.pos, 46, (58, 39, 15))
                pg.draw.circle(view, color, pickup.pos, halo + 6, 2)
                pane(view, (x - 17, y - 13, 34, 26), "#55401F", color, 4)
                for strap in (-11, 11):
                    pg.draw.line(view, "#9A6B37", (x + strap, y - 11), (x + strap, y + 11), 2)
                module_mark(view, pickup.kind, pickup.pos, color)
                seconds = max(0, SUPPLY_EXPIRES_AT - battle.elapsed)
                pane(view, (x - 75, y + 30, 150, 24), "#251F18", "#8E6235", 5)
                text(view, f"SUPPLY DROP · {seconds:.0f}s", x, y + 42, 14,
                     color, bold=True, anchor="center")
                continue
            cast_light(view, pickup.pos, 31, (24, 47, 38))
            pg.draw.circle(view, color, pickup.pos, halo, 1)
            pane(view, (x - 13, y - 13, 26, 26), "#233742", color, 6)
            module_mark(view, pickup.kind, pickup.pos, color)
            text(view, UPGRADES[pickup.kind][0], x, y + 26, 14, color, bold=True, anchor="midtop")
            if pickup.kind in SALVAGE_KINDS:
                detail = "Draws fire when you boost" if pickup.kind == "decoy" else "Shells bounce twice"
                text(view, detail, x, y + 44, 13, PAPER, anchor="midtop")

        for enemy in battle.enemies:
            if enemy.charge > 0:
                position = enemy.pos
                base = aim_vector(enemy.target)
                color = "#D58B61" if enemy.kind != "boss" else "#FFAE77"
                if enemy.attack == "ring":
                    pg.draw.circle(view, color, position, enemy.radius + 22 + round(enemy.charge * 30), 2)
                    pg.draw.circle(view, "#955F49", position, enemy.radius + 31, 1)
                else:
                    if enemy.attack == "fan":
                        spread = (-.5, 0, .5) if enemy.phase > 1 else (-.35, 0, .35)
                    else:
                        spread = (-.18, 0, .18) if enemy.attack == "burst" else (0,)
                    for a in spread:
                        pg.draw.line(view, color, position, position + base.rotate_rad(a) * 850,
                                     2 if a == 0 else 1)

        target = battle.shield_target
        if target and (point := battle.bank_point(target.pos)) is not None:
            pg.draw.line(view, "#5C8193", battle.pos, point, 1)
            pg.draw.circle(view, BRIGHT, point, 12, 2)
            pg.draw.circle(view, CYAN, point, 4)
            x = max(92, min(WIDTH - 92, point.x))
            y = max(161, min(ARENA.bottom - 24, point.y - 24))
            pane(view, (x - 46, y - 11, 92, 22), "#1B2931", "#5C8193", 5)
            text(view, "BANK HERE", x, y, 14, BRIGHT, bold=True, anchor="center")

        for pulse in battle.pulses:
            direction = pulse.velocity.normalize()
            tint = BRIGHT if pulse.bounced else CYAN if pulse.friendly else "#F3A465"
            tail = pulse.pos - direction * (22 if pulse.friendly else 11)
            if pulse.bounce_point is not None and pulse.bounce_point.distance_squared_to(pulse.pos) < 104 ** 2:
                impact = pulse.bounce_point
                pg.draw.aaline(view, "#719EAD", impact - pulse.incoming * 66, impact)
                pg.draw.aaline(view, "#A78A68", impact, pulse.pos)
                pg.draw.circle(view, BRIGHT, impact, 3)
            cast_light(view, pulse.pos, 13, (49, 36, 17) if pulse.bounced or not pulse.friendly else (17, 37, 51))
            pg.draw.line(view, tint, tail, pulse.pos, 4)
            pg.draw.line(view, PAPER, pulse.pos - direction * 7, pulse.pos, 2)
            pg.draw.circle(view, tint, pulse.pos, 4)

        for enemy in battle.enemies:
            self.vehicle(view, enemy.kind, enemy.pos, enemy.facing, enemy.aim,
                         active=enemy.charge > 0, flash=enemy.flash > 0)
            if enemy.shielded:
                radius = enemy.radius + 10
                cast_light(view, enemy.pos, radius + 17, (14, 29, 42))
                pg.draw.circle(view, "#3D7E93", enemy.pos, radius, 2)
                ring = pg.Rect(0, 0, radius * 2, radius * 2)
                ring.center = enemy.pos
                for i in range(3):
                    start = battle.elapsed * .9 + i * 2 * pi / 3
                    pg.draw.arc(view, CYAN, ring, start, start + 1.25, 4)
                if enemy.kind == "mirror":
                    text(view, "MIRROR GUARD", enemy.pos.x, enemy.pos.y - radius - 21,
                         15, CYAN, bold=True, anchor="midtop")
            elif enemy.stunned > 0 and enemy.kind != "boss":
                text(view, "STUNNED", enemy.pos.x, enemy.pos.y - enemy.radius - 50,
                     14, BRIGHT, bold=True, anchor="midtop")
            if enemy.kind != "boss" and not enemy.shielded and enemy.hp < UNITS[enemy.kind][0]:
                meter(view, (enemy.pos.x - 18, enemy.pos.y - 34, 36, 4),
                      enemy.hp / UNITS[enemy.kind][0], ORANGE)

        if battle.invulnerable > 0:
            pg.draw.circle(view, "#557E8D" if battle.boost > 0 else "#9B695E", battle.pos, 26, 2)
        if battle.boost > 0:
            behind = battle.pos - aim_vector(battle.facing) * 29
            pg.draw.circle(view, "#72A8BB", behind, 15, 2)
            pg.draw.circle(view, CYAN, behind, 7)
        if battle.decoy is not None:
            self.vehicle(view, "player", battle.decoy, battle.facing, battle.aim)
            pg.draw.circle(view, MODULE_COLORS["decoy"], battle.decoy, 26, 2)
            text(view, "DECOY", battle.decoy.x, battle.decoy.y + 28, 13,
                 MODULE_COLORS["decoy"], bold=True, anchor="midtop")
        self.vehicle(view, "player", battle.pos, battle.facing, battle.aim, recoil=battle.recoil)
        if battle.overcharge_time > 0:
            tone = MODULE_COLORS["overcharge"]
            rear = battle.pos - aim_vector(battle.facing) * 21
            for side in (-1, 1):
                light = rear + aim_vector(battle.facing + pi / 2) * (side * 15)
                pg.draw.circle(view, tone, light, 4)
        if battle.upgrades:
            marker = battle.pos - aim_vector(battle.facing) * 24
            right = aim_vector(battle.facing + pi / 2)
            bonus = next(iter(battle.upgrades & SALVAGE_KINDS), None)
            for i, kind in enumerate(("loader", "plating", "core", bonus), -1):
                if kind in battle.upgrades:
                    pg.draw.circle(view, MODULE_COLORS[kind], marker + right * (i * 7), 2)
        for part in battle.particles:
            fade = part.life / part.span
            color = tuple(round(base * fade + 39 * (1 - fade)) for base in part.color)
            pg.draw.circle(view, color, part.pos, max(1, round(part.size * fade + 1)))
        view.set_clip(None)
        return view

    def vehicle(self, surface, kind, position, heading, aim, recoil=0, active=False, flash=False):
        size = self.config[kind][0]
        shadow = pg.Rect(0, 0, size[0], int(size[1] * .80))
        shadow.center = (position.x + 5, position.y + 7)
        pg.draw.ellipse(surface, "#151E26", shadow)
        lower = pg.transform.rotozoom(self.hulls[kind], -degrees(heading) - 90, 1)
        surface.blit(lower, lower.get_rect(center=position))
        upper = pg.transform.rotozoom(self.turrets[kind], -degrees(aim) - 90, 1)
        mount = position - aim_vector(aim) * recoil * 7
        surface.blit(upper, upper.get_rect(center=mount))
        for sign in (-1, 1):
            front = position + aim_vector(heading) * (size[1] * .33)
            front += aim_vector(heading + pi / 2) * sign * (size[0] * .34)
            color = CYAN if kind == "player" else "#FFCF91" if active else "#BD7C5D"
            pg.draw.circle(surface, color, front, 3 if kind == "boss" else 2)
        if flash:
            pg.draw.circle(surface, "#C6AB85", position, size[0] // 2 + 2, 1)
        if active:
            pg.draw.circle(surface, ORANGE, position + aim_vector(aim) * size[1] * .40, 5)

    @staticmethod
    def hud(surface, app, battle):
        text(surface, "IRONLINE", 30, 17, 34, PAPER, bold=True)
        text(surface, f"LEVEL {battle.stage + 1} / 3", 31, 65, 16, ARENA_ACCENTS[battle.stage], bold=True)
        text(surface, battle.name, 253, 25, 32, PAPER, bold=True)
        if battle.stage == 2:
            label = "Final boss · Atlas"
        else:
            remaining = len(battle.enemies)
            label = f"{remaining} enemy tank{'s' if remaining != 1 else ''} remaining"
        text(surface, label, 256, 66, 16, MUTED)
        text(surface, f"SCORE   {battle.score:,}", 580, 27, 18, PAPER, bold=True)
        text(surface, "MODULES", 581, 65, 14, MUTED, bold=True)
        bonus = next(iter(battle.upgrades & SALVAGE_KINDS), None)
        kinds = ("loader", "plating", "core", bonus) if bonus else ("loader", "plating", "core")
        for i, kind in enumerate(kinds):
            point = (675 + i * 37, 73)
            color = MODULE_COLORS[kind] if kind in battle.upgrades else "#627782"
            pg.draw.circle(surface, color, point, 13, 1)
            module_mark(surface, kind, point, color, .88)
        text(surface, f"ARMOR   {battle.health} / {battle.max_health}", 914, 30, 20,
             CYAN if battle.health > 30 else RED, bold=True)
        meter(surface, (916, 66, 250, 8), battle.health / battle.max_health, CYAN if battle.health > 30 else RED)
        if battle.stage == 2 and battle.enemies:
            boss = battle.enemies[0]
            pane(surface, (380, 124, 440, 48), "#15222C", None, 7)
            text(surface, "ATLAS", 395, 129, 15, ORANGE, bold=True)
            if boss.shielded or boss.stunned > 0:
                flag = "SHIELD UP" if boss.shielded else "STUNNED"
                text(surface, flag, 600, 138, 14, CYAN if boss.shielded else BRIGHT, bold=True, anchor="center")
            text(surface, f"PHASE {boss.phase} / 3", 805, 129, 14, MUTED, bold=True, anchor="topright")
            meter(surface, (396, 155, 407, 6), boss.hp / UNITS["boss"][0], ORANGE if boss.phase < 3 else RED)
        if app.mode == "play":
            target = battle.shield_target
            if battle.train_warning or battle.train:
                hint = "TRAIN APPROACHING · Clear the tracks" if battle.train_warning else "TRAIN CROSSING"
            elif any(p.kind == "overcharge" for p in battle.pickups):
                hint = "SUPPLY DROP · Drive over the gold crate"
            elif target:
                hint = "Shield up · Aim at the BANK HERE marker" if battle.bank_point(target.pos) else (
                    "Shield up · Move to a clear angle for a bank shot"
                )
            elif battle.stage == 0 and not battle.has_fired:
                hint = "Aim with the mouse. Hold the left mouse button to fire."
            else:
                hint = battle.summary if battle.stage > 0 and battle.elapsed < 2.4 else ""
            if hint:
                width = font(15, True).size(hint)[0] + 29
                pane(surface, (44, ARENA.top + 13, width, 32), "#1A272F", "#4D6570", 6)
                text(surface, hint, 57, ARENA.top + 20, 15, PAPER, bold=True)
        if battle.last_pickup and battle.pickup_time > 0 and app.mode in {"play", "clear"}:
            name, effect = UPGRADES[battle.last_pickup]
            tint = MODULE_COLORS[battle.last_pickup]
            pane(surface, (46, 206, 330, 65), "#192832", tint, 8)
            module_mark(surface, battle.last_pickup, (65, 228), tint, 1.14)
            text(surface, name, 82, 214, 20, tint, bold=True)
            text(surface, effect, 82, 242, 15, PAPER)
        if app.mode == "play" and battle.overcharge_time > 0:
            tint = MODULE_COLORS["overcharge"]
            text(surface, "OVERCHARGE", 916, 83, 14, tint, bold=True)
            text(surface, f"{battle.overcharge_time:.1f}s", 1166, 83, 14, tint, bold=True, anchor="topright")
            meter(surface, (916, 103, 250, 4), battle.overcharge_time / OVERCHARGE_DURATION, tint)
        text(surface, "WASD / arrows   Drive    Mouse   Aim    Hold left click   Fire    Esc   Pause", 30, 703, 16, MUTED)
        text(surface, "F / F11   Display", 722, 703, 15, MUTED)
        text(surface, "BOOST   SPACE", 916, 689, 16, PAPER, bold=True)
        text(surface, "READY" if battle.boost_cooldown <= 0 else f"{battle.boost_cooldown:.1f}s",
             1166, 689, 15, CYAN, bold=True, anchor="topright")
        meter(surface, (918, 719, 249, 5), 1 - battle.boost_cooldown / BOOST_COOLDOWN, CYAN)
        if app.mode == "play" and ARENA.collidepoint(app.cursor):
            x, y = app.cursor
            pg.draw.circle(surface, CYAN, (x, y), 9, 1)
            for a, b in (((x - 15, y), (x - 7, y)), ((x + 7, y), (x + 15, y)),
                         ((x, y - 15), (x, y - 7)), ((x, y + 7), (x, y + 15))):
                pg.draw.line(surface, CYAN, a, b, 2)

    def overlay(self, surface, app, battle):
        surface.blit(self.dim, (0, 0))
        if app.mode == "brief":
            self.briefing(surface, app)
            return
        card = pg.Rect(333, 238, 534, 313)
        pane(surface, card, "#1A2630", "#4D6570", 11)
        if app.mode == "pause":
            title, detail, button, action, tint = "Paused", "Resume the current arena.", "Resume", "resume", CYAN
        elif app.mode == "victory":
            title = "Campaign complete"
            detail, button, action, tint = f"Atlas defeated · {battle.score:,} points", "Play again", "start", CYAN
        else:
            title = "Tank disabled"
            detail, button, action, tint = f"Restart level {battle.stage + 1} with full armor.", "Retry level", "retry", RED
        text(surface, title, 362, 287, 46, PAPER, bold=True)
        text(surface, detail, 365, 377, 20, tint)
        self.button(surface, app, MODAL_BUTTON, button, action)
        self.button(surface, app, SECOND_BUTTON, "Main menu", "menu", False)

    def secured(self, surface, app, battle):
        pane(surface, (42, 120, 1116, 58), "#172A33", "#577989", 8)
        text(surface, "Arena secure", 57, 126, 23, CYAN, bold=True)
        uncollected = any(p.kind != "repair" for p in battle.pickups)
        detail = "Collect any remaining field modules before advancing." if uncollected else (
            "Your installed modules carry into the next arena."
        )
        if any(p.kind in SALVAGE_KINDS for p in battle.pickups):
            detail = "Drive to a salvage module and press E to install it."
        text(surface, detail, 58, 154, 15, PAPER)
        text(surface, "or press Enter", 920, 148, 15, MUTED, anchor="midright")
        self.button(surface, app, CLEAR_BUTTON, "Next level", "advance")

    def briefing(self, surface, app):
        pane(surface, (281, 195, 638, 410), "#1A2630", "#58717C", 11)
        text(surface, "LEVEL 1 OF 3", 315, 223, 16, CYAN, bold=True)
        text(surface, "Freight Yard", 313, 252, 50, PAPER, bold=True)
        text(surface, "Destroy five enemy tanks to unlock the Relay Station.", 315, 317, 18, PAPER)
        text(surface, "Collect the Quick Loader. Clear the tracks when the signal flashes.", 315, 345, 17, CYAN)
        for x, y, action, control in (
            (315, 384, "DRIVE", "WASD or arrow keys"),
            (609, 384, "AIM", "Move the mouse"),
            (315, 448, "FIRE", "Hold the left mouse button"),
            (609, 448, "BOOST", "Press Space"),
        ):
            text(surface, action, x, y, 15, CYAN, bold=True)
            text(surface, control, x, y + 20, 18, PAPER)
        self.button(surface, app, BRIEF_DEPLOY, "Deploy", "deploy")
        self.button(surface, app, BRIEF_BACK, "Main menu", "menu", False)
        text(surface, "Enter to deploy", 740, 544, 16, MUTED, anchor="midleft")
