import math
import random
import os
import pygame
from animation import SpriteAnimation
from motion import CharacterMotion, draw_character, PALETTES
from settings import *


def draw_pixel_ninja(surface, x, y, facing=1, blocking=False, jumping=False,
                     frame=0, hit_flash=False, skill=False):
    x, y = int(x), int(y)
    ink=(17,20,34); cloth=(42,65,145); shine=(82,125,220); red=(205,48,65)
    skin=(238,207,177)
    if hit_flash: cloth,shine,red=(245,245,255),(255,255,255),(255,190,190)
    pygame.draw.ellipse(surface,(8,12,22),(x+2,y+29,23,4))
    if skill:
        pulse = 19 + int(5 * abs(math.sin(frame * .45)))
        pygame.draw.circle(surface,(65,185,255),(x+13,y+15),pulse,2)
    stride=int(math.sin(frame*.8)*2) if frame and not jumping else 0
    pygame.draw.rect(surface,ink,(x+5,y+21+stride,7,9))
    pygame.draw.rect(surface,ink,(x+15,y+21-stride,7,9))
    pygame.draw.rect(surface,cloth,(x+3,y+10,20,15))
    pygame.draw.rect(surface,shine,(x+7,y+12,10,3))
    pygame.draw.rect(surface,ink,(x+5,y+1,17,13))
    pygame.draw.rect(surface,(31,39,67),(x+7,y+3,13,9))
    pygame.draw.rect(surface,skin,(x+8,y+8,12,3))
    pygame.draw.rect(surface,(250,245,225),(x+(15 if facing>0 else 8),8+y,3,2))
    pygame.draw.rect(surface,red,(x+(2 if facing>0 else 17),y+3,8,3))
    if blocking:
        pygame.draw.circle(surface,(90,205,255),(x+13,y+15),19,2)


def draw_enemy(surface,x,y,boss=False,hit_flash=False,frame=0):
    x,y=int(x),int(y); main=(145,48,58) if not boss else (103,53,166); light=(205,75,82) if not boss else (157,95,225)
    ink=(28,22,38); bob=int(math.sin(frame*.12)*1.5); w,h=(30,42) if boss else (25,32)
    if hit_flash: main,light=(255,238,230),(255,255,255)
    pygame.draw.ellipse(surface,(9,12,20),(x,y+h-2,w,4))
    pygame.draw.rect(surface,ink,(x+5,y+23,6,9)); pygame.draw.rect(surface,ink,(x+16,y+23,6,9))
    pygame.draw.rect(surface,main,(x+4,y+10+bob,18,15)); pygame.draw.rect(surface,light,(x+7,y+12+bob,11,4))
    pygame.draw.rect(surface,ink,(x+5,y+1+bob,17,13)); pygame.draw.rect(surface,main,(x+7,y+3+bob,13,9))
    pygame.draw.rect(surface,(245,210,175),(x+8,y+8+bob,12,3))
    if boss:
        pygame.draw.circle(surface,(150,70,210),(x+15,y+18),23,1)
        pygame.draw.polygon(surface,(232,191,90),[(x+5,y+6+bob),(x-1,y-2+bob),(x+10,y+3+bob)])
        pygame.draw.polygon(surface,(232,191,90),[(x+25,y+6+bob),(x+32,y-2+bob),(x+20,y+3+bob)])


def sprite_rect_for(cx, foot_y, w, h, pad=2):
    """Khung ve sprite: chan nhan vat luon nam sat day khung (chua tru dem trong suot)."""
    return pygame.Rect(int(round(cx - w / 2)), int(round(foot_y + pad - h)), w, h)


def draw_ground_shadow(surface, cx, foot_y, width, alpha=110):
    shadow = pygame.Surface((width + 2, 7), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (6, 8, 16, alpha), (0, 0, width + 2, 7))
    surface.blit(shadow, (int(cx - width / 2 - 1), int(foot_y - 3)))


