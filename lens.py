"""The last step of every picture: soft shadows in corners, light rays, glow, rain and drops on the glass."""
import math

from direct.filter.FilterManager import FilterManager
from panda3d.core import FrameBufferProperties, Point2, Point3, SamplerState, Shader, Texture, Vec4

QUAD = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix; in vec4 p3d_Vertex; in vec2 p3d_MultiTexCoord0; out vec2 uv;
void main() { gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; uv = p3d_MultiTexCoord0; }"""

# small picture with only the bright things: the sun and the sky close to it, lamps and fire
BRIGHT = """#version 150
uniform sampler2D sceneTex, depthTex; uniform vec4 sunAt; uniform vec2 dot; in vec2 uv; out vec4 color;
void main() {
    vec3 c = vec3(0.0); float far = 0.0;
    for (int x = 0; x < 2; x++) for (int y = 0; y < 2; y++) {
        vec2 p = uv + (vec2(x, y) - .5) * dot * 2.0;
        vec3 s = texture(sceneTex, p).rgb;
        c += s * smoothstep(.93, 1.0, max(s.r, max(s.g, s.b)) * .75 + min(s.r, min(s.g, s.b)) * .25) * .25;
        far += step(.99999, texture(depthTex, p).r) * .25;
    }
    vec2 d = (uv - sunAt.xy) * vec2(sunAt.w, 1.0);
    color = vec4(c, far * exp(-dot2(d)));
}""".replace("exp(-dot2(d))", "exp(-(d.x * d.x + d.y * d.y) * 9.0)").replace("uniform vec2 dot;", "uniform vec2 dots;").replace("* dot * 2.0", "* dots * 2.0")

FINAL = """#version 150
uniform sampler2D sceneTex, depthTex, brightTex, noiseTex;
uniform vec4 sunAt, sunTint, view, rain, blast; uniform float time, best;
in vec2 uv; out vec4 color;
float far(vec2 p) { float z = texture(depthTex, p).r * 2.0 - 1.0; return 2.0 * view.x * view.y / (view.y + view.x - z * (view.y - view.x)); }
float rnd(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 43758.5); }
float streaks(vec2 p, float size, float speed) {        // one curtain of rain, or snowflakes
    p.x += p.y * rain.z;
    p *= size;
    p.y += time * speed;
    vec2 g = rain.y > .5 ? p * vec2(1.0, 1.0) : p * vec2(1.0, .055), i = floor(g), f = fract(g) - .5;
    float r = rnd(i);
    if (r > .55 * rain.x) return 0.0;
    f.x += (r * 7.0 - floor(r * 7.0) - .5) * .7 + (rain.y > .5 ? sin(time * 1.5 + r * 60.0) * .15 : 0.0);
    if (rain.y > .5) return smoothstep(.13, .05, length(f + vec2(0.0, r - .3)));
    return smoothstep(.05, .0, abs(f.x)) * smoothstep(.5, .1, abs(f.y)) * .6;
}
void main() {
    vec2 p = uv;
    if (rain.w > .5 && rain.x > 0.0 && rain.y < .5) {       // drops that run over the glass
        for (int k = 0; k < 2; k++) {
            float s = k == 0 ? 16.0 : 30.0;
            vec2 g = vec2(uv.x * view.z, uv.y) * s; g.y += time * (.25 + .4 * rnd(vec2(floor(g.x), 3.0))) * (k == 0 ? 1.0 : .1);
            vec2 i = floor(g), f = fract(g) - .5 + (vec2(rnd(i), rnd(i + 9.0)) - .5) * .5;
            float r = .08 + .17 * rnd(i + 5.0), l = length(f * vec2(1.0, .8));
            if (rnd(i + 2.0) < .4 && l < r) p += f / s * (l / r) * 2.2 * vec2(1.0 / view.z, 1.0);
        }
    }
    vec3 c = texture(sceneTex, p).rgb;
    if (best > .5) {
        float z = far(p), shade = 0.0;
        if (z < 900.0) {                    // corners and creases get less light from the sky
            float wide = clamp(z * .02, .30, 2.6), reach = min(wide / z * view.w, .10);
            float turn = fract(52.98 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711, .00584)))) * 6.283;
            for (int k = 0; k < 20; k++) {
                float a = turn + float(k) * 2.4, r = reach * sqrt((float(k) + .5) / 20.0);
                vec2 o = vec2(cos(a) / view.z, sin(a)) * r;
                float h = z - far(p + o), q = z - far(p - o);       // both sides, so that slanted flat ground stays clean
                float d = (h + q) * .5;
                shade += smoothstep(.02, .30, d / wide) * smoothstep(3.0, 1.0, max(abs(h), abs(q)) / wide);
            }
            c *= 1.0 - min(.42, shade / 20.0 * 1.15) * smoothstep(600.0, 120.0, z);
        }
    }
    vec3 glow = vec3(0.0);
    for (int k = 0; k < 16; k++) {
        float a = float(k) * 2.4, r = .045 * sqrt((float(k) + .5) / 16.0);
        glow += texture(brightTex, p + vec2(cos(a) / view.z, sin(a)) * r).rgb;
    }
    c += glow / 16.0 * .55;
    if (sunAt.z > .01) {                    // rays of light past clouds, hills and wings
        vec2 step1 = (sunAt.xy - p) / 26.0, q = p + step1 * rnd(gl_FragCoord.xy);
        float ray = 0.0, k = 1.0;
        for (int i = 0; i < 26; i++) { ray += texture(brightTex, q).a * k; k *= .955; q += step1; }
        c += sunTint.rgb * ray / 26.0 * sunAt.z * .34;
    }
    if (rain.x > 0.0) {
        vec2 q = vec2((uv.x - .5) * view.z, uv.y - .5);
        float w = rain.y > .5 ? streaks(q, 14.0, 3.2) + streaks(q + 3.0, 26.0, 4.2) * .8 + streaks(q + 7.0, 46.0, 5.0) * .5
                              : streaks(q, 26.0, 62.0) + streaks(q + 3.0, 48.0, 95.0) * .7 + streaks(q + 7.0, 80.0, 130.0) * .5;
        c = mix(c, vec3(.80, .85, .90) * sunTint.a, min(1.0, w) * (rain.y > .5 ? .85 : .30));
    }
    c += vec3(.75, .82, 1.0) * blast.x * .12;
    vec2 e = uv - .5;
    c *= 1.0 - dot(e, e) * .28;
    float grey = dot(c, vec3(.30, .59, .11));
    c = mix(vec3(grey), c, .84 + .16 * smoothstep(.10, .45, c.r - c.g));         // real grass and sky are softer in colour; fire stays bright
    c = mix(c, c * c * (3.0 - 2.0 * c), .22);          // a little more contrast, like a camera
    color = vec4(c + (rnd(gl_FragCoord.xy + fract(time) * 91.0) - .5) * .008, 1.0);
}"""


class Lens:
    def __init__(self, game):
        self.g = game
        self.manager = FilterManager(game.win, game.cam)
        self.color, self.depth, self.bright = Texture("scene"), Texture("depth"), Texture("bright")
        for t in (self.color, self.depth, self.bright):
            t.setWrapU(SamplerState.WMClamp)
            t.setWrapV(SamplerState.WMClamp)
        fb = FrameBufferProperties()
        fb.setRgbaBits(8, 8, 8, 8)
        fb.setDepthBits(24)
        fb.setMultisamples(4)
        self.quad = self.manager.renderSceneInto(colortex=self.color, depthtex=self.depth, fbprops=fb)
        self.on = self.quad is not None
        if not self.on:
            return
        self.small = self.manager.renderQuadInto(colortex=self.bright, div=4)
        self.small.setShader(Shader.make(Shader.SL_GLSL, QUAD, BRIGHT))
        self.quad.setShader(Shader.make(Shader.SL_GLSL, QUAD, FINAL))
        for q in (self.small, self.quad):
            q.setShaderInput("sceneTex", self.color)
            q.setShaderInput("depthTex", self.depth)
            q.setShaderInput("sunAt", Vec4(0))
        self.quad.setShaderInput("brightTex", self.bright)
        self.quad.setShaderInput("noiseTex", game.tex("noise.png"))
        self.update(False)

    def update(self, inside):
        if not self.on:
            return
        g, q, lens = self.g, self.quad, self.g.camLens
        near, end, wide = lens.getNear(), lens.getFar(), lens.getAspectRatio()
        spot, seen = Point2(), 0.0
        d = g.cam.getRelativeVector(g.render, g.sun)
        if d.y > .05 and lens.project(Point3(d * 100), spot):
            seen = 1.0
        at = Vec4(spot.x * .5 + .5, spot.y * .5 + .5, seen * (1 - .85 * float(g.now["night"])) * (1 - g.wet), wide)
        for n in (self.small, q):
            n.setShaderInput("sunAt", at)
        self.small.setShaderInput("dots", (1 / max(1, g.win.getXSize()), 1 / max(1, g.win.getYSize())))
        c = g.now["sunCol"]
        bright = min(1.0, float(g.now["ambCol"].mean()) * .9 + .12)
        q.setShaderInput("sunTint", Vec4(*(c / max(1e-3, c.max())), bright))
        # near, far, picture shape, how big one metre is one metre away
        q.setShaderInput("view", Vec4(near, end, wide, .5 / math.tan(math.radians(lens.getVfov() / 2))))
        fall = g.rain
        q.setShaderInput("rain", Vec4(fall, float(g.snowing), -.12 if inside else max(-.5, min(.5, getattr(g, "r", 0) * -.012)) + .08, float(inside)))
        q.setShaderInput("blast", Vec4(g.flash, 0, 0, 0))
        q.setShaderInput("time", g.t % 1000)
        q.setShaderInput("best", 1.0 if g.high else 0.0)
