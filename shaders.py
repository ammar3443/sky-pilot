"""The light: sun, sky, shadows, haze, water and clouds, all worked out by the graphics card."""
from panda3d.core import Shader

from layout import CITY, FLOODS, SIZE, TOWNS

COMMON = """
const float SIZE = %f;
uniform vec3 sunDir, sunCol, ambCol, skyLow, skyMid, skyTop, skyGlow; uniform float night, fog, wet, snow, flex;
#define SUN sunDir
#define SUNLIGHT sunCol
vec3 sky(vec3 d) {
    float h = max(d.z, 0.0), s = max(dot(d, SUN), 0.0);
    vec3 c = mix(skyMid, skyTop, 1.0 - exp(-3.0 * h));
    c = mix(c, skyLow, exp(-8.0 * h) * (1.0 - .35 * night));
    return c + skyGlow * (pow(s, 6.0) * .10 + pow(s, 48.0) * .22);
}
vec3 linear(vec3 c) { return pow(c, vec3(2.2)); }
vec3 film(vec3 c) {
    c *= .55;
    c = (c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14);
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
}
""" % SIZE

HAZE = """
uniform vec3 camPos;
vec3 haze(vec3 c, vec3 wp) {
    vec3 v = wp - camPos; float d = length(v); v /= d;
    float thin = exp(-max(camPos.z + wp.z, 0.0) * .0004);
    vec3 fade = exp(-d * thin * fog * vec3(.000085, .000115, .00016));
    vec3 far = sky(normalize(vec3(v.xy, max(v.z, .02)))) * .92;
    return c * fade + far * (1.0 - fade);
}
"""

SHADOW = ("""
uniform sampler2DShadow shadowTex;
uniform mat4 shadowMat;
uniform float shadowOn;
uniform sampler2D reliefTex;
uniform vec3 lampPos, lampDir; uniform float lampOn, hillOn; uniform vec4 fire;
const vec2 FLOODS[999] = vec2[999](@@);
vec3 extra = vec3(0.0);
uniform vec3 cloudy;                // how far the clouds have drifted, and how dark their shadows are
float dice(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float lump(vec2 p) {
    vec2 i = floor(p), f = p - i; f = f * f * (3.0 - 2.0 * f);
    return mix(mix(dice(i), dice(i + vec2(1, 0)), f.x), mix(dice(i + vec2(0, 1)), dice(i + vec2(1, 1)), f.x), f.y);
}
float under(vec3 wp) {              // the shadows of clouds that slide over the land
    if (cloudy.z < .01 || wp.z > 600.0) return 1.0;
    vec2 p = (wp.xy + SUN.xy / max(SUN.z, .25) * (650.0 - wp.z) + cloudy.xy) / 620.0;
    float n = lump(p) * .58 + lump(p * 2.3 + 7.0) * .28 + lump(p * 5.9 + 3.0) * .14;
    return 1.0 - cloudy.z * smoothstep(.50, .66, n);
}
void lamps(vec3 wp, vec3 n) {       // landing lights, burning wrecks and the floodlights at the airport
    vec3 l = wp - lampPos; float d = length(l); l /= max(d, .01);
    extra = vec3(1.0, .95, .85) * lampOn * smoothstep(.86, .985, dot(l, lampDir)) * (.25 + .75 * max(dot(n, -l), 0.0)) * 3.2 / (1.0 + d * d * .0006);
    l = fire.xyz - wp; d = length(l);
    extra += vec3(1.0, .42, .10) * fire.w * (.4 + .6 * max(dot(n, l / max(d, .1)), 0.0)) * 9.0 / (1.0 + d * d * .012);
    if (night > .02 && wp.z < 80.0) for (int i = 0; i < 999; i++) {
        l = vec3(FLOODS[i], 38.0) - wp; d = dot(l, l);
        if (d < 32000.0) extra += vec3(1.0, .86, .62) * night * (.35 + .65 * max(dot(n, normalize(l)), 0.0)) * 1.5 * exp(-d / 3400.0);
    }
}
float shade(vec3 wp, vec3 n) {
    lamps(wp, n);
    float hill = mix(1.0, texture(reliefTex, wp.xy / SIZE + .5).b, hillOn) * under(wp);
    if (shadowOn < .5) return hill;
    vec3 p = (shadowMat * vec4(wp + n * .14, 1.0)).xyz * .5 + .5;
    vec2 e = abs(p.xy - .5);
    float rim = max(e.x, e.y);
    if (rim > .495 || p.z > 1.0) return hill;
    float s = 0.0;
    for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++)
        s += texture(shadowTex, vec3(p.xy + vec2(i, j) * .0006, p.z - .00006));
    return min(hill, mix(s / 9.0, 1.0, smoothstep(.42, .49, rim)));
}
vec3 lit(vec3 base, vec3 n, vec3 v, float gloss, float metal, float sun, float ao) {
    float nl = max(dot(n, SUN), 0.0), nv = max(dot(n, v), .02);
    vec3 up = mix(vec3(.24, .22, .17), vec3(.44, .58, .82), n.z * .5 + .5) * ao * ambCol + extra;
    vec3 h = normalize(v + SUN);
    float p = exp2(2.0 + gloss * 9.0), nh = max(dot(n, h), 0.0);
    vec3 f0 = mix(vec3(.04), base, metal);
    vec3 fres = f0 + (1.0 - f0) * pow(1.0 - nv, 5.0) * gloss;
    vec3 c = base * (1.0 - metal) * (SUNLIGHT * nl * sun + up) * .80;
    c += SUNLIGHT * sun * nl * f0 * pow(nh, p) * (p + 8.0) * .04;
    vec3 r = reflect(-v, n);
    vec3 seen = mix(vec3(.16, .17, .13) * ambCol, sky(r), smoothstep(-.12, .08, r.z));
    return c + seen * fres * gloss * gloss * ao;
}
""").replace("999", str(len(FLOODS))).replace("@@", ", ".join("vec2(%.1f, %.1f)" % f for f in FLOODS))

# Damage. harm: how badly the nose, left wing, right wing and tail are cracked (0 to 1). cuts: where they are broken off.
# frame: half the length, half the wingspan, body radius, cracks everywhere. bodyMat turns a place in the world into a place on the plane.
HURT = """
uniform mat4 bodyMat; uniform vec4 harm, cuts, frame; @F@
vec3 bend(vec3 b) {         // the nose crumples, a cracked wing hangs down, the tail leans over
    vec3 d = vec3(0.0);
    float k = smoothstep(frame.x * .60, frame.x, b.y) * harm.x, j = sin(b.x * 6.1 / frame.z + b.z * 4.3) * .5 + sin(b.y * 5.7 + b.z * 7.1 / frame.z) * .5;
    d.y -= k * frame.z * 1.15 * (1.0 + .45 * j);
    d.xz += k * frame.z * .22 * vec2(sin(b.y * 4.0 + b.z * 5.0), sin(b.y * 5.0 + b.x * 6.0) - .6);
    float t = max(abs(b.x) / frame.y - .5, 0.0);
    d.z -= t * frame.y * .34 * (b.x < 0.0 ? harm.y : harm.z);
    float w = max(abs(b.x) - frame.z, 0.0) / frame.y;
    d.z += w * w * flex;        // wings bend up when they carry the plane
    d.x += smoothstep(-frame.x * .55, -frame.x, b.y) * harm.w * max(b.z, 0.0) * .16;
    return d;
}
"""

