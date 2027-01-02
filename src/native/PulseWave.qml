import QtQuick

// The static decorative ribbon remains on other pages. Only the player reads
// actual audio values; GPU rendering when possible, smooth lightweight Canvas fallback.
Loader {
    id: wave
    property bool hollow: false
    property bool preview: false
    property bool ambient: false
    property bool reactive: false
    property bool playing: reactive
    objectName: reactive ? "musicPulseWave" : ""
    active: visible && (preview || ((Theme.pulse || ambient) && !Theme.lite)) && width > 1 && height > 1
    sourceComponent: Item {
        id: surface
        objectName: "pulseWaveSurface"
        readonly property bool bright: wave.preview || Theme.dark
        readonly property bool hollow: wave.hollow
        readonly property bool listening: wave.reactive && Theme.motion && !Theme.lite && App.visualActive
        readonly property bool animating: listening && wave.playing
        readonly property bool gpu: listening && !hollow && GraphicsInfo.api !== GraphicsInfo.Software && gpuWave.status !== ShaderEffect.Error
        property real amp: 0
        property real bass: 0
        property real mid: 0
        property real high: 0
        property real phase: 0
        property real phase2: 0
        property var target: [0,0,0,0]
        property real sampleClock: 1
        onListeningChanged: {
            if (!listening) { amp = 0; bass = 0; mid = 0; high = 0; phase = 0; phase2 = 0; target = [0,0,0,0] }
            sampleClock = 1
            canvas.requestPaint()
        }
        onGpuChanged: if (!gpu) canvas.requestPaint()
        onAnimatingChanged: if (animating) sampleClock = 1
        function smooth(a,b,dt) { return a+(b-a)*(1-Math.exp(-dt/(b>a?.055:.220))) }
        // Elapsed-time interpolation in all profiles. Two independent phases have no wrap jump.
        function step(dt) {
                surface.sampleClock += dt
                if(surface.sampleClock >= .03) { surface.target=backend.waveLevels(); surface.sampleClock=0 }
                const v=surface.target
                if(Math.max(surface.amp,surface.bass,surface.mid,surface.high,v[0],v[1],v[2],v[3]) < .0015) {
                    if(surface.amp || surface.bass || surface.mid || surface.high) {
                        surface.amp=0;surface.bass=0;surface.mid=0;surface.high=0
                        if(!surface.gpu) canvas.requestPaint()
                    }
                    return
                }
                surface.amp=surface.smooth(surface.amp,v[0],dt)
                surface.bass=surface.smooth(surface.bass,v[1],dt)
                surface.mid=surface.smooth(surface.mid,v[2],dt)
                surface.high=surface.smooth(surface.high,v[3],dt)
                const speed=3.5*surface.amp + 4.2*surface.bass
                surface.phase=(surface.phase+dt*speed)%(Math.PI*2)
                surface.phase2=(surface.phase2+dt*(speed*1.42+surface.high))%(Math.PI*2)
                if(!surface.gpu) canvas.requestPaint()
        }
        FrameAnimation {
            running: surface.animating && wave.visible && Theme.highDetail
            onTriggered: surface.step(Math.max(.001,Math.min(.05,frameTime || .0167)))
        }
        Timer {
            interval: Theme.visualInterval
            repeat: true
            running: surface.animating && wave.visible && !Theme.highDetail
            property real last: 0
            onRunningChanged: last=0
            onTriggered: { const now=Date.now(); surface.step(last?Math.max(.001,Math.min(.10,(now-last)/1000)):interval/1000); last=now }
        }
        ShaderEffect {
            id: gpuWave
            anchors.fill: parent
            visible: surface.gpu
            property real uW: width
            property real uH: height
            property real uAmp: surface.amp
            property real uBass: surface.bass
            property real uMid: surface.mid
            property real uHigh: surface.high
            property real uPhase: surface.phase
            property real uPhase2: surface.phase2
            property real uBright: surface.bright ? 1 : 0
            fragmentShader: "pulse.frag.qsb"
        }
        Canvas {
            id: canvas
            objectName: "pulseWaveCanvas"
            anchors.fill: parent
            visible: !surface.gpu
            readonly property bool bright: surface.bright
            readonly property bool hollow: surface.hollow
            // Expose meter values for diagnostic tests, no duplicate audio processing.
            readonly property real amp: surface.amp
            readonly property real phase: surface.phase
            onHollowChanged: requestPaint()
            onBrightChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                const c=getContext("2d")
                c.reset()
                const ramp=c.createLinearGradient(0,0,width,0)
                ramp.addColorStop(0,"#005824fa")
                ramp.addColorStop(.15,bright?"#9660ff":"#6a3de5")
                if(hollow) {
                    const gap=Math.min(.16,34/width)
                    ramp.addColorStop(.37-gap,bright?"#ff54ce":"#d52baa")
                    ramp.addColorStop(.5-gap,"#00ff54ce")
                    ramp.addColorStop(.5+gap,"#008d50ff")
                    ramp.addColorStop(.63+gap,"#8d50ff")
                } else {
                    ramp.addColorStop(.38,bright?"#ff54ce":"#d52baa")
                    ramp.addColorStop(.59,"#8d50ff")
                }
                ramp.addColorStop(.83,bright?"#37edff":"#008aee")
                ramp.addColorStop(1,"#001accff")
                c.strokeStyle=ramp
                const live=surface.listening, strands=width<200?7:live?(Theme.eco?6:Theme.highDetail?10:8):20, steps=live?(Theme.eco?40:Theme.highDetail?72:56):160
                const energy=live?.23+.50*surface.amp+.27*surface.bass:1
                const ab=(hollow?1.18:live?.43:.36)*energy
                // Precompute phase and envelope once per x instead of every strand.
                const xs=[],amps=[],a1=[],a2=[]
                for(let j=0;j<=steps;j++){
                    const u=j/steps
                    xs.push(u*width); amps.push(Math.sin(Math.PI*u)*(hollow?Math.pow(Math.abs(2*u-1),1.5):1)*ab)
                    a1.push((14+4*surface.mid)*u+(live?surface.phase:0))
                    a2.push((25+10*surface.high)*u-(live?surface.phase2:0))
                }
                for(let i=0;i<strands;i++){
                    const t=i/(strands-1),off1=2.9*t,off2=-3*t,off3=.32*(t-.5)
                    c.beginPath()
                    for(let j=0;j<=steps;j++){
                        const y=(.5+amps[j]*(.68*Math.sin(a1[j]+off1)+.32*Math.sin(a2[j]+off2)+off3))*height
                        if(!j)c.moveTo(xs[j],y);else c.lineTo(xs[j],y)
                    }
                    const outer=i===0||i===strands-1
                    if(outer){c.lineWidth=8;c.globalAlpha=.065;c.stroke()}
                    c.lineWidth=outer?1.4:.85
                    c.globalAlpha=outer?.94:.26+.14*Math.sin(7*t)+(live?.12*surface.amp:0)
                    c.stroke()
                }
            }
        }
    }
}
