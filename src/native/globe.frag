#version 440
// Глобус екрана очікування: куля, рельєф, вогні, лінії й сяйво рахуються тут, у відеокарті.
// Після змін: pyside6-qsb --glsl "300 es,330,150" --hlsl 50 --msl 12 -o globe.frag.qsb globe.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 O;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix; float qt_Opacity;
  float uR, uT, uDay, uFlat, uReady, uMode, uGrade, uZoom, uDet; vec2 uRes, uC, uRot; vec4 uBg, uGa, uGm, uGb, uLine; float uQuality;
};
layout(binding = 1) uniform sampler2D tMap; // R — вогні, G — береги (відстань), B — рельєф
layout(binding = 2) uniform sampler2D tReg; // те саме докладно: 12–50° сх. д., 40–58° пн. ш. (G — ±0.25° до берега)
layout(binding = 3) uniform sampler2D tLin; // R — кордон України (±0.15°, усередині > 0.5), G — межі областей, B — інші кордони
const vec4 REG = vec4((12. + 180.) / 360., (90. - 58.) / 180., 38. / 360., 18. / 180.);
const float PI = 3.14159265;
float hash(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vn(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z); }
float h2(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
vec3 geo(vec3 v) { float c = cos(uRot.y), s = sin(uRot.y); v = vec3(v.x, v.y * c + v.z * s, -v.y * s + v.z * c);
  c = cos(uRot.x); s = sin(uRot.x); return vec3(v.x * c + v.z * s, v.y, -v.x * s + v.z * c); } // y — полюс, z — довгота 0
vec2 uvOf(vec3 g) { return vec2(atan(g.x, g.z) / (2. * PI) + .5, .5 - asin(clamp(g.y, -1., 1.)) / PI); }
vec3 ofUv(vec2 u) { float lo = (u.x - .5) * 2. * PI, la = (.5 - u.y) * PI; return vec3(sin(lo) * cos(la), sin(la), cos(lo) * cos(la)); }
// карта світу, а біля України (коли наблизили) — докладна
vec3 mapAt(vec2 u, float l) {
  vec3 a = textureLod(tMap, u, l).rgb; if (uDet < .01) return a;
  vec2 q = (u - REG.xy) / REG.zw, m = min(q, 1. - q); float e = smoothstep(0., .07, min(m.x, m.y * .5)) * uDet; if (e <= 0.) return a;
  vec3 b = textureLod(tReg, q, l * .8).rgb; b.g = .5 + (b.g - .5) * .1405; return mix(a, b, e); }
float coast(vec2 u) { return mapAt(u, 0.).g - .5; }
float topo(vec2 u, float l) { return mapAt(u, l).b; }
float heightAt(vec3 m) { float c = m.g - .5; return c > 0. ? (.016 + .030 * m.b * smoothstep(0., .12, c)) / (uZoom * uZoom) : 0.; }
float fbm(vec3 p) { return vn(p) * .62 + vn(p * 2.03 + 5.1) * .26 + vn(p * 4.1 + 9.7) * .12; }
// ізолінії, як на морській карті: замкнені кільця навколо «вершин» шуму, товщина — один піксель
float lines(float v, float n, float lo) { float l = v * n, w = max(fwidth(l), 1e-4); float f = abs(fract(l) - .5); return smoothstep(1.15, .25, (.5 - f) / w) * smoothstep(.62, .22, w) * smoothstep(lo, lo + .012, v); }
vec3 landCol(vec2 u, vec3 g, vec3 n, vec3 data) {
  float t = data.b, c = data.g - .5, d = 1.6 / 2048.;
  // At low/interactive detail, one-sided height derivatives halve texture reads.
  float dx, dy;
  if (uQuality > .85) {
    dx = topo(u + vec2(d, 0.), 1.) - topo(u - vec2(d, 0.), 1.);
    dy = topo(u + vec2(0., d * 2.), 1.) - topo(u - vec2(0., d * 2.), 1.);
  } else {
    float m = topo(u, 1.);
    dx = (topo(u + vec2(d * 2., 0.), 1.) - m);
    dy = (topo(u + vec2(0., d * 4.), 1.) - m);
  }
  float rel = clamp((-dx * .8 + dy * .9) * 3.2, -1., 1.); float ndv = max(n.z, 0.);
  float key = pow(clamp(dot(n, normalize(vec3(-.45, .55, .55))), 0., 1.), 1.2);
  vec3 col = mix(vec3(.010, .020, .090), vec3(.040, .080, .300), key * .8 + .10) * (1. + rel * 1.0);
  col += vec3(.16, .24, .42) * max(rel, 0.) * (.35 + .5 * key) + vec3(.05, .08, .16) * smoothstep(.25, .8, t);
  col += vec3(.42, .55, .72) * smoothstep(.10 / uZoom, 0., c) * (.30 + .4 * key);                                  // світлий край берега
  // Cities remain real texture lights at every tier; synthetic sparks are
  // cheaper at low detail, and have zero contribution at close zoom.
  float L = data.r, G = mapAt(u, 3.).r;
  float sp = 0.;
  if (uZoom < 2.6 && uDay < .99) {
    vec2 su = u * vec2(1500., 750.), si = floor(su);
    float random = h2(si);
    // Most cells do not sparkle. Skip the costly noise for these.
    if (random > .89) {
      float cl = smoothstep(.42, .74, vn(g * 9. + 3.3));
      if (random >= .975 - .085 * cl) {
        sp = smoothstep(.5, .12, length((su-si-.5)*vec2(max(.3,cos((u.y-.5)*PI)),1.))) * step(abs(u.y-.5),.36) * (.30+.9*cl) * (.35+h2(si+3.1)) * smoothstep(2.6,1.3,uZoom);
      }
    }
  }
  float tw = .75 + .25 * sin(uT * 1.3 + h2(floor(u * 700.)) * 40.);
  vec3 lights = vec3(1., .93, .80) * (pow(L, .9) * 1.05 + sp * 1.25 * tw) + vec3(1., .74, .42) * G * .30;
  col += lights * mix(1., .16, uDay) * mix(1., .42, smoothstep(7., 30., uZoom));
  vec3 day = mix(vec3(.13, .22, .34), vec3(.50, .61, .72), clamp(t * 1.7 + .1, 0., 1.)) * (.30 + 1.05 * key) * (1. + rel * 1.3);
  col = mix(col, day, uDay * .85);
  return col * mix(.55, 1., smoothstep(0., .5, ndv)) + vec3(.10, .26, .48) * pow(1. - ndv, 3.) * .8; }
vec3 seaCol(vec2 u, vec3 g, vec3 n, float px, float c, float ln) {
  float f = 1. - max(n.z, 0.); float side = dot(normalize(n.xy + 1e-4), normalize(vec2(-1., -.12)));      // світло зліва і праворуч знизу
  float side2 = dot(normalize(n.xy + 1e-4), normalize(vec2(.80, -.60)));
  float a = pow(f, 1.15) * smoothstep(-.05, 1., side), b = pow(f, 1.35) * smoothstep(.25, 1., side2), e = pow(f, 4.) * .35;
  vec3 col = vec3(.014, .030, .050) + vec3(.012, .030, .048) * (1. - f);
  col += vec3(.30, .50, .62) * a * .95 + vec3(.24, .47, .62) * b * .95 + vec3(.07, .22, .36) * e;
  col += vec3(.50, .72, .84) * pow(f, 5.) * smoothstep(.25, 1., max(side, side2)) * .40;
  float gr = (.5 + .5 * cos(g.y * 430.)) * (.5 + .5 * cos(atan(g.x, g.z) * 360.)); col *= 1. + (gr - .25) * .34 * smoothstep(.0052, .0026, px);
  col += vec3(.17, .47, .68) * ln * (.26 - .1 * a) * smoothstep(5., 2., uZoom);
  col += vec3(.16, .42, .58) * smoothstep(-.16 / uZoom, 0., c) * .20;
  return mix(col, col * 1.5 + vec3(.02, .06, .10), uDay * .7); }
// Only calculate a second material in the antialiased coast band. The
// previous mix evaluated both land and sea for every deep-zoom pixel.
vec3 surfaceCol(vec2 u, vec3 g, vec3 n, vec3 data, float px, float lSea) {
  float c = data.g - .5, w = max(px * 57.3 * .9 * .281, 2e-4);
  if (c >= w) return landCol(u, g, n, data);
  if (c <= -w) return seaCol(u, g, n, px, c, lSea);
  return mix(seaCol(u, g, n, px, c, lSea), landCol(u, g, n, data), smoothstep(-w, w, c));
}
void main() {
  vec2 fc = vec2(qt_TexCoord0.x, 1. - qt_TexCoord0.y) * uRes, p = (fc - uC) / max(uR,1.);
  float px = 1. / max(uR,1.), r = length(p);
  vec3 bg = vec3(.008, .011, .020); vec2 cell = floor(fc / 46.);
  vec2 so = vec2(h2(cell), h2(cell + 9.7)) * 40. + 3.; float sd = length(fc - cell * 46. - so); float st = smoothstep(1.5, .3, sd) * step(.62, h2(cell + 3.3)) * (.35 + .65 * h2(cell + 5.1));
  bg += vec3(.5, .75, 1.) * st * smoothstep(2.3, 1., r) * .55;
  bool isFlat = uFlat > .5;
  // Sky, halo and sparse dust do not need spherical projection, three
  // octaves of contour noise or any map reads.
  vec3 col = bg;
  if (isFlat) {
    col += vec3(.08, .24, .48) * exp(-length(max(abs(p) - vec2(1.15, .5), 0.)) * 5.) * .22;
  } else {
    float d = max(r - 1., 0.); vec2 dir = p / max(r, 1e-3); float s1 = smoothstep(-.6, 1., dot(dir, normalize(vec2(-1., .15)))), s2 = smoothstep(-.2, 1., dot(dir, normalize(vec2(.7, -.7))));
    float lit = .42 + .55 * s1 + .45 * s2;
    vec3 glow = vec3(.07, .21, .34) * exp(-d * 13.) * .80 * lit + vec3(.028, .085, .165) * exp(-d * 2.6) * .85 * lit;
    col += glow * step(1., r);
  }
  float body = isFlat ? (1. - smoothstep(1.17, 1.30, abs(p.x))) * (1. - smoothstep(.57, .65, abs(p.y))) : (1. - smoothstep(1.04, 1.052, r));
  if (body <= 0.) {
    float lum = dot(max(col, 0.), vec3(.26, .52, .22));
    O = vec4(uBg.rgb + uGm.rgb * clamp(lum * .52, 0., .25), 1.) * qt_Opacity;
    return;
  }
  vec3 gs = geo(vec3(p, sqrt(max(1. - r * r, 0.))));
  vec2 fq = p / vec2(1.30, .65), fu = vec2(fq.x * .5 + .5 + uRot.x / (2. * PI), .5 - fq.y * .5);
  // Keep contour derivatives uniform across the visible body; at deep zoom
  // their contribution is exactly zero, so skip all procedural noise there.
  float lSea = 0.;
  if (uZoom < 5. || isFlat) {
    vec3 v = (isFlat ? ofUv(fu) : gs) * 1.9 + 3.1;
    lSea = lines(fbm(v), 30., .545);
  }
  if (isFlat) {
    vec2 q = p / vec2(1.30, .65); vec2 u = vec2(fract(fu.x),fu.y);
    float fade = smoothstep(1., .90, abs(q.x)) * smoothstep(1., .88, abs(q.y));
    vec3 data = mapAt(u,0.); float c = data.g - .5;
    vec3 mapc;
    if (c < .02) {
      vec3 sea = vec3(.014, .034, .068) + vec3(.05, .15, .26) * pow(clamp(1. - length(q * vec2(.7, .8)), 0., 1.), 1.4) + vec3(.17, .47, .68) * lSea * .75;
      sea = mix(sea, sea * 1.5 + .03, uDay);
      mapc = c <= -.02 ? sea : mix(sea, landCol(u,ofUv(u),normalize(vec3(-.3,.35,.9)),data),smoothstep(-.02,.02,c));
    } else mapc=landCol(u,ofUv(u),normalize(vec3(-.3,.35,.9)),data);
    // Preserve the original halo independent of map coverage.
    col = col - bg + mix(bg, mapc, fade * uReady);
  } else {
    const float TOP = 1.046;
    if (r < TOP && uReady > .001) {
      vec3 v = vec3(p,sqrt(max(1.-r*r,0.))), g = gs; vec2 u = uvOf(g);
      vec3 data = r<1. ? mapAt(u,0.) : vec3(0.);
      if (uZoom > 2.2) {
        if (r<1.) col = mix(col, mix(vec3(.012,.026,.052), surfaceCol(u,g,v,data,px,lSea),uReady),smoothstep(1.,1.-1.6*px,r));
      } else {
        float hit = 0., rad = TOP;
        int steps = uQuality > .85 ? 18 : uQuality > .55 ? 10 : 6;
        // The world texture contains a signed coastal distance. In the
        // central deep ocean no raised land can occlude the surface; at
        // economy/balanced, skip the march for such pixels.
        bool march = uQuality > .85 || r >= .76 || data.g > .15;
        if (march) {
          for (int i = 0; i <= 18; ++i) {
            if (i > steps) break;
            rad = mix(TOP,1.,float(i)/float(steps));
            float z2 = rad*rad-r*r;
            if (z2 <= 0.) break;
            v=vec3(p,sqrt(z2))/rad; g=geo(v); u=uvOf(g); data=mapAt(u,0.);
            float h=heightAt(data);
            if (h>0. && 1.+h>=rad) {hit=1.;break;}
          }
        }
        vec3 surf; float cov=1.;
        if (hit>.5) {
          // A cheap refinement limits bright terrace noise from a coarser
          // march while retaining real raised coastlines and topography.
          if (steps < 18 && rad < TOP) {
            float lo=rad, hi=min(TOP,rad+(TOP-1.)/float(steps));
            for (int j=0;j<2;++j) {
              if (j==1 && steps>=10) break;
              float mid=(lo+hi)*.5, z2=mid*mid-r*r;
              if(z2<=0.) break;
              vec3 tryV=vec3(p,sqrt(z2))/mid, tryG=geo(tryV);vec2 tryU=uvOf(tryG);vec3 tryData=mapAt(tryU,0.);
              if(heightAt(tryData)>0. && 1.+heightAt(tryData)>=mid) {lo=mid;v=tryV;g=tryG;u=tryU;data=tryData;} else hi=mid;
            }
            rad=lo;
          }
          surf=landCol(u,g,v,data);
          float wall=smoothstep(.0012,.006,1.+heightAt(data)-rad);
          // Wall noise contributes only when the ray has hit the raised edge.
          if (wall>.001) {
            float lm=.45+.55*clamp(dot(v,normalize(vec3(-.5,.3,.6))),0.,1.);
            vec3 stone=mix(vec3(.07,.10,.18),vec3(.78,.72,.68),pow(vn(g*170.),2.2))*lm*mix(1.,1.25,uDay);
            if(uQuality>.55) stone+=vec3(.9,.8,.68)*step(.80,vn(g*210.+4.))*.45;
            surf=mix(surf,stone,wall*.88);
          }
        } else if (r<1.) {
          v=vec3(p,sqrt(1.-r*r));g=gs;u=uvOf(g);
          data=mapAt(u,0.); surf=seaCol(u,g,v,px,data.g-.5,lSea);
          cov=smoothstep(1.,1.-1.6*px,r);
        } else { surf=vec3(0.);cov=0.; }
        col=mix(col,mix(vec3(.012,.026,.052),surf,uReady),cov);
      }
    }
    // Sparse dust is cheap and visible around the globe, not at deep zoom.
    vec2 dc=floor(fc/21.), dof=vec2(h2(dc+1.7),h2(dc+4.1))*17.+2.;
    float dd=length(fc-dc*21.-dof);
    col+=vec3(.75,.9,1.)*smoothstep(1.3,.2,dd)*step(.90,h2(dc+8.8))*.42*smoothstep(1.25,.9,r)*smoothstep(.15,.7,r);
  }
  // кордони: України — яскравий зі світінням, областей і сусідів — тонкі. Накладаються після фарбування стилю, тому завжди чіткі
  vec4 ov = vec4(0.); float inU = 0.;
  if (uDet > .01 && uFlat < .5 && r < 1.) {
    vec2 q = (uvOf(gs) - REG.xy) / REG.zw;
    if (min(q.x, q.y) > 0. && max(q.x, q.y) < 1.) {
      vec3 b = textureLod(tLin, q, 0.).rgb; float k = .15 * uR / 57.3, dU = (b.r - .5) * 2. * k, tx = .35 * 38. / 3072. * uR / 57.3, dO = max(0., (1. - b.g) * k - tx), dB = max(0., (1. - b.b) * k - tx); inU = smoothstep(-1., 1., dU) * uDet;
      float in3 = step(b.r, .99) * step(.01, b.r), edge = smoothstep(1.7, .7, abs(dU)) * in3, halo = exp(-abs(dU) / 7.) * .34 * in3, o = smoothstep(1.2, .3, dO) * .42 * smoothstep(3., 6., uZoom) * step(.02, b.g), n = smoothstep(1.2, .3, dB) * .34 * step(.02, b.b);
      float al = max(max(edge, halo), max(o, n)); ov = vec4(mix(uLine.rgb, vec3(1.), max(edge * .35, o * .5)), al * uDet * smoothstep(1., .97, r)); } }
  // Grade only the body, not the sky. A three-stop ramp keeps shadows colored,
  // midtones distinct and specular highlights below white. Compress bright city
  // lights smoothly rather than clipping them into large isFlat patches.
  float lum = dot(max(col, 0.), vec3(.26, .52, .22));
  float tone = pow(lum / (.32 + lum), .82);
  vec3 ramp = mix(uGa.rgb, uGm.rgb, smoothstep(0., .53, tone));
  ramp = mix(ramp, uGb.rgb, smoothstep(.39, .97, tone));
  vec3 raw = max(col, 0.) / (1. + max(col, 0.) * .72);
  vec3 surface = mix(raw, ramp, uGrade);
  // Restore a restrained highlight to points of light; no white overshoot.
  surface = mix(surface, uGb.rgb, smoothstep(.65, 1.45, lum) * .30);
  vec3 sky = uBg.rgb + uGm.rgb * clamp(lum * .52, 0., .25) * (1. - body);
  float focus = 1. - .26 * (1. - inU) * uDet * body;
  if (uMode > .5) {
    if (uMode > 1.5) { // holographic variants: soft lines and subdued edge glow
      float ln = .5 + .5 * sin(fc.y * 2.1);
      surface *= 1. - .07 * ln;
      if (uFlat < .5) surface = mix(surface, uGb.rgb, pow(clamp(r, 0., 1.), 8.) * .16);
    }
    vec3 f = mix(sky, surface, body) * focus + uLine.rgb * .025 * inU;
    O = vec4(mix(f, ov.rgb, ov.a), 1.) * qt_Opacity; return;
  }
  // Brutalism retains its engraved halftone, with smaller ink dots and an
  // off-white maximum so terrain is legible rather than a white silhouette.
  float gr = 4.0 * max(1., uR / uZoom / 330.);
  vec2 hp = mat2(.7071, -.7071, .7071, .7071) * fc / gr, hc = fract(hp) - .5;
  float ink = 1. - smoothstep(sqrt(tone) * .55 - .12, sqrt(tone) * .55 + .12, length(hc));
  vec3 paper = mix(uGm.rgb, uGb.rgb, smoothstep(.45, .95, tone));
  vec3 engrave = mix(surface, mix(uGa.rgb, paper, max(ink * .76, tone * .32)), .44);
  engrave = mix(engrave, uGb.rgb, smoothstep(.70, 1.4, lum) * .55);
  vec3 f = mix(sky, engrave, body) * focus;
  O = vec4(mix(f, ov.rgb, ov.a), 1.) * qt_Opacity;
}