THING_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix, p3d_ModelMatrix;
uniform vec4 look; uniform float time;
""" + HURT.replace("@F@", "uniform float flex;") + """in vec4 p3d_Vertex; in vec3 p3d_Normal; in vec4 p3d_Color;
out vec3 wp, lp, wn, ln, bp; out vec4 col;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = p3d_Vertex.xyz; ln = p3d_Normal; col = p3d_Color;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    wn = mat3(p3d_ModelMatrix) * p3d_Normal;
    if (frame.x > 0.0) {
        bp = (bodyMat * vec4(wp, 1.0)).xyz;
        vec3 d = bend(bp);
        gl_Position = p3d_ModelViewProjectionMatrix * vec4(lp + d, 1.0);
        wp += mat3(p3d_ModelMatrix) * d;
    } else bp = vec3(0.0);
}"""

TORN = """
uniform sampler2D noiseTex;
float torn(vec3 b) {        // how far this spot is from a broken edge; below 0 it is gone
    float side = (b.x < 0.0 ? cuts.y : cuts.z) - abs(b.x);
    float e = min(min(cuts.x - b.y, side), b.y < -frame.x * .4 ? cuts.w - b.z : 1e4);
    if (e > 4.0) return e;
    return e + (texture(noiseTex, b.yz * .21 + b.x * .13).g - .5) * 2.2 * min(1.0, frame.z) + (texture(noiseTex, b.xy * .9).b - .5) * .5 * min(1.0, frame.z);
}
"""

# the shadow of a broken plane is broken too
SHADE_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix, p3d_ModelMatrix;
in vec4 p3d_Vertex; out vec3 bp;
""" + HURT.replace("@F@", "uniform float flex;") + """
void main() {
    bp = vec3(0.0); vec3 d = vec3(0.0);
    if (frame.x > 0.0) { bp = (bodyMat * p3d_ModelMatrix * p3d_Vertex).xyz; d = bend(bp); }
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(p3d_Vertex.xyz + d, 1.0);
}"""
SHADE_F = """#version 150
""" + HURT.replace("@F@", "uniform float flex;") + TORN + """
in vec3 bp; out vec4 color;
void main() { if (frame.x > 0.0 && torn(bp) < 0.0) discard; color = vec4(1.0); }"""

