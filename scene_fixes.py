"""Length-preserving edits for known Workshop shader and visibility issues."""
import re
import struct
from datetime import datetime


def iris_shader(data):
    old = b'transformedCursorPosition * g_CursorScale * g_CursorScaleMultiplier'
    new = b'transformedCursorPosition.xy*g_CursorScale* g_CursorScaleMultiplier'
    guard = b'v_TexCoordIris = da.xy;\r\n#endif\r\n\r\n#endif\r\n\r\n#if MANUALCONTROL'
    if data.count(old) != 1 or data.count(guard) != 1:
        return data
    fixed = guard.replace(b'#endif', b'      ', 1)
    return data.replace(old, new).replace(guard, fixed)


VISIBILITY = re.compile(
    rb'"visible"\s*:\s*(?P<body>\{\s*"script"\s*:\s*"[^"]{0,400}?dateTime.getHours\(\)'
    rb'[^"]{0,30}?if \(h >= (\d+) && h <= (\d+)\)[^"]{0,120}?return true;'
    rb'[^"]{0,60}?return false;[^"]{0,20}"\s*,\s*"value"\s*:\s*(?:true|false)\s*\})'
)


def day_layers(data, hour=None):
    if hour is None:
        hour = datetime.now().hour

    def update(match):
        active = int(match[2]) <= hour <= int(match[3])
        value = b'true' if active else b'false'
        return match[0].replace(match[1], value.ljust(len(match[1])))

    return VISIBILITY.sub(update, data)


def gif_timing(data):
    """Repair Joji's zero-duration legacy sprite sheet in a private copy."""
    marker = b'TEXS0001\0' + struct.pack('<I', 11)
    start = len(data) - 11*32
    if start < len(marker) or data[start-len(marker):start] != marker:
        return data
    offsets = range(start+4, len(data), 32)
    if any(struct.unpack_from('<f', data, i)[0] != 0 for i in offsets):
        return data
    fixed = bytearray(data)
    for i in offsets:
        struct.pack_into('<f', fixed, i, 0.1)
    return bytes(fixed)


def cloud_speed(data):
    """Keep both perspective branches consistent with this scene's four speeds."""
    v = b'uniform vec2 g_CloudSpeeds; // {"material":"ui_editor_properties_speed","default":"0.01 -0.02"}'
    f = b'uniform vec4 g_CloudSpeeds; // {"material":"ui_editor_properties_speed","default":"0.01 0.01 -0.02 -0.02"}'
    guard = b'ui_editor_properties_speed" : "-0.5 0.2 0 0"'
    if data.count(v) != 1 or data.count(f) != 1 or data.count(guard) != 1:
        return data
    replacement = v.replace(b'vec2', b'vec4').replace(b'0.01 -0.02', b'.01 -.02 0 0').replace(b'; // ', b';//')
    return data.replace(v, replacement) if len(replacement) == len(v) else data

FIXES = {'1394105789': cloud_speed, '843503333': gif_timing, '3762312138': iris_shader, '2273022067': day_layers}


# These legacy atlases contain rotated sprites. The renderer skips both
# off-diagonal components of version 1, treating rotated frames as 0 by 0.
# Version 2 uses the same record size and reads the full transform as floats.
ROTATED = {
    "846529278": (16, 1200, 843, 5),
    "851236090": (16, 1200, 843, 5),
    "961582593": (256, 384, 216, 10),
}


def sprite_trailer(data, layout):
    """Translate only the known complete frame table. Return None on mismatch."""
    count, width, height, expected = layout
    header = b"TEXS0001\0" + struct.pack("<I", count)
    if len(data) != len(header) + count * 32 or not data.startswith(header):
        return None
    output = bytearray(b"TEXS0002\0" + struct.pack("<I", count))
    rotated = 0
    for page, duration, x, y, a, b, c, d in struct.iter_unpack("<If6i", data[len(header):]):
        if not (0 < duration < 60) or min(x, y) < 0 or max(x, y) > 16384:
            return None
        if (a, b, c, d) == (0, -width, height, 0):
            if len(output) == len(header):
                return None
            rotated += 1
        elif (a, b, c, d) != (width, 0, 0, height):
            return None
        output.extend(struct.pack("<I7f", page, duration, x, y, a, b, c, d))
    return output if rotated == expected else None
