#version 440
// Фон вікна для стилів: 1 — сяйво, 2 — зорі, 3 — голограма, 4 — переливи, 5 — кольорові кулі. Малюється раз, далі лежить готовою картинкою.
// Після змін: pyside6-qsb --glsl "300 es,330,150" --hlsl 50 --msl 12 -o back.frag.qsb back.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 O;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix; float qt_Opacity;
  float uMode, uDark; vec2 uRes; vec4 uBg, uA, uB;
};
float h2(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 x) { vec2 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { return vn(p) * .5 + vn(p * 2.1 + 3.7) * .27 + vn(p * 4.3 + 9.1) * .15 + vn(p * 8.7 + 1.3) * .08; }
float stars(vec2 fc, float cell, float rate, float size) { vec2 c = floor(fc / cell), o = vec2(h2(c + 1.7), h2(c + 8.3)) * (cell - 4.) + 2.; float d = length(fc - c * cell - o); return step(rate, h2(c + 4.4)) * smoothstep(size, size * .2, d) * (.25 + .75 * h2(c + 6.6)); }
// куля: чітка чи розмита, з переливом по краю
vec4 orb(vec2 p, vec2 c, float r, float soft, vec3 a, vec3 b, vec3 rim) {
  vec2 d = (p - c) / r; float l = length(d), m = smoothstep(1. + soft, 1. - soft, l); float z = sqrt(max(0., 1. - min(l * l, 1.)));
  float lit = clamp(dot(vec3(d, z), normalize(vec3(-.45, -.6, .66))), 0., 1.);
  vec3 col = mix(b, a, smoothstep(.1, .95, lit)); float f = pow(1. - z, 2.2);
  col = mix(col, rim, f * .75 * smoothstep(-.4, .8, d.x + d.y * .4)); col = mix(col, vec3(1.), pow(lit, 26.) * .8 * (1. - soft)); return vec4(col, m); }
void main() {
  vec2 uv = qt_TexCoord0, fc = uv * uRes; float asp = uRes.x / uRes.y; vec2 p = vec2(uv.x * asp, uv.y); vec3 col = uBg.rgb;
  if (uMode < 1.5) {
    col = mix(col, uDark > .5 ? vec3(.118, .345, .667) : vec3(.24, .47, .96), (uDark > .5 ? .24 : .14) * smoothstep(1., 0., length((uv - vec2(.54, .46)) * vec2(1., uRes.y / uRes.x)) / .55));
  } else if (uMode < 2.5) {
    float band = exp(-pow((uv.x * .55 + uv.y * .85 - .78 + (fbm(p * 2.) - .5) * .5) / .26, 2.)); float n = fbm(p * 3.1 + 2.);
    if (uDark > .5) { col += vec3(.040, .062, .105) * band * n * 2.1 + vec3(.05, .032, .02) * band * pow(n, 3.) * 3.;
      float s = stars(fc, 23., .80, .95) * .55 + stars(fc + 7., 61., .62, 1.35) * .9 + stars(fc + 31., 9., .90, .7) * .30 * band; col += vec3(.80, .90, 1.) * s * .62; }
    else { col += (vec3(.03, .05, .09) * band * n - .015) * 1.6; col = mix(col, uA.rgb, (stars(fc, 23., .84, .9) * .5 + stars(fc + 7., 61., .66, 1.3)) * .34); }
  } else if (uMode < 3.5) {
    float k = uDark > .5 ? 1. : .55; vec3 c = uA.rgb;
    float floorG = exp(-pow(length((uv - vec2(.5, 1.10)) * vec2(1.05, 2.3)), 2.) * 3.2), top = exp(-pow(length((uv - vec2(.62, -.12)) * vec2(1., 2.8)), 2.) * 4.);
    col = mix(col, c, (floorG * .26 + top * .15) * k);
    vec2 g = abs(fract(fc / 44.) - .5) * 44.; float dotg = smoothstep(1.5, .4, length(22. - g)); float ln = smoothstep(.8, .0, abs(22. - max(g.x, g.y)));
    col = mix(col, c, (dotg * .16 + ln * .030) * k * (.35 + .65 * smoothstep(.2, 1., uv.y)));
    float r = length((p - vec2(asp * .5, 1.16)) * vec2(1., 2.4)); for (int i = 0; i < 4; i++) { float q = .42 + float(i) * .17, w = abs(r - q); float a = atan(p.y - 1.16, p.x - asp * .5); col = mix(col, c, smoothstep(.0045, .0, w) * .22 * k * step(.3, fract(a * (3. + float(i)) + float(i) * .37))); }
  } else if (uMode < 4.5) {
    if (uDark > .5) { float a = exp(-pow(length((uv - vec2(-.05, .30)) * vec2(1.4, 1.05)), 2.) * 2.6), b = exp(-pow(length((uv - vec2(1.05, 1.05)) * vec2(1.3, 1.2)), 2.) * 3.2);
      col = mix(col, vec3(.030, .265, .470), a * .62); col = mix(col, uA.rgb, b * .13); }
    else { col = mix(col, vec3(.905, .885, .965), smoothstep(.55, 1.45, length(uv - vec2(.35, .55)) * 1.5) * .42); col = mix(col, uA.rgb, exp(-pow(length(uv - vec2(.0, .1)) * 1.5, 2.) * 3.) * .10); }
  } else {
    vec3 hi = uDark > .5 ? vec3(.36, .40, .62) : vec3(.74, .78, .92), lo = uDark > .5 ? vec3(.13, .145, .27) : vec3(.60, .655, .84); col = mix(hi, lo, smoothstep(0., 1.05, uv.y * .75 + (1. - uv.x) * .25));
    col = mix(col, vec3(.98, .86, .84), exp(-pow(length((uv - vec2(1.04, 1.02)) * vec2(1.1, 1.5)), 2.) * 5.) * (uDark > .5 ? .38 : .75)); col = mix(col, vec3(.55, .93, .92), exp(-pow(length((uv - vec2(.60, .98)) * vec2(1.4, 2.)), 2.) * 9.) * (uDark > .5 ? .30 : .5));
    float d = uDark > .5 ? .74 : 1.; vec4 q;
    q = orb(p, vec2(.17, .10), .33, .30, vec3(.90, .93, 1.), vec3(.40, .40, .93), vec3(1., .80, .76)); col = mix(col, q.rgb * d, q.a * .92);
    q = orb(p, vec2(asp - .06, .24), .25, .16, vec3(.84, .90, 1.), vec3(.30, .38, .86), vec3(.80, .95, 1.)); col = mix(col, q.rgb * d, q.a * .95);
    q = orb(p, vec2(asp * .46, .055), .10, .16, vec3(.93, .96, 1.), vec3(.50, .58, .95), vec3(1., .86, .95)); col = mix(col, q.rgb * d, q.a * .9);
    q = orb(p, vec2(asp * .60, .60), .24, .55, vec3(.55, .95, .88), vec3(.30, .33, .92), vec3(.35, .40, .95)); col = mix(col, q.rgb * d, q.a * .60);
    q = orb(p, vec2(asp * .83, .80), .13, .24, vec3(.96, .95, 1.), vec3(.46, .44, .93), vec3(1., .82, .74)); col = mix(col, q.rgb * d, q.a * .92);
    q = orb(p, vec2(.10, .93), .20, .42, vec3(.72, .80, 1.), vec3(.32, .30, .82), vec3(.7, .9, 1.)); col = mix(col, q.rgb * d, q.a * .7);
  }
  O = vec4(col + (h2(fc) - .5) / 255. * 1.6, 1.) * qt_Opacity;   // ледь помітний шум: без нього на переходах видно смуги
}