# look.x: 0 plain, 1 aircraft skin, 2 buildings, 3 glowing, 4 writing, 5 tail picture, 6 airliner body, 7 trees,
# 8 pieces of a broken building (like 2, but the windows stay on the piece when it moves)
THING_F = """#version 150
""" + COMMON + HAZE + SHADOW + HURT.replace("@F@", "") + TORN + """
uniform vec4 look, box, p3d_ColorScale, wound0, wound1, wound2; uniform vec3 belly;
uniform sampler2D decalTex; uniform vec4 burn;      // burn: where the fire began on this piece, and how far it has come
in vec3 wp, lp, wn, ln, bp; in vec4 col; out vec4 color;
float seam(float x, float every, float w) {
    float f = abs(fract(x / every - .5) - .5) * every, px = fwidth(x);
    return (1.0 - smoothstep(w, w + px * 1.2, f)) * (1.0 - smoothstep(.02, .09, px));
}
vec3 rusty(vec3 p, float s) {       // burnt metal: soot, dull rust, grey ash and a little bare steel
    vec4 big = texture(noiseTex, p.yz * .045 * s + p.x * .037 * s), mid = texture(noiseTex, p.xy * .16 * s + p.z * .13 * s);
    vec4 fine = texture(noiseTex, p.xz * .55 * s + p.y * .47 * s), run = texture(noiseTex, vec2(p.y * .55 + p.x * .3, p.z * .06) * s);
    float w = big.r * .5 + mid.g * .35 + fine.b * .15;
    vec3 rust = mix(vec3(.060, .026, .014), vec3(.150, .066, .030), smoothstep(.35, .68, mid.r * .6 + fine.r * .4));
    vec3 r = mix(vec3(.017, .016, .015), rust, smoothstep(.40, .60, w));
    r = mix(r, vec3(.155, .150, .142), smoothstep(.52, .74, big.b * .55 + mid.b * .45) * .55);      // ash
    r = mix(r, vec3(.24, .235, .23), smoothstep(.62, .76, fine.g * .6 + mid.r * .4) * .35);           // scraped steel
    r *= .62 + .60 * run.g + .25 * (fine.r - .5);           // streaks that ran down
    float panel = abs(fract(p.y * .62 * s) - .5);
    return r * (.72 + .28 * smoothstep(.0, .035, .5 - panel));
}
float cell(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 43758.5); }
float cracks(vec2 p) {      // 0 on a crack, bigger away from it
    p += (texture(noiseTex, p * .13).rg - .5) * 1.1;
    vec2 i = floor(p), f = p - i; float a = 9.0, b = 9.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 g = vec2(x, y), o = vec2(cell(i + g), cell(i + g + 57.3));
        float d = length(g + o - f);
        if (d < a) { b = a; a = d; } else b = min(b, d);
    }
    return b - a;
}
vec2 flat2(vec3 p, vec3 n) { n = abs(n); return n.z > .6 ? p.xy : n.x > n.y ? p.yz : p.xz; }
void main() {
    int kind = int(look.x + .5);
    float alpha = p3d_ColorScale.a, edge = 1e4;
    if (frame.x > 0.0) { edge = torn(bp); if (edge < 0.0) discard; }
    if (kind == 3) { color = vec4(col.rgb * p3d_ColorScale.rgb, alpha); return; }
    vec3 n = normalize(wn), v = normalize(camPos - wp), m = normalize(ln);
    if (!gl_FrontFacing) n = -n;
    vec3 base = linear(col.rgb * p3d_ColorScale.rgb), glow = vec3(0.0);
    float gloss = .25, metal = 0.0, ao = 1.0, a = col.a * 255.0;
    if (a > 252.0) gloss = kind == 0 || kind == 2 ? .25 : .72;
    else if (a > 225.0) { gloss = 1.0; base *= .35; }
    else if (a > 100.0) { gloss = .62; metal = .75; }
    else gloss = .08;
    if (kind == 4) {
        vec2 uv = (lp.yz - box.xy) / (box.zw - box.xy);
        if (lp.x < 0.0) uv.x = 1.0 - uv.x;
        vec4 t = texture(decalTex, uv);
        alpha *= t.a; base = linear(t.rgb); gloss = .7;
        if (alpha < .02) discard;
    }
    if (kind == 5) { base = linear(texture(decalTex, (lp.yz - box.xy) / (box.zw - box.xy)).rgb); gloss = .72; }
    if (kind == 6 && a > 252.0) {
        float w = fwidth(lp.z);
        base = mix(linear(belly), base, smoothstep(box.x - w, box.x + w, lp.z + max(0.0, lp.y - box.y) * box.z));
    }
    if ((kind == 1 || kind == 5 || kind == 6) && a > 252.0) {
        float s = seam(lp.y, look.y, .008);
        if (abs(m.z) > .75) s = max(s, seam(lp.x, look.y * 1.3, .008));
        else if (abs(m.x) > .5) s = max(s, seam(lp.z + .37, look.y * .9, .008));
        base *= 1.0 - s * .42;
        vec2 sheet = abs(m.z) > .75 ? lp.xy / vec2(look.y * 1.3, look.y) : vec2(lp.z + .37, lp.y) / vec2(look.y * .9, look.y);
        vec2 at = fract(sheet), wide = vec2(look.y); float one = cell(floor(sheet) + 3.0);
        base *= .955 + .09 * one;           // every sheet of metal is a little different
        gloss *= .95 + .08 * one;
        vec2 e = min(at, 1.0 - at) * wide, run = (abs(m.z) > .75 ? lp.xy : lp.zy) / .13;
        float px = max(fwidth(run.x), fwidth(run.y));       // rows of rivets along the seams, seen from close by
        if (px < .7 && min(e.x, e.y) < .12) {
            float row = min(abs(e.x - .06), abs(e.y - .06)) / .13;
            float dot1 = length(vec2(row, abs(fract(e.x < e.y ? run.y : run.x) - .5)));
            base *= 1.0 - .15 * (1.0 - smoothstep(.10, .10 + px, dot1)) * (1.0 - smoothstep(.12, .35, px));
        }
        float streak = texture(noiseTex, vec2(lp.x * .9 + lp.z * .9, lp.y * .035)).g;       // grime pulled back by the wind
        base *= 1.0 - .13 * smoothstep(.52, .80, streak) * smoothstep(.4, -.6, m.z + .1 * one);
        float dirt = texture(noiseTex, lp.yz * .11 + lp.x * .07).r;
        base *= .93 + dirt * .13;
        gloss *= .92 + .1 * dirt;
    }
    if (kind == 2 || kind == 8) {
        vec3 op = kind == 8 ? lp : wp, on = kind == 8 ? (gl_FrontFacing ? m : -m) : n;
        vec4 t = texture(noiseTex, op.xy * .05 + op.z * .03);
        float broke = 0.0, line = 0.0;
        if (kind == 8) {
            for (int i = 0; i < 3; i++) {
                vec4 w = i == 0 ? wound0 : i == 1 ? wound1 : wound2;
                if (w.w > 0.0) broke = max(broke, smoothstep(1.0, .25, length(op - w.xyz) / w.w + (t.g - .5) * .5));
            }
            if (broke > 0.0) {
                vec2 q = flat2(op, on);
                line = max(1.0 - smoothstep(.0, .035 + .09 * broke, cracks(q * .16)), (1.0 - smoothstep(.0, .05 * broke, cracks(q * .5 + 9.0))) * step(.35, broke));
            }
            if (a < 252.0 && abs(on.z) < .5) base *= .45 + .75 * t.b;
        }
        base *= .86 + .28 * t.r;
        if (abs(on.z) < .3 && a > 252.0 && look.w < .5) {      // look.w: a building without windows
            float u = dot(op.xy, vec2(-on.y, on.x)), z = op.z - 14.0;
            float style = a > 254.5 ? 0.0 : floor(cell(floor(col.rg * 255.0 + .5)) * 4.0);     // four kinds of front
            vec2 g = vec2(u / 3.1, z / 3.5), lo = vec2(.16, .22), hi = vec2(.84, .86);
            if (style > .5) { lo = vec2(-1.0, .30); hi = vec2(2.0, .88); }                  // long bands of glass
            if (style > 1.5) { g.x = u / 1.6; lo = vec2(.05, .05); hi = vec2(.95, .97); }     // all glass
            if (style > 2.5) { g.x = u / 2.4; lo = vec2(.27, -1.0); hi = vec2(.73, 2.0); }   // tall stripes
            vec2 f = fract(g), px = fwidth(g);
            vec2 q = smoothstep(lo - px, lo + px, f) * (1.0 - smoothstep(hi - px, hi + px, f));
            if (a < 254.5 && z < 4.6) {             // shops along the street
                g = vec2(u / 6.2, 0.0); f = vec2(fract(g.x), z / 4.6); px = fwidth(vec2(u / 6.2, z / 4.6));
                q = vec2(smoothstep(.06, .08, f.x) * (1.0 - smoothstep(.92, .94, f.x)), smoothstep(.06, .08, f.y) * (1.0 - smoothstep(.66, .68, f.y)));
                float s = cell(vec2(floor(g.x), floor(op.x * .02) + floor(op.y * .02)));
                if (f.y > .70 && f.y < .90) base = linear(mix(vec3(.42, .40, .37), .40 + .35 * cos(6.283 * (s + vec3(0.0, .33, .67))), .13)) * .62;
            } else if (style > 1.5 && a < 254.5) base *= fract(z / 3.5) < .05 ? .5 : 1.0;
            float win = q.x * q.y * step(0.0, z);
            win *= 1.0;
            float near = 1.0 - smoothstep(.25, .7, max(px.x, px.y));
            win = mix(.42, win, near);
            float room = cell(floor(g));
            vec3 glass = vec3(.035, .05, .07) + (room > .86 ? vec3(.16, .13, .08) : vec3(0.0)) + .05 * room;
            if (room < broke * .9) { glass *= .25; }          // broken windows are black holes
            base = mix(base, glass, win);
            glow = vec3(1.0, .70, .36) * night * win * mix(.13, step(.52, room) * (.4 + room), near) * (1.0 - broke);
            gloss = mix(gloss, .95, win);
            ao = .72 + .28 * smoothstep(0.0, 12.0, z);
        } else if (n.z < .92 && n.z > .2) {
            float row = fract(op.z * 3.2);
            base *= .82 + .25 * smoothstep(.0, .5, row);
        }
        base *= (1.0 - .93 * line) * (1.0 - .55 * broke * (.4 + t.r));
        gloss *= 1.0 - broke * .7;
    }
    if (kind == 7) {
        float t = texture(noiseTex, wp.xy * .23 + wp.z * .17).g;
        base *= .55 + .9 * t;
        n = normalize(n + (vec3(t, texture(noiseTex, wp.yz * .31).b, texture(noiseTex, wp.xz * .27).r) - .5) * 1.5);
        ao = .55 + .45 * n.z; gloss = 0.0;
        base += base * vec3(.5, .55, .1) * pow(max(dot(-v, SUN), 0.0), 3.0);
    }
    if (frame.x > 0.0) {
        float far = abs(bp.x) / frame.y - .55;
        float c = max(frame.w, max(harm.x * smoothstep(frame.x * .30, frame.x * .75, bp.y), harm.w * smoothstep(-frame.x * .35, -frame.x * .7, bp.y)));
        c = max(c, (bp.x < 0.0 ? harm.y : harm.z) * exp(-far * far * 22.0));
        float s = .95 / clamp(frame.z, .7, 2.6);
        if (c > .02) {
            vec2 q = flat2(bp, m) * s;
            float grime = texture(noiseTex, bp.yz * .16 + bp.x * .11).r;
            float line = max(1.0 - smoothstep(.0, .015 + .05 * c, cracks(q)), (1.0 - smoothstep(.0, .045 * c, cracks(q * 2.3 + 4.0))) * smoothstep(.5, .9, c) * .8);
            base *= (1.0 - .95 * line * min(1.0, c * 3.0)) * (1.0 - c * .55 * smoothstep(.45, .8, grime));
            gloss *= 1.0 - .6 * c;
            float bare = smoothstep(.50, .66, texture(noiseTex, bp.yz * .47 * s + bp.x * .39 * s).b + (grime - .5) * .5) * smoothstep(.15, .8, c);
            base = mix(base, rusty(bp, s), bare * .9);          // the paint is scraped off
        }
        float burnt = exp(-edge * 2.2);         // torn metal at the broken edge
        base = mix(base, rusty(bp, s * 1.6) * .8, burnt);
        if (!gl_FrontFacing) { base = mix(vec3(.05, .052, .055), rusty(bp, s) * .45, .6); gloss = .2; metal = 0.0; }
        if (burn.w > 0.0) {                     // the fire eats its way along the plane
            float wild = texture(noiseTex, bp.yz * .19 * s + bp.x * .13 * s).g - .5 + (texture(noiseTex, bp.xy * .7 * s + bp.z * .5 * s).r - .5) * .5;
            float b = (burn.w - length(bp - burn.xyz)) / (1.2 + frame.z * .8) + wild * 2.4;
            float gone = smoothstep(.2, 1.3, b), brown = smoothstep(-1.1, .3, b);
            base *= mix(vec3(1.0), vec3(.40, .31, .24), brown);         // the paint turns brown and blisters
            base = mix(base, rusty(bp, s), gone);
            gloss = mix(gloss, .10, brown); metal *= 1.0 - gone;
            float rim = exp(-pow((b - .45) * 2.6, 2.0));
            glow += vec3(1.0, .26, .04) * rim * .55 * step(.0, burn.w - .2) * (.6 + .4 * sin(burn.w * 5.0 + wild * 30.0)) * smoothstep(60.0, 20.0, burn.w);
        }
    }
    if (kind != 7) gloss = mix(gloss, max(gloss, .75), wet * max(n.z, 0.0));
    if (snow > .01 && look.x > 1.5 && look.x < 9.0 && kind != 4 && kind != 5 && kind != 6) base = mix(base, vec3(.80, .84, .90), snow * smoothstep(.35, .7, n.z + (texture(noiseTex, wp.xy * .2).r - .5) * .4) * (kind == 7 ? .8 : .95));
    float sun = shade(wp, normalize(wn));
    if (look.z > .5 && a > 225.0 && a < 252.0) glow += vec3(1.0, .74, .42) * .8 * night;     // cabin lights
    color = vec4(film(haze(lit(base, n, v, gloss, metal, sun, ao) + glow, wp)), alpha);
}"""