class Player:
    def __init__(self):
        self.x=float(WORLD_WIDTH/2-12); self.y=float(WORLD_HEIGHT*.53-16)
        self.health=100; self.max_health=100; self.energy=100; self.facing=1
        self.heal_frames_remaining=0
        self.heal_per_frame=(self.max_health * 0.35) / (2 * FPS)
        self.attack_timer=0; self.blocking=False; self.crouching=False
        self.invulnerable=0; self.skill_timer=0; self.skill_effect=0; self.hit_flash=0
        self.score=0; self.anim_frame=0; self.move_x_smooth=0; self.move_y_smooth=0
        self.move_speed_multiplier=1.20
        self.slow_timer=0
        self.dodge_timer=0; self.dodge_dir_x=1; self.dodge_dir_y=0; self.skill_name=''; self.skill_switch_timer=0; self.skill_effect_type=''; self.skill_cooldowns={3:0,4:0,5:0,6:0}
        self.anim_state = "idle"
        self.animation = SpriteAnimation(os.path.join("assets", "characters", "player"))
        # Toc do toi da (px/s) = toc do/frame * FPS; dung de chuan hoa nhip chan.
        self.motion = CharacterMotion(max_speed=PLAYER_SPEED*self.move_speed_multiplier*FPS, stride_len=30.0)
    @property
    def rect(self): return pygame.Rect(int(self.x+3),int(self.y+2),22,28)
    def update(self,controls,keys,dt=1.0/FPS):
        mx=float(controls.get('move_x',controls.get('move',0))); my=float(controls.get('move_y',0))
        # WASD = di chuyen; mui ten = huong tan cong (xu ly trong main.py).
        if keys[pygame.K_a]: mx=-1
        if keys[pygame.K_d]: mx=1
        if keys[pygame.K_w]: my=-1
        if keys[pygame.K_s]: my=1
        if keys[pygame.K_a] or keys[pygame.K_d]: my=0 if not (keys[pygame.K_w] or keys[pygame.K_s]) else my
        # Tang toc / giam toc theo thoi gian (khong doi dot ngot): tang nhanh hon, tha tay thi truot chậm lai.
        tx, ty = max(-1,min(1,mx)), max(-1,min(1,my))
        def _rate(target, cur):
            return 9.0 if (target*cur < 0 or abs(target) > abs(cur)) else 6.0
        self.move_x_smooth += (tx-self.move_x_smooth)*(1-math.exp(-_rate(tx,self.move_x_smooth)*dt))
        self.move_y_smooth += (ty-self.move_y_smooth)*(1-math.exp(-_rate(ty,self.move_y_smooth)*dt))
        if abs(self.move_x_smooth)<.025:self.move_x_smooth=0
        if abs(self.move_y_smooth)<.025:self.move_y_smooth=0
        speed=PLAYER_SPEED*self.move_speed_multiplier
        if self.slow_timer > 0:
            speed *= 0.55
            self.slow_timer -= 1
        # Chuan hoa vector de di cheo khong nhanh hon di thang.
        length=math.hypot(self.move_x_smooth,self.move_y_smooth)
        vx,vy=self.move_x_smooth,self.move_y_smooth
        if length>1: vx,vy=vx/length,vy/length
        if self.dodge_timer>0:
            speed *= 2.1
            vx, vy = self.dodge_dir_x, self.dodge_dir_y
            self.dodge_timer -= 1
        self.x=max(8,min(WORLD_WIDTH-34,self.x+vx*speed))
        self.y=max(43,min(WORLD_HEIGHT-57,self.y+vy*speed))
        if abs(self.move_x_smooth)>.05: self.facing=1 if self.move_x_smooth>0 else -1
        self.anim_frame+=1
        self.blocking=bool(controls.get('block',False) or keys[pygame.K_LSHIFT])
        if (controls.get('dodge',False) or keys[pygame.K_SPACE]) and self.dodge_timer==0:
            self.dodge_timer=12; self.invulnerable=max(self.invulnerable,14)
        for attr in ('attack_timer','invulnerable','skill_timer','skill_effect','hit_flash','skill_switch_timer'):
            if getattr(self,attr)>0:setattr(self,attr,getattr(self,attr)-1)
        for slot in self.skill_cooldowns:
            self.skill_cooldowns[slot]=max(0,self.skill_cooldowns[slot]-1)
        self.energy=min(100,self.energy+.12)
        # Hoi dan 35% mau toi da trong 2 giay (120 frame o 60 FPS).
        if self.heal_frames_remaining > 0:
            self.health = min(self.max_health, self.health + self.heal_per_frame)
            self.heal_frames_remaining -= 1

        # Chuyen dong lien tuc: motion tinh nhip chan, nghieng nguoi, nhun, quay mat tu van toc thuc.
        self.motion.update(
            dt, self.x + 13, self.y + 31, self.facing, intent=(tx, ty),
            dodge=self.dodge_timer > 0, block=self.blocking,
            hurt_level=self.hit_flash, dead=self.health <= 0
        )
        # Trang thai cho sprite that (neu co): death > hurt > attack > block > walk > idle.
        if self.health <= 0:
            self.anim_state = "death"
        elif self.hit_flash > 0:
            self.anim_state = "hurt"
        elif self.attack_timer > 0:
            self.anim_state = "attack"
        elif self.blocking:
            self.anim_state = "block"
        elif self.motion.moving or self.dodge_timer > 0:
            self.anim_state = "walk"
        else:
            self.anim_state = "idle"
        self.animation.play(self.anim_state, dt, self.motion.anim_speed_scale)

    def death_animation_done(self):
        if self.health > 0:
            return False
        if self.animation.has("death"):
            return self.animation.finished
        return self.motion.death_finished

    def attack(self):
        if self.attack_timer==0 and not self.blocking:
            self.attack_timer=15; self.motion.fire(15 / FPS, 0.2); return True
        return False
    def select_skill(self, slot):
        self.skill_switch_timer = 12
        self.skill_effect = 12
        self.skill_effect_type = 'switch'
        self.skill_name = {1:'TAN CONG',2:'PHONG THU',3:'HOI MAU',4:'LUOT',5:'PHAN THAN',6:'HOA CAU'}.get(slot, '')

    def use_skill(self,slot=3):
        # Chi phi duoc can doi de 100 MP co the dung nhieu ky nang trong mot luot.
        skills={
            3:(25,7 * FPS),
            4:(20,90),
            5:(35,8 * FPS),
            6:(50,150)
        }
        if slot not in skills:
            return 0
        cost,cooldown=skills[slot]
        if self.energy < cost or self.skill_cooldowns[slot] > 0:
            return 0
        # Khong kich hoat neu mau da day; tranh ton nang luong vo ich.
        if slot == 3 and self.health >= self.max_health:
            return 0
        self.energy-=cost
        self.skill_cooldowns[slot]=cooldown
        self.skill_timer=cooldown
        self.skill_effect=24 if slot != 6 else 34
        self.skill_effect_type={3:'heal',4:'dash',5:'clone',6:'blast'}[slot]
        self.skill_name={3:'HOI MAU',4:'LUOT',5:'PHAN THAN',6:'HOA CAU'}[slot]
        if slot == 3:
            self.heal_frames_remaining = 2 * FPS
        if slot==4:
            dx, dy = self.move_x_smooth, self.move_y_smooth
            length = math.hypot(dx, dy)
            if length < 0.12:
                dx, dy = float(self.facing), 0.0
            else:
                dx, dy = dx / length, dy / length
            self.dodge_dir_x, self.dodge_dir_y = dx, dy
            self.dodge_timer=20
            self.invulnerable=max(self.invulnerable,22)
        return slot

    def take_damage(self,amount):
        if self.invulnerable>0:return
        if self.blocking:amount=max(1,amount//4)
        self.health=max(0,self.health-amount); self.invulnerable=28; self.hit_flash=8

    def apply_slow(self, frames):
        self.slow_timer = max(self.slow_timer, frames)
    def draw(self,surface):
        blink = bool(self.invulnerable and self.invulnerable%6<3)
        alpha = 110 if blink else 255   # nhap nhay mo di thay vi bien mat han
        # Hieu ung ky nang rieng: vong nang luong va vet luot.
        cx,cy=int(self.x+13),int(self.y+16)
        if self.skill_effect>0:
            t=self.skill_effect
            kind=self.skill_effect_type
            colors={'shuriken':(100,210,255),'dash':(80,235,235),'kunai':(190,135,255),'clone':(185,135,255),'blast':(255,135,55),'switch':(255,220,100)}
            color=colors.get(kind,(100,210,255))
            elapsed = (24 if kind != 'blast' else 34) - t
            radius = max(5, 8 + elapsed * (2.8 if kind == 'blast' else 1.45))
            # Hai vong nang luong mo rong, vien ngoai ro hon.
            pygame.draw.circle(surface,color,(cx,cy),int(radius),2)
            if elapsed > 2:
                pygame.draw.circle(surface,(245,245,255),(cx,cy),int(max(4,radius-7)),1)
            if kind=='dash':
                # Vet luot keo dai theo huong lao toi.
                dx,dy=self.dodge_dir_x,self.dodge_dir_y
                for offset,width in ((30,4),(22,3),(14,2)):
                    start=(int(cx-dx*offset),int(cy-dy*offset))
                    end=(int(cx-dx*5),int(cy-dy*5))
                    pygame.draw.line(surface,(90,235,255),start,end,width)
                pygame.draw.circle(surface,(220,255,255),(cx,cy),8,2)
            elif kind in ('shuriken','kunai','clone'):
                for a in (0,math.pi/2,math.pi,math.pi*1.5):
                    px=cx+int(math.cos(a+elapsed*.22)*radius)
                    py=cy+int(math.sin(a+elapsed*.22)*radius)
                    pygame.draw.line(surface,color,(cx,cy),(px,py),2)
                    pygame.draw.circle(surface,(245,250,255),(px,py),3)
            elif kind=='blast':
                for a in range(0,360,45):
                    rad=math.radians(a)
                    ex=cx+int(math.cos(rad)*radius)
                    ey=cy+int(math.sin(rad)*radius)
                    pygame.draw.line(surface,(255,205,95),(cx,cy),(ex,ey),2)
            elif kind=='switch':
                pygame.draw.circle(surface,(255,245,170),(cx,cy),int(radius+5),1)
        use_sprites = self.animation.has("idle") and self.animation.has("walk")
        if use_sprites:
            draw_ground_shadow(surface, self.x + 13, self.y + 31, 20)
            sprite_rect = sprite_rect_for(self.x + 13, self.y + 31, 32, 40)
            self.animation.draw(surface, self.anim_state, sprite_rect, facing=self.facing,
                                motion=self.motion, alpha=alpha)
        else:
            draw_character(surface, self.motion, self.x + 13, self.y + 31, PALETTES["player"],
                           alpha=alpha, flash=self.hit_flash > 0)


class EnemyProjectile:
    def __init__(self,x,y,speed,angle,damage=8,boss=False,radius=4,
                 target=None,homing=0.0,explode_radius=0):
        self.x=float(x)
        self.y=float(y)
        self.vx=math.cos(angle)*speed
        self.vy=math.sin(angle)*speed
        self.speed=speed
        self.target=target
        self.homing=homing
        self.explode_radius=explode_radius
        self.damage=int(round(damage*BOSS_DAMAGE_MULT)) if boss else damage
        self.boss=boss
        self.radius=radius
        self.lifetime=180

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x-self.radius),
            int(self.y-self.radius),
            self.radius*2,
            self.radius*2
        )

    def update(self):
        if self.target is not None and getattr(self.target, "health", 1) > 0:
            dx=self.target.x+13-self.x
            dy=self.target.y+15-self.y
            distance=max(1,math.hypot(dx,dy))
            aim_x,aim_y=dx/distance,dy/distance
            self.vx=(1-self.homing)*self.vx+self.homing*self.speed*aim_x
            self.vy=(1-self.homing)*self.vy+self.homing*self.speed*aim_y
            velocity=math.hypot(self.vx,self.vy)
            if velocity:
                self.vx=self.vx/velocity*self.speed
                self.vy=self.vy/velocity*self.speed
        self.x+=self.vx
        self.y+=self.vy
        self.lifetime-=1
        return self.lifetime>0

    def draw(self,surface):
        color=(255,125,100) if not self.boss else (205,125,255)
        pygame.draw.circle(surface,color,(int(self.x),int(self.y)),self.radius)
        pygame.draw.circle(surface,(255,230,205),(int(self.x),int(self.y)),max(1,self.radius//2))


class Enemy:
    ELITE_SCALE = 1.2

    def __init__(self,x,y=None,boss=False,elite=False):
        self.x=float(x); self.y=float(y if y is not None else WORLD_HEIGHT*.5)
        self.boss=boss; self.elite=bool(elite) and not boss
        self.name='Linh gac' if not boss else 'Boss'
        # Kich thuoc: linh thuong 1.0, linh tinh anh 1.2, boss = BOSS_SCALE.
        self.size_scale = BOSS_SCALE if boss else (self.ELITE_SCALE if self.elite else 1.0)
        base_w, base_h = (30, 40) if boss else (24, 30)
        self.body_w = int(round(base_w * self.size_scale))
        self.body_h = int(round(base_h * self.size_scale))
        self.health=150 if boss else (70 if self.elite else 32); self.max_health=self.health
        self.speed=.30 if boss else (.40 if self.elite else .34)
        self.fire_mult=0.7 if self.elite else 1.0
        self.attack_cooldown=random.randint(110,170)
        self.attack_timer=self.hit_flash=self.anim_frame=0; self.alive=True; self.facing=-1
        self.ranged_skill_timer=int(random.randint(200,260)*BOSS_FIRE_DELAY) if boss else 0
        self.pending_projectiles=[]
        self.boss_phase=1
        self.boss_last_phase=1
        self.boss_skill_name=""
        self.boss_last_skill=""
        self.boss_skill_timer=0
        self.boss_skill_windup=42
        self.boss_skill_cooldown=120
        self.boss_ultimate_cooldown=0
        self.boss_weakened=0
        self.boss_target_x=self.x
        self.boss_target_y=self.y
        self.shield_health=0
        self.shield_max=80
        self.shield_timer=0
        self.enraged=False
        self.anim_state = "idle"
        self.death_timer = 0.0
        self.animation = None
        # Linh/boss di cham (px/s nho) nen buoc chan ngan hon de nhip chan tu nhien.
        self.motion = CharacterMotion(max_speed=(26.0 if boss else 24.0), stride_len=(12.0 if boss else 8.0),
                                      scale=(1.35 * BOSS_SCALE if boss else self.size_scale))
        self._prev_skill_timer = 0
        self._init_animation()
    def _init_animation(self):
        if self.boss:
            folder_by_name = {
                "Hac Truc Kiem Si": "bamboo_samurai",
                "Tuyet Nu Phap Su": "ice_witch",
                "Hoa Son Quai Thu": "lava_beast",
            }
            folder = folder_by_name.get(self.name, "bamboo_samurai")
        else:
            folder = "guard"
        self.animation_folder = folder
        root = os.path.join("assets", "characters", "bosses") if self.boss else os.path.join("assets", "characters")
        self.animation = SpriteAnimation(os.path.join(root, folder))

    def set_character_animation(self, folder):
        if folder != self.animation_folder:
            self.animation_folder = folder
            root = os.path.join("assets", "characters", "bosses") if self.boss else os.path.join("assets", "characters")
            self.animation = SpriteAnimation(os.path.join(root, folder))

    # Tam than / ban chan: dung chung cho dan, don danh, ve sprite.
    @property
    def cx(self): return self.x + 0.5 + self.body_w / 2.0
    @property
    def cy(self): return self.y + self.body_h * 0.5 + 1
    @property
    def foot_y(self): return self.y + self.body_h + 1
    @property
    def sprite_size(self):
        return (int(round((56 if self.boss else 32) * self.size_scale)),
                int(round((64 if self.boss else 40) * self.size_scale)))
    @property
    def rect(self):return pygame.Rect(int(self.x+2),int(self.y+2),self.body_w,self.body_h)

    def clamp_to_arena(self):
        """Giu boss (to) nam gon trong san dau truong, khong tran len thanh HUD."""
        if not self.boss:
            return
        sw, sh = self.sprite_size
        self.x = max(6, min(WORLD_WIDTH - 6 - self.body_w, self.x))
        min_y = 38 + sh - 2 - self.body_h - 1          # dinh sprite khong cham thanh tren
        max_y = WORLD_HEIGHT - 12 - self.body_h - 1
        self.y = max(min_y, min(max_y, self.y))

    def update(self,player,dt=1.0/FPS):
        if not self.alive:
            self.pending_projectiles = []
            self.death_timer = max(0.0, self.death_timer - dt)
            self.anim_state = "death"
            self.animation.play("death", dt)
            self.motion.update(dt, self.cx, self.foot_y, self.facing, dead=True)
            return self.death_timer > 0
        if self.shield_timer>0:
            self.shield_timer-=1
            if self.shield_timer==0:
                self.shield_health=0
        self.anim_frame+=1
        if self.boss:
            dx=(player.x+13)-self.cx; dy=(player.y+15)-self.cy
        else:
            dx=player.x-self.x; dy=player.y-self.y
        dist=max(1,math.hypot(dx,dy))
        self.facing=1 if dx>=0 else -1
        self.pending_projectiles=[]

        preferred=min(135 if self.boss else 82, WORLD_WIDTH-50)
        retreat=68 if self.boss else 48
        speed=self.speed
        if self.boss and self.boss_weakened>0:
            speed*=0.55
        elif self.boss and self.enraged:
            speed*=1.35
        if dist>preferred:
            self.x+=dx/dist*speed
            self.y+=dy/dist*speed
        elif dist<retreat:
            self.x-=dx/dist*speed*.75
            self.y-=dy/dist*speed*.75
        self.clamp_to_arena()

        self.attack_cooldown-=1
        if dist<WORLD_WIDTH*.85 and self.attack_cooldown<=0:
            angle=math.atan2(dy,dx)
            if self.boss:
                # Boss ban chum 3 vien, khi cuong no ban chum 5 vien va nhanh hon.
                offsets=(-0.30,-0.15,0,0.15,0.30) if self.enraged else (-0.18,0,0.18)
                self.pending_projectiles.extend([
                    EnemyProjectile(
                        self.cx,self.cy,
                        2.4*BOSS_PROJECTILE_SPEED,
                        angle+offset,
                        damage=10 if self.enraged else 8,
                        boss=True
                    ) for offset in offsets
                ])
                self.attack_cooldown=int((90 if self.enraged else 120)*BOSS_FIRE_DELAY)
            else:
                offsets=(-0.12,0.12) if self.elite else (0,)
                for offset in offsets:
                    self.pending_projectiles.append(
                        EnemyProjectile(
                            self.cx,self.cy,
                            2.15*ENEMY_PROJECTILE_SPEED*(1.1 if self.elite else 1.0),
                            angle+offset,
                            damage=5 if self.elite else 4
                        )
                    )
                self.attack_cooldown=int(random.randint(135,180)*ENEMY_FIRE_DELAY*self.fire_mult)

        if self.boss:
            self.ranged_skill_timer-=1
            if self.ranged_skill_timer<=0:
                base=math.atan2(dy,dx)
                spread=(base-math.pi/4,base-math.pi/8,base,base+math.pi/8,base+math.pi/4) if self.enraged \
                    else (base-math.pi/6,base,base+math.pi/6)
                for angle in spread:
                    self.pending_projectiles.append(
                        EnemyProjectile(
                            self.cx,self.cy,
                            2.0*BOSS_PROJECTILE_SPEED,
                            angle,
                            damage=9,
                            boss=True,
                            radius=6
                        )
                    )
                base_cd=random.randint(200,260)*(0.7 if self.enraged else 1.0)
                self.ranged_skill_timer=int(base_cd*BOSS_FIRE_DELAY)

        if self.hit_flash>0:
            self.hit_flash-=1
        if self.hit_flash > 0:
            self.anim_state = "hurt"
        elif self.attack_cooldown <= 12:
            self.anim_state = "attack"
        elif self.motion.moving:
            self.anim_state = "walk"
        else:
            self.anim_state = "idle"
        # Chuyen dong lien tuc: telegraph (gio tay) truoc khi ban, theo da sau khi ban.
        windup = 0.0
        if 0 < self.attack_cooldown <= 24:
            windup = 1.0 - self.attack_cooldown / 24.0
        if self.boss and self.boss_skill_timer > 0:
            windup = max(windup, 1.0 - self.boss_skill_timer / float(max(1, self.boss_skill_windup)))
        fired = bool(self.pending_projectiles) or (self._prev_skill_timer > 0 and self.boss_skill_timer == 0)
        self._prev_skill_timer = self.boss_skill_timer
        if fired:
            self.motion.fire(0.4, 0.3)
        self.motion.update(dt, self.cx, self.foot_y,
                           self.facing, dodge=False, hurt_level=self.hit_flash, windup=windup)
        self.animation.play(self.anim_state, dt, self.motion.anim_speed_scale)
        return False
    def take_hit(self,damage):
        if not self.alive:return False
        if self.boss and self.shield_health>0:
            absorbed=min(self.shield_health, damage // 2)
            self.shield_health=max(0,self.shield_health-absorbed)
            damage-=absorbed
            self.hit_flash=4
            if self.shield_health==0:
                self.shield_timer=0
        self.health-=damage; self.hit_flash=8
        if self.boss and self.health<=self.max_health*.5:
            self.enraged=True
        if self.health<=0:
            self.alive=False
            self.death_timer=0.55
            self.anim_state="death"
            return True
        return False
    def draw(self,surface):
        if not self.alive and self.death_timer <= 0:
            return
        s = self.size_scale
        palette = PALETTES.get(self.name, PALETTES["boss"]) if self.boss else PALETTES["guard"]
        if self.elite and self.alive:
            # Vong vang duoi chan de nhan ra linh tinh anh.
            pygame.draw.ellipse(surface,(250,210,80),
                                (int(self.cx-15),int(self.foot_y-4),30,8),1)
        if self.animation.has("idle") and self.animation.has("walk"):
            sw, sh = self.sprite_size
            if self.boss:
                draw_ground_shadow(surface, self.cx, self.foot_y, int(34*s), 120)
            else:
                draw_ground_shadow(surface, self.cx, self.foot_y, int(20*s))
            sprite_rect = sprite_rect_for(self.cx, self.foot_y, sw, sh)
            self.animation.draw(surface, self.anim_state, sprite_rect, facing=self.facing,
                                motion=self.motion)
        else:
            draw_character(surface, self.motion, self.cx, self.foot_y, palette,
                           flash=self.hit_flash > 0 and self.alive)
        if not self.alive:
            return
        sw, sh = self.sprite_size
        bw=int(round((44 if self.boss else 28)*s))
        bx=int(self.cx-bw/2)
        by=max(39,int(self.foot_y+2-sh)-3)
        bar_col=(250,210,80) if self.elite else (220,55,65)
        pygame.draw.rect(surface,(45,25,30),(bx,by,bw,3))
        pygame.draw.rect(surface,bar_col,(bx,by,int(bw*max(0,self.health)/self.max_health),3))
        if self.boss and self.shield_health>0:
            pygame.draw.circle(surface,(140,225,255),(int(self.cx),int(self.cy+2)),int(25*s),2)
            pygame.draw.rect(surface,(45,65,75),(bx,by-5,bw,3))
            pygame.draw.rect(surface,(120,220,255),(bx,by-5,
                             int(bw*self.shield_health/max(1,self.shield_max)),3))


class Projectile:
    def __init__(self, x, y, direction, damage, speed, lifetime, color, radius=3):
        self.x = float(x)
        self.y = float(y)
        self.direction = 1 if direction >= 0 else -1
        self.direction_x = float(self.direction)
        self.direction_y = 0.0
        self.damage = damage
        self.speed = speed
        self.lifetime = lifetime
        self.color = color
        self.radius = radius

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x - self.radius),
            int(self.y - self.radius),
            self.radius * 2,
            self.radius * 2
        )

    def update(self):
        self.x += self.direction_x * self.speed
        self.y += self.direction_y * self.speed
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, surface):
        pygame.draw.circle(
            surface, self.color, (int(self.x), int(self.y)), self.radius
        )


