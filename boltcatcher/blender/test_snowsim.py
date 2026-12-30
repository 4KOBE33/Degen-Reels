# python test_snowsim.py
import numpy as np
from snowsim import SnowField, walk, LOOSE

def near(a, b, tol): assert abs(a - b) <= tol * max(abs(b), 1e-9), (a, b)
def at(s, f, x, y): return float(s.sample(f, x, y))

def test_step_presses_and_raises_a_rim():
    s = SnowField((20, 20), .1); m = s.total(); s.step((10, 10), (1, 0)); D = s.depth
    deep = 4.5 - at(s, D, 10.8, 10); assert 1.2 < deep < 2.0 and at(s, s.pack, 10.8, 10) > .3, deep    # 12-20 cm, floor pressed firm
    assert D.max() > 4.5 + .1                                    # rim stands above the old surface
    ring = [D[int((10 + 1.0 * np.sin(a)) * 10), int((10 + 1.0 * np.cos(a)) * 10)] for a in np.linspace(-.7, .7, 15)]
    assert np.std(ring) > .02                                     # and it is uneven
    assert at(s, D, 12.0, 10.1) < 4.5                              # toe drag ahead of the boot
    up = np.maximum(D - 4.5, 0); assert up[(s.X > 11.7)].sum() > 1.5 * up[(s.X < 8.6)].sum()    # most spoil lies ahead of the toe
    near(s.total(), m, 1e-4); assert s.volume() < 20 * 20 * 4.5    # same snow, squeezed smaller

def test_print_is_boot_shaped_with_leaning_walls():
    s = SnowField((12, 12), .05); s.step((6, 6), (1, 0)); D = 4.5 - s.depth; width = lambda u: (D[int((6 + u) / .05)] > .8 * D.max()).sum() * .05
    assert width(-.28) < width(-.95) < width(.8), (width(-.95), width(-.28), width(.8))      # arch < heel < toe
    i = int(6.4 / .05); g = np.abs(np.diff(s.depth[i])) / .05; j = np.nonzero(D[i] > .8 * D.max())[0]; assert D.max() < 2.0
    a, b = D[i][:j[0]], D[i][j[-1]:][::-1]; run = [((e > .15 * D.max()) & (e < .8 * D.max())).sum() * .05 for e in (a, b)]; slope = np.degrees(np.arctan(.65 * D.max() / np.array(run)))
    assert 55 < max(slope) < 80 and min(slope) < max(slope) - 5, slope                                                  # one side stands, the other has slumped

def test_heavier_sinks_deeper_and_trail_packs():
    a = SnowField((12, 12)).step((6, 6), (1, 0), .6); b = SnowField((12, 12)).step((6, 6), (1, 0), 1.6); assert b > a
    s = SnowField((12, 12)); sinks = [s.step((6, 6), (1, 0)) for _ in range(5)]; assert sinks[-1] < sinks[0] * .6

def test_shot_digs_throws_and_melts():
    s = SnowField((40, 40), .1); m, v = s.total(), s.depth.copy(); r = s.shoot((20, 20, 0), (1, 0, -1), 1); R = r['radius']
    i = np.argmin(s.depth); x, y = s.X.flat[i], s.Y.flat[i]; assert s.depth.min() < 1.6 and s.heat.max() > .9 and 20.2 < x < 20 + .8 * R and abs(y - 20) < .5 * R     # deepest where the bolt burned in: ahead of the impact, inside the bowl
    top = SnowField((40, 40), .1); top.shoot((20, 20, 0), (0, 0, -1), 1); assert at(top, top.depth, 20, 20) < 1.6                                                    # straight down: deepest in the middle
    far = np.hypot(s.X - 20, s.Y - 20) > 1.6 * R; assert (s.depth - v)[far].sum() > 0           # material landed around it
    fwd, back = (s.X > 20 + 1.6 * R), (s.X < 20 - 1.6 * R); assert (s.depth - v)[fwd].sum() > (s.depth - v)[back].sum()
    near(s.total() + s.lost, m, 1e-4); assert 0 < s.lost < .35 * (r['thrown'] + r['melted'])
    big = SnowField((60, 60), .2); assert big.shoot((30, 30, 0), (0, 0, -1), 8)['radius'] > 1.9 * R

def test_crater_is_steep_glazed_and_hot_only_at_the_bottom():
    s = SnowField((20, 20), .1); R = s.shoot((10, 10, 0), (0, 0, -1))['radius']; s.update(.1); r = np.hypot(s.X - 10, s.Y - 10); wall = np.abs(np.diff(s.depth, axis=0)).max() / .1
    assert wall > 2 and s.ice[r < .7 * R].mean() > .6; hot = (s.heat > .3).sum() / (s.depth < 3).sum(); assert .02 < hot < .30, hot

def test_hole_glows_cools_and_refreezes():
    s = SnowField((20, 20), .1); s.shoot((10, 10, 0), (0, 0, -1)); g = [s.heat.max()]; wet = s.wet.sum()
    for _ in range(30): s.update(.5); g.append(s.heat.max())
    assert all(b <= a for a, b in zip(g, g[1:])) and g[4] > .4 and g[-1] == 0
    assert at(s, s.ice, 10, 10) > .8 and s.wet.sum() < .05 * wet and at(s, s.ice, 16, 16) == 0

def test_steep_powder_slides_but_packed_walls_stand():
    s = SnowField((10, 10), .1); s.depth[50:] += 3; s.mass = s.depth * LOOSE; m = s.total()
    for _ in range(60): s.update(.1, slump=30)
    assert np.abs(np.diff(s.depth, axis=0)).max() / .1 < 1.0; near(s.total(), m, 1e-4)
    p = SnowField((10, 10), .1); p.depth[50:] += .5; p.mass = p.depth * .75; q = p.depth.copy()
    for _ in range(20): p.update(.1)
    assert np.allclose(p.depth, q)

def test_wind_fills_tracks_without_making_snow():
    s = SnowField((24, 16), .1); walk(s, [(2, 8), (22, 8)]); m = s.total(); low = s.depth.min(); r = s.rough.mean()
    for _ in range(40): s.update(5, (8, 3))
    assert s.depth.min() > low + .35, (low, s.depth.min()); near(s.total(), m, 1e-3); assert s.rough.mean() < r

def test_walk_speed():
    s = SnowField((30, 12), .1); deep = s.walk_speed((15, 6)); shallow = SnowField((30, 12), .1, depth=1).walk_speed((15, 6))
    for k in range(8): walk(s, [(2 + k * .85, 6), (28, 6)], width=.35, seed=k)
    trail = s.walk_speed((15, 6)); assert deep < .6 < .8 < trail <= 1 and deep < shallow, (deep, trail, shallow)

def test_edges_of_the_field_are_safe():
    s = SnowField((10, 10), .1); m = s.total(); s.step((0, 0), (1, 1)); s.shoot((9.9, 5, 0), (1, 0, -.2)); s.shoot((99, 99, 0), (0, 0, -1)); s.step((-50, 3), (1, 0))
    s.update(.5, (3, 0)); near(s.total() + s.lost, m, 1e-3); assert np.isfinite(s.depth).all() and s.depth.min() >= 0

if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'): f(); print('ok  ', k[5:].replace('_', ' '))
