import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

random.seed(42)
np.random.seed(42)

WIDTH = 1280
HEIGHT = 720
OUTPUT_DIR = "static/images/games"
os.makedirs(OUTPUT_DIR, exist_ok=True)


def add_volumetric_light_rays(img, origin_x, origin_y, ray_color, num_rays=8, max_length=HEIGHT):
    """Adds dramatic volumetric lighting god rays."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    
    for i in range(num_rays):
        angle = -1.2 + (i / num_rays) * 2.4
        dx = math.sin(angle) * max_length
        dy = math.cos(angle) * max_length
        spread = 45 + i * 8
        alpha = random.randint(18, 45)
        
        points = [
            (origin_x, origin_y),
            (origin_x + dx - spread, origin_y + dy),
            (origin_x + dx + spread, origin_y + dy)
        ]
        draw.polygon(points, fill=(*ray_color, alpha))
        
    overlay = overlay.filter(ImageFilter.GaussianBlur(15))
    img.paste(overlay, (0, 0), overlay)


def add_cinematic_vignette(img, intensity=0.7):
    """Applies a smooth cinematic vignette border."""
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    cx, cy = WIDTH / 2, HEIGHT / 2
    max_d = math.sqrt(cx**2 + cy**2)
    dist = np.sqrt((x - cx)**2 + (y - cy)**2) / max_d
    vignette = np.clip(1.0 - (dist ** 2) * intensity, 0, 1)
    
    arr = np.array(img, dtype=np.float32)
    for c in range(3):
        arr[:, :, c] *= vignette
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def add_atmospheric_smoke_and_particles(img, num_particles=150, particle_color=(255, 200, 100), max_size=6):
    """Adds tactical smoke dust and glowing embers."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    
    for _ in range(num_particles):
        px = random.randint(0, WIDTH - 1)
        py = random.randint(int(HEIGHT * 0.2), HEIGHT - 1)
        sz = random.uniform(1.5, max_size)
        alpha = random.randint(30, 180)
        c = (*particle_color, alpha)
        draw.ellipse([px - sz, py - sz, px + sz, py + sz], fill=c)
        
    overlay = overlay.filter(ImageFilter.GaussianBlur(1.2))
    img.paste(overlay, (0, 0), overlay)


