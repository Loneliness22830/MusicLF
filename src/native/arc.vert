#version 440
// Промінь по дузі великого кола між двома точками Землі: стрічка, вигнута над поверхнею. uP — хід: 0…1 летить, далі згасає.
// Після змін: pyside6-qsb -b --glsl "300 es,330,150" --hlsl 50 --msl 12 -o arc.vert.qsb arc.vert (і так само arc.frag, без -b)
layout(location = 0) in vec4 qt_Vertex;
layout(location = 1) in vec2 qt_MultiTexCoord0;
layout(location = 0) out vec4 vK; // k уздовж, відстань упоперек (px), видимість, довжина (px)
layout(location = 1) out vec2 vD; // від вогника на кінці променя (px)
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix; float qt_Opacity;
  float uR, uP, uFlat, uW; vec2 uC, uRot, uA, uB; vec4 uAcc;
};
out gl_PerVertex { vec4 gl_Position; };
const float PI = 3.14159265;
vec3 vec(vec2 g) { return vec3(cos(g.y) * sin(g.x), sin(g.y), cos(g.y) * cos(g.x)); }
float wrap(float x) { return x - 2. * PI * floor((x + PI) / (2. * PI)); }
vec3 at(float k) {
  if (uFlat > .5) { // розгорнута карта
    float a = wrap(uA.x - uRot.x), d = wrap(uB.x - uA.x); vec2 q = vec2(a + d * k, mix(uA.y, uB.y, k));
    return vec3(q.x / PI * 1.3, q.y / (PI * .5) * .65 + sin(k * PI) * .16 * min(1., abs(d)), 1.); }
  vec3 A = vec(uA), B = vec(uB); float w = acos(clamp(dot(A, B), -1., 1.)), s = max(sin(w), 1e-3);
  vec3 v = (A * sin((1. - k) * w) + B * sin(k * w)) / s * (1.015 + .30 * sin(clamp(k, 0., 1.) * PI) * min(1., w));
  float cl = cos(uRot.x), sl = sin(uRot.x), cb = cos(uRot.y), sb = sin(uRot.y);
  float x = v.x * cl - v.z * sl, z = v.x * sl + v.z * cl;
  return vec3(x, v.y * cb - z * sb, v.y * sb + z * cb); }
void main() {
  float k = qt_MultiTexCoord0.x, end = step(.9999, k) - step(k, .0001), side = qt_MultiTexCoord0.y * 2. - 1.;
  vec3 p = at(k), a = at(k - .012), b = at(k + .012); vec2 t = b.xy - a.xy; t = length(t) > 1e-5 ? normalize(t) : vec2(1., 0.);
  vec2 s = p.xy * uR + vec2(-t.y, t.x) * side * uW + t * end * uW; // кінці трохи довші — щоб вогник не обрізався
  float len = 0.; vec3 o = at(0.); for (int i = 1; i <= 8; i++) { vec3 n = at(float(i) / 8.); len += length(n.xy - o.xy) * uR; o = n; }
  float vis = uFlat > .5 ? smoothstep(1.3, 1.24, abs(p.x)) : max(smoothstep(-.02, .06, p.z), smoothstep(.985, 1.012, length(p.xy)));
  len = max(len, 1.); vK = vec4(k + end * uW / len, side * uW, vis, len); vD = s - at(clamp(uP, 0., 1.)).xy * uR;
  gl_Position = qt_Matrix * vec4(uC.x + s.x, uC.y - s.y, 0., 1.);
}