LAND_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex; out vec3 wp;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; wp = p3d_Vertex.xyz; }"""

LAND_F = """#version 150
""" + COMMON + HAZE + SHADOW + """
uniform sampler2D groundTex, noiseTex;
in vec3 wp; out vec4 color;
void main() {
    vec2 uv = wp.xy / SIZE + .5;
    vec4 r = texture(reliefTex, uv);
    vec2 s = r.rg * 2.0 - 1.0;
    vec3 n = normalize(vec3(s, sqrt(max(.05, 1.0 - dot(s, s))))), v = camPos - wp;
    float d = length(v); v /= d;
    vec3 base = linear(texture(groundTex, uv).rgb);
    float grey = 1.0 - smoothstep(.0, .09, max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b)));
    float steep = smoothstep(.25, .6, 1.0 - n.z);
    vec4 a = texture(noiseTex, wp.xy * .013), b = texture(noiseTex, wp.xy * .11), c = texture(noiseTex, wp.xy * .9);
    vec4 q = texture(noiseTex, vec2((wp.x + wp.y) * .02, wp.z * .035));
    float nearby = exp(-d / 260.0), middle = exp(-d / 1600.0);
    float k = 1.0 + (a.r - .5) * .55;
    k *= 1.0 + (b.g - .5) * .8 * middle * (1.0 - grey * .7);
    k *= 1.0 + (c.b - .5) * 1.1 * nearby * (1.0 - grey * .6);
    base *= mix(k, .45 + 1.1 * q.a, steep * .8);
    n = normalize(n + vec3((b.rg - .5) * .5 * middle + (c.gb - .5) * .6 * nearby, 0.0) * (1.0 - grey * .8)
              + vec3((q.ra - .5) * 1.3, 0.0) * steep);
    float white = smoothstep(.55, .75, base.b);
    float beach = 1.0 - smoothstep(.2, 2.4, wp.z);
    base *= 1.0 - .45 * beach;
    if (nearby > .02) {         // blades of grass, seen from close by
        vec2 w1 = mat2(.80, .60, -.60, .80) * wp.xy, w2 = mat2(.36, -.93, .93, .36) * wp.xy;
        vec4 e = texture(noiseTex, w1 * .83), h = texture(noiseTex, w2 * .31);
        base *= 1.0 + ((e.r + h.g - 1.0) * .9 + (e.b - .5) * .5) * smoothstep(.02, .6, nearby) * (1.0 - grey);
    }
    base = mix(base, vec3(.78, .83, .90) * (.85 + .3 * a.r), snow * smoothstep(.70, .90, n.z + (b.r - .5) * .3) * smoothstep(1.0, 4.0, wp.z) * (1.0 - .6 * grey));
    base *= 1.0 - .28 * wet;
    float puddle = wet * smoothstep(.56, .70, a.g + (b.b - .5) * .3) * smoothstep(.97, .995, n.z);
    float town = 0.0; @T@
    vec3 c2 = lit(base, n, v, .10 + white * .35 + beach * .4 + wet * .18 + puddle * .5, 0.0, shade(wp, vec3(0, 0, 1)), r.a);
    c2 += vec3(1.0, .58, .24) * night * town * (.05 + .28 * grey) * (.5 + b.r);
    color = vec4(film(haze(c2, wp)), 1.0);
}""".replace("@T@", " ".join("town += exp(-pow(length(wp.xy - vec2(%.1f, %.1f)) / %.1f, 6.0));" % t for t in [CITY] + TOWNS))

# Runways and car parks: flat pieces with a picture (box = the area the picture covers)
PAVE_F = """#version 150
""" + COMMON + HAZE + SHADOW + """
uniform sampler2D decalTex, noiseTex; uniform vec4 box, look;
in vec3 wp; out vec4 color;
void main() {
    vec3 v = normalize(camPos - wp);
    vec3 base;
    vec4 b = texture(noiseTex, wp.xy * .06), c = texture(noiseTex, wp.xy * 1.3);
    if (look.x > .5) base = linear(texture(decalTex, (wp.xy - box.xy) / (box.zw - box.xy)).rgb);
    else {
        vec2 g = abs(fract(wp.xy / 7.5) - .5) * 7.5, px = fwidth(wp.xy);
        float joint = max(1.0 - smoothstep(3.70 - px.x, 3.72, 7.42 - g.x) , 0.0);
        base = vec3(.20, .20, .195) * (.8 + .4 * b.r);
        float l = max(smoothstep(3.69 - px.x, 3.72, g.x), smoothstep(3.69 - px.y, 3.72, g.y));
        base *= 1.0 - .35 * l * (1.0 - smoothstep(.05, .5, max(px.x, px.y)));
    }
    base *= .86 + .28 * c.b;
    float pool = wet * (.45 + .55 * smoothstep(.42, .62, b.g + (c.r - .5) * .1));
    base *= 1.0 - .45 * wet;
    base = mix(base, vec3(.78, .83, .90), snow * (.18 + .55 * smoothstep(.40, .72, texture(noiseTex, wp.xy * vec2(.0071, .0023)).g + (c.b - .5) * .35)));
    vec3 n = normalize(vec3((c.rg - .5) * .12 * (1.0 - pool * .85), 1.0));
    color = vec4(film(haze(lit(base, n, v, .22 + .74 * pool, 0.0, shade(wp, vec3(0, 0, 1)), 1.0), wp)), 1.0);
}"""

SEA_F = """#version 150
""" + COMMON + HAZE + SHADOW + """
uniform sampler2D noiseTex, heightTex; uniform float time;
in vec3 wp; out vec4 color;
void main() {
    vec3 v = camPos - wp; float d = length(v); v /= d;
    float t = time;
    vec2 p = wp.xy;
    float bed = texture(heightTex, (p / SIZE * 384.0 + 192.5) / 385.0).r;
    float deep = max(-bed, 0.0);
    vec2 far = mat2(.80, .60, -.60, .80) * p;       // two turned layers, so that no pattern repeats out at sea
    vec2 w = (texture(noiseTex, p * .0041 + vec2(t * .0021, t * .0013)).rg - .5) * .9 * exp(-d / 3000.0);
    w += (texture(noiseTex, far * .00137 + vec2(-t * .0009, t * .0007)).gr - .5) * .55 * exp(-d / 7000.0);
    w += (texture(noiseTex, p.yx * .00031 + 3.1).rg - .5) * .5;
    w += (texture(noiseTex, p * .017 + vec2(-t * .006, t * .005)).gb - .5) * .8 * exp(-d / 2600.0);
    w += (texture(noiseTex, p * .083 + vec2(t * .021, -t * .016)).rb - .5) * .7 * exp(-d / 520.0);
    vec3 n = normalize(vec3(w * .24, 1.0));
    float nv = max(dot(n, v), .02), f = .02 + .98 * pow(1.0 - nv, 5.0);
    f *= mix(1.0, .72, smoothstep(300.0, 4000.0, d));
    vec3 r = reflect(-v, n); r.z = abs(r.z);
    vec3 body = mix(vec3(.10, .34, .33), vec3(.012, .075, .125), 1.0 - exp(-deep * .13));
    float sun = shade(wp, vec3(0, 0, 1));
    body *= (.45 * ambCol + .65 * sun * sunCol / 3.0);
    vec3 c = mix(body, sky(normalize(r)), f);
    float s = max(dot(normalize(r), SUN), 0.0);
    c += SUNLIGHT * sun * (pow(s, 420.0) * 2.4 + pow(s, 60.0) * .10);
    float swash = texture(noiseTex, p * .03 + vec2(t * .008, 0.0)).r + .35 * sin(deep * 2.2 - t * .9);
    float foam = smoothstep(.55, .95, swash) * (1.0 - smoothstep(.4, 3.2, deep));
    foam += smoothstep(.80, .92, texture(noiseTex, p * .011 + t * .001).g * .6 + texture(noiseTex, p * .07 - t * .004).b * .45) * .25 * exp(-d / 1500.0);
    c = mix(c, (.45 * ambCol + .75 * sun * sunCol / 3.0), clamp(foam, 0.0, 1.0) * .8);
    float a = max(1.0 - exp(-deep * .55), max(foam, f));
    color = vec4(film(haze(c, wp)), clamp(a, 0.0, 1.0));
}"""

SKY_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix; in vec4 p3d_Vertex; out vec3 dir;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; dir = p3d_Vertex.xyz; }"""

