"""Pygame Zero entry point for Ironline."""

from array import array
from io import BytesIO
from math import exp, pi, sin
import os
from pathlib import Path
from random import Random
import wave

import pygame
from pgzero.constants import keys, mouse

from battle import ARENA, Battle, HEIGHT, V, WIDTH
from visuals import Artwork

TITLE = "Ironline"
ASSETS = Path(__file__).resolve().parent / "assets"
MENU_MODES = {"menu", "brief"}


class Audio:
    def __init__(self):
        self.library = {}
        self.menu_active = False
        self.ambience = None
        self.voice = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            rng = Random(871)
            clips = {
                "fire": (.09, 155, .66, .25), "ricochet": (.11, 720, .33, .29),
                "hit": (.10, 290, .55, .24), "break": (.35, 82, .61, .46),
                "hurt": (.19, 110, .36, .42), "boost": (.22, 325, .48, .24),
                "bossfire": (.29, 76, .53, .46), "charge": (.22, 456, .15, .27),
                "clear": (.47, 520, .02, .37), "victory": (.68, 555, .02, .52),
                "pickup": (.32, 660, .04, .44),
                "train": (.72, 173, .13, .37), "shield": (.10, 420, .26, .24),
                "shatter": (.36, 840, .36, .48),
                "supply": (.27, 245, .28, .30),
            }
            for name, (duration, pitch, noise, volume) in clips.items():
                samples = array("h")
                for i in range(round(duration * 22050)):
                    t = i / 22050
                    envelope = min(1.0, t * 340, (duration - t) * 120) * exp(-2.7 * t / duration)
                    tone = sin(2 * pi * (pitch * t - .26 * pitch * t * t / duration))
                    if name in {"clear", "victory", "pickup"}:
                        tone = .56 * tone + .24 * sin(2 * pi * pitch * 1.5 * t) + .19 * sin(2 * pi * pitch * 2 * t)
                    sample = tone * (1 - noise) + rng.uniform(-1, 1) * noise
                    samples.append(round(12700 * volume * envelope * sample))
                data = BytesIO()
                with wave.open(data, "wb") as file:
                    file.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
                    file.writeframes(samples.tobytes())
                data.seek(0)
                self.library[name] = pygame.mixer.Sound(file=data)
        except pygame.error:
            self.library.clear()
        self.enabled = bool(self.library)
        if not self.enabled:
            return

        pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
        pygame.mixer.set_reserved(2)
        self.ambience = pygame.mixer.Channel(0)
        self.voice = pygame.mixer.Channel(1)
        for name, volume in (
            ("fire", .77), ("pickup", .78), ("overcharge_pickup", .80),
            ("menu_ambience", .24), ("intro", .84),
        ):
            try:
                sound = pygame.mixer.Sound(str(ASSETS / "audio" / f"{name}.wav"))
            except (pygame.error, OSError):
                continue
            sound.set_volume(volume)
            self.library[name] = sound

    def set_menu(self, active):
        if self.menu_active != active:
            self.menu_active = active
            self.sync_ambience()

    def sync_ambience(self):
        if not self.enabled:
            return
        if not self.menu_active:
            self.ambience.stop()
            self.voice.stop()
        elif loop := self.library.get("menu_ambience"):
            self.ambience.play(loop, loops=-1, fade_ms=400)

    def welcome(self):
        if self.enabled and (intro := self.library.get("intro")):
            self.voice.play(intro)

    def toggle(self):
        if self.library:
            self.enabled = not self.enabled
            if self.enabled:
                self.sync_ambience()
            else:
                pygame.mixer.stop()

    def play(self, name):
        if not self.enabled:
            return
        sound = self.library.get(name)
        if sound is None and name == "overcharge_pickup":
            sound = self.library.get("pickup")
        if sound is not None:
            sound.play()


