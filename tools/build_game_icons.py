"""Build SnowMap's map-symbol atlas from the owner's installed SnowRunner UI package."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import venv
import zipfile


REQUIRED = {
    "garageImg30", "serviceHubImg30", "fuelStationImg30", "taskImg30", "contestImg30",
    "watchTowerImg30", "gatewayImg30", "townStorage30", "trailerShopImg30",
    "upgradeCreateImg30", "taskSubImg30",
}


def u16(data, at):
    return struct.unpack_from("<H", data, at)[0]


def u32(data, at):
    return struct.unpack_from("<I", data, at)[0]


def records(movie, start):
    pos = start
    while pos + 2 <= len(movie):
        tag = u16(movie, pos)
        pos += 2
        length = tag & 63
        if length == 63:
            length = u32(movie, pos)
            pos += 4
        if pos + length > len(movie):
            raise ValueError("Incomplete Scaleform record")
        yield tag >> 6, movie[pos:pos + length]
        pos += length
        if tag >> 6 == 0:
            return
    raise ValueError("Missing end of icon library")


def record(code, body):
    if len(body) < 63:
        return struct.pack("<H", (code << 6) | len(body)) + body
    return struct.pack("<HI", (code << 6) | 63, len(body)) + body


def find_movie(bundle, symbol):
    for marker in re.finditer(rb"GFX[\x08-\x15]", bundle):
        start = marker.start()
        length = u32(bundle, start + 4)
        if length < 20 or length > min(len(bundle) - start, 8 * 1024 * 1024):
            continue
        movie = bundle[start:start + length]
        if symbol.encode("ascii") + b"\0" in movie:
            return movie
    raise ValueError("Cannot locate game UI movie for " + symbol)


def original_texture(pak, entry):
    from PIL import Image

    # Scaleform DefineExternalImage2 names the BC7 texture and its original dimensions.
    width, height = struct.unpack_from("<HH", entry, 6)
    name = entry[12:12 + entry[11]].decode("ascii")
    if not re.fullmatch(r"(?:icons_lib|minimap)_i[0-9a-f]+\.tga", name):
        raise ValueError("Unexpected texture name " + name)
    pct = pak.read("[textures]/ui/flash_auto/" + name[:-4] + ".pct")
    padded = ((width + 3) // 4 * 4, (height + 3) // 4 * 4)
    if pct[6:10] != b"TCIP" or struct.unpack_from("<II", pct, 16) != padded:
        raise ValueError("Incompatible UI texture " + name)
    size = ((width + 3) // 4) * ((height + 3) // 4) * 16
    if len(pct) != size + 88:
        raise ValueError("Unsupported BC7 mip layout in " + name)
    # The current game writes the mip after its 82-byte PCT header and before the footer.
    return Image.frombytes("RGBA", padded, pct[82:-6], "bcn", (7, "BC7")).crop((0, 0, width, height))


def standalone_movie(pak, movie, keep):
    # Replace Scaleform-specific subimages with standard lossless PNG bitmap tags.
    # No ActionScript, external imports or executable game code is included.
    offset = 8 + (5 + 4 * (movie[8] >> 3) + 7) // 8 + 4
    tags = list(records(movie, offset))
    textures = {u16(d, 0): original_texture(pak, d) for code, d in tags if code == 1009}
    symbols = {}
    out = bytearray(movie[8:offset])
    for code, data in tags:
        if code == 1008:  # GFX DefineSubImage
            ident, atlas, x, y, right, bottom = struct.unpack("<6H", data)
            texture = textures[atlas]
            if not (0 <= x < right <= texture.width and 0 <= y < bottom <= texture.height):
                raise ValueError("Invalid UI subimage bounds")
            png = io.BytesIO()
            texture.crop((x, y, right, bottom)).save(png, "PNG")
            out.extend(record(21, struct.pack("<H", ident) + png.getvalue()))
        elif code == 76:  # SymbolClass maps original zone icon names to display objects.
            pos = 2
            for _ in range(u16(data, 0)):
                ident = u16(data, pos)
                end = data.index(0, pos + 2)
                name = data[pos + 2:end].decode("utf-8")
                pos = end + 1
                if keep(name):
                    symbols[name] = (ident, None)
        elif code == 37:
            # Text fields are supplied by gameplay (e.g. "999M" in the route-point preview).
            out.extend(record(39, data[:2] + b"\x01\x00" + record(1, b"") + record(0, b"")))
        elif code == 39:
            visual = b"".join(record(k, v) for k, v in records(data, 4) if k in (0, 1, 4, 5, 26, 28, 43, 70))
            out.extend(record(39, data[:4] + visual))
        elif code in (0, 1, 2, 22, 32, 46, 83):
            out.extend(record(code, data))
    return b"FWS" + movie[3:4] + struct.pack("<I", 8 + len(out)) + out, symbols


def route_frames(movie):
    # The GPS movie contains one timeline with labelled endpoint and intermediate states.
    # Character IDs and frame numbers may change between game versions.
    wanted = {b"mid": "gps_mid", b"midNext": "gps_mid_next", b"end": "minimap_gps_point"}
    offset = 8 + (5 + 4 * (movie[8] >> 3) + 7) // 8 + 4
    candidates = []
    for code, sprite in records(movie, offset):
        if code != 39:
            continue
        frame = 0
        states = {}
        for tag, payload in records(sprite, 4):
            if tag == 1:  # ShowFrame
                frame += 1
            elif tag == 43:  # FrameLabel
                label = payload.partition(b"\x00")[0]
                if label in wanted:
                    states[wanted[label]] = (u16(sprite, 0), frame)
        if len(states) == len(wanted):
            candidates.append(states)
    if len(candidates) != 1:
        raise ValueError("Cannot identify the game's intermediate and final GPS marker states")
    return candidates[0]


def publish(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content)
        filename = tmp.name
    try:
        os.replace(filename, path)
    finally:
        Path(filename).unlink(missing_ok=True)


def render_symbols(swf, symbols):
    from PIL import Image
    import prespyc
    from resvg_py import svg_to_bytes

    images = {}
    errors = {}
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "map.swf"
        source.write_bytes(swf)
        characters = prespyc.open(source).extractor
        for name, (ident, frame) in sorted(symbols.items()):
            try:
                art = characters[ident]
                svg = art.to_svg() if frame is None else art.to_svg(frame=frame)
                png = svg_to_bytes(svg_string=svg, zoom=2, skip_system_fonts=True)
                image = Image.open(io.BytesIO(png)).convert("RGBA")
                box = image.getchannel("A").getbbox()
                if not box:
                    raise ValueError("empty image")
                images[name] = image.crop(box)
            except (ValueError, KeyError, prespyc.SwfError) as err:
                errors[name] = str(err)
    if errors:
        raise ValueError("Failed to render game symbols: " + repr(errors))
    return images


def build(pak_path, output):
    from PIL import Image

    with zipfile.ZipFile(pak_path) as pak:
        bundle = pak.read("[gfx]/gfxbundle.gfxbundle")
        icons = find_movie(bundle, "garageImg30")
        swf, symbols = standalone_movie(pak, icons, lambda name: name.endswith("30") or name == "markerGpsImg")
        if not REQUIRED.issubset(symbols):
            raise ValueError("Missing game symbols: " + ", ".join(sorted(REQUIRED - symbols.keys())))
        images = render_symbols(swf, symbols)
        route = find_movie(bundle, "minimap_gps_point")
        gps_movie, _ = standalone_movie(pak, route, lambda name: name == "minimap_gps_point")
        images.update(render_symbols(gps_movie, route_frames(route)))
    cell = max(max(im.size) for im in images.values()) + 4
    cols = math.ceil(math.sqrt(len(images)))
    atlas = Image.new("RGBA", (cols * cell, math.ceil(len(images) / cols) * cell))
    regions = {}
    for index, (name, image) in enumerate(images.items()):
        x, y = (index % cols) * cell + 2, (index // cols) * cell + 2
        atlas.paste(image, (x, y))
        regions[name] = [x, y, x + image.width, y + image.height]
    png = io.BytesIO()
    atlas.save(png, "PNG")
    content = png.getvalue()
    filename = "ui_icons_" + hashlib.sha256(content).hexdigest()[:16] + ".png"
    output.mkdir(exist_ok=True, parents=True)
    publish(output / filename, content)
    publish(output / "ui_icons.json", json.dumps({"version": 1, "png": filename, "icons": regions}).encode())
    print(f"Generated {len(regions)} original game icons in {output}.")


def prepare(pak_path, output):
    if not pak_path.is_file():
        raise FileNotFoundError(f"Missing game UI archive: {pak_path}")
    if getattr(sys, "frozen", False):
        # Compiled build: all dependencies are bundled, no private environment needed.
        return build(pak_path, output)
    version = sys.version_info[:2]
    if version not in ((3, 13), (3, 14)):
        raise ValueError("Install Python 3.13 or 3.14 for the game icon generator.")
    env = Path(os.environ["LOCALAPPDATA"]) / "SnowMap" / "tools" / f"ui-icons-py{version[0]}{version[1]}-v1"
    python = env / "Scripts" / "python.exe"
    if not python.is_file():
        print(f"Creating a private icon-generator environment in {env}", flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    pins = {"pillow": "12.2.0", "prespyc": "0.3.0", "resvg-py": "0.5.0", "xxhash": "4.1.0"}
    check = ("from importlib.metadata import distributions; import json, sys; "
             "installed = {d.metadata['Name'].lower().replace('_', '-'): d.version for d in distributions()}; "
             "sys.exit(any(installed.get(k) != v for k,v in json.loads(sys.argv[1]).items()))")
    if subprocess.run([python, "-I", "-c", check, json.dumps(pins)]).returncode:
        print("Installing pinned icon-renderer packages in the private environment.", flush=True)
        subprocess.run([python, "-I", "-m", "pip", "--disable-pip-version-check", "install",
                        "--only-binary=:all:", *(f"{k}=={v}" for k, v in pins.items())], check=True)
    subprocess.run([python, "-I", "-B", __file__, pak_path, output], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="use a private Windows Python environment")
    parser.add_argument("gfx_pak", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    try:
        (prepare if arguments.prepare else build)(arguments.gfx_pak, arguments.output)
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Game icon generation failed: {error}\n")