SKY_F = """#version 150
""" + COMMON + """
uniform sampler2D noiseTex; uniform float time;
uniform float space;
vec3 stars(vec3 d, float size, float few, float seed) {
    vec3 q = d * size, id = floor(q);
    float r = fract(sin(dot(id, vec3(12.99, 78.23, 37.72)) + seed) * 43758.5), t = fract(r * 7919.0);
    return mix(vec3(1.0, .80, .60), vec3(.70, .82, 1.0), fract(r * 313.0)) * step(few, r) * smoothstep(.42, .05, length(fract(q) - .5)) * (.25 + 2.2 * t * t * t);
}
in vec3 dir; out vec4 color;
void main() {
    vec3 d = normalize(dir), c = sky(d) * (1.0 - space);
    float s = max(dot(d, SUN), 0.0);
    if (d.z > .02) {
        vec2 p = d.xy / (d.z + .12);
        float a = texture(noiseTex, p * .055 + time * .0002).r, b = texture(noiseTex, p * vec2(.19, .10) + a * .08).b;
        float wisp = smoothstep(.52, .95, a * .62 + b * .50) * smoothstep(.02, .25, d.z);
        c = mix(c, (vec3(1.05, 1.05, 1.08) + pow(s, 8.0) * .5) * (sunCol * .22 + ambCol * .32), wisp * .55 * (1.0 - space));
    }
    if (night > .1 && d.z > .01) {      // stars
        vec3 q = d * 260.0, id = floor(q);
        float r = fract(sin(dot(id, vec3(12.99, 78.23, 37.72))) * 43758.5);
        c += vec3(.9, .95, 1.0) * step(.9965, r) * smoothstep(.45, .1, length(fract(q) - .5)) * (.3 + 1.6 * fract(r * 7919.0)) * night * smoothstep(.01, .2, d.z);
    }
    if (space > .02) {                  // no air: every star, and the Milky Way
        vec3 m = normalize(vec3(.35, -.25, .90));
        float b = dot(d, m), w = exp(-b * b * 22.0);
        vec3 a = abs(d); a = a * a; a /= a.x + a.y + a.z;
        float n = 0.0, n2 = 0.0, k = .55, z = .8;
        for (int i = 0; i < 4; i++) {
            n += k * dot(a, vec3(texture(noiseTex, d.yz * z).r, texture(noiseTex, d.xz * z).r, texture(noiseTex, d.xy * z).r));
            n2 += k * dot(a, vec3(texture(noiseTex, d.yz * z + .37).g, texture(noiseTex, d.xz * z + .37).g, texture(noiseTex, d.xy * z + .37).g));
            z *= 2.1; k *= .52;
        }
        c += space * (stars(d, 240.0, .9945, 0.0) + stars(d, 420.0, .9925, 3.7) * .7 + stars(d, 620.0, 1.0 - .045 * w, 8.1) * .8);
        float lane = smoothstep(.44, .66, n2 + .16 * exp(-b * b * 160.0));
        c += space * w * mix(vec3(.05, .065, .12), vec3(.15, .12, .13), w * w) * smoothstep(.30, .75, n) * (1.0 - .8 * lane) * 1.1;
    }
    if (space < .99) c += mix(vec3(1.0, .9, .7), vec3(.75, .8, .9) * .08, night) * (smoothstep(mix(.99955, .9992, night), mix(.9998, .9994, night), s) * 30.0) + skyGlow * pow(s, 900.0) * 2.5;
    color = vec4(film(c), 1.0);
}"""

