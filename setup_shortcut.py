"""
Run once to:
  1. Generate icon.ico (Sentinel brand mark)
  2. Create a 'Sentinel' shortcut on the Desktop
"""
import os, sys, subprocess

# ── 1. Generate icon ──────────────────────────────────────────────────────────
try:
    from PIL import Image, ImageDraw
except ImportError:
    subprocess.run([sys.executable, '-m', 'pip', 'install', 'Pillow'], check=True)
    from PIL import Image, ImageDraw

PROJECT = os.path.dirname(os.path.abspath(__file__))
ICON    = os.path.join(PROJECT, 'icon.ico')

# Sentinel palette
GRAPHITE = '#111217'
TEAL     = '#2dd4bf'
TEAL_DIM = '#1a3d3a'
SURFACE  = '#16171e'


def make_icon(size=256):
    """Graphite tile + teal sentinel mark (concentric watch rings + pulse)."""
    img  = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    r = size // 5

    # Graphite rounded tile
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=GRAPHITE)

    # Subtle teal top edge (brand cue at small sizes)
    strip_h = max(6, size // 14)
    draw.rounded_rectangle([0, 0, size - 1, strip_h + r], radius=r, fill=TEAL)
    draw.rectangle([0, strip_h, size, strip_h + r + 2], fill=GRAPHITE)

    cx = cy = size // 2
    # Outer watch ring
    outer = size * 0.34
    draw.ellipse(
        [cx - outer, cy - outer, cx + outer, cy + outer],
        outline=TEAL_DIM, width=max(2, size // 48),
    )
    # Mid ring
    mid = size * 0.22
    draw.ellipse(
        [cx - mid, cy - mid, cx + mid, cy + mid],
        outline=TEAL, width=max(2, size // 36),
    )
    # Pulse core
    core = size * 0.08
    draw.ellipse(
        [cx - core, cy - core, cx + core, cy + core],
        fill=TEAL,
    )

    return img

base = make_icon(256)
sizes = [256, 128, 64, 48, 32, 16]
variants = [base.resize((s, s), Image.LANCZOS) for s in sizes]
variants[0].save(ICON, format='ICO', append_images=variants[1:])
print(f'Icon saved -> {ICON}')

# ── 2. Create Desktop shortcut ────────────────────────────────────────────────
desktop   = os.path.join(os.environ['USERPROFILE'], 'Desktop')
lnk_path  = os.path.join(desktop, 'Sentinel.lnk')
# Remove old journal shortcut name if present
old_lnk = os.path.join(desktop, 'Libertrade Journal.lnk')
if os.path.exists(old_lnk):
    try:
        os.remove(old_lnk)
    except OSError:
        pass

pythonw   = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
main_py   = os.path.join(PROJECT, 'main.py')
desc = "Sentinel — your always-on mental-game agent"

ps = f"""
$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{lnk_path}')
$s.TargetPath      = '{pythonw}'
$s.Arguments       = '"{main_py}"'
$s.WorkingDirectory= '{PROJECT}'
$s.IconLocation    = '{ICON}'
$s.Description     = '{desc}'
$s.Save()
"""

subprocess.run(['powershell', '-Command', ps], check=True)
print(f'Shortcut created -> {lnk_path}')
print('Done. You can now launch Sentinel from your Desktop.')
