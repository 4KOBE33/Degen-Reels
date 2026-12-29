# The KR-4 "Rimefang" blaster: slim, worn, made of old machined parts. Barrel points down +X, 1 unit = 10 cm.
# The tweak: the finned barrel glows as it heats, and a needle gauge on the back shows the player how close it is to overheating.
#   python shot.py blaster hero out.jpg     python blaster.py  (exports the model)
from kit import *
import kit, sys

Z = .5   # barrel axis height

def build(HEAT=0, fire=0, seed=4, **place):
    random.seed(seed); gun = group('Blaster', **place)
    hot = mix((1.0, .05, .003), (1.0, .30, .05), max(0, HEAT - .4) / .6)
    BLACK = metal('WornBlack', (.022, .022, .024), .40, wear=(.42, .40, .37), wearamt=1.0, metallic=.6, scale=3.5)
    DARK = metal('DarkSteel', (.10, .10, .105), .34, wear=(.5, .48, .45))
    STEEL = metal('BareSteel', (.36, .35, .34), .27)
    BRASS = metal('OldBrass', (.45, .27, .085), .32, wear=(.85, .62, .28))
    LEATHER = metal('Leather', (.085, .036, .016), .62, wear=(.20, .10, .05), metallic=0)
    WRAP = metal('ClothWrap', (.20, .17, .125), .9, wear=(.3, .26, .2), metallic=0)
    PAINT = metal('FadedOchre', (.50, .22, .03), .5, wear=(.10, .09, .08), metallic=.1, scale=7)
    BORE = metal('Bore', (.004, .004, .004), .8, wearamt=0, metallic=0)
    G_HOT = glow('BarrelHeat', hot, 9 * HEAT ** 1.6)
    G_GAS = glow('GasLevel', (1, .42, .08), 3.2)
    G_DIAL = glow('DialMarks', (1, .55, .18), 2.6); G_RED = glow('DialRed', (1, .04, .02), 3.0)
    LENS = metal('Lens', (.02, .05, .09), .04, wearamt=0)

    def X(name, x0, x1, r, mat, **k): return tube(name, (x0, 0, Z), (x1, 0, Z), r, mat, **k)

    # ---- receiver: a machined tube sitting on a slab-sided frame ----
    X('ReceiverTube', -1.25, 1.52, .205, BLACK, sides=48, bevel=.02)
    for x, w in ((-1.18, .05), (-.62, .035), (.98, .035), (1.45, .07)): X('ReceiverBand', x - w, x + w, .222, DARK, sides=48)
    plate('Frame', [(-1.12, .40), (-1.18, .18), (-.86, .04), (.92, .04), (1.12, .16), (1.30, .22), (1.30, .42)], -.145, .145, BLACK, .025)
    both('SidePlate', [(-.95, .34), (-.92, .14), (-.78, .10), (.34, .10), (.46, .20), (.46, .34)], .135, .168, DARK, .012)
    both('PaintMark', [(-.30, .115), (-.16, .325), (-.02, .325), (-.16, .115)], .160, .1705, PAINT, .002)
    for x, z in [(-.86, .22), (.36, .24), (-.45, .15), (.80, .13), (1.05, .28)]:
        for k in (1, -1): bolt(x, (.165 if x < .5 else .143) * k, z, .030, STEEL, BORE)
    # Vent slots cut in the tube: dark when cool, burning when hot
    for i in range(6):
        for k in (1, -1):
            x = .02 + i * .14; a = math.radians(38)
            for r, m, w, nm in ((.199, BORE, .036, 'VentSlot'), (.203, G_HOT, .020, 'VentHeat')):
                c = Vector((x, k * r * math.cos(a), Z + r * math.sin(a))); u = Vector((0, -k * math.sin(a), math.cos(a))) * .075
                tube(nm, c - u, c + u, w * .62, m, 12, bevel=0)
    # Charging handle, right side
    plate('HandleSlot', [(-.52, .56), (-.52, .60), (-.02, .60), (-.02, .56)], -.212, -.17, BORE, .004)
    tube('ChargeHandle', (-.12, -.19, .58), (-.12, -.36, .60), .030, STEEL, 20); tube('ChargeKnob', (-.12, -.34, .60), (-.12, -.42, .607), .052, BRASS, 24, bevel=.015)

    # ---- barrel: hot core inside a stack of cooling fins that swells, then pinches ----
    X('BarrelSleeve', 1.5, 1.68, .15, BRASS, sides=40)
    X('Barrel', 1.55, 4.02, .078, DARK, sides=32)
    X('BarrelHeat', 1.68, 3.14, .084, G_HOT, sides=32, bevel=0)
    for i in range(17):
        x = 1.74 + i * .084; r = .168 + .045 * math.sin(i / 16 * math.pi) - .0022 * i
        X('Fin%02d' % i, x - .015, x + .015, r, BLACK if i % 4 else DARK, sides=40, inner=.09, bevel=.006)
    for k in range(3):   # tie rods through the fins
        a = math.radians(90 + 120 * k); y, z = .128 * math.cos(a), .128 * math.sin(a)
        tube('TieRod', (1.62, y, Z + z), (3.26, y, Z + z), .014, STEEL, 12)
    X('FinCap', 3.13, 3.24, .155, BRASS, sides=40, bevel=.02)
    X('BarrelStep', 3.24, 3.42, .108, DARK, sides=32, bevel=.02)
    # Six-sided muzzle block with side ports
    X('Muzzle', 3.92, 4.42, .148, BLACK, sides=6, bevel=.018, inner=.060)
    X('MuzzleBore', 4.0, 4.38, .062, BORE, sides=24, bevel=0, inner=.045)
    X('MuzzleRing', 4.40, 4.45, .098, STEEL, sides=32, inner=.058, bevel=.008)
    for i in range(3):
        x = 4.02 + i * .12
        for k in (1, -1): plate('Port', [(x, Z - .055), (x + .02, Z + .055), (x + .06, Z + .055), (x + .04, Z - .055)], k * .120, k * .1305, BORE, 0)
    plate('FrontPost', [(3.46, Z + .09), (3.52, Z + .235), (3.56, Z + .235), (3.60, Z + .09)], -.016, .016, BLACK, .004)
    # Gas rod slung under the barrel
    tube('GasRod', (1.2, 0, .25), (3.36, 0, .25), .042, STEEL, 24); tube('GasRodCap', (3.32, 0, .25), (3.46, 0, .25), .058, BRASS, 24, bevel=.015)
    for x in (1.62, 3.30): plate('RodClamp', [(x - .045, .19), (x - .045, Z), (x + .045, Z), (x + .045, .19)], -.062, .062, BLACK, .014)
    # Cloth-wrapped handguard so you can hold it in the cold
    for i in range(13):
        x = 2.02 + i * .062; tilt = .02 * (-1) ** i
        tube('Wrap%02d' % i, (x - .037, 0, .235 + tilt * .3), (x + .037, 0, .235 - tilt * .3), .082 + random.uniform(-.006, .006), WRAP, 24, bevel=.022)
    wire('WrapTail', [(2.76, -.05, .17), (2.78, -.07, .06), (2.73, -.055, -.05), (2.77, -.06, -.17)], .012, WRAP)

    # ---- scope ----
    S = 1.0
    def SX(name, x0, x1, r, mat, **k): return tube(name, (x0, 0, S), (x1, 0, S), r, mat, **k)
    SX('ScopeTube', -.52, .78, .098, BLACK, sides=40)
    SX('ScopeBell', .72, .92, .10, BLACK, sides=40, r1=.158); SX('ScopeHood', .92, 1.18, .158, BLACK, sides=40, inner=.135, bevel=.01)
    SX('ScopeRing', 1.15, 1.20, .166, BRASS, sides=40, inner=.135, bevel=.008); SX('ScopeLens', 1.02, 1.04, .137, LENS, sides=40, bevel=0)
    SX('ScopeEye', -.74, -.50, .128, DARK, sides=40, bevel=.03, inner=.09); SX('EyeCup', -.84, -.72, .138, LEATHER, sides=40, bevel=.03, inner=.098)
    SX('EyeLens', -.62, -.60, .095, LENS, sides=32, bevel=0)
    tube('TurretTop', (.14, 0, S + .08), (.14, 0, S + .185), .060, BRASS, 24, bevel=.012); tube('TurretSide', (.14, -.08, S), (.14, -.18, S), .055, DARK, 24, bevel=.012)
    tube('TurretCap', (.14, 0, S + .18), (.14, 0, S + .20), .040, BORE, 24)
    for x in (-.34, .52):
        SX('ScopeClamp', x - .055, x + .055, .120, DARK, sides=40, bevel=.012)
        plate('ScopeMount', [(x - .09, .68), (x - .05, .92), (x + .05, .92), (x + .09, .68)], -.055, .055, BLACK, .012)
    # ---- gas bottle on the left, with a sight glass showing what is left ----
    tube('Bottle', (.16, .335, .47), (.96, .335, .47), .105, BRASS, 40, bevel=.045)
    tube('BottleNeck', (.94, .335, .47), (1.08, .335, .47), .045, STEEL, 24); tube('BottleValve', (1.06, .335, .47), (1.14, .335, .47), .062, DARK, 8, bevel=.01)
    for x in (.30, .82): tube('BottleStrap', (x - .035, .335, .47), (x + .035, .335, .47), .114, BLACK, 40, bevel=.008); plate('StrapArm', [(x - .035, .41), (x - .035, .53), (x + .035, .53), (x + .035, .41)], .17, .26, BLACK, .008)
    plate('SightGlassFrame', [(.40, .435), (.40, .505), (.72, .505), (.72, .435)], .42, .4445, BLACK, .006)
    plate('SightGlass', [(.42, .452), (.42, .488), (.42 + .28 * (1 - .35 * HEAT), .488), (.42 + .28 * (1 - .35 * HEAT), .452)], .43, .4475, G_GAS, .003)
    wire('GasLine', [(1.12, .335, .47), (1.30, .34, .47), (1.40, .30, .40), (1.44, .16, .30), (1.52, .04, .26)], .020, BRASS)

    # ---- grip, trigger, cell ----
    plate('Grip', [(-.98, .10), (-.52, .06), (-.60, -.24), (-.80, -.78), (-.90, -.86), (-1.18, -.78), (-1.19, -.68), (-1.03, -.26)], -.125, .125, LEATHER, .055)
    for i in range(6):
        z = -.10 - i * .115; x = -.80 - i * .042
        both('GripStitch', [(x - .16, z), (x + .15, z + .045), (x + .15, z + .030), (x - .16, z - .015)], .118, .1295, BORE, .003)
    plate('GripHeel', [(-.76, -.76), (-.84, -.90), (-1.21, -.80), (-1.20, -.70)], -.135, .135, BRASS, .02)
    wire('TriggerGuard', [(-.56, 0, -.16), (-.48, 0, -.24), (-.30, 0, -.27), (-.10, 0, -.24), (-.03, 0, -.12), (-.02, 0, .06)], .020, DARK)
    plate('Trigger', [(-.36, .06), (-.27, .06), (-.29, -.04), (-.25, -.14), (-.29, -.15), (-.35, -.05)], -.026, .026, STEEL, .008)
    plate('PowerCell', [(.20, .06), (.66, .06), (.74, -.36), (.68, -.42), (.34, -.42), (.27, -.36)], -.105, .105, DARK, .022)
    for i in range(4): both('CellRib', [(.34 + i * .085, -.02), (.40 + i * .085, -.34), (.42 + i * .085, -.34), (.36 + i * .085, -.02)], .10, .115, BLACK, .004)
    plate('CellFoot', [(.31, -.40), (.31, -.46), (.74, -.46), (.76, -.38)], -.118, .118, BLACK, .014)
    # ---- folding wire stock ----
    tube('StockHinge', (-1.24, 0, .50), (-1.36, 0, .50), .15, BLACK, 40, bevel=.02)
    for k in (1, -1): wire('StockWire', [(-1.20, .15 * k, .33), (-1.7, .13 * k, .30), (-2.3, .09 * k, .22), (-2.75, .06 * k, .17), (-2.86, .05 * k, .05), (-2.88, .05 * k, -.25)], .034, DARK)
    tube('StockHingePin', (-1.14, -.19, .33), (-1.14, .19, .33), .055, STEEL, 24)
    plate('ButtPlate', [(-2.80, .30), (-2.92, .30), (-2.98, -.30), (-2.86, -.34)], -.085, .085, BLACK, .03)
    plate('StockPad', [(-1.75, .37), (-1.80, .23), (-2.50, .12), (-2.52, .27)], -.115, .115, LEATHER, .04)
    # ---- needle gauge on the back: the player's heat meter ----
    X('DialCase', -1.44, -1.34, .165, BRASS, sides=48, inner=.13, bevel=.012); X('DialFace', -1.40, -1.36, .132, BORE, sides=48, bevel=0)
    for i in range(11):
        a = math.radians(215 - i * 25); L = .025 if i % 5 else .042; d = Vector((0, -math.cos(a), math.sin(a)))
        wire('DialTick', [Vector((-1.404, 0, Z)) + d * (.115 - L), Vector((-1.404, 0, Z)) + d * .115], .0042, G_RED if i > 7 else G_DIAL, False)
    a = math.radians(215 - 250 * min(1, .06 + .9 * HEAT)); d = Vector((0, -math.cos(a), math.sin(a)))
    wire('DialNeedle', [Vector((-1.410, 0, Z)) - d * .02, Vector((-1.410, 0, Z)) + d * .098], .0065, G_RED, False); X('DialPin', -1.42, -1.40, .014, BRASS, sides=16)
    # Sling ring and strap
    wire('SlingRing', [(1.38 + .055 * math.cos(t * .5), .15, .20 + .055 * math.sin(t * .5)) for t in range(13)], .011, STEEL, False)

    if fire:
        G_F = glow('Flash', (1, .72, .34), 16 * fire); G_O = glow('FlashO', (1, .20, .02), 7 * fire)
        for i in range(9):
            a = i * 2 * math.pi / 9 + random.uniform(-.2, .2); s = random.uniform(.16, .42); f = random.uniform(.25, .7)
            tube('FlashSpike', (4.46, 0, Z), (4.46 + f, s * math.cos(a), Z + s * math.sin(a)), .05, G_O if i % 3 else G_F, 8, r1=.002, bevel=0)
        X('FlashCore', 4.44, 5.3, .07, G_F, sides=12, r1=.004, bevel=0)
    return gun

