#version 440
// Звукова корона навколо планети: 180 смужок — хвиля наступної пісні, засвічено стільки, скільки лишилось до поста.
// Після змін: pyside6-qsb --glsl "300 es,330,150" --hlsl 50 --msl 12 -o crown.frag.qsb crown.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 O;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix; float qt_Opacity;
  float uSize, uR, uT, uPart, uHit, uGrow, uOn, uPx, uSoft, uMusic; vec4 uAcc, uOff, uAcc2;
  vec4 uB0, uB1, uB2, uB3, uB4, uB5;
};
layout(binding = 1) uniform sampler2D tWave;
const float N = 180., TAU = 6.2831853;
float liveBand(int j) {
  int k=j%4;
  if(j<4)return uB0[k];
  if(j<8)return uB1[k];
  if(j<12)return uB2[k];
  if(j<16)return uB3[k];
  if(j<20)return uB4[k];
  return uB5[k];
}
float liveLevel(float i) {
  // mirrored log-frequency spectrum twice around the globe, preserving a smooth seam.
  float q=(1.-abs(2.*fract((i+.5)/N*2.)-1.))*23.;
  int lo=int(floor(q));
  return .035+.96*mix(liveBand(lo),liveBand(min(23,lo+1)),fract(q));
}
float level(float i) { // висота смужки 0…1: хвиля пісні, легке дихання й кільце, що біжить від щойно виданого поста
  // During live playback, the static waveform texture and its procedural
  // oscillation make no contribution; avoid both at every rendered bar.
  if(uMusic >= .997) return liveLevel(i)*uGrow;
  float v = textureLod(tWave, vec2((i + .5) / N, .5), 0.).r;
  v *= .88 + .12 * sin(uT * 1.5 + i * .37) * sin(uT * .7 + i * .13);
  float boom = exp(-uHit * 1.3) * (.35 + .65 * abs(sin(i * .9 + uT * 9.)));
  float scheduled=clamp(v * mix(1., 1.25, exp(-uHit)) + boom * .7, 0., 1.35);
  if(uMusic <= .003) return scheduled*uGrow;
  return mix(scheduled,liveLevel(i),uMusic)*uGrow;
}
void main() {
  vec2 p = (qt_TexCoord0 - .5) * uSize; p.y = -p.y;
  float r = length(p); O = vec4(0.);
  if (r < uR*.90 || r > uR*1.52 || uGrow<.001) return;
  if (r > uR * 1.03 && r < uR * 1.50) {
    float a = atan(p.x, p.y); if (a < 0.) a += TAU;
    float seg = TAU / N, i = floor(a / seg), w = seg * uR * .28;
    float ac = (i + .5) * seg; vec2 d = vec2(sin(ac), cos(ac));
    float along = dot(p, d), across = dot(p, vec2(d.y, -d.x)), v = level(i);
    float h0 = uR * 1.09, h1 = h0 + uR * (.030 + .255 * v);
    float dist = length(vec2(across, along - clamp(along, h0 + w, max(h0 + w, h1 - w)))) - w;
    float body = clamp(.5 - dist / uPx, 0., 1.);
    float lit = mix(clamp((uPart - (i + .5) / N) * N * .8 + .5, 0., 1.) * uOn,1.,uMusic);
    vec3 accent = mix(uAcc.rgb,mix(uAcc.rgb,uAcc2.rgb,.5+.5*cos(ac)),uMusic);
    vec3 hot = mix(accent, vec3(1.), clamp(.06 + .20 * v, 0., .28) * uSoft); hot = mix(hot, vec3(1.), exp(-uHit * 1.8) * .38);
    vec3 col = mix(uOff.rgb, hot, lit);
    float al = body * mix(.72, 1., lit), glow = exp(-max(dist, 0.) / (uR * .016)) * .20 * uSoft * lit * (1. - body);
    float mask = smoothstep(uR * 1.03, uR * 1.07, r) * (1.-smoothstep(uR * 1.42,uR * 1.50,r));
    O = vec4(col * al + accent * glow * mask, al + glow * mask * .6);
  }
  // The scheduled countdown point is not visible while music is playing.
  if (uOn > .001 && uMusic < .997) {
  float ea = uPart * TAU; vec2 e = vec2(sin(ea), cos(ea)) * uR * 1.09; float q = length(p - e), k = uR * .026;
  float dotA = clamp(.5 - (q - k) / uPx, 0., 1.), halo = exp(-max(q - k, 0.) / (k * .9)) * .45; float s = clamp(dotA + halo * (1. - dotA), 0., 1.) * uOn * uGrow * (1.-uMusic);
  O = O * (1. - s) + vec4(vec3(1.) * s, s);
  }
  O *= qt_Opacity;
}
