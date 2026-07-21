"""
Run once to:
  1. Generate icon.ico (custom LibertradeDeck icon)
  2. Create a 'Libertrade Journal' shortcut on the Desktop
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

def make_icon(size=256):
    img  = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    r = size // 5  # corner radius

    # Graphite background (Trade Desk)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill='#111217')

    # Saltire blue header strip (top third — references the HUD pill)
    strip_h = size // 3
    draw.rounded_rectangle([0, 0, size - 1, strip_h], radius=r, fill='#0065bd')
    # Square off the bottom of the strip
    draw.rectangle([0, strip_h - r, size, strip_h], fill='#0065bd')

    # Dark pulse dot (left side of strip, like the HUD)
    dot_r = size // 16
    dot_x = size // 5
    dot_y = strip_h // 2
    draw.ellipse(
        [dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r],
        fill='#111217'
    )

    # Two muted journal lines (lower section)
    line_h   = max(6, size // 32)
    line_r   = line_h // 2
    margin_x = size // 6
    for i, y in enumerate([
        strip_h + size // 8,
        strip_h + size // 8 + size // 6,
    ]):
        width = [size - margin_x * 2, int((size - margin_x * 2) * 0.65)][i]
        draw.rounded_rectangle(
            [margin_x, y, margin_x + width, y + line_h],
            radius=line_r,
            fill='#2a2d38'
        )

    return img

base = make_icon(256)
sizes = [256, 128, 64, 48, 32, 16]
variants = [base.resize((s, s), Image.LANCZOS) for s in sizes]
variants[0].save(ICON, format='ICO', append_images=variants[1:])
print(f'Icon saved → {ICON}')

# ── 2. Create Desktop shortcut ────────────────────────────────────────────────
desktop   = os.path.join(os.environ['USERPROFILE'], 'Desktop')
lnk_path  = os.path.join(desktop, 'Libertrade Journal.lnk')
pythonw   = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
main_py   = os.path.join(PROJECT, 'main.py')

ps = f"""
$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{lnk_path}')
$s.TargetPath      = '{pythonw}'
$s.Arguments       = '"{main_py}"'
$s.WorkingDirectory= '{PROJECT}'
$s.IconLocation    = '{ICON}'
$s.Description     = 'Libertrade Journal HUD'
$s.Save()
"""

subprocess.run(['powershell', '-Command', ps], check=True)
print(f'Shortcut created → {lnk_path}')
print('Done. You can now launch from your Desktop.')
