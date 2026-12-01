#!/usr/bin/env python3
"""Build every launcher icon the app can switch between, and register them in the manifest.

Usage: python3 native/make_icons.py native/icon-source.png android/app/src/main/res android/app/src/main/AndroidManifest.xml

Icons: "photo" (the picture in native/icon-source.png, the default) plus the flat calculator presets below.
Each icon becomes a launcher alias (Icon<Name>) in the manifest. Only the default one is enabled; the app turns
the others on/off at run time (Settings > App icon).
"""
import os
import re
import sys
from PIL import Image, ImageDraw, ImageFilter

SRC, RES = sys.argv[1], sys.argv[2]
MANIFEST = sys.argv[3] if len(sys.argv) > 3 else None
S = 1024
LEGACY = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
ADAPT = {"mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432}

PRESETS = {   # name: (bg top, bg bottom, body, display, key, accent)
    "blue":   ((30, 136, 255), (11, 63, 214), (255, 255, 255), (206, 232, 255), (186, 206, 240), (255, 152, 0)),
    "green":  ((46, 204, 113), (14, 122, 74), (255, 255, 255), (208, 244, 222), (184, 222, 202), (255, 193, 7)),
    "dark":   ((38, 50, 46), (11, 17, 16), (47, 58, 54), (127, 214, 208), (74, 88, 83), (127, 214, 208)),
    "orange": ((255, 179, 71), (255, 106, 0), (255, 255, 255), (255, 234, 205), (255, 212, 168), (20, 40, 110)),
}
ORDER = ["photo"] + list(PRESETS)


# ---------- helpers ----------
def gradient(top, bottom, size=S):
    g = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255.0
        g.putpixel((0, y), tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3)))
    return g.resize((size, size), Image.BILINEAR)


def mask_shape(img, shape, radius=0.22):
    s = img.size[0]
    m = Image.new("L", (s * 4, s * 4), 0)
    d = ImageDraw.Draw(m)
    if shape == "circle":
        d.ellipse((0, 0, s * 4 - 1, s * 4 - 1), fill=255)
    else:
        d.rounded_rectangle((0, 0, s * 4 - 1, s * 4 - 1), radius=int(s * 4 * radius), fill=255)
    out = img.convert("RGBA")
    out.putalpha(m.resize((s, s), Image.LANCZOS))
    return out


def glyph(colors, k):
    """Flat calculator drawn on a transparent 1024 canvas; k = body width / canvas width."""
    _, _, body, display, key, accent = colors
    big = S * 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = k * big
    h = w * 1.25
    x0, y0 = (big - w) / 2, (big - h) / 2
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=w * 0.12, fill=body + (255,))
    pad = w * 0.08
    d.rounded_rectangle((x0 + pad, y0 + pad, x0 + w - pad, y0 + pad + w * 0.24), radius=w * 0.04, fill=display + (255,))
    gap = w * 0.04
    kw = (w - 2 * pad - 3 * gap) / 4
    kh = w * 0.16
    top = y0 + pad + w * 0.24 + w * 0.06
    for r in range(4):
        for c in range(4):
            if c == 3 and r >= 2:
                continue
            kx, ky = x0 + pad + c * (kw + gap), top + r * (kh + gap)
            d.rounded_rectangle((kx, ky, kx + kw, ky + kh), radius=kw * 0.22, fill=key + (255,))
    kx, ky = x0 + pad + 3 * (kw + gap), top + 2 * (kh + gap)
    d.rounded_rectangle((kx, ky, kx + kw, ky + 2 * kh + gap), radius=kw * 0.22, fill=accent + (255,))
    return im.resize((S, S), Image.LANCZOS)


def save(path, img):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


