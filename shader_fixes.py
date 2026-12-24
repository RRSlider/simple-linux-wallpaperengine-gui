"""Create a local compatibility tree from installed Workshop shader sources."""

from pathlib import Path
import hashlib, os, re, struct, tempfile
from compat import HERE, PROJECTS, WORKSHOP
from overlay import build as copy_assets

# Each entry targets the shader's Workshop ID rather than a generic filename.
patches = [
    ("2806956811", ("2795521260", "color_grading___tone_mapping.frag")),
    ("3584071721", ("3583649524", "Simple_Audio_Bars.vert")),
    ("3584071721", ("3573886911", "frame_builder.frag")),
    ("3629741237", ("3485726739", "phantomtransitionfx.frag")),
    ("3019043758", ("2821337237", "shadow_map.frag")),
    ("3469390911", ("3403631383", "simple_gradient_audio_bar.frag")),
    ("3479521040", ("3082978660", "Simple_Audio_Bars.vert")),
    ("3490034653", ("3082978660", "Simple_Audio_Bars.vert")),
    ("3629741237", ("3157623591", "geometric_transform.frag")),
]


def shader(package, path):
    with package.open("rb") as file:

        def number():
            return struct.unpack("<I", file.read(4))[0]

        def text():
            size = number()
            if size > 4096:
                raise ValueError("Invalid package")
            return file.read(size).decode()

        if not text().startswith("PKGV"):
            raise ValueError("Unexpected format")
        count = number()
        if count > 200000:
            raise ValueError("Too many entries")
        entries = [(text(), number(), number()) for _ in range(count)]
        for name, offset, length in entries:
            if name == path and length < 2000000:
                file.seek(offset, 1)
                return file.read(length).decode().replace("\r\n", "\n")
    raise KeyError(path)


# Apply the substitutions only to versions verified on this build.
VERSIONS = {
    'color_grading___tone_mapping.frag': 'c0fc9f8ef9389784f40c32116e1cb57790d84bd77e9a491c5a9c21d2b0a3689d',
    'Simple_Audio_Bars.vert': 'f951fef19b763d03bb4bba2ef34b2ef2b4e62d000627a6f72a34bb16e82ebd5b',
    'frame_builder.frag': 'c17e6e46aacdbc5f340040b58e63e4223bc5124af675e4c993fb910034bf25cc',
    'phantomtransitionfx.frag': '7577b87ed85d95d58b2d519d68ea57a6b47c6cbb7d5813d191638fced5837c70',
    'shadow_map.frag': '79bc0a06d900de147d5d69cf2e694b2e54c6986baa0e77f9315a5bfbf0a78a7b',
    'simple_gradient_audio_bar.frag': '34b71ddce1b7473d2cc58bf95200ed1538f9b9b50d23b475fd704b8e5b3e27a2',
    'geometric_transform.frag': '283992259752f713d34aeacd5e8597ac3ddc446576d7c2ae4c3571f560275b8a',
}


def build():
    target = HERE / "compat-assets"
    if os.path.lexists(target):
        raise SystemExit("Move the existing compat-assets directory aside before rebuilding.")
    enabled = set()
    prepared = {}
    for key, (sid, name) in patches:
        package = WORKSHOP / key / "scene.pkg"
        if not package.exists():
            continue
        try:
            s = shader(package, "shaders/workshop/" + sid + "/effects/" + name)
        except KeyError:
            raise ValueError(f"Missing shader {key} {name}")
        if hashlib.sha256(s.encode()).hexdigest() != VERSIONS[name]:
            raise ValueError(f"Untested shader version {key} {name}")
        original = s
        if name == "color_grading___tone_mapping.frag":
            s = re.sub(
                r"if \((INVERTCOLORS|LINEARINVERT|INVERTVALUE)\)", r"if (\1 != 0)", s
            )
            s = re.sub(r"\bmul\(", "toneMatrixProduct(", s)
        if name == "frame_builder.frag":
            s = s.replace("= outside ?", "= (outside != 0.0) ?")
        if name == "phantomtransitionfx.frag":
            s = s.replace("v_TexCoordOpacity", "v_TexCoord")
            s = re.sub(r"const float FEATHER = ([^;]+);", r"#define FEATHER (\1)", s)
        if name == "shadow_map.frag":
            s = re.sub(
                r"(vec3 ShadowMask\(vec2 uv\)\{[^}]+)\}",
                r"\1    return vec3(1.0);\n}",
                s,
                count=1,
            )
        if name == "simple_gradient_audio_bar.frag":
            s = re.sub(r"(#elif AUDIOSAMPLES == \d+);", r"\1", s)
        if name == "Simple_Audio_Bars.vert":
            s = s.replace(
                "#endif\n\n#endif\n\n#if TRANSFORM", "#endif\n\n#if TRANSFORM"
            )
        if name == "geometric_transform.frag":
            pre, sep, body = s.partition("void main() {")
            if not sep:
                raise ValueError("Missing shader entry point")
            s = (
                pre
                + sep
                + "\n vec2 localUV = v_TexCoord;\n"
                + body.replace("v_TexCoord", "localUV")
            )
        dest = Path("zcompat/scene/shaders") / sid / name
        if original == s:
            raise ValueError(f"Unrecognized shader version {key} {name}")
        if dest in prepared and prepared[dest] != s:
            raise ValueError(f"Conflicting shader {name}")
        prepared[dest] = s
        enabled.add(key)
    if not enabled:
        raise SystemExit("None of the matching projects are installed.")
    source = PROJECTS.parent / "assets"
    if not source.is_dir() or any(p.is_symlink() for p in source.rglob("*")):
        raise SystemExit("Expected a local Steam assets directory without symbolic links.")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tree = Path(tmp) / "compat-assets"
        copy_assets(source, tree)
        for dest, text in prepared.items():
            output = tree / dest
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text)
        (tree / "enabled.txt").write_text("".join(key + "\n" for key in sorted(enabled)))
        tree.rename(target)
    print(f"Enabled shader fixes for {len(enabled)} installed projects.")


if __name__ == "__main__":
    build()
