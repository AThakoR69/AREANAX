import os
from PIL import Image, ImageDraw

os.makedirs('static/images/games', exist_ok=True)
os.makedirs('static/images/hero', exist_ok=True)

# 1. BGMI SVG (Olive / Gold / Tan - Tactical Helmet & Crosshair)
bgmi_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <defs>
    <linearGradient id="bgmi-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#eab308"/>
      <stop offset="100%" stop-color="#854d0e"/>
    </linearGradient>
  </defs>
  <rect width="120" height="120" rx="24" fill="#12161f" stroke="#eab308" stroke-width="1.5" stroke-opacity="0.5"/>
  <g transform="translate(25, 22)">
    <path d="M35 8 C18 8 10 22 8 38 C8 48 12 56 18 60 L52 60 C58 56 62 48 62 38 C60 22 52 8 35 8 Z" fill="url(#bgmi-grad)"/>
    <path d="M15 32 L55 32 C57 32 58 34 57 36 L53 44 C52 46 50 47 48 47 L22 47 C20 47 18 46 17 44 L13 36 C12 34 13 32 15 32 Z" fill="#0d111a" stroke="#fde047" stroke-width="1.5"/>
    <circle cx="35" cy="20" r="5" fill="none" stroke="#0d111a" stroke-width="1.5"/>
    <line x1="35" y1="12" x2="35" y2="17" stroke="#0d111a" stroke-width="1.5"/>
    <line x1="35" y1="23" x2="35" y2="28" stroke="#0d111a" stroke-width="1.5"/>
    <line x1="27" y1="20" x2="32" y2="20" stroke="#0d111a" stroke-width="1.5"/>
    <line x1="38" y1="20" x2="43" y2="20" stroke="#0d111a" stroke-width="1.5"/>
  </g>
</svg>"""

with open('static/images/games/bgmi.svg', 'w', encoding='utf-8') as f:
    f.write(bgmi_svg)

# 2. Free Fire SVG (Orange / Red / Flame Crest)
ff_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <defs>
    <linearGradient id="ff-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fb923c"/>
      <stop offset="50%" stop-color="#f97316"/>
      <stop offset="100%" stop-color="#ef4444"/>
    </linearGradient>
  </defs>
  <rect width="120" height="120" rx="24" fill="#181114" stroke="#f97316" stroke-width="1.5" stroke-opacity="0.5"/>
  <g transform="translate(25, 18)">
    <path d="M35 5 C45 20 58 32 55 52 C52 70 35 78 35 78 C35 78 18 70 15 52 C12 36 22 22 28 14 C27 24 32 32 37 36 C37 36 34 24 35 5 Z" fill="url(#ff-grad)"/>
    <path d="M35 32 C38 42 45 48 42 60 C40 68 35 72 35 72 C35 72 30 68 28 60 C26 50 32 42 35 32 Z" fill="#fef08a" opacity="0.9"/>
  </g>
</svg>"""

with open('static/images/games/freefire.svg', 'w', encoding='utf-8') as f:
    f.write(ff_svg)

# 3. Call of Duty SVG (Dark-Grey / Amber Tactical Warfare Shield)
cod_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <defs>
    <linearGradient id="cod-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fbbf24"/>
      <stop offset="100%" stop-color="#d97706"/>
    </linearGradient>
  </defs>
  <rect width="120" height="120" rx="24" fill="#14171d" stroke="#fbbf24" stroke-width="1.5" stroke-opacity="0.5"/>
  <g transform="translate(24, 20)">
    <path d="M36 5 L64 15 L64 45 C64 62 36 74 36 74 C36 74 8 62 8 45 L8 15 Z" fill="#202634" stroke="url(#cod-grad)" stroke-width="2"/>
    <path d="M24 28 C24 22 48 22 48 28 C48 36 44 42 44 46 L28 46 C28 42 24 36 24 28 Z" fill="url(#cod-grad)"/>
    <circle cx="30" cy="32" r="2.5" fill="#14171d"/>
    <circle cx="42" cy="32" r="2.5" fill="#14171d"/>
    <rect x="30" y="46" width="3" height="5" fill="url(#cod-grad)"/>
    <rect x="35" y="46" width="2" height="5" fill="url(#cod-grad)"/>
    <rect x="39" y="46" width="3" height="5" fill="url(#cod-grad)"/>
  </g>
