#version 440
// GPU-drawn header ribbons, real audio values, continuous independently wrapped phases.
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 O;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix; float qt_Opacity;
    float uW, uH, uAmp, uBass, uMid, uHigh, uPhase, uPhase2, uBright;
};
vec3 tint(float x) {
    vec3 a=mix(vec3(.42,.24,.90),vec3(.59,.38,1.),uBright);
    vec3 b=mix(vec3(.83,.17,.67),vec3(1.,.33,.81),uBright);
    vec3 c=vec3(.55,.31,1.);
    vec3 d=mix(vec3(0.,.54,.93),vec3(.21,.93,1.),uBright);
    if(x<.38) return mix(a,b,smoothstep(.15,.38,x));
    if(x<.59) return mix(b,c,smoothstep(.38,.59,x));
    return mix(c,d,smoothstep(.59,.86,x));
}
void main() {
    float x=qt_TexCoord0.x,y=qt_TexCoord0.y;
    float a=sin(3.14159265*x)*(.13+.28*uAmp+.15*uBass);
    float base1=(14.+3.*uMid)*x+uPhase;
    float base2=(25.+7.*uHigh)*x-uPhase2;
    float s1=sin(base1),c1=cos(base1),s2=sin(base2),c2=cos(base2);
    float ink=0., glow=0.;
    for(int i=0;i<14;i++){
        float t=float(i)/13.;
        float v=.68*(s1*cos(2.9*t)+c1*sin(2.9*t))+.32*(s2*cos(3.*t)-c2*sin(3.*t))+.32*(t-.5);
        float dist=abs(y-.5-a*v)*max(1.,uH);
        float outer=(i==0||i==13)?1.:0.;
        float body=1.-smoothstep(.25,mix(1.0,1.55,outer),dist);
        ink=max(ink,body*mix(.33+.10*uAmp,.94,outer));
        if(outer>.5) glow=max(glow,(1.-smoothstep(.4,5.5,dist))*.14);
    }
    float fade=smoothstep(0.,.14,x)*(1.-smoothstep(.83,1.,x));
    float alpha=clamp(ink+glow*(1.-ink),0.,1.)*fade*qt_Opacity;
    O=vec4(tint(x)*alpha,alpha);
}