class Shuriken(Projectile):
    def __init__(self, player, direction_x=None, direction_y=None):
        dx = player.facing if direction_x is None else direction_x
        dy = 0.0 if direction_y is None else direction_y
        length = math.hypot(dx, dy)
        if length < 0.12:
            dx, dy = float(player.facing), 0.0
        else:
            dx, dy = dx / length, dy / length
        super().__init__(
            player.x + 13 + dx * 12,
            player.y + 15 + dy * 12,
            dx,
            damage=22,
            speed=3.2,
            lifetime=75,
            color=(175, 225, 255),
            radius=4
        )
        self.direction_x = dx
        self.direction_y = dy
        self.rotation = 0

    def update(self):
        active = super().update()
        self.rotation += 0.45
        return active

    def draw(self, surface):
        cx, cy = int(self.x), int(self.y)
        for angle in (self.rotation, self.rotation + math.pi / 2):
            dx, dy = math.cos(angle) * self.radius, math.sin(angle) * self.radius
            pygame.draw.line(
                surface, self.color,
                (int(cx - dx), int(cy - dy)),
                (int(cx + dx), int(cy + dy)), 2
            )


class Fireball(Projectile):
    def __init__(self, player):
        super().__init__(
            player.x + 13 + player.facing * 13,
            player.y + 15,
            player.facing,
            damage=30,
            speed=2.3,
            lifetime=90,
            color=(255, 135, 55),
            radius=6
        )

    def draw(self, surface):
        pygame.draw.circle(
            surface, (255, 205, 95), (int(self.x), int(self.y)), self.radius - 2
        )
        super().draw(surface)