def write_icon(name, legacy, round_img, bg, fg):
    """name 'photo' -> ic_launcher*, others -> ic_launcher_<name>*"""
    base = "ic_launcher" if name == "photo" else "ic_launcher_" + name
    for d, s in LEGACY.items():
        save(os.path.join(RES, "mipmap-" + d, base + ".png"), legacy.resize((s, s), Image.LANCZOS))
        save(os.path.join(RES, "mipmap-" + d, base + "_round.png"), round_img.resize((s, s), Image.LANCZOS))
    for d, s in ADAPT.items():
        save(os.path.join(RES, "mipmap-" + d, base + "_background.png"), bg.resize((s, s), Image.LANCZOS).convert("RGB"))
        save(os.path.join(RES, "mipmap-" + d, base + "_foreground.png"), fg.resize((s, s), Image.LANCZOS))
    anydpi = os.path.join(RES, "mipmap-anydpi-v26")
    os.makedirs(anydpi, exist_ok=True)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
           '    <background android:drawable="@mipmap/%s_background"/>\n'
           '    <foreground android:drawable="@mipmap/%s_foreground"/>\n</adaptive-icon>\n' % (base, base))
    for suffix in ("", "_round"):
        with open(os.path.join(anydpi, base + suffix + ".xml"), "w") as f:
            f.write(xml)


# ---------- photo icon: the picture exactly as designed, nothing cropped ----------
im = Image.open(SRC).convert("RGB").resize((S, S), Image.LANCZOS)
mask = im.convert("L").point(lambda v: 255 if v >= 238 else 0)          # near-white
for corner in ((0, 0), (S - 1, 0), (0, S - 1), (S - 1, S - 1)):
    ImageDraw.floodfill(mask, corner, 128, thresh=0)
outside = mask.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(5))
alpha = outside.point(lambda v: 0 if v else 255).filter(ImageFilter.GaussianBlur(0.8))
art = im.convert("RGBA")
art.putalpha(alpha)                                                     # white outside the rounded corners -> transparent

bg_photo = gradient((10, 168, 253), (3, 40, 200))
round_canvas = bg_photo.convert("RGBA")
k = int(S * 0.80)
round_canvas.alpha_composite(art.resize((k, k), Image.LANCZOS), ((S - k) // 2, (S - k) // 2))
fg_photo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
k = int(S * 0.56)                                                       # whole picture inside what every launcher shape keeps
fg_photo.alpha_composite(art.resize((k, k), Image.LANCZOS), ((S - k) // 2, (S - k) // 2))
write_icon("photo", art, mask_shape(round_canvas, "circle"), bg_photo, fg_photo)

# ---------- flat calculator presets ----------
for name, colors in PRESETS.items():
    bg = gradient(colors[0], colors[1])
    legacy = bg.convert("RGBA")
    legacy.alpha_composite(glyph(colors, 0.56))
    legacy = mask_shape(legacy, "square", 0.22)
    rnd = bg.convert("RGBA")
    rnd.alpha_composite(glyph(colors, 0.50))
    write_icon(name, legacy, mask_shape(rnd, "circle"), bg, glyph(colors, 0.40))

# ---------- manifest: one launcher alias per icon (only the default is enabled) ----------
def alias_xml(name):
    cls = "Icon" + name.capitalize()
    base = "ic_launcher" if name == "photo" else "ic_launcher_" + name
    enabled = "true" if name == "photo" else "false"
    return ('        <activity-alias\n'
            '            android:name=".%s"\n'
            '            android:targetActivity=".MainActivity"\n'
            '            android:enabled="%s"\n'
            '            android:exported="true"\n'
            '            android:icon="@mipmap/%s"\n'
            '            android:roundIcon="@mipmap/%s_round"\n'
            '            android:label="@string/app_name">\n'
            '            <intent-filter>\n'
            '                <action android:name="android.intent.action.MAIN" />\n'
            '                <category android:name="android.intent.category.LAUNCHER" />\n'
            '            </intent-filter>\n'
            '        </activity-alias>\n' % (cls, enabled, base, base))


if MANIFEST:
    with open(MANIFEST, encoding="utf-8") as f:
        m = f.read()
    if "<activity-alias" not in m:
        # MainActivity no longer is a launcher itself; the aliases are
        m, n = re.subn(r'\s*<category android:name="android.intent.category.LAUNCHER"\s*/>', "", m, count=1)
        assert n == 1, "LAUNCHER category not found in manifest"
        aliases = "".join(alias_xml(n) for n in ORDER)
        assert "</application>" in m
        m = m.replace("</application>", "\n" + aliases + "    </application>", 1)
        with open(MANIFEST, "w", encoding="utf-8") as f:
            f.write(m)
    print("manifest patched with aliases:", ", ".join(ORDER))
print("icons written to", RES)
