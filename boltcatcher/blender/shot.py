# Renders a picture:  python shot.py <module> <view> <out> [--heat 0..1] [--fire 0..1] [--w 960] [--samples 32]
# <module> is a file here (blaster, soldier, snow...) with a scene(view, heat, fire) that builds, lights and aims the camera.
import argparse, importlib, kit
ap = argparse.ArgumentParser()
ap.add_argument('module'); ap.add_argument('view'); ap.add_argument('out')
ap.add_argument('--heat', type=float, default=0); ap.add_argument('--fire', type=float, default=0)
ap.add_argument('--w', type=int, default=960); ap.add_argument('--samples', type=int, default=32)
A = ap.parse_args(); kit.reset()
opts = importlib.import_module(A.module).scene(A.view, A.heat, A.fire) or {}
kit.render(A.out, A.w, A.samples, **opts)