</svg>"""

with open('static/images/games/cod.svg', 'w', encoding='utf-8') as f:
    f.write(cod_svg)

# 4. Valorant SVG (Ruby / Crimson V-Blade Duelist Badge)
val_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <defs>
    <linearGradient id="val-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ff4655"/>
      <stop offset="100%" stop-color="#b91c1c"/>
    </linearGradient>
  </defs>
  <rect width="120" height="120" rx="24" fill="#181014" stroke="#ff4655" stroke-width="1.5" stroke-opacity="0.5"/>
  <g transform="translate(25, 25)">
    <path d="M22 5 L42 5 L22 45 L5 45 Z" fill="url(#val-grad)"/>
    <path d="M50 5 L68 5 L68 20 L50 20 Z" fill="url(#val-grad)"/>
    <path d="M50 28 L68 28 L40 68 L28 68 Z" fill="url(#val-grad)"/>
  </g>
</svg>"""

with open('static/images/games/valorant.svg', 'w', encoding='utf-8') as f:
    f.write(val_svg)

# 5. Mixed-Game Hero Wallpaper SVG
hero_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 800" width="1920" height="800">
  <defs>
    <radialGradient id="hero-glow-purple" cx="25%" cy="35%" r="60%">
      <stop offset="0%" stop-color="#a855f7" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="transparent" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="hero-glow-cyan" cx="80%" cy="40%" r="60%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="transparent" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="dark-base" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#080b16"/>
      <stop offset="50%" stop-color="#0d1224"/>
      <stop offset="100%" stop-color="#080b16"/>
    </linearGradient>
    <pattern id="cyber-grid" width="60" height="60" patternUnits="userSpaceOnUse">
      <path d="M 60 0 L 0 0 0 60" fill="none" stroke="rgba(255,255,255,0.03)" stroke-width="1"/>
    </pattern>
  </defs>

  <rect width="1920" height="800" fill="url(#dark-base)"/>
  <rect width="1920" height="800" fill="url(#hero-glow-purple)"/>
  <rect width="1920" height="800" fill="url(#hero-glow-cyan)"/>
  <rect width="1920" height="800" fill="url(#cyber-grid)"/>

  <!-- Tactical Silhouettes & Geometry -->
  <!-- BGMI Drop Crate & Airdrop -->
  <g opacity="0.12" transform="translate(100, 220)">
    <rect x="60" y="140" width="130" height="100" rx="4" fill="#eab308" stroke="#fef08a" stroke-width="1.5"/>
    <line x1="60" y1="140" x2="190" y2="240" stroke="#fef08a" stroke-width="1.5"/>
    <line x1="190" y1="140" x2="60" y2="240" stroke="#fef08a" stroke-width="1.5"/>
    <path d="M30 80 Q125 -10 220 80 Z" fill="none" stroke="#eab308" stroke-width="3"/>
    <line x1="30" y1="80" x2="100" y2="140" stroke="#eab308" stroke-width="1"/>
    <line x1="220" y1="80" x2="150" y2="140" stroke="#eab308" stroke-width="1"/>
  </g>

  <!-- Free Fire Phoenix Flame Crest -->
  <g opacity="0.08" transform="translate(560, 160)">
    <path d="M120 0 C160 80 220 120 200 200 C180 280 100 320 100 320 C100 320 20 280 10 200 C-5 130 50 60 70 30 Z" fill="#f97316"/>
  </g>

  <!-- COD Radar & Crosshairs -->
  <g opacity="0.12" transform="translate(1220, 180)">
    <circle cx="160" cy="160" r="140" fill="none" stroke="#00f0ff" stroke-width="1" stroke-dasharray="10 6"/>
    <circle cx="160" cy="160" r="80" fill="none" stroke="#00f0ff" stroke-width="1"/>
    <line x1="160" y1="10" x2="160" y2="310" stroke="#00f0ff" stroke-width="1"/>
    <line x1="10" y1="160" x2="310" y2="160" stroke="#00f0ff" stroke-width="1"/>
    <polygon points="160,110 200,160 160,210 120,160" fill="none" stroke="#a855f7" stroke-width="2"/>
  </g>

  <!-- Valorant Radiant Duelist Polygon -->
  <g opacity="0.10" transform="translate(1620, 220)">
    <polygon points="120,0 240,160 180,300 0,220" fill="none" stroke="#ff4655" stroke-width="2.5"/>
    <polygon points="80,60 160,160 120,240 20,200" fill="#ff4655" opacity="0.4"/>
  </g>

  <!-- Dark readable vignette overlay -->
  <linearGradient id="vignette" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#080b16" stop-opacity="0.6"/>
    <stop offset="50%" stop-color="#080b16" stop-opacity="0.82"/>
    <stop offset="100%" stop-color="#080b16" stop-opacity="0.95"/>
  </linearGradient>
  <rect width="1920" height="800" fill="url(#vignette)"/>
</svg>"""

with open('static/images/hero/hero-bg.svg', 'w', encoding='utf-8') as f:
    f.write(hero_svg)

print('Vector icon and hero wallpaper assets created successfully.')
