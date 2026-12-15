import math, os, random, pygame
from settings import *
from entities import (BambooPillar, CloneShuriken, Enemy, EnemyProjectile, Fireball,
                      FireZone, ShadowClone, Shuriken)

STAGES={1:{'name':'RUNG TRE','floor':(34,55,49),'accent':(69,135,91),'wall':(18,35,35)},2:{'name':'LANG TUYET','floor':(65,78,99),'accent':(174,213,239),'wall':(31,48,69)},3:{'name':'NUI LUA','floor':(67,39,34),'accent':(230,103,52),'wall':(42,22,24)}}

class BossHazard:
    COLORS = {
        "impact": (255, 95, 70),
        "area": (255, 135, 55),
        "slow": (120, 205, 255),
        "vortex": (180, 225, 255),
        "shockwave": (255, 185, 90),
    }

    def __init__(self, kind, x, y, radius, damage, warning=0, duration=1,
                 vx=0.0, vy=0.0, slow_frames=0, max_radius=90):
        self.kind = kind
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.max_radius = max_radius
        self.previous_radius = 0.0
        self.damage = int(round(damage * BOSS_DAMAGE_MULT))
        self.warning = warning
        self.duration = duration
        self.vx = vx
        self.vy = vy
        self.slow_frames = slow_frames
        self.damage_timer = 0
        self.hit = False

    def update(self):
        if self.warning > 0:
            self.warning -= 1
            return False
        if self.duration <= 0:
            return False

        self.previous_radius = self.radius
        if self.kind == "shockwave":
            self.radius = min(self.max_radius, self.radius + 2.8)
        elif self.kind == "vortex":
            self.x += self.vx
            self.y += self.vy
            if self.x < 16 or self.x > WORLD_WIDTH - 16:
                self.vx *= -1
            if self.y < 48 or self.y > WORLD_HEIGHT - 20:
                self.vy *= -1

        self.duration -= 1
        self.damage_timer -= 1
        if self.damage_timer <= 0:
            self.damage_timer = 24
            return True
        return False

    @property
    def finished(self):
        return self.warning <= 0 and self.duration <= 0

    def contains(self, rect):
        nearest_x = max(rect.left, min(self.x, rect.right))
        nearest_y = max(rect.top, min(self.y, rect.bottom))
        distance = ((self.x - nearest_x) ** 2 + (self.y - nearest_y) ** 2) ** 0.5
        if self.kind == "shockwave":
            center_distance = ((self.x - rect.centerx) ** 2 +
                               (self.y - rect.centery) ** 2) ** 0.5
            return (self.previous_radius - 5 <= center_distance <= self.radius + 5)
        return distance <= self.radius

    def draw(self, surface):
        color = self.COLORS[self.kind]
        width = 2 if self.warning > 0 else 1
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)),
                           max(3, int(self.radius)), width)
        if self.warning > 0:
            pygame.draw.line(surface, color,
                             (int(self.x - 5), int(self.y)),
                             (int(self.x + 5), int(self.y)), 1)
            pygame.draw.line(surface, color,
                             (int(self.x), int(self.y - 5)),
                             (int(self.x), int(self.y + 5)), 1)


