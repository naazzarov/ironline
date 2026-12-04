"""Arena layouts, vehicle control, and arcade projectile rules."""

from collections import deque
from dataclasses import dataclass
from math import atan2, ceil, exp, pi, sin
from random import Random

import pygame as pg

V = pg.Vector2
ARENA = pg.Rect(30, 114, 1140, 564)
CELL = 34
WIDTH, HEIGHT = 1200, 740
BASE_HEALTH = 100
BOOST_COOLDOWN = 3.1
UPGRADES = {
    "loader": ("Quick Loader", "Fires 33% faster."),
    "plating": ("Armor Plating", "Maximum armor increased to 135."),
    "core": ("Pulse Core", "Each shot deals 1 extra damage."),
    "repair": ("Field Repair", "Restores up to 30 armor."),
}
SUPPLIES = (
    (("loader", 369, 586), ("repair", 975, 482)),
    (("plating", 665, 296), ("core", 875, 533), ("repair", 244, 571)),
    (("repair", 169, 588), ("repair", 1048, 593)),
)

LEVELS = (
    ("Freight Yard", "Clear the yard to unlock the Relay Station.",
     (119, 562),
     ((268, 193, 151, 45, 0), (264, 430, 151, 49, 0), (515, 302, 58, 145, 0),
      (703, 179, 102, 42, 0), (751, 526, 153, 45, 0), (974, 376, 115, 44, 0),
      (622, 361, 48, 45, 4), (441, 552, 53, 50, 4)),
     (("scout", 1015, 242), ("scout", 953, 588), ("scout", 667, 230),
      ("scout", 662, 582), ("guard", 866, 341))),
    ("Relay Station", "Defeat the patrol and sentries to unlock the Foundry Core.",
     (120, 584),
     ((213, 193, 163, 57, 0), (212, 438, 169, 55, 0), (471, 243, 66, 134, 0),
      (573, 494, 146, 48, 0), (786, 197, 54, 181, 0), (969, 462, 104, 51, 0),
      (672, 180, 48, 47, 4), (405, 507, 53, 50, 4), (899, 280, 57, 47, 4)),
     (("scout", 641, 279), ("scout", 863, 580), ("scout", 1083, 356),
      ("guard", 756, 420), ("guard", 1009, 225), ("sentry", 633, 201),
      ("sentry", 1050, 582))),
    ("Foundry Core", "Defeat Atlas, the final boss.",
     (600, 596),
     ((218, 276, 111, 44, 0), (871, 277, 111, 44, 0),
      (343, 485, 59, 57, 5), (799, 485, 59, 57, 5)),
     (("boss", 600, 216),)),
)

# Health, collision radius, speed, and score for each fictional vehicle.
UNITS = {"scout": (5, 17, 133, 150), "guard": (13, 23, 85, 350),
         "sentry": (9, 20, 55, 250), "boss": (116, 46, 73, 2500)}


def bearing(vector):
    return atan2(vector.y, vector.x)


def aim_vector(angle):
    return V(1, 0).rotate_rad(angle)


def turn_towards(angle, target, step):
    difference = (target - angle + pi) % (2 * pi) - pi
    return angle + max(-step, min(step, difference))


@dataclass
class Barrier:
    rect: pg.Rect
    hp: int
    breakable: bool


@dataclass
class Enemy:
    kind: str
    pos: V
    hp: int
    radius: int
    speed: int
    value: int
    facing: float = pi / 2
    aim: float = pi / 2
    cooldown: float = .7
    charge: float = 0.0
    attack: str = ""
    target: float = pi / 2
    flash: float = 0.0
    shot_index: int = 0

    @property
    def phase(self):
        if self.kind != "boss":
            return 1
        limit = UNITS["boss"][0]
        return 3 if self.hp * 3 <= limit else 2 if self.hp * 3 <= 2 * limit else 1


@dataclass
class Pickup:
    kind: str
    pos: V


