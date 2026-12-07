"""V3-B2 (D47): "the shot flood". Leafs 2025-26 shots against vs a league-average team, pre-rendered in Blender.

  Blender -b -P blender/shot_flood.py            full run: 3 stills, MP4, GIF   (Blender = /Applications/Blender.app/Contents/MacOS/Blender)
  Blender -b -P blender/shot_flood.py -- --test  3-second low-resolution test render + one still

Reads data/processed/sim_shots.csv (shot spots, xG = p_boost_cal, made by src/export_sim_shots.py) and the headline
numbers from team_split.parquet (read by the project's own Python, because Blender has no pyarrow). No model is run.
Shot paths are straight lines and time is compressed: that is stated on screen.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "processed" / "sim_shots.csv"
REPORTS = ROOT / "reports"
TEST = "--test" in sys.argv

FPS, SEASON_S, CARD_S, FLIGHT_S = 30, 30, 5, 0.5
SEASON_F, CARD_F, FLIGHT_F = FPS * SEASON_S, FPS * CARD_S, int(FPS * FLIGHT_S)
LAST_F = SEASON_F + CARD_F
XG_TOP = 0.35  # one fixed colour scale for both sides: xG at or above this is the darkest colour
NET = (89.0, 0.0)
PANEL = {"leafs": -108.0, "average": 14.0}  # world x of rink x = 0
X_MIN_VISIBLE = -6.0  # panel left edge in rink x; pucks from further out start on the edge
NOTE = "Shot paths are straight lines for illustration; timing compressed."


def srgb(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v ** 2.2 for v in c) + (1.0,)


def xg_colour(xg):
    """pale yellow (low) -> orange -> dark crimson (high), fixed scale."""
    stops = [(0.0, (255, 243, 176)), (0.5, (240, 140, 40)), (1.0, (107, 15, 26))]
    t = min(max(xg / XG_TOP, 0.0), 1.0)
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            u = (t - t0) / (t1 - t0)
            rgb = [(c0[i] + u * (c1[i] - c0[i])) / 255 for i in range(3)]
            return tuple(v ** 2.2 for v in rgb) + (1.0,)


def headline_numbers():
    code = ("import pandas as pd, json; t = pd.read_parquet('data/processed/team_split.parquet'); s = t[t.season == 2025]; "
            "l = s[s.team_id == 10].iloc[0]; print(json.dumps(dict(leafs_n=int(l.N), avg_n=int(round(s.N.mean())), volume=float(l.volume))))")
    out = subprocess.run([str(ROOT / ".venv" / "bin" / "python"), "-I", "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def load_shots():
    rows = {"leafs": [], "average": []}
    with open(CSV) as f:
        for r in csv.DictReader(f):
            rows[r["group"]].append(dict(x=float(r["x"]), y=float(r["y"]), xg=float(r["xg"]), goal=int(r["is_goal"]), order=int(r["order"])))
    for g in rows:
        rows[g].sort(key=lambda r: r["order"])
    return rows


# ---------- scene building ----------
def emission_mat(name, colour, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value, em.inputs["Strength"].default_value = colour, strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def object_colour_mat():
    """One shared material; every puck sets its own object colour."""
    m = bpy.data.materials.new("puck")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, em, oi = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeObjectInfo")
    nt.links.new(oi.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def disc_mesh(name, radius, verts=24):
    me = bpy.data.meshes.new(name)
    import math
    pts = [(0, 0, 0)] + [(radius * math.cos(2 * math.pi * i / verts), radius * math.sin(2 * math.pi * i / verts), 0) for i in range(verts)]
    me.from_pydata(pts, [], [(0, 1 + i, 1 + (i + 1) % verts) for i in range(verts)])
    return me


def add(name, data, mat, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if mat is not None and data is not None:
        data.materials.append(mat)
    return o


def rect(name, x0, x1, y0, y1, z, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [], [(0, 1, 2, 3)])
    return add(name, me, mat, (0, 0, z))


def text(name, body, size, loc, mat, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, align, "CENTER"
    return add(name, cu, mat, loc)


def build_rink(ox, mats):
    rect("ice", ox + X_MIN_VISIBLE, ox + 100, -40, 46, 0.0, mats["ice"])
    rect("blueline", ox + 24.5, ox + 25.5, -40, 46, 0.05, mats["blue"])
    rect("goalline", ox + 88.8, ox + 89.2, -40, 46, 0.05, mats["red"])
    rect("net", ox + 89.2, ox + 93, -3, 3, 0.08, mats["net"])
    rect("crease", ox + 83, ox + 89.2, -4, 4, 0.03, mats["crease"])


def keys(obj, path, frame_values):
    for f, v in frame_values:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=f)


def main():
    nums = headline_numbers()
    shots = load_shots()
    assert len(shots["leafs"]) == nums["leafs_n"] and len(shots["average"]) == nums["avg_n"], "CSV does not match team_split"
    print("numbers:", nums, "| shots:", {g: len(v) for g, v in shots.items()})
    far = sum(1 for g in shots.values() for s in g if s["x"] < X_MIN_VISIBLE)
    print(f"{far} shots start left of the panel edge and are drawn from the edge")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 8
    sc.view_settings.view_transform = "Standard"
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, LAST_F
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = srgb("#0E1B2C")
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    cam = bpy.data.cameras.new("cam"); cam.type, cam.ortho_scale = "ORTHO", 240
    co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); co.location = (0, 0, 50); sc.camera = co

    mats = {k: emission_mat(k, srgb(c)) for k, c in dict(ice="#9FB3C8", blue="#3F6FB5", red="#B83A3A", net="#1B2430",
                                                          crease="#86A0BE", white="#FFFFFF", dim="#9FB0C4", gold="#FFD84A", card="#0E1B2C").items()}
    puck_mat, puck_me, flash_me = object_colour_mat(), disc_mesh("puck", 1.7), disc_mesh("flash", 4.0)
    puck_me.materials.append(puck_mat)
    flash_me.materials.append(mats["gold"])

    for g, ox in PANEL.items():
        build_rink(ox, mats)
        text(f"title_{g}", "Toronto Maple Leafs, 2025-26" if g == "leafs" else "League-average team, 2025-26",
             6.5, (ox + 47, 55, 1), mats["white"])
        text(f"sub_{g}", "shots on goal against", 3.4, (ox + 47, 49.3, 1), mats["dim"])
    counters = {g: text(f"count_{g}", "", 6, (PANEL[g] + 47, -49, 1), mats["white"]) for g in PANEL}
    text("note", NOTE, 3.4, (0, -64, 1), mats["dim"])
    # colour legend: 7 swatches on the fixed xG scale
    for i in range(7):
        s = rect(f"leg{i}", -21 + i * 6, -16 + i * 6, -59.5, -56.5, 1.0, None)
        m = bpy.data.materials.new(f"leg{i}"); m.use_nodes = True; m.node_tree.nodes.clear()
        o, e = m.node_tree.nodes.new("ShaderNodeOutputMaterial"), m.node_tree.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = xg_colour(XG_TOP * i / 6)
        m.node_tree.links.new(e.outputs["Emission"], o.inputs["Surface"]); s.data.materials.append(m)
    text("leg_lo", "low xG", 3.2, (-27, -58, 1), mats["dim"], "RIGHT")
    text("leg_hi", f"{XG_TOP:.2f}+ xG", 3.2, (23, -58, 1), mats["dim"], "LEFT")

    # pucks and flashes: both sides run on the same clock
    series = {}
    for g, rows in shots.items():
        n, ox = len(rows), PANEL[g]
        shots_at, goals_at, xg_at = [0] * (LAST_F + 2), [0] * (LAST_F + 2), [0.0] * (LAST_F + 2)
        for i, r in enumerate(rows):
            f0 = 1 + int(i / n * (SEASON_F - FLIGHT_F))
            f1 = f0 + FLIGHT_F
            shots_at[f0] += 1; xg_at[f0] += r["xg"]
            if r["goal"]:
                goals_at[f1] += 1
            sx = max(r["x"], X_MIN_VISIBLE)
            p = add(f"puck{g}{i}", puck_me, None, (ox + sx, r["y"], 0.5))
            p.color = xg_colour(r["xg"])
            p.scale = (0, 0, 0); p.keyframe_insert("scale", frame=max(f0 - 1, 0))
            p.scale = (1, 1, 1); p.keyframe_insert("scale", frame=f0)
            p.location = (ox + sx, r["y"], 0.5); p.keyframe_insert("location", frame=f0)
            p.location = (ox + NET[0], NET[1], 0.5); p.keyframe_insert("location", frame=f1)
            p.keyframe_insert("scale", frame=f1)
            p.scale = (0, 0, 0); p.keyframe_insert("scale", frame=f1 + 6)
            if r["goal"]:
                fl = add(f"flash{g}{i}", flash_me, None, (ox + NET[0] + 1, 0, 0.7))
                fl.scale = (0, 0, 0); fl.keyframe_insert("scale", frame=f1 - 1)
                fl.scale = (0.4, 0.4, 0.4); fl.keyframe_insert("scale", frame=f1)
                fl.scale = (1.4, 1.4, 1.4); fl.keyframe_insert("scale", frame=f1 + 3)
                fl.scale = (0, 0, 0); fl.keyframe_insert("scale", frame=f1 + 12)
        cum = [0, 0, 0.0]; per_frame = []
        for f in range(LAST_F + 1):
            cum[0] += shots_at[f]; cum[1] += goals_at[f]; cum[2] += xg_at[f]
            per_frame.append(f"Shots {cum[0]:,}     Goals {cum[1]}     xG {cum[2]:.1f}")
        series[g] = per_frame
        print(f"{g}: final counters -> {per_frame[SEASON_F]}")

    def on_frame(scene, *_):
        f = min(max(scene.frame_current, 0), LAST_F)
        for g, t in counters.items():
            t.data.body = series[g][f]
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(on_frame)

    # end card: opaque plane and text appear after the season
    card = [rect("card", -125, 125, -72, 72, 3.0, mats["card"])]
    card += [text("card1", f"Leafs {nums['leafs_n']:,} shots  ·  league average {nums['avg_n']:,}", 9, (0, 12, 4), mats["white"]),
             text("card2", f"extra shots cost about {nums['volume']:.0f} goals", 11, (0, -3, 4), mats["gold"]),
             text("card3", "2025-26 regular season, shots on goal against. Expected goals from the project's calibrated model.", 3.4, (0, -22, 4), mats["dim"])]
    for o in card:
        o.hide_render = True; o.keyframe_insert("hide_render", frame=SEASON_F)
        o.hide_render = False; o.keyframe_insert("hide_render", frame=SEASON_F + 1)
    return sc


def render_still(sc, frame, path):
    sc.frame_set(frame)
    sc.render.image_settings.media_type = "IMAGE"
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    sc = main()
    REPORTS.mkdir(exist_ok=True)
    if TEST:
        sc.render.resolution_percentage = 50
        sc.frame_end = 3 * FPS
        render_still(sc, 3 * FPS, REPORTS / "shot_flood_test_still.png")
        sc.render.image_settings.media_type = "VIDEO"
        sc.render.image_settings.file_format = "FFMPEG"
        sc.render.ffmpeg.format, sc.render.ffmpeg.codec = "MPEG4", "H264"
        sc.render.filepath = "/private/tmp/claude-501/s/231526420947/scratchpad/shot_flood_test.mp4"
        bpy.ops.render.render(animation=True)
    else:
        for name, f in (("start", 60), ("middle", SEASON_F // 2 + 60), ("end", LAST_F - 20)):
            render_still(sc, f, REPORTS / f"shot_flood_still_{name}.png")
        sc.frame_set(1)
        sc.render.image_settings.media_type = "VIDEO"
        sc.render.image_settings.file_format = "FFMPEG"
        sc.render.ffmpeg.format, sc.render.ffmpeg.codec = "MPEG4", "H264"
        sc.render.ffmpeg.constant_rate_factor = "MEDIUM"
        sc.render.filepath = str(REPORTS / "shot_flood.mp4")
        bpy.ops.render.render(animation=True)
        print("MP4 done")