def create_bgmi_cover():
    """Generates tactical Battle Royale military battlefield cover."""
    # 1. Sky & Ground Gradient: Dramatic twilight battlefield
    img = Image.new("RGB", (WIDTH, HEIGHT), (16, 18, 24))
    draw = ImageDraw.Draw(img)
    
    # Sunset battlefield horizon
    for y in range(HEIGHT):
        ratio = y / HEIGHT
        if ratio < 0.55:
            # Twilight sky: deep charcoal blue transitioning to tactical amber-gold horizon
            t = ratio / 0.55
            r = int(14 * (1 - t) + 80 * t)
            g = int(18 * (1 - t) + 55 * t)
            b = int(28 * (1 - t) + 20 * t)
        else:
            # Battleground terrain: rugged dark terrain
            t = (ratio - 0.55) / 0.45
            r = int(28 * (1 - t) + 12 * t)
            g = int(24 * (1 - t) + 10 * t)
            b = int(18 * (1 - t) + 10 * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # 2. Distant mountain silhouettes
    mountain_overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(mountain_overlay)
    
    # Layer 1 distant peaks
    points = [(0, 420)]
    for x in range(0, WIDTH + 50, 40):
        h = 330 + int(math.sin(x * 0.008) * 50 + math.cos(x * 0.02) * 30)
        points.append((x, h))
    points.extend([(WIDTH, HEIGHT), (0, HEIGHT)])
    mdraw.polygon(points, fill=(24, 28, 38, 160))

    # Layer 2 closer rugged ridges
    points2 = [(0, 460)]
    for x in range(0, WIDTH + 50, 30):
        h = 390 + int(math.sin(x * 0.015) * 40 + math.cos(x * 0.03) * 25)
        points2.append((x, h))
    points2.extend([(WIDTH, HEIGHT), (0, HEIGHT)])
    mdraw.polygon(points2, fill=(18, 20, 26, 220))

    img.paste(mountain_overlay, (0, 0), mountain_overlay)

    # 3. Airdrop Crate falling with parachute in the distance (Iconic PUBG/BGMI symbol)
    drop_overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(drop_overlay)
    
    cx, cy = 820, 240
    # Parachute canopy
    ddraw.pieslice([cx - 70, cy - 110, cx + 70, cy - 20], 180, 360, fill=(220, 40, 40, 240))
    # Lines
    ddraw.line([(cx - 65, cy - 65), (cx, cy)], fill=(200, 200, 200, 180), width=2)
    ddraw.line([(cx + 65, cy - 65), (cx, cy)], fill=(200, 200, 200, 180), width=2)
    ddraw.line([(cx - 20, cy - 65), (cx, cy)], fill=(200, 200, 200, 150), width=1)
    ddraw.line([(cx + 20, cy - 65), (cx, cy)], fill=(200, 200, 200, 150), width=1)
    # Red & Blue Airdrop Crate
    ddraw.rectangle([cx - 25, cy, cx + 25, cy + 45], fill=(180, 20, 20, 255), outline=(220, 40, 40, 255), width=2)
    ddraw.rectangle([cx - 25, cy + 30, cx + 25, cy + 45], fill=(30, 60, 120, 255))
    # Red Smoke Plume
    for i in range(12):
        sy = cy + 45 + i * 15
        sx = cx + int(math.sin(i * 0.5) * 15)
        s_rad = 12 + i * 4
        alpha = max(10, 160 - i * 12)
        ddraw.ellipse([sx - s_rad, sy - s_rad, sx + s_rad, sy + s_rad], fill=(230, 50, 50, alpha))
        
    img.paste(drop_overlay, (0, 0), drop_overlay)

    # 4. Foreground Hero Operator Silhouette (Tactical Level 3 Helmet, assault rifle, tactical rig)
    hero = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(hero)
    
    hx, hy = 420, 410
    # Shoulders and torso
    hdraw.polygon([
        (hx - 140, HEIGHT), (hx - 120, hy + 180), (hx - 70, hy + 70), (hx - 30, hy + 30),
        (hx + 30, hy + 30), (hx + 70, hy + 70), (hx + 130, hy + 160), (hx + 170, HEIGHT)
    ], fill=(12, 14, 18, 255))
    
    # Spetsnaz Level 3 Helmet (Iconic BGMI helmet)
    hdraw.ellipse([hx - 48, hy - 65, hx + 48, hy + 35], fill=(16, 18, 22, 255))
    # Helmet visor metal slit
    hdraw.rectangle([hx - 36, hy - 15, hx + 36, hy - 4], fill=(8, 10, 12, 255), outline=(234, 179, 8, 200), width=2)
    # Visor slit reflection glow
    hdraw.line([(hx - 30, hy - 9), (hx + 30, hy - 9)], fill=(234, 179, 8, 220), width=3)
    # Helmet ridge
    hdraw.arc([hx - 46, hy - 60, hx + 46, hy + 20], 200, 340, fill=(60, 68, 80, 255), width=3)

    # Assault rifle barrel & sight raised
    hdraw.polygon([(hx + 60, hy + 80), (hx + 280, hy - 40), (hx + 295, hy - 30), (hx + 80, hy + 110)], fill=(15, 17, 20, 255))
    # Rifle scope
    hdraw.rectangle([hx + 150, hy + 10, hx + 200, hy + 25], fill=(10, 12, 14, 255), outline=(234, 179, 8, 180), width=1)
    hdraw.line([(hx + 155, hy + 17), (hx + 195, hy + 17)], fill=(234, 179, 8, 200), width=2)

    # Tactical backpack silhouette
    hdraw.ellipse([hx - 130, hy + 90, hx - 50, hy + 220], fill=(10, 12, 15, 255))

    img.paste(hero, (0, 0), hero)

    # 5. Tactical Crosshair & Grid HUD Overlay
    hud = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    hud_draw = ImageDraw.Draw(hud)
    
    # Outer tactical vignette
    add_atmospheric_smoke_and_particles(img, num_particles=160, particle_color=(234, 179, 8), max_size=5)

    # Tactical frame lines
    hud_draw.line([(40, 40), (140, 40)], fill=(234, 179, 8, 140), width=2)
    hud_draw.line([(40, 40), (40, 140)], fill=(234, 179, 8, 140), width=2)
    hud_draw.line([(WIDTH - 40, 40), (WIDTH - 140, 40)], fill=(234, 179, 8, 140), width=2)
    hud_draw.line([(WIDTH - 40, 40), (WIDTH - 40, 140)], fill=(234, 179, 8, 140), width=2)
    
    # Tactical HUD Rangefinder Circle
    hud_draw.ellipse([900, 160, 1020, 280], outline=(234, 179, 8, 90), width=1)
    hud_draw.line([(960, 150), (960, 290)], fill=(234, 179, 8, 110), width=1)
    hud_draw.line([(890, 220), (1030, 220)], fill=(234, 179, 8, 110), width=1)

    img.paste(hud, (0, 0), hud)
    
    # Enhance contrast
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.15)
    return img