class Ironline:
    def __init__(self):
        self.art = Artwork(ASSETS)
        self.audio = Audio()
        self.mode = "menu"
        self.battle = None
        self.checkpoint_score = 0
        self.checkpoint_upgrades = set()
        self.buttons = []
        self.cursor = ARENA.center
        self.shooting = False
        self.resume_mode = "play"
        self.fullscreen = False
        self.frame = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.viewport = pygame.Rect(0, 0, WIDTH, HEIGHT)
        if pygame.display.get_driver() != "dummy" and os.environ.get("IRONLINE_WINDOWED") != "1":
            self.toggle_display()
        self.audio.set_menu(True)
        self.audio.welcome()

    def toggle_display(self):
        use_fullscreen = not self.fullscreen
        try:
            surface = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if use_fullscreen else (
                pygame.display.set_mode((WIDTH, HEIGHT))
            )
        except pygame.error:
            return
        self.fullscreen = use_fullscreen
        screen.surface = surface
        self.viewport = pygame.Rect(0, 0, WIDTH, HEIGHT).fit(surface.get_rect())
        self.cursor = self.logical_pointer(pygame.mouse.get_pos())
        self.shooting = False
        pygame.mouse.set_visible(self.mode != "play" or not ARENA.collidepoint(self.cursor))

    def logical_pointer(self, point):
        area = self.viewport
        return (int((point[0] - area.x) * WIDTH // area.w),
                int((point[1] - area.y) * HEIGHT // area.h))

    def mode_change(self, mode):
        self.mode = mode
        self.buttons.clear()
        self.shooting = False
        self.audio.set_menu(mode in MENU_MODES)
        pygame.mouse.set_visible(mode != "play" or not ARENA.collidepoint(self.cursor))

    def start(self):
        self.checkpoint_score = 0
        self.checkpoint_upgrades.clear()
        self.battle = Battle(0)
        self.mode_change("brief")

    def advance(self):
        if self.mode != "clear":
            return
        self.checkpoint_score = self.battle.score
        self.checkpoint_upgrades = self.battle.upgrades.copy()
        self.battle = Battle(self.battle.stage + 1, self.checkpoint_score, self.checkpoint_upgrades)
        self.mode_change("play")

    def retry(self):
        self.battle = Battle(self.battle.stage, self.checkpoint_score, self.checkpoint_upgrades)
        self.mode_change("play")

    def tick(self, dt, movement):
        if self.mode not in {"play", "clear"}:
            return
        self.battle.update(dt, movement, V(self.cursor), self.shooting and ARENA.collidepoint(self.cursor))
        for sound in dict.fromkeys(self.battle.sounds):
            self.audio.play(sound)
        self.battle.sounds.clear()
        if self.battle.outcome and self.battle.outcome != self.mode:
            self.mode_change(self.battle.outcome)
            if self.mode in {"clear", "victory"}:
                self.audio.play(self.mode)

    def dispatch(self, action):
        if action == "start":
            self.start()
        elif action == "deploy" and self.mode == "brief":
            self.mode_change("play")
        elif action == "advance":
            self.advance()
        elif action == "retry":
            self.retry()
        elif action == "resume":
            self.mode_change(self.resume_mode)
        elif action == "menu":
            self.mode_change("menu")
        elif action == "display":
            self.toggle_display()
        elif action == "quit":
            pygame.event.post(pygame.event.Event(pygame.QUIT))


instance = None


def game():
    global instance
    if instance is None:
        instance = Ironline()
    return instance


def motion():
    x = int(keyboard.d or keyboard.right) - int(keyboard.a or keyboard.left)
    y = int(keyboard.s or keyboard.down) - int(keyboard.w or keyboard.up)
    move = V(x, y)
    return move.normalize() if move.length_squared() else move


def draw():
    app = game()
    surface = screen.surface
    if app.viewport.size == surface.get_size() == (WIDTH, HEIGHT):
        app.art.paint(surface, app)
    else:
        app.art.paint(app.frame, app)
        surface.fill("#090F16")
        scaled = pygame.transform.smoothscale(app.frame, app.viewport.size)
        surface.blit(scaled, app.viewport)


def update(dt):
    game().tick(dt, motion())


def on_mouse_move(pos):
    app = game()
    app.cursor = app.logical_pointer(pos)
    pygame.mouse.set_visible(app.mode != "play" or not ARENA.collidepoint(app.cursor))


def on_mouse_down(pos, button):
    app = game()
    pos = app.logical_pointer(pos)
    app.cursor = pos
    if button != mouse.LEFT:
        return
    if app.mode == "play":
        app.shooting = ARENA.collidepoint(pos)
    else:
        for rect, action in app.buttons:
            if rect.collidepoint(pos):
                app.dispatch(action)
                break


def on_mouse_up(button):
    if button == mouse.LEFT:
        game().shooting = False


def on_key_down(key):
    app = game()
    if key in (keys.F, keys.F11):
        app.toggle_display()
    elif key == keys.SPACE and app.mode in {"play", "clear"}:
        app.battle.boost_now(motion())
    elif key in (keys.RETURN, keys.KP_ENTER):
        action = {"menu": "start", "brief": "deploy", "clear": "advance", "defeat": "retry",
                  "victory": "start", "pause": "resume"}.get(app.mode)
        if action:
            app.dispatch(action)
    elif key == keys.ESCAPE and app.mode in {"play", "clear", "pause"}:
        if app.mode == "pause":
            app.dispatch("resume")
        else:
            app.resume_mode = app.mode
            app.mode_change("pause")
    elif key == keys.ESCAPE and app.mode == "brief":
        app.mode_change("menu")
    elif key == keys.ESCAPE and app.mode == "menu":
        app.dispatch("quit")
    elif key == keys.R and app.mode in {"pause", "defeat"}:
        app.retry()
    elif key == keys.E and app.mode == "clear":
        app.battle.collect_pickups(salvage=True)
    elif key == keys.M:
        app.audio.toggle()


if __name__ == "__main__":
    import pgzrun

    pgzrun.go()