class FireZone:
    def __init__(self, x, y, radius=25, lifetime=90):
        self.x = float(x)
        self.y = float(y)
        self.radius = radius
        self.lifetime = lifetime
        self.damage_timer = 0

    def update(self):
        self.lifetime -= 1
        self.damage_timer -= 1
        damage_tick = self.damage_timer <= 0
        if damage_tick:
            self.damage_timer = 20
        return self.lifetime > 0, damage_tick

    def contains(self, rect):
        nearest_x = max(rect.left, min(self.x, rect.right))
        nearest_y = max(rect.top, min(self.y, rect.bottom))
        return math.hypot(self.x - nearest_x, self.y - nearest_y) <= self.radius

    def draw(self, surface):
        pygame.draw.circle(
            surface, (195, 70, 35), (int(self.x), int(self.y)), self.radius, 2
        )
        pygame.draw.circle(
            surface, (255, 155, 55), (int(self.x), int(self.y)),
            max(2, self.radius - 5), 1
        )


class BambooPillar:
    def __init__(self, x, y, lifetime=150):
        self.x = int(x)
        self.y = int(y)
        self.lifetime = lifetime

    @property
    def rect(self):
        return pygame.Rect(self.x - 5, self.y - 12, 10, 24)

    def update(self):
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, surface):
        pygame.draw.rect(surface, (28, 76, 52), self.rect, border_radius=2)
        pygame.draw.rect(surface, (105, 165, 100), self.rect, 1, border_radius=2)
        pygame.draw.line(surface, (155, 190, 120),
                         (self.x, self.y - 10), (self.x, self.y + 10), 1)