# Every cloud is a heap of soft puffs that always face the camera. The normal holds (corner x, corner y, size).
CLOUD_V = """#version 150
uniform mat4 p3d_ModelViewMatrix, p3d_ProjectionMatrix, p3d_ModelMatrix, p3d_ViewMatrixInverse;
in vec4 p3d_Vertex; in vec3 p3d_Normal; in vec4 p3d_Color;
out vec2 uv; out vec4 col; out vec3 wp, right, up;
void main() {
    vec4 e = p3d_ModelViewMatrix * p3d_Vertex;
    e.xy += p3d_Normal.xy * p3d_Normal.z;
    gl_Position = p3d_ProjectionMatrix * e;
    uv = p3d_Normal.xy; col = p3d_Color;
    right = mat3(p3d_ViewMatrixInverse) * vec3(1, 0, 0); up = mat3(p3d_ViewMatrixInverse) * vec3(0, 1, 0);
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz + (right * uv.x + up * uv.y) * p3d_Normal.z;
}"""

CLOUD_F = """#version 150
""" + COMMON + HAZE + """
uniform sampler2D puffTex;
in vec2 uv; in vec4 col; in vec3 wp, right, up; out vec4 color;
void main() {
    if (dot(uv, uv) > 1.0) discard;
    float turn = col.a * 6.283, c = cos(turn), s = sin(turn);
    vec2 q = mat2(c, s, -s, c) * uv * .5 + .5;
    vec4 t = texture(puffTex, vec2((floor(col.b * 3.99) + clamp(q.x, .01, .99)) * .25, q.y));
    float d = length(wp - camPos);
    float a = t.a * smoothstep(8.0, 90.0, d);
    if (a < .004) discard;
    float r2 = min(dot(uv, uv), 1.0);
    vec3 n = normalize(right * uv.x + up * uv.y + cross(right, up) * sqrt(1.0 - r2 * .9));
    float light = clamp(.42 + .45 * dot(n, SUN) + .38 * (col.r - .4) + .22 * (t.r - .5), 0.0, 1.0);
    vec3 body = mix(vec3(.40, .47, .60) * ambCol, vec3(1.75, 1.68, 1.58) * sunCol / vec3(3.3, 2.95, 2.45), light);
    vec3 v = normalize(wp - camPos);
    body += skyGlow * pow(max(dot(v, SUN), 0.0), 10.0) * (1.0 - t.a) * 1.2;
    color = vec4(film(haze(body, wp)), a * .85);
}"""

# Fire. look.x: 0 flame that stands up, 1 ball of fire; look.y = how old (0 to 1); look.z = a number to make each one different
FIRE_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix; in vec4 p3d_Vertex; out vec2 q;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; q = p3d_Vertex.xz; }"""

FIRE_F = """#version 150
uniform sampler2D noiseTex; uniform vec4 look; uniform float time; in vec2 q; out vec4 color;
void main() {
    float heat, a;
    if (look.x < .5) {
        float y = clamp(q.y / 2.1, 0.0, 1.0);
        vec2 u = vec2(q.x * .16 + look.z * .37, q.y * .13 - time * .42 + look.z);
        float n = texture(noiseTex, u).r * .6 + texture(noiseTex, u * 2.3 + vec2(.3, -time * .35)).b * .5;
        float x = q.x + (texture(noiseTex, vec2(look.z, q.y * .10 - time * .30)).g - .5) * 1.5 * y;
        float body = 1.0 - abs(x) / mix(.80, .16, pow(y, .8));
        heat = body * 1.25 + (n - .55) * 2.1 - y * .55;
        heat *= smoothstep(-.12, .12, q.y) * smoothstep(1.0, .75, y);
        a = clamp(heat * 1.6, 0.0, 1.0) * .55;
    } else {
        float r = length(q), k = look.y;
        vec2 u = q * .19 * (1.0 - .35 * k) + look.z;
        float n = texture(noiseTex, u + time * .02).r * .65 + texture(noiseTex, u * 2.7 - time * .03).b * .45;
        float edge = 1.0 - r + (n - .55) * 1.5 - k * k * .75;
        a = smoothstep(.02, .40, edge) * smoothstep(1.0, .8, r);
        heat = a * (1.35 - k * 1.9 + (n - .5) * 1.7);
    }
    heat = clamp(heat, 0.0, 1.3);
    vec3 c = vec3(1.0, .30, .045) * smoothstep(.02, .45, heat) + vec3(.35, .52, .10) * smoothstep(.35, .85, heat) + vec3(.1, .28, .55) * smoothstep(.85, 1.3, heat);
    if (look.x > .5) c = mix(vec3(.035, .030, .028), c, smoothstep(.0, .30, heat));
    color = vec4(c * a * (look.x < .5 ? 1.5 : 1.0), a);
}"""

# ---- inside the cockpit. The pilot's eye is at 0,0,0 and nothing here moves with the plane, only the light does.
ROOM_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix, p3d_ModelMatrix;
in vec4 p3d_Vertex; in vec3 p3d_Normal; in vec4 p3d_Color;
out vec3 wp, lp, wn; out vec4 col;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = p3d_Vertex.xyz; col = p3d_Color;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz; wn = mat3(p3d_ModelMatrix) * p3d_Normal;
}"""

