#version 440
layout(location = 0) in vec4 vK;
layout(location = 1) in vec2 vD;
layout(location = 0) out vec4 O;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix; float qt_Opacity;
  float uR, uP, uFlat, uW; vec2 uC, uRot, uA, uB; vec4 uAcc;
};
void main() {
  float head = clamp(uP, 0., 1.), fade = 1. - smoothstep(1.8, 2.8, uP), ac = abs(vK.y), z = uW / 12.; // z — масштаб вікна
  float dx = (vK.x - head) * vK.w, on = smoothstep(1., -1., dx) * step(0., vK.x), tail = exp(min(dx, 0.) / (uR * .55));
  float core = smoothstep(1.6 * z, .5 * z, ac), glow = exp(-ac / (2.6 * z)) * .42;
  float line = on * (core * (.42 + .58 * tail) + glow * (.35 + .65 * tail));
  float q = length(vD), spark = smoothstep(4.6 * z, 3.3 * z, q), halo = exp(-q / (3.2 * z)) * .7;
  vec3 col = mix(uAcc.rgb, vec3(1.), clamp(core * .62 + tail * .25, 0., 1.)); float al = clamp(line, 0., 1.);
  float s = clamp(spark + halo * (1. - spark), 0., 1.); s *= smoothstep(uW, uW * .75, max(ac, q * .9));
  vec4 c = vec4(col * al, al); c = c * (1. - s) + vec4(mix(uAcc.rgb, vec3(1.), spark), 1.) * s;
  O = c * fade * vK.z * smoothstep(0., .04, uP) * qt_Opacity;
}