@dataclass
class Pulse:
    pos: V
    velocity: V
    friendly: bool
    damage: int
    life: float
    bounced: bool = False
    bounce_point: V | None = None
    incoming: V | None = None


@dataclass
class Particle:
    pos: V
    velocity: V
    life: float
    span: float
    color: tuple
    size: int = 2


class Battle:
    def __init__(self, stage, previous_score=0, upgrades=()):
        self.stage = stage
        name, summary, spawn, obstacles, vehicles = LEVELS[stage]
        self.name = name
        self.summary = summary
        self.pos = V(spawn)
        self.facing = self.aim = -pi / 2
        self.velocity = V()
        self.upgrades = set(upgrades)
        self.health = self.max_health
        self.pickups = [Pickup(kind, V(x, y)) for kind, x, y in SUPPLIES[stage]]
        self.last_pickup = None
        self.pickup_time = 0.0
        self.score = previous_score
        self.kills = 0
        self.boost = 0.0
        self.boost_cooldown = 0.0
        self.boost_vector = V()
        self.invulnerable = 0.0
        self.reload = 0.0
        self.has_fired = False
        self.recoil = 0.0
        self.shake = 0.0
        self.elapsed = 0.0
        self.outcome = None
        self.barriers = [Barrier(pg.Rect(x, y, w, h), hp, hp > 0) for x, y, w, h, hp in obstacles]
        self.enemies = [Enemy(kind, V(x, y), *UNITS[kind], cooldown=.8 + index * .36)
                        for index, (kind, x, y) in enumerate(vehicles)]
        self.pulses = []
        self.particles = []
        self.tracks = deque(maxlen=92)
        self.track_anchor = V(self.pos)
        self.sounds = []
        self.rng = Random(87 + stage * 193)
        self.nav_age = 0.0
        self.nav = {}
        self.walkable = set()
        self.rebuild_navigation()

    @property
    def max_health(self):
        return BASE_HEALTH + (35 if "plating" in self.upgrades else 0)

    @property
    def fire_delay(self):
        return .235 * .75 if "loader" in self.upgrades else .235

    @property
    def shot_damage(self):
        return 2 + int("core" in self.upgrades)

    def set_shake(self, intensity):
        self.shake = max(self.shake, intensity)

    def flare(self, point, color, count=12, speed=115, size=3):
        for _ in range(count):
            duration = self.rng.uniform(.12, .42)
            kick = V(self.rng.uniform(.25, 1) * speed, 0).rotate(self.rng.randrange(360))
            self.particles.append(Particle(V(point), kick, duration, duration, color, size))

    def in_arena(self, point, radius):
        return (ARENA.left + radius <= point.x <= ARENA.right - radius
                and ARENA.top + radius <= point.y <= ARENA.bottom - radius)

    def open_position(self, point, radius):
        return self.in_arena(point, radius) and all(
            not barrier.rect.inflate(radius * 2, radius * 2).collidepoint(point)
            for barrier in self.barriers
        )

    def move(self, point, vector, radius):
        x = V(point.x + vector.x, point.y)
        if not self.open_position(x, radius):
            x = V(point)
        y = V(x.x, x.y + vector.y)
        return y if self.open_position(y, radius) else x

    def body_center(self, cell):
        return V(ARENA.left + CELL * (cell[0] + .5), ARENA.top + CELL * (cell[1] + .5))

    def body_cell(self, point):
        return int((point.x - ARENA.left) // CELL), int((point.y - ARENA.top) // CELL)

    def rebuild_navigation(self):
        self.walkable = {(x, y) for x in range(ARENA.w // CELL) for y in range(ARENA.h // CELL)
                         if self.open_position(self.body_center((x, y)), 25)}
        self.nav_age = 0.0

    def navigation(self):
        start = self.body_cell(self.pos)
        if start not in self.walkable:
            start = min(self.walkable, key=lambda cell: self.body_center(cell).distance_squared_to(self.pos))
        distances = {start: 0}
        queue = deque([start])
        while queue:
            x, y = queue.popleft()
            for cell in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if cell in self.walkable and cell not in distances:
                    distances[cell] = distances[x, y] + 1
                    queue.append(cell)
        self.nav = distances

    def visible(self, start, stop, margin=0):
        return all(not barrier.rect.inflate(margin * 2, margin * 2).clipline(start, stop)
                   for barrier in self.barriers)

    def steer(self, point, goal, radius):
        if self.visible(point, goal, radius + 2) or radius >= 40:
            return goal - point
        cell = self.body_cell(point)
        x, y = cell
        options = ((x+1, y), (x-1, y), (x, y+1), (x, y-1), cell)
        cost = self.nav.get(cell, 1_000)
        reasonable = [other for other in options if other in self.nav and self.nav[other] <= cost]
        if reasonable:
            closest = min(reasonable, key=lambda other: self.nav[other])
            return self.body_center(closest) - point
        return goal - point

    def boost_now(self, direction):
        if self.boost_cooldown > 0 or self.outcome not in {None, "clear"}:
            return
        self.boost_vector = direction.normalize() if direction.length_squared() else aim_vector(self.facing)
        self.boost = .22
        self.boost_cooldown = BOOST_COOLDOWN
        self.invulnerable = max(self.invulnerable, .29)
        self.sounds.append("boost")
        self.flare(self.pos, (141, 190, 226), 18, 155)

    def update(self, dt, movement, cursor, firing):
        if self.outcome not in {None, "clear"}:
            return
        dt = min(.055, dt)
        steps = max(1, ceil(dt * 120))
        for _ in range(steps):
            self.step(dt / steps, movement, cursor, firing and self.outcome is None)
            if self.outcome not in {None, "clear"}:
                break

    def step(self, dt, movement, cursor, firing):
        self.elapsed += dt
        self.reload -= dt
        self.recoil = max(0, self.recoil - dt * 7)
        self.shake = max(0, self.shake - dt * 30)
        self.boost = max(0, self.boost - dt)
        self.boost_cooldown = max(0, self.boost_cooldown - dt)
        self.invulnerable = max(0, self.invulnerable - dt)
        self.pickup_time = max(0, self.pickup_time - dt)
        self.nav_age -= dt
        if self.nav_age <= 0 and self.enemies:
            self.navigation()
            self.nav_age = .23

        to_mouse = cursor - self.pos
        if to_mouse.length_squared() > 10:
            self.aim = bearing(to_mouse)
        if movement.length_squared():
            self.facing = turn_towards(self.facing, bearing(movement), dt * 7.5)
        desired = movement * 233 if self.boost <= 0 else self.boost_vector * 515
        self.velocity += (desired - self.velocity) * (1 - exp(-dt * 13))
        self.pos = self.move(self.pos, self.velocity * dt, 19)
        self.collect_pickups()
        if self.pos.distance_squared_to(self.track_anchor) >= 9 ** 2:
            self.tracks.append((V(self.pos), self.facing, self.elapsed))
            self.track_anchor.update(self.pos)
        while self.tracks and self.elapsed - self.tracks[0][2] > 6.5:
            self.tracks.popleft()

        if firing and self.reload <= 0:
            direction = aim_vector(self.aim)
            self.pulses.append(Pulse(self.pos + direction * 18, direction * 780, True, self.shot_damage, 2.35))
            self.has_fired = True
            self.reload = self.fire_delay
            self.recoil = 1
            self.sounds.append("fire")
            self.flare(self.pos + direction * 30, (156, 230, 255), 4, 72, 2)

        for enemy in self.enemies:
            self.advance_enemy(enemy, dt)
        for pulse in self.pulses[:]:
            if not self.advance_pulse(pulse, dt):
                self.pulses.remove(pulse)

        self.particles = [part for part in self.particles if part.life > dt]
        for part in self.particles:
            part.life -= dt
            part.pos += part.velocity * dt
            part.velocity *= 1 - 3 * dt

        if self.health <= 0:
            self.outcome = "defeat"
        elif not self.enemies and self.outcome is None:
            self.outcome = "victory" if self.stage == len(LEVELS) - 1 else "clear"
            if self.outcome == "clear":
                self.pulses.clear()

    def collect_pickups(self):
        for pickup in self.pickups[:]:
            if self.pos.distance_squared_to(pickup.pos) > 31 ** 2:
                continue
            if pickup.kind == "repair":
                if self.health >= self.max_health:
                    continue
                self.health = min(self.max_health, self.health + 30)
            else:
                old_capacity = self.max_health
                self.upgrades.add(pickup.kind)
                self.health += self.max_health - old_capacity
            self.pickups.remove(pickup)
            self.last_pickup = pickup.kind
            self.pickup_time = 3.2
            self.flare(pickup.pos, (177, 237, 208), 21, 125, 3)
            self.sounds.append("pickup")

    def advance_enemy(self, enemy, dt):
        delta = self.pos - enemy.pos
        distance = delta.length()
        enemy.flash = max(0, enemy.flash - dt)
        if distance < enemy.radius + 21:
            self.hurt(11 if enemy.kind == "scout" else 17)
        if enemy.charge > 0:
            enemy.charge -= dt
            if enemy.charge <= 0:
                self.enemy_fire(enemy)
            return

        enemy.aim = turn_towards(enemy.aim, bearing(delta), dt * (2.7 if enemy.kind == "boss" else 4.4))
        enemy.cooldown -= dt
        line_of_sight = self.visible(enemy.pos, self.pos)
        firing_range = {"scout": 330, "guard": 450, "sentry": 495, "boss": 1020}[enemy.kind]
        if line_of_sight and distance < firing_range and enemy.cooldown <= 0:
            enemy.target = bearing(delta)
            enemy.aim = enemy.target
            if enemy.kind == "boss":
                patterns = ("fan", "ring") if enemy.phase < 3 else ("ring", "fan", "ring")
                enemy.attack = patterns[enemy.shot_index % len(patterns)]
                enemy.charge = .83 if enemy.phase == 1 else .60 if enemy.phase == 2 else .48
                self.sounds.append("charge")
            else:
                enemy.attack = "burst" if enemy.kind == "guard" else "aim"
                enemy.charge = .49 if enemy.kind == "scout" else .65
            return

        standoff = {"scout": 150, "guard": 228, "sentry": 335, "boss": 250}[enemy.kind]
        if (distance > standoff or not line_of_sight) and distance > 5:
            direction = self.steer(enemy.pos, self.pos, enemy.radius)
        elif enemy.kind in {"scout", "boss"} and distance > 5:
            direction = delta.rotate(82 if enemy.shot_index % 2 else -82) * .64
        else:
            return
        if direction.length_squared() < 3:
            return
        direction = direction.normalize()
        for neighbor in self.enemies:
            separation = enemy.pos - neighbor.pos
            if 0 < separation.length_squared() < 49 ** 2:
                direction += separation.normalize() * .43
        if direction.length_squared() > 0:
            enemy.facing = turn_towards(enemy.facing, bearing(direction), dt * 4.7)
            enemy.pos = self.move(enemy.pos, direction.normalize() * enemy.speed * dt, enemy.radius)

    def enemy_fire(self, enemy):
        if enemy.attack == "ring":
            count = 11 if enemy.phase == 1 else 14 if enemy.phase == 2 else 17
            angles = [enemy.target + i * 2 * pi / count for i in range(count)]
        elif enemy.attack == "fan":
            width = 2 if enemy.phase == 1 else 3
            angles = [enemy.target + i * .18 for i in range(-width, width + 1)]
        elif enemy.attack == "burst":
            angles = [enemy.target + offset for offset in (-.18, 0, .18)]
        else:
            angles = [enemy.target]

        boss = enemy.kind == "boss"
        speed = 270 if boss else 255 if enemy.kind != "sentry" else 335
        damage = 20 if boss else 13 if enemy.kind != "scout" else 10
        for angle in angles:
            direction = aim_vector(angle)
            self.pulses.append(Pulse(enemy.pos + direction * (enemy.radius + 7),
                                     direction * speed, False, damage, 4.4))
        enemy.shot_index += 1
        enemy.cooldown = (1.48 - .19 * enemy.phase if boss else
                          1.66 if enemy.kind == "scout" else 2.05 if enemy.kind == "guard" else 1.75)
        self.flare(enemy.pos + aim_vector(enemy.target) * enemy.radius, (255, 161, 91), 7, 90)
        if boss:
            self.sounds.append("bossfire")

    def advance_pulse(self, pulse, dt):
        pulse.life -= dt
        if pulse.life <= 0:
            return False
        old = V(pulse.pos)
        pulse.pos += pulse.velocity * dt
        if not self.in_arena(pulse.pos, 4):
            if not pulse.friendly or pulse.bounced:
                return False
            incoming = V(pulse.velocity)
            if not ARENA.left + 4 <= pulse.pos.x <= ARENA.right - 4:
                pulse.velocity.x *= -1
            if not ARENA.top + 4 <= pulse.pos.y <= ARENA.bottom - 4:
                pulse.velocity.y *= -1
            self.ricochet(pulse, old, incoming)
            return True

        for barrier in self.barriers[:]:
            rect = barrier.rect.inflate(8, 8)
            if not rect.collidepoint(pulse.pos):
                continue
            if barrier.breakable and pulse.friendly:
                barrier.hp -= 1
                self.flare(pulse.pos, (255, 192, 114), 7, 110)
                if barrier.hp <= 0:
                    self.barriers.remove(barrier)
                    self.rebuild_navigation()
                    self.score += 50
                    self.flare(barrier.rect.center, (255, 166, 94), 23, 172, 4)
                    self.sounds.append("break")
                return False

            if pulse.friendly and not pulse.bounced:
                incoming = V(pulse.velocity)
                if old.x < rect.left or old.x >= rect.right:
                    pulse.velocity.x *= -1
                else:
                    pulse.velocity.y *= -1
                self.ricochet(pulse, old, incoming)
                return True
            self.flare(pulse.pos, (148, 167, 166), 3, 40)
            return False

        if pulse.friendly:
            for enemy in self.enemies[:]:
                if pulse.pos.distance_squared_to(enemy.pos) <= (enemy.radius + 4) ** 2:
                    enemy.hp -= pulse.damage + int(pulse.bounced)
                    enemy.flash = .13
                    self.flare(pulse.pos, (255, 200, 125), 8, 115)
                    self.sounds.append("hit")
                    if enemy.hp <= 0:
                        self.enemies.remove(enemy)
                        self.score += enemy.value + (100 if pulse.bounced else 0)
                        self.kills += 1
                        self.flare(enemy.pos, (255, 152, 84), 55 if enemy.kind == "boss" else 24, 193, 4)
                        self.flare(enemy.pos, (248, 225, 168), 11, 132, 3)
                        self.sounds.append("break")
                        self.set_shake(12 if enemy.kind == "boss" else 5)
                    return False
        elif pulse.pos.distance_squared_to(self.pos) < 23 ** 2:
            self.hurt(pulse.damage)
            return False
        return True

    def ricochet(self, pulse, origin, incoming):
        pulse.pos = origin
        pulse.bounced = True
        pulse.bounce_point = V(origin)
        pulse.incoming = incoming.normalize()
        self.flare(origin, (160, 227, 255), 7, 108, 2)
        self.sounds.append("ricochet")

    def hurt(self, damage):
        if self.invulnerable > 0:
            return
        self.health = max(0, self.health - damage)
        self.invulnerable = .57
        self.set_shake(8)
        self.flare(self.pos, (255, 127, 104), 16, 152, 3)
        self.sounds.append("hurt")