# look.x: 0 solid, 1 dial picture, 2 horizon, 3 moving map, 4 glowing, 5 engine screen
ROOM_F = """#version 150
""" + COMMON + """
uniform vec4 look, box, p3d_ColorScale, roof; uniform vec3 sunL, upL, att, mapAt;
uniform sampler2D decalTex, groundTex, noiseTex, shoreTex;
in vec3 wp, lp, wn; in vec4 col; out vec4 color;
void main() {
    int kind = int(look.x + .5);
    vec3 tint = col.rgb * p3d_ColorScale.rgb;
    if (kind == 4) { color = vec4(tint, p3d_ColorScale.a); return; }
    vec2 uv = (lp.xz - box.xy) / (box.zw - box.xy), q = uv * 2.0 - 1.0;
    vec3 glow = vec3(0.0), base = linear(tint);
    float gloss = .18;
    if (kind == 1) { base = linear(texture(decalTex, uv).rgb); glow = base * .35; }
    if (kind == 2) {
        q.x *= look.y;
        float c = cos(att.y), s = sin(att.y);
        vec2 p = mat2(c, -s, s, c) * q;
        float y = p.y + att.x * 1.9, w = fwidth(y);
        vec3 g = mix(vec3(.28, .17, .08), vec3(.07, .30, .68), smoothstep(-w, w, y));
        g = mix(g, vec3(1.0), (1.0 - smoothstep(.012, .012 + w, abs(y))));
        float step5 = 1.9 * .0873, k = floor(y / step5 + .5), l = abs(y - k * step5);
        float wide = mod(abs(k), 2.0) < .5 ? .26 : .12;
        if (abs(k) > .5 && abs(k) < 7.0) g = mix(g, vec3(.95), (1.0 - smoothstep(.006, .006 + w, l)) * step(abs(p.x), wide));
        vec2 m = abs(q);
        if (m.y < .022 && m.x > .28 && m.x < .55) g = vec3(1.0, .8, .1);
        if (max(m.x, m.y) < .03) g = vec3(1.0, .8, .1);
        if (look.y > 1.0 && m.x > look.y - .42) g = mix(g, vec3(.03, .035, .05), .85);
        glow = linear(g) * .85; base = g * .1;
    }
    if (kind == 3) {
        float c = cos(att.z), s = sin(att.z);
        vec2 p = mapAt.xy + mat2(c, s, -s, c) * vec2(q.x * look.y, q.y) * mapAt.z;
        vec3 g = texture(groundTex, p / SIZE + .5).rgb;
        if (max(abs(p.x), abs(p.y)) > SIZE * .5) g = vec3(.35, .37, .28);
        g = mix(vec3(.10, .28, .45), g, smoothstep(.46, .54, texture(shoreTex, p / SIZE + .5).r));
        float ring = abs(length(vec2(q.x * look.y, q.y)) - .66);
        g = mix(g, vec3(1.0), (1.0 - smoothstep(.006, .016, ring)) * .8);
        vec2 a = vec2(abs(q.x * look.y), q.y);
        if (a.y < .13 - a.x * 1.9 && a.y > -.10 + a.x * .5) g = vec3(1.0, .85, .1);
        glow = linear(g) * .9; base = g * .1;
    }
    if (kind == 5) {
        vec3 g = vec3(.025, .03, .04);
        vec2 p = fract(vec2(uv.x * look.y, uv.y)) - vec2(.5, .62);
        float r = length(p * vec2(1.0, .9)), an = atan(p.x, p.y);
        float at = (an + 2.3) / 4.6;
        if (r > .30 && r < .36 && at > 0.0 && at < 1.0) g = at < att.x ? (at > .92 ? vec3(1.0, .5, .1) : vec3(.2, .9, .45)) : vec3(.16, .18, .2);
        if (uv.y < .2 && uv.y > .12 && fract(uv.x * look.y) > .2 && fract(uv.x * look.y) < .2 + .6 * att.y) g = vec3(.2, .7, 1.0);
        glow = linear(g) * .9; base = g * .1;
    }
    vec3 n = normalize(wn); if (!gl_FrontFacing) n = -n;
    vec3 v = normalize(-wp);
    float open = 1.0;
    if (sunL.z > .02) {     // does the roof stop the sun from reaching this spot?
        vec3 p = wp + sunL * ((roof.z - wp.z) / sunL.z);
        float e = .015;
        open = 1.0 - roof.w * smoothstep(roof.x + e, roof.x - e, abs(p.x)) * smoothstep(roof.y + e, roof.y - e, p.y) * step(wp.z, roof.z);
    } else open = .3;
    float a = col.a * 255.0;
    if (kind == 0) gloss = a > 252.0 ? .3 : a > 225.0 ? .9 : a > 100.0 ? .6 : .1;
    float grain = texture(noiseTex, (lp.xz + lp.yy) * 2.7).g;
    if (kind == 0) base *= mix(.85 + .3 * grain, 1.0, look.w);
    float amb = .62 + .40 * max(dot(n, normalize(upL + vec3(0.0, .9, 0.0))), 0.0);
    vec3 c = base * (SUNLIGHT * max(dot(n, sunL), 0.0) * open + vec3(.62, .76, 1.0) * amb * ambCol + vec3(.20, .16, .12) * night);
    vec3 h = normalize(v + sunL);
    c += SUNLIGHT * open * pow(max(dot(n, h), 0.0), 8.0 + gloss * 120.0) * gloss * .18;
    c += vec3(.5, .65, .9) * ambCol * pow(1.0 - max(dot(n, v), 0.0), 4.0) * gloss * .25;
    color = vec4(film(c + glow * 1.3), p3d_ColorScale.a);
}"""