def create_freefire_cover():
    """Generates Free Fire fast-paced fiery battle royale cover."""
    img = Image.new("RGB", (WIDTH, HEIGHT), (20, 10, 12))
    draw = ImageDraw.Draw(img)

    # 1. Warm Fire Gradient Sky
    for y in range(HEIGHT):
        ratio = y / HEIGHT
        if ratio < 0.6:
            t = ratio / 0.6
            r = int(24 * (1 - t) + 160 * t)
            g = int(12 * (1 - t) + 50 * t)
            b = int(16 * (1 - t) + 18 * t)
        else:
            t = (ratio - 0.6) / 0.4
            r = int(50 * (1 - t) + 18 * t)
            g = int(20 * (1 - t) + 12 * t)
            b = int(14 * (1 - t) + 10 * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # 2. Bermuda Island Coastal Ruin & Factory Silhouettes
    factory = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(factory)
    
    # Factory towers / smokestacks
    fdraw.rectangle([700, 260, 740, 480], fill=(26, 16, 20, 240))
    fdraw.rectangle([760, 220, 810, 480], fill=(22, 14, 18, 240))
    fdraw.polygon([(700, 260), (720, 240), (740, 260)], fill=(26, 16, 20, 240))
    
    # Industrial warehouse structure
    fdraw.polygon([(620, 360), (720, 320), (880, 320), (950, 360), (950, 520), (620, 520)], fill=(18, 12, 16, 250))
    
    # Distant palm tree silhouettes (Bermuda island signature)
    def draw_palm(x, y, scale=1.0):
        # trunk
        fdraw.line([(x, y + int(100 * scale)), (x + int(10 * scale), y)], fill=(15, 10, 12, 230), width=int(5 * scale))
        # leaves
        for ang in [-70, -40, -10, 20, 50, 80]:
            rad = math.radians(ang)
            lx = x + int(10 * scale) + int(math.sin(rad) * 45 * scale)
            ly = y - int(math.cos(rad) * 35 * scale)
            fdraw.line([(x + int(10 * scale), y), (lx, ly)], fill=(15, 10, 12, 230), width=int(3 * scale))

    draw_palm(220, 340, scale=0.9)
    draw_palm(280, 350, scale=0.7)
    draw_palm(1050, 340, scale=0.85)

    img.paste(factory, (0, 0), factory)

    # 3. Dynamic Free Fire Operator Duo Silhouette in action pose
    chars = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(chars)

    # Main Striker Silhouette
    cx, cy = 520, 360
    # Head & Spiky hair
    cdraw.polygon([
        (cx - 20, cy - 40), (cx - 15, cy - 65), (cx, cy - 75), (cx + 15, cy - 85),
        (cx + 10, cy - 60), (cx + 25, cy - 68), (cx + 20, cy - 45), (cx + 28, cy - 35),
        (cx + 20, cy - 10), (cx - 18, cy - 10)
    ], fill=(12, 8, 10, 255))
    
    # Body in dynamic tactical crouch
    cdraw.polygon([
        (cx - 50, cy + 30), (cx - 20, cy - 10), (cx + 20, cy - 10), (cx + 60, cy + 20),
        (cx + 90, cy + 120), (cx + 140, HEIGHT), (cx - 40, HEIGHT), (cx - 80, cy + 140)
    ], fill=(12, 8, 10, 255))
    
    # Dual SMG weapons raised
    cdraw.polygon([(cx + 40, cy), (cx + 160, cy - 45), (cx + 170, cy - 35), (cx + 50, cy + 15)], fill=(16, 12, 14, 255))
    cdraw.polygon([(cx - 30, cy + 10), (cx - 140, cy - 30), (cx - 145, cy - 20), (cx - 40, cy + 25)], fill=(16, 12, 14, 255))

    # Muzzle flash orange aura
    cdraw.ellipse([cx + 160, cy - 55, cx + 185, cy - 30], fill=(249, 115, 22, 230))
    cdraw.ellipse([cx + 165, cy - 50, cx + 180, cy - 35], fill=(254, 240, 138, 255))

    # Glowing amber edge rim-lighting on operator
    cdraw.arc([cx - 22, cy - 70, cx + 22, cy - 15], 180, 330, fill=(249, 115, 22, 220), width=2)
    cdraw.line([(cx + 45, cy - 3), (cx + 160, cy - 43)], fill=(249, 115, 22, 180), width=2)

    img.paste(chars, (0, 0), chars)

    # 4. Fire particles and embers rising
    add_atmospheric_smoke_and_particles(img, num_particles=220, particle_color=(249, 115, 22), max_size=6)
    add_atmospheric_smoke_and_particles(img, num_particles=80, particle_color=(254, 240, 138), max_size=3)

    # 5. Free Fire Phoenix Flame Crest Watermark
    phoenix = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(phoenix)
    
    # Flame geometry on the right
    fx, fy = 980, 260
    pdraw.polygon([
        (fx, fy - 100), (fx + 50, fy - 30), (fx + 100, fy + 40), (fx + 60, fy + 120),
        (fx, fy + 160), (fx - 60, fy + 120), (fx - 100, fy + 40), (fx - 50, fy - 30)
    ], fill=(249, 115, 22, 35), outline=(249, 115, 22, 90), width=2)
    
    img.paste(phoenix, (0, 0), phoenix)
    return img


def create_cod_cover():
    """Generates Call of Duty cinematic tactical military FPS cover."""
    img = Image.new("RGB", (WIDTH, HEIGHT), (12, 14, 18))
    draw = ImageDraw.Draw(img)

    # 1. Midnight tactical operations background
    for y in range(HEIGHT):
        ratio = y / HEIGHT
        t = ratio
        r = int(8 * (1 - t) + 24 * t)
        g = int(10 * (1 - t) + 30 * t)
        b = int(16 * (1 - t) + 38 * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # 2. Modern Combat City Skyline / Extraction Helipad
    city = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(city)

    # Skyscraper blocks with tactical amber windows
    buildings = [
        (100, 240, 70), (190, 180, 90), (300, 280, 80), (400, 220, 110),
        (720, 200, 80), (820, 160, 100), (940, 240, 90), (1050, 190, 120)
    ]
    for bx, by, bw in buildings:
        cdraw.rectangle([bx, by, bx + bw, 520], fill=(16, 20, 28, 240), outline=(28, 36, 48, 255), width=1)
        # Random windows
        for wy in range(by + 20, 500, 30):
            for wx in range(bx + 10, bx + bw - 10, 20):
                if random.random() > 0.6:
                    cdraw.rectangle([wx, wy, wx + 6, wy + 10], fill=(251, 191, 36, random.randint(40, 140)))

    # Attack Helicopter Silhouette hovering in night sky
    hx, hy = 320, 140
    # Rotor
    cdraw.line([(hx - 90, hy - 15), (hx + 90, hy - 15)], fill=(18, 22, 30, 220), width=3)
    # Fuselage
    cdraw.ellipse([hx - 45, hy - 15, hx + 45, hy + 20], fill=(14, 18, 24, 255))
    # Tail boom
    cdraw.polygon([(hx - 40, hy), (hx - 110, hy - 8), (hx - 110, hy + 5)], fill=(14, 18, 24, 255))
    # Tail rotor
    cdraw.line([(hx - 110, hy - 25), (hx - 110, hy + 20)], fill=(18, 22, 30, 220), width=2)
    # Cockpit amber reflection
    cdraw.arc([hx + 10, hy - 10, hx + 40, hy + 12], 280, 360, fill=(251, 191, 36, 160), width=2)

    img.paste(city, (0, 0), city)

    # 3. Special Forces Ghost / Task Force 141 Operative Silhouette
    operator = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    opdraw = ImageDraw.Draw(operator)

    ox, oy = 600, 390
    # Shoulders and tactical vest
    opdraw.polygon([
        (ox - 170, HEIGHT), (ox - 140, oy + 160), (ox - 80, oy + 60), (ox - 30, oy + 25),
        (ox + 30, oy + 25), (ox + 80, oy + 60), (ox + 140, oy + 160), (ox + 180, HEIGHT)
    ], fill=(10, 12, 16, 255))
    
    # Head with ballistic helmet & night-vision goggles (NVG quad tubes)
    opdraw.ellipse([ox - 45, oy - 65, ox + 45, oy + 30], fill=(12, 15, 20, 255))
    # Tactical skull balaclava hint
    opdraw.rectangle([ox - 25, oy - 20, ox + 25, oy + 15], fill=(16, 18, 24, 255))
    # Tactical NVG Quad tubes glowing tactical green/amber
    nvg_glow = (251, 191, 36, 240)
    for i, offset in enumerate([-28, -10, 10, 28]):
        opdraw.ellipse([ox + offset - 6, oy - 38, ox + offset + 6, oy - 26], fill=(14, 18, 24, 255), outline=nvg_glow, width=2)
        opdraw.ellipse([ox + offset - 2, oy - 34, ox + offset + 2, oy - 30], fill=nvg_glow)

    # Radio antenna on shoulder
    opdraw.line([(ox - 70, oy + 60), (ox - 85, oy - 50)], fill=(20, 24, 30, 255), width=3)

    img.paste(operator, (0, 0), operator)

    # 4. Tactical Radar Grid & Amber Scope Reticle
    hud = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(hud)
    
    # Tactical HUD radar circles
    hdraw.ellipse([880, 180, 1140, 440], outline=(251, 191, 36, 70), width=1)
    hdraw.ellipse([930, 230, 1090, 390], outline=(251, 191, 36, 50), width=1)
    hdraw.line([(1010, 160), (1010, 460)], fill=(251, 191, 36, 60), width=1)
    hdraw.line([(860, 310), (1160, 310)], fill=(251, 191, 36, 60), width=1)

    add_atmospheric_smoke_and_particles(img, num_particles=120, particle_color=(251, 191, 36), max_size=4)
    img.paste(hud, (0, 0), hud)
    return img


def create_valorant_cover():
    """Generates Valorant tactical 5v5 futuristic shooter cover."""
    img = Image.new("RGB", (WIDTH, HEIGHT), (18, 12, 16))
    draw = ImageDraw.Draw(img)

    # 1. Stylized Radiant Ruby & Obsidian Gradient
    for y in range(HEIGHT):
        ratio = y / HEIGHT
        if ratio < 0.5:
            t = ratio / 0.5
            r = int(22 * (1 - t) + 120 * t)
            g = int(14 * (1 - t) + 24 * t)
            b = int(20 * (1 - t) + 38 * t)
        else:
            t = (ratio - 0.5) / 0.5
            r = int(120 * (1 - t) + 18 * t)
            g = int(24 * (1 - t) + 14 * t)
            b = int(38 * (1 - t) + 18 * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # 2. Futuristic Geometric Kingdom Architecture (Bind/Ascent style angled blocks)
    arch = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    adraw = ImageDraw.Draw(arch)

    # Angular polygon structures
    adraw.polygon([(100, 520), (220, 240), (440, 240), (520, 520)], fill=(22, 16, 22, 240), outline=(255, 70, 85, 120), width=2)
    adraw.polygon([(780, 520), (840, 200), (1120, 200), (1180, 520)], fill=(18, 14, 20, 240), outline=(255, 70, 85, 90), width=2)

    # Radiant Floating Radianite Box
    rx, ry = 860, 280
    adraw.polygon([(rx, ry - 40), (rx + 45, ry - 15), (rx + 45, ry + 40), (rx, ry + 15)], fill=(255, 70, 85, 220))
    adraw.polygon([(rx, ry - 40), (rx - 45, ry - 15), (rx - 45, ry + 40), (rx, ry + 15)], fill=(185, 28, 28, 220))
    adraw.polygon([(rx, ry - 40), (rx + 45, ry - 15), (rx, ry + 10), (rx - 45, ry - 15)], fill=(254, 205, 211, 230))

    img.paste(arch, (0, 0), arch)

    # 3. Duelist Operative Jett/Reyna Silhouette with Radiant Energy Blades
    duelist = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(duelist)

    dx, dy = 460, 370
    # Sleek hair / ponytail silhouette
    ddraw.polygon([
        (dx - 18, dy - 50), (dx - 22, dy - 75), (dx - 45, dy - 95), (dx - 70, dy - 85),
        (dx - 35, dy - 70), (dx - 15, dy - 60), (dx + 15, dy - 60), (dx + 22, dy - 40),
        (dx + 18, dy - 15), (dx - 15, dy - 15)
    ], fill=(14, 10, 14, 255))
    
    # Sleek athletic operative silhouette
    ddraw.polygon([
        (dx - 45, dy + 25), (dx - 20, dy - 15), (dx + 20, dy - 15), (dx + 45, dy + 25),
        (dx + 80, dy + 140), (dx + 130, HEIGHT), (dx - 40, HEIGHT), (dx - 70, dy + 150)
    ], fill=(14, 10, 14, 255))

    # Glowing Radiant Kunai / Throwing Knives floating around operative
    knife_color = (255, 70, 85, 255)
    knife_inner = (254, 226, 226, 255)
    
    knives = [(dx + 80, dy - 20, 25), (dx + 130, dy + 30, 45), (dx + 90, dy + 90, 10), (dx - 60, dy - 30, -35)]
    for kx, ky, rot in knives:
        rad = math.radians(rot)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)
        
        tip = (kx + int(28 * cos_a), ky + int(28 * sin_a))
        base1 = (kx - int(15 * cos_a) + int(8 * sin_a), ky - int(15 * sin_a) - int(8 * cos_a))
        base2 = (kx - int(15 * cos_a) - int(8 * sin_a), ky - int(15 * sin_a) + int(8 * cos_a))
        ddraw.polygon([tip, base1, base2], fill=knife_color, outline=knife_inner, width=1)

    # Stylized Radiant aura glow
    ddraw.arc([dx - 25, dy - 75, dx + 25, dy - 20], 190, 340, fill=(255, 70, 85, 230), width=3)

    img.paste(duelist, (0, 0), duelist)

    # 4. Stylized Valorant "V" Blade Geometric Slash
    v_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(v_layer)
    
    # Angular slash lines
    vdraw.line([(0, 480), (WIDTH, 200)], fill=(255, 70, 85, 70), width=2)
    vdraw.line([(0, 490), (WIDTH, 210)], fill=(255, 70, 85, 40), width=1)

    add_atmospheric_smoke_and_particles(img, num_particles=160, particle_color=(255, 70, 85), max_size=5)
    add_atmospheric_smoke_and_particles(img, num_particles=60, particle_color=(254, 205, 211), max_size=3)

    img.paste(v_layer, (0, 0), v_layer)
    return img


def generate_all():
    print("Generating cinematic BGMI artwork...")
    bgmi = add_cinematic_vignette(create_bgmi_cover())
    bgmi.save(os.path.join(OUTPUT_DIR, "bgmi-cover.webp"), "WEBP", quality=92)
    print("BGMI cover saved.")

    print("Generating cinematic Free Fire artwork...")
    ff = add_cinematic_vignette(create_freefire_cover())
    ff.save(os.path.join(OUTPUT_DIR, "freefire-cover.webp"), "WEBP", quality=92)
    print("Free Fire cover saved.")

    print("Generating cinematic Call of Duty artwork...")
    cod = add_cinematic_vignette(create_cod_cover())
    cod.save(os.path.join(OUTPUT_DIR, "call-of-duty-cover.webp"), "WEBP", quality=92)
    print("Call of Duty cover saved.")

    print("Generating cinematic Valorant artwork...")
    val = add_cinematic_vignette(create_valorant_cover())
    val.save(os.path.join(OUTPUT_DIR, "valorant-cover.webp"), "WEBP", quality=92)
    print("Valorant cover saved.")

    print("All 4 game cover artworks created successfully!")


if __name__ == "__main__":
    generate_all()