class Level:
    def __init__(self,level_number=1):
        self.level_number=max(1,min(3,int(level_number))); self.stage=STAGES[self.level_number]
        background_path = os.path.join("assets", "maps", f"Map{self.level_number}.png")
        background = pygame.image.load(background_path).convert()
        scale = max(WORLD_WIDTH / background.get_width(), WORLD_HEIGHT / background.get_height())
        background_size = (
            max(WORLD_WIDTH, round(background.get_width() * scale)),
            max(WORLD_HEIGHT, round(background.get_height() * scale)),
        )
        self.background = pygame.transform.scale(background, background_size)
        self.background_area = pygame.Rect(
            (self.background.get_width() - WORLD_WIDTH) // 2,
            (self.background.get_height() - WORLD_HEIGHT) // 2,
            WORLD_WIDTH,
            WORLD_HEIGHT,
        )
        self.enemies=[]; self.projectiles=[]; self.enemy_projectiles=[]; self.fire_zones=[]; self.clones=[]
        self.boss_hazards=[]; self.bamboo_pillars=[]; self.boss_decoys=[]; self.puffs=[]
        self.wave=0; self.max_waves=MAX_WAVES; self.boss_spawned=False; self.finished=False
        self.spawn_wave()

    def _make_guard(self, x, y, elite=False):
        e = Enemy(x, y, elite=elite)
        e.health += (self.level_number - 1) * 7 + max(0, self.wave - 1) * 2
        e.max_health = e.health
        e.speed += (self.level_number - 1) * .035
        return e

    def spawn_wave(self):
        self.wave += 1
        w = self.wave
        count = 2 + w // 2
        if self.level_number == 3 and w >= 4:
            count += 1
        count = min(7, count)
        elites = min(count - 1, {3: 1, 4: 1, 5: 1, 6: 2, 7: 2}.get(w, 3 if w >= 8 else 0))
        self.enemies = []
        for i in range(count):
            side = random.randrange(4)
            if side == 0: x, y = random.randint(12, WORLD_WIDTH - 42), 42
            elif side == 1: x, y = WORLD_WIDTH - 38, random.randint(48, WORLD_HEIGHT - 58)
            elif side == 2: x, y = random.randint(12, WORLD_WIDTH - 42), WORLD_HEIGHT - 58
            else: x, y = 8, random.randint(48, WORLD_HEIGHT - 58)
            self.enemies.append(self._make_guard(x, y, elite=(i < elites)))
        self.boss_spawned = False

    def _boss_phase_of(self, boss):
        return (1 if boss.health >= boss.max_health * 0.7
                else 2 if boss.health >= boss.max_health * 0.3 else 3)

    def _summon_minions(self, boss, count):
        alive = sum(1 for e in self.enemies if e.alive and not e.boss)
        count = max(0, min(count, 4 - alive))
        for i in range(count):
            side = -1 if i % 2 == 0 else 1
            x = boss.cx + side * (boss.body_w * 0.7 + 12 + 16 * (i // 2)) - 12
            x = max(12, min(WORLD_WIDTH - 42, x))
            y = max(48, min(WORLD_HEIGHT - 58, boss.foot_y - 31))
            self.enemies.append(self._make_guard(x, y, elite=(i == 2)))
            self.puffs.append([x + 12, y + 16, 0])

    def _schedule_boss_skill(self, boss, target):
        skill_sets = {
            1: ("charge", "afterimage", "sword_wave", "bamboo"),
            2: ("ice_arrows", "ice_zone", "ice_shield", "snow_vortex"),
            3: ("quake", "fireball", "lava"),
        }
        boss.boss_phase = phase = self._boss_phase_of(boss)
        ultimate = (boss.boss_ultimate_cooldown <= 0
                    and (phase == 3 or (phase == 2 and boss.enraged)))
        if ultimate:
            skill = "ultimate"
            boss.boss_ultimate_cooldown = 420
        else:
            available = skill_sets[self.level_number]
            if phase == 1:
                available = available[:3]
            choices = [s for s in available if s != boss.boss_last_skill] or list(available)
            skill = random.choice(choices)
        boss.boss_last_skill = skill

        boss.boss_skill_name = skill
        boss.boss_target_x = target.x + 13
        boss.boss_target_y = target.y + 15
        if skill == "quake":
            boss.boss_target_x = boss.cx
            boss.boss_target_y = boss.cy
        boss.boss_skill_windup = {1: 42, 2: 36, 3: 32}[phase]
        boss.boss_skill_timer = boss.boss_skill_windup
        lo, hi = {1: (150, 190), 2: (105, 145), 3: (70, 105)}[phase]
        cooldown = random.randint(lo, hi) * BOSS_SKILL_RATE
        if boss.enraged and phase < 3:
            cooldown *= 0.85
        boss.boss_skill_cooldown = int(cooldown)
        # Pha 3: 30% co hoi tung lien tiep chieu thu hai gan nhu ngay lap tuc.
        if phase == 3 and not ultimate and random.random() < 0.30:
            boss.boss_skill_cooldown = random.randint(10, 22)

    def _resolve_boss_skill(self, boss, target):
        x, y = boss.boss_target_x, boss.boss_target_y
        skill = boss.boss_skill_name
        bx, by = boss.cx, boss.cy
        strong = boss.boss_phase >= 2
        rage = boss.enraged
        clamp_x = lambda v: max(18, min(WORLD_WIDTH - 18, v))

        if skill == "charge":
            dx, dy = x - bx, y - by
            distance = max(1, (dx * dx + dy * dy) ** 0.5)
            step = min(64, distance)
            boss.x += dx / distance * step
            boss.y += dy / distance * step
            boss.clamp_to_arena()
            self.boss_hazards.append(BossHazard(
                "impact", boss.cx, boss.cy, 40, 18
            ))
        elif skill == "afterimage":
            for offset in ((-56, -28, 28, 56) if strong else (-28, 28)):
                strike_x = clamp_x(x + offset)
                self.boss_decoys.append([strike_x, y, 34])
                self.boss_hazards.append(BossHazard(
                    "impact", strike_x, y, 19, 14, warning=30
                ))
        elif skill == "sword_wave":
            angle = math.atan2(y - by, x - bx)
            for offset in ((-0.22, 0, 0.22) if strong else (0,)):
                self.enemy_projectiles.append(EnemyProjectile(
                    bx, by, 4.8 * BOSS_PROJECTILE_SPEED, angle + offset,
                    damage=12, boss=True, radius=5
                ))
        elif skill == "bamboo":
            for offset in ((-40, -20, 0, 20, 40) if strong else (-20, 0, 20)):
                self.bamboo_pillars.append(BambooPillar(clamp_x(x + offset), y))
        elif skill == "ice_arrows":
            angle = math.atan2(y - by, x - bx)
            for offset in ((-0.40, -0.20, 0, 0.20, 0.40) if rage else (-0.24, 0, 0.24)):
                self.enemy_projectiles.append(EnemyProjectile(
                    bx, by, 2.8 * BOSS_PROJECTILE_SPEED, angle + offset,
                    damage=8, boss=True, radius=5, target=target, homing=0.035
                ))
        elif skill == "ice_zone":
            self.boss_hazards.append(BossHazard(
                "slow", x, y, 34, 2, duration=120, slow_frames=30
            ))
            if strong:
                self.boss_hazards.append(BossHazard(
                    "slow", clamp_x(WORLD_WIDTH - x), y, 30, 2,
                    warning=20, duration=110, slow_frames=30
                ))
        elif skill == "ice_shield":
            boss.shield_max = 110
            boss.shield_health = 110
            boss.shield_timer = 300
        elif skill == "snow_vortex":
            self.boss_hazards.append(BossHazard(
                "vortex", x, y, 20, 4, duration=132, vx=0.9, vy=0.45,
                slow_frames=36
            ))
            if strong:
                self.boss_hazards.append(BossHazard(
                    "vortex", clamp_x(WORLD_WIDTH - x), y, 20, 4,
                    duration=132, vx=-0.9, vy=0.45, slow_frames=36
                ))
        elif skill == "quake":
            self.boss_hazards.append(BossHazard(
                "shockwave", x, y, 0, 15 if rage else 12,
                duration=44 if rage else 40,
                max_radius=125 if rage else 110
            ))
        elif skill == "fireball":
            angle = math.atan2(y - by, x - bx)
            for offset in ((-0.22, 0.22) if rage else (0,)):
                self.enemy_projectiles.append(EnemyProjectile(
                    bx, by, 2.9 * BOSS_PROJECTILE_SPEED, angle + offset,
                    damage=0, boss=True, radius=7, target=target,
                    homing=0.012, explode_radius=38 if rage else 32
                ))
        elif skill == "lava":
            for _ in range(1 + (boss.boss_phase > 1) + (boss.boss_phase > 2)):
                lava_x = random.randint(32, WORLD_WIDTH - 32)
                lava_y = random.randint(55, WORLD_HEIGHT - 30)
                self.boss_hazards.append(BossHazard(
                    "area", lava_x, lava_y, 30 if rage else 26,
                    6 if rage else 4, warning=30, duration=100
                ))
        elif skill == "ultimate":
            if self.level_number == 1:
                base = math.atan2(y - by, x - bx)
                for offset in (-72, -48, -24, 0, 24, 48, 72):
                    self.enemy_projectiles.append(EnemyProjectile(
                        bx, by, 3.4 * BOSS_PROJECTILE_SPEED,
                        base + offset / 65,
                        damage=10, boss=True, radius=5
                    ))
                for offset in (-60, -30, 0, 30, 60):
                    self.boss_hazards.append(BossHazard(
                        "impact", clamp_x(x + offset), y, 20, 10, warning=30
                    ))
            elif self.level_number == 2:
                for _ in range(6):
                    self.boss_hazards.append(BossHazard(
                        "impact", random.randint(24, WORLD_WIDTH - 24),
                        random.randint(55, WORLD_HEIGHT - 28), 18, 10,
                        warning=30
                    ))
                self.boss_hazards.append(BossHazard(
                    "slow", WORLD_WIDTH / 2, WORLD_HEIGHT / 2, 82, 2,
                    warning=30, duration=100, slow_frames=30
                ))
            else:
                for _ in range(7):
                    self.boss_hazards.append(BossHazard(
                        "impact", random.randint(24, WORLD_WIDTH - 24),
                        random.randint(55, WORLD_HEIGHT - 28),
                        23 if rage else 19,
                        15 if rage else 12,
                        warning=30
                    ))
                self.boss_hazards.append(BossHazard(
                    "shockwave", bx, by, 0,
                    12 if rage else 10,
                    warning=30, duration=44 if rage else 40,
                    max_radius=125 if rage else 112
                ))
            boss.boss_weakened = 80

        boss.boss_skill_name = ""

    def _update_boss(self, boss, target):
        # Chuyen pha: goi them quan hau can moi khi boss xuong pha 2 / pha 3.
        phase = self._boss_phase_of(boss)
        if phase > boss.boss_last_phase:
            boss.boss_last_phase = phase
            boss.boss_phase = phase
            self._summon_minions(boss, 2 if phase == 2 else 3)
        if boss.boss_ultimate_cooldown > 0:
            boss.boss_ultimate_cooldown -= 1
        if boss.boss_weakened > 0:
            boss.boss_weakened -= 1
            return
        if boss.boss_skill_timer > 0:
            boss.boss_skill_timer -= 1
            if boss.boss_skill_timer == 0:
                self._resolve_boss_skill(boss, target)
            return
        if boss.boss_skill_cooldown > 0:
            boss.boss_skill_cooldown -= 1
            return
        self._schedule_boss_skill(boss, target)

    def _apply_hazard(self, hazard, player, damage_tick):
        if hazard.kind == "shockwave":
            if hazard.hit:
                return
            targets = [
                clone for clone in self.clones
                if clone.health > 0 and hazard.contains(clone.rect)
            ]
            if hazard.contains(player.rect):
                targets.append(player)
            if not targets:
                return
            hazard.hit = True
            damage_tick = True
        elif not damage_tick:
            return

        if hazard.kind != "shockwave":
            targets = [
                clone for clone in self.clones
                if clone.health > 0 and hazard.contains(clone.rect)
            ]
            if hazard.contains(player.rect):
                targets.append(player)
        for target in targets:
            if target is player:
                if hazard.damage:
                    player.take_damage(hazard.damage)
                if hazard.slow_frames:
                    player.apply_slow(hazard.slow_frames)
            else:
                target.take_damage(hazard.damage)

    def update(self,player):
        self._prune_clones()
        for enemy in self.enemies:
            target = min(
                self.clones,
                key=lambda clone: (enemy.x - clone.x) ** 2 + (enemy.y - clone.y) ** 2,
                default=player
            )
            enemy.update(target)
            self.enemy_projectiles.extend(enemy.pending_projectiles)
            if enemy.boss:
                self._update_boss(enemy, target)

        for projectile in self.enemy_projectiles[:]:
            projectile.update()
            target_clone = next(
                (
                    clone for clone in self.clones
                    if clone.health > 0 and projectile.rect.colliderect(clone.rect)
                ),
                None
            )
            if target_clone is not None:
                if projectile.explode_radius:
                    self.boss_hazards.append(BossHazard(
                        "impact", projectile.x, projectile.y,
                        projectile.explode_radius,
                        12 if self.level_number == 3 and any(
                            enemy.boss and enemy.enraged for enemy in self.enemies
                        ) else 10
                    ))
                else:
                    target_clone.take_damage(projectile.damage)
                self.enemy_projectiles.remove(projectile)
            elif projectile.rect.colliderect(player.rect):
                if projectile.explode_radius:
                    self.boss_hazards.append(BossHazard(
                        "impact", projectile.x, projectile.y,
                        projectile.explode_radius,
                        12 if self.level_number == 3 and any(
                            enemy.boss and enemy.enraged for enemy in self.enemies
                        ) else 10
                    ))
                else:
                    player.take_damage(projectile.damage)
                self.enemy_projectiles.remove(projectile)
            elif projectile.lifetime<=0 or projectile.x<0 or projectile.x>WORLD_WIDTH or projectile.y<38 or projectile.y>WORLD_HEIGHT-10:
                self.enemy_projectiles.remove(projectile)

        self._prune_clones()
        for projectile in self.projectiles[:]:
            projectile.update()
            target = next(
                (
                    enemy for enemy in self.enemies
                    if enemy.alive and projectile.rect.colliderect(enemy.rect)
                ),
                None
            )
            if target is not None:
                died = target.take_hit(projectile.damage)
                if died:
                    player.score += 100 if target.boss else 25
                if isinstance(projectile, Fireball):
                    self.fire_zones.append(
                        FireZone(target.cx, target.cy)
                    )
                self.projectiles.remove(projectile)
            elif projectile.lifetime <= 0:
                if isinstance(projectile, Fireball):
                    self.fire_zones.append(FireZone(projectile.x, projectile.y))
                self.projectiles.remove(projectile)

        for zone in self.fire_zones[:]:
            active, damage_tick = zone.update()
            if damage_tick:
                for enemy in self.enemies:
                    if zone.contains(enemy.rect):
                        died = enemy.take_hit(8)
                        if died:
                            player.score += 100 if enemy.boss else 25
            if not active:
                self.fire_zones.remove(zone)

        for hazard in self.boss_hazards[:]:
            damage_tick = hazard.update()
            self._apply_hazard(hazard, player, damage_tick)
            if hazard.finished:
                self.boss_hazards.remove(hazard)

        self.bamboo_pillars = [
            pillar for pillar in self.bamboo_pillars if pillar.update()
        ]
        for pillar in self.bamboo_pillars:
            if pillar.rect.colliderect(player.rect):
                if player.rect.centerx < pillar.x:
                    player.x = max(8, pillar.rect.left - 25)
                else:
                    player.x = min(WORLD_WIDTH - 34, pillar.rect.right - 3)

        self.boss_decoys = [
            [x, y, lifetime - 1]
            for x, y, lifetime in self.boss_decoys
            if lifetime > 1
        ]

        for clone in self.clones[:]:
            target = clone.update(self.enemies)
            if target is not None:
                # Phan than nem phi tieu that (nhin thay duoc) vao ke dich gan nhat.
                self.projectiles.append(CloneShuriken(clone, target.cx, target.cy))
            if clone.lifetime <= 0:
                self.puffs.append([clone.x + 13, clone.y + 18, 0])
                self.clones.remove(clone)
        for puff in self.puffs:
            puff[2] += 1
        self.puffs = [p for p in self.puffs if p[2] < 22]

        self.enemies=[e for e in self.enemies if e.alive]
        # Boss chet thi quan hau can bien mat luon, man choi ket thuc.
        if self.boss_spawned and not any(e.boss for e in self.enemies):
            self.enemies = []
        if not self.enemies:
            if self.wave<self.max_waves:self.spawn_wave()
            elif not self.boss_spawned:
                boss = Enemy(0, 80, boss=True)
                boss.x = WORLD_WIDTH / 2 - boss.body_w / 2
                boss.clamp_to_arena()
                # Moi chuong co mot Boss rieng, gan voi mach truyen va muc do kho.
                boss_data = {
                    1: ("Hac Truc Kiem Si", 240, 0.04),
                    2: ("Tuyet Nu Phap Su", 340, 0.07),
                    3: ("Hoa Son Quai Thu", 450, 0.10),
                }
                boss.name, boss.health, speed_bonus = boss_data[self.level_number]
                boss.set_character_animation({1: "bamboo_samurai", 2: "ice_witch", 3: "lava_beast"}[self.level_number])
                boss.health = int(boss.health * BOSS_HP_MULT)
                boss.max_health = boss.health
                boss.speed += speed_bonus
                self.enemies = [boss]
                self.boss_spawned = True
            else:self.finished=True

    def _prune_clones(self):
        alive = []
        for clone in self.clones:
            if clone.health > 0:
                alive.append(clone)
            else:
                self.puffs.append([clone.x + 13, clone.y + 18, 0])
        self.clones = alive

    def activate_skill(self, player, slot):
        if slot == 5:
            # Chi mot phan than cung luc: goi lai se thay the phan than cu.
            for old in self.clones:
                self.puffs.append([old.x + 13, old.y + 18, 0])
            clone = ShadowClone(player)
            self.clones = [clone]
            self.puffs.append([clone.x + 13, clone.y + 18, 0])
        elif slot == 6:
            self.projectiles.append(Fireball(player))

    def shoot_basic_shuriken(self, player, direction_x=None, direction_y=None):
        projectile = Shuriken(player, direction_x, direction_y)
        projectile.damage = 18
        projectile.speed = 4.8
        projectile.lifetime = 110
        projectile.radius = 5
        self.projectiles.append(projectile)

    def draw_effects(self, surface):
        for zone in self.fire_zones:
            zone.draw(surface)
        for hazard in self.boss_hazards:
            hazard.draw(surface)
        for pillar in self.bamboo_pillars:
            pillar.draw(surface)
        for decoy in self.boss_decoys:
            x, y = decoy[0], decoy[1]
            pygame.draw.circle(surface, (180, 130, 255), (int(x), int(y)), 14, 1)
            pygame.draw.line(surface, (180, 130, 255),
                             (int(x - 9), int(y)), (int(x + 9), int(y)), 2)
        for boss in self.enemies:
            if boss.boss and boss.boss_skill_timer > 0:
                target = (int(boss.boss_target_x), int(boss.boss_target_y))
                color = (255, 115, 85) if boss.boss_phase == 3 else (255, 210, 105)
                pygame.draw.circle(surface, color, target, 28, 2)
                pygame.draw.line(
                    surface, color,
                    (int(boss.cx), int(boss.cy)), target, 1
                )
        for projectile in self.projectiles:
            projectile.draw(surface)
        for projectile in self.enemy_projectiles:
            projectile.draw(surface)
        for clone in self.clones:
            clone.draw(surface)
        for x, y, age in self.puffs:
            r = 6 + age
            ring = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(ring, (200, 160, 255, int(220 * (1 - age / 22))), (r + 2, r + 2), r, 2)
            surface.blit(ring, (int(x - r - 2), int(y - r - 2)))

    def draw_background(self,surface):
        surface.blit(self.background, (0, 0), self.background_area)