class CloneShuriken(Shuriken):
    """Phi tieu tim cua phan than, bay thang ve phia ke dich duoc chon."""

    def __init__(self, clone, target_x, target_y):
        dx, dy = target_x - (clone.x + 13), target_y - (clone.y + 15)
        length = max(1e-3, math.hypot(dx, dy))
        dx, dy = dx / length, dy / length
        Projectile.__init__(self, clone.x + 13 + dx * 12, clone.y + 15 + dy * 12,
                            1 if dx >= 0 else -1, damage=14, speed=3.8, lifetime=80,
                            color=(205, 150, 255), radius=4)
        self.direction_x, self.direction_y = dx, dy
        self.rotation = 0.0


class ShadowClone:
    """Phan than: tu di chuyen, thu hut quai vat va nem phi tieu vao ke dich gan nhat."""
    LIFETIME = 6 * FPS

    def __init__(self, player):
        self.x = max(8, min(WORLD_WIDTH - 34, player.x + player.facing * 18))
        self.y = player.y
        self.facing = player.facing
        self.lifetime = self.LIFETIME
        self.health = 70
        self.max_health = self.health
        self.attack_timer = 20
        self.attack_range = 175
        self.damage = 14
        self.age = 0
        self.anim_state = "idle"
        self.animation = SpriteAnimation(os.path.join("assets", "characters", "clone"))
        self.motion = CharacterMotion(max_speed=PLAYER_SPEED * 1.2 * FPS, stride_len=30.0)

    @property
    def rect(self):
        return pygame.Rect(int(self.x + 3), int(self.y + 2), 22, 28)

    def take_damage(self, amount):
        self.health = max(0, self.health - amount)

    def update(self, enemies, dt=1.0 / FPS):
        self.lifetime -= 1
        self.attack_timer -= 1
        self.age += 1
        targets = [e for e in enemies if e.alive]
        nearest = min(targets, key=lambda e: math.hypot(e.x - self.x, e.y - self.y), default=None)
        fired_at = None
        if nearest is not None:
            dx, dy = nearest.x - self.x, nearest.y - self.y
            dist = max(1.0, math.hypot(dx, dy))
            self.facing = 1 if dx >= 0 else -1
            keep = 105 if nearest.boss else 80       # giu khoang cach, lam moi nhu de quai duoi theo
            speed = 1.15
            if dist > keep + 12:
                self.x += dx / dist * speed
                self.y += dy / dist * speed
            elif dist < keep - 18:
                self.x -= dx / dist * speed * 0.8
                self.y -= dy / dist * speed * 0.8
            else:                                     # nhay ngang nhe de khong dung yen
                self.y += math.sin(self.age * 0.09) * 0.35
            if self.attack_timer <= 0 and dist <= self.attack_range:
                self.attack_timer = 34
                fired_at = nearest
        self.x = max(8, min(WORLD_WIDTH - 34, self.x))
        self.y = max(43, min(WORLD_HEIGHT - 57, self.y))
        attacking = self.attack_timer > 22
        self.anim_state = "attack" if attacking else ("walk" if self.motion.moving else "idle")
        self.motion.update(dt, self.x + 13, self.y + 31, self.facing)
        if fired_at is not None:
            self.motion.fire(0.3, 0.25)
        self.animation.play(self.anim_state, dt, self.motion.anim_speed_scale)
        return fired_at

    def draw(self, surface):
        t = pygame.time.get_ticks() / 1000.0
        cx, cy = int(self.x + 13), int(self.y + 18)
        # Vong thu hut ke dich (taunt): dap nhip va lan toa ra ngoai.
        pulse = (t * 1.6) % 1.0
        pygame.draw.circle(surface, (150, 100, 220), (cx, cy), 20, 1)
        ring_r = int(14 + 26 * pulse)
        ring = pygame.Surface((ring_r * 2 + 4, ring_r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(ring, (200, 150, 255, int(150 * (1 - pulse))), (ring_r + 2, ring_r + 2), ring_r, 1)
        surface.blit(ring, (cx - ring_r - 2, cy - ring_r - 2))
        # Do mo khi moi xuat hien / sap bien mat.
        alpha = 215
        if self.age < 18:
            alpha = int(215 * self.age / 18)
        elif self.lifetime < 60 and (self.lifetime // 5) % 2 == 0:
            alpha = 110
        draw_ground_shadow(surface, self.x + 13, self.y + 31, 18, 80)
        if self.animation.has("idle") and self.animation.has("walk"):
            sprite_rect = sprite_rect_for(self.x + 13, self.y + 31, 32, 40)
            self.animation.draw(surface, self.anim_state, sprite_rect, facing=self.facing,
                                motion=self.motion, alpha=alpha)
        else:
            draw_character(surface, self.motion, self.x + 13, self.y + 31, PALETTES["clone"], alpha=190)
        pygame.draw.rect(surface, (45, 25, 50), (int(self.x), int(self.y - 9), 28, 3))
        pygame.draw.rect(surface, (185, 135, 255),
                         (int(self.x), int(self.y - 9), int(28 * self.health / self.max_health), 3))
        pygame.draw.rect(surface, (120, 220, 255),
                         (int(self.x), int(self.y - 6), int(28 * self.lifetime / self.LIFETIME), 1))