def studio(heat, floor=-1.0, c=(.7, 0, .4)):
    """Dark workshop bench: one big cold window, one warm lamp."""
    area((1, -6, 6), c, 7, 520, (.80, .90, 1), 1.6); area((1, -8, .8), c, 6, 150, (.9, .94, 1), 1.2)
    area((-6, 3, 3), c, 3, 420, (1, .60, .28), 1.2); area((4, 6, 3.5), c, 7, 900, (.60, .78, 1), .9)
    world((.010, .012, .016))
    me = bpy.data.meshes.new('Floor'); s = 80; me.from_pydata([(-s, -s, floor), (s, -s, floor), (s, s, floor), (-s, s, floor)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new('Floor', me); kit.scene.collection.objects.link(o)
    me.materials.append(metal('FloorM', (.03, .031, .034), .42, wearamt=0, scale=.8))

VIEWS = {
    'hero': ((5.4, -8.6, 2.6), (.85, 0, .30), 50, 5), 'side': ((.7, -12.5, .9), (.75, 0, .3), 55, 16), 'left': ((-3.4, 8.2, 2.5), (.7, 0, .3), 48, 5),
    'close': ((4.0, -3.1, 1.6), (2.1, 0, .45), 48, 2.6), 'fire': ((7.0, -8.6, 1.9), (1.9, 0, .4), 44, 6), 'dial': ((-3.6, 1.2, 1.35), (-.6, .1, .55), 46, 3),
}

def scene(view, heat=0, fire=0):
    build(heat, fire); studio(heat)
    if fire: point((4.9, -.4, .6), 500 * fire, (1, .42, .10))
    loc, tgt, lens, f = VIEWS[view]; camera(loc, tgt, lens, f)
    return {}   # extra settings for kit.render, e.g. fog, exposure

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '../models'
    os.makedirs(out, exist_ok=True); kit.reset(); build()
    kit.export(out + '/blaster.glb', {'SM_Blaster_BarrelHeat': lambda n: n.startswith(('BarrelHeat', 'VentHeat')),
        'SM_Blaster_Needle': lambda n: n.startswith('DialNeedle'), 'SM_Blaster': lambda n: True}, blend=out + '/blaster.blend')