# Planets. look.x: 0 ground, 1 the Earth, 2 clouds, 3 the Sun; look.y how rough; look.z the size
PLANET_V = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix, p3d_ModelMatrix; in vec4 p3d_Vertex; in vec3 p3d_Normal;
out vec3 wp, lp, wn;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; lp = p3d_Vertex.xyz;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz; wn = mat3(p3d_ModelMatrix) * p3d_Normal;
}"""

PLANET_F = """#version 150
""" + COMMON + "uniform vec3 camPos;\n" + SHADOW + """
uniform sampler2D mapTex, highTex, noiseTex; uniform vec4 look, air, ring; uniform float time; uniform mat4 p3d_ModelMatrix;
in vec3 wp, lp, wn; out vec4 color;
vec4 fine(vec3 p, vec3 n) { n = abs(n); n /= n.x + n.y + n.z; return texture(noiseTex, p.yz) * n.x + texture(noiseTex, p.xz) * n.y + texture(noiseTex, p.xy) * n.z; }
void main() {
    vec3 d = normalize(lp), v = normalize(camPos - wp), n = normalize(wn);
    float u = atan(d.y, d.x) / 6.28318 + .5, u2 = fract(u + .5) - .5;
    vec2 uv = vec2(u, asin(clamp(d.z, -1.0, 1.0)) / 3.14159 + .5);
    vec2 gx = vec2(abs(dFdx(u)) < abs(dFdx(u2)) ? dFdx(u) : dFdx(u2), dFdx(uv.y)), gy = vec2(abs(dFdy(u)) < abs(dFdy(u2)) ? dFdy(u) : dFdy(u2), dFdy(uv.y));
    float far = length(camPos - wp), nv = max(dot(n, v), 0.0);
    if (look.x > 2.5) {                 // the Sun boils
        float a = fine(d * 1.3 + time * .004, d).r, b = fine(d * 3.1 - time * .006, d).b, c = fine(d * 7.0 + a * .3 + time * .01, d).g;
        float h = a * .45 + b * .35 + c * .35;
        vec3 q = mix(vec3(1.0, .30, .04), vec3(1.0, .72, .22), smoothstep(.38, .62, h));
        q = mix(q, vec3(1.0, .96, .72), smoothstep(.60, .74, h));
        color = vec4(q * (.72 + .45 * nv), 1.0); return;
    }
    vec3 base = linear(textureGrad(mapTex, uv, gx, gy).rgb), c;
    vec3 east = normalize(vec3(-d.y, d.x, .0001)), north = cross(d, east);
    mat3 turn = mat3(p3d_ModelMatrix);
    float sun = 1.0;
    if (look.x < .5) {
        vec2 px = vec2(1.0 / 2048.0, 1.0 / 1024.0);
        float hx = textureGrad(highTex, uv + vec2(px.x, 0), gx, gy).r - textureGrad(highTex, uv - vec2(px.x, 0), gx, gy).r;
        float hy = textureGrad(highTex, uv + vec2(0, px.y), gx, gy).r - textureGrad(highTex, uv - vec2(0, px.y), gx, gy).r;
        n = normalize(n - turn * (east * hx + north * hy) * look.y * 3.4);
        float close = smoothstep(900.0, 60.0, far);
        if (close > 0.0) {              // sand and pebbles, for people who walk here
            vec4 a = fine(lp * .012, d), b = fine(lp * .11, d), e = fine(lp * .75, d);
            vec3 t = (a.rgb - .5) * .5 + (b.rgb - .5) * .55 + (e.rgb - .5) * .45;
            n = normalize(n + turn * (t - d * dot(t, d)) * close * .75);
            base *= 1.0 + close * ((a.r - .5) * .7 + (b.g - .5) * .6 + (e.b - .5) * .45);
        }
        sun = far < 400.0 ? shade(wp, normalize(wn)) : 1.0;
    }
    float nl = dot(n, SUN), day = max(nl, 0.0), round_ = dot(normalize(wn), SUN);
    if (look.x < .5) c = base * (vec3(2.6, 2.52, 2.4) * day * sun * smoothstep(-.02, .10, round_) + vec3(.030, .036, .05));
    else if (look.x < 1.5) {
        vec3 x = textureGrad(highTex, uv, gx, gy).rgb;
        float cloud = textureGrad(highTex, uv + vec2(time * .00035, 0.0), gx, gy).g, shadow = textureGrad(highTex, uv + vec2(time * .00035 + .0025, .002), gx, gy).g;
        c = base * (vec3(2.9, 2.8, 2.65) * day * (1.0 - .45 * shadow) + .02);
        c += vec3(3.2, 2.7, 2.0) * pow(max(dot(reflect(-v, n), SUN), 0.0), 60.0) * (1.0 - x.r) * (1.0 - cloud) * .55 * step(0.0, nl);
        c = mix(c, vec3(2.0, 2.05, 2.12) * (day + .008), cloud * .92);
        c += vec3(1.0, .62, .25) * x.b * smoothstep(.06, -.12, round_) * (1.0 - cloud * .8) * 1.5;
    } else {
        c = base * (vec3(1.95, 1.9, 1.8) * pow(day, .85) + .014);
        if (ring.w > .5) {              // the shadow of the rings
            float k = -dot(normalize(wn) * look.z, ring.xyz) / (dot(SUN, ring.xyz) + 1e-5);
            float r = length(normalize(wn) * look.z + SUN * k) / look.z;
            if (k > 0.0) c *= 1.0 - .62 * smoothstep(1.24, 1.34, r) * smoothstep(2.3, 2.2, r) * (1.0 - .7 * smoothstep(.03, .01, abs(r - 1.97)));
        }
    }
    float edge = pow(1.0 - nv, 3.2);
    c = mix(c, linear(air.rgb) * 2.9 * smoothstep(-.18, .5, round_), edge * .75 * air.w);
    color = vec4(film(c), 1.0);
}"""

HALO_F = """#version 150
""" + COMMON + """
uniform vec3 camPos; uniform vec4 air; in vec3 wp, lp, wn; out vec4 color;
void main() {
    vec3 n = normalize(wn), v = normalize(wp - camPos);
    float k = smoothstep(0.0, .29, dot(n, v));
    color = vec4(air.rgb * k * k * .62 * air.a * smoothstep(-.28, .45, dot(n, SUN)), 1.0);
}"""

RING_F = """#version 150
""" + COMMON + """
uniform sampler2D noiseTex; uniform vec4 look, ring; in vec3 wp, lp, wn; out vec4 color;
void main() {
    float r = length(lp.xy) / ring.w, a;
    float s = texture(noiseTex, vec2(r * 1.9, .31)).r * .5 + texture(noiseTex, vec2(r * 7.3, .73)).g * .3 + texture(noiseTex, vec2(r * 23.0, .17)).b * .2;
    vec3 c = mix(vec3(.50, .42, .31), vec3(.95, .87, .72), smoothstep(.32, .66, s));
    if (look.x < .5) {
        a = smoothstep(1.22, 1.30, r) * smoothstep(2.32, 2.28, r) * (.30 + .85 * smoothstep(.30, .55, s));
        a *= mix(.35, 1.0, smoothstep(1.46, 1.54, r));                          // thin inside
        a *= 1.0 - .95 * smoothstep(.055, .035, abs(r - 2.0));                  // the dark gap
        a *= 1.0 - .8 * smoothstep(.012, .006, abs(r - 2.21));
    } else { c = vec3(.35, .42, .46); a = .5 * smoothstep(.02, .008, abs(r - 1.95)) + .25 * smoothstep(.012, .004, abs(r - 1.8)) + .2 * smoothstep(.012, .004, abs(r - 1.68)); }
    vec3 q = wp - ring.xyz; float k = dot(q, SUN);
    if (k < 0.0) c *= mix(.05, 1.0, smoothstep(.97, 1.03, length(q - SUN * k) / ring.w));       // the shadow of the planet
    color = vec4(film(linear(c) * 2.5), clamp(a, 0.0, 1.0));
}"""

GLOW_F = """#version 150
in vec2 q; out vec4 color;
void main() {
    float r = length(q), a = max(0.0, 1.0 - r);
    vec3 c = vec3(1.0, .70, .34) * (a * a * a * .55 + .055 / (r + .05) * a);
    color = vec4(c * smoothstep(.19, .21, r) + vec3(1.0, .75, .4) * .10 * step(r, .2), 1.0);
}"""


def make(v, f):
    return Shader.make(Shader.SL_GLSL, vertex=v, fragment=f)
