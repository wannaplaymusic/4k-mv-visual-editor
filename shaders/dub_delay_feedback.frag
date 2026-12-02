#version 300 es
precision highp float;

out vec4 fragColor;
in vec2 vUv;

uniform sampler2D u_currentFrame;
uniform sampler2D u_feedbackBuffer;
uniform float u_delayFeedback;
uniform float u_stabTrigger;

void main() {
    vec2 echoUv = vec2(0.5) + (vUv - vec2(0.5)) * 0.985;
    vec3 current = texture(u_currentFrame, vUv).rgb;
    
    vec3 feedback;
    feedback.r = texture(u_feedbackBuffer, echoUv + vec2(0.002, 0.0)).r;
    feedback.g = texture(u_feedbackBuffer, echoUv).g;
    feedback.b = texture(u_feedbackBuffer, echoUv - vec2(0.002, 0.0)).b;
    
    // v2: 能量守恆 mix 回饋（置於 Tonemap 前之 RGBA16F 線性空間），鎖定回饋上限 <= 0.95 防止過曝洗白
    float fb = clamp(u_delayFeedback, 0.0, 0.95);
    float stabGain = 0.85 + 0.15 * clamp(u_stabTrigger, 0.0, 1.0);
    vec3 finalCol = mix(current, feedback, clamp(fb * stabGain, 0.0, 0.95));
    fragColor = vec4(finalCol, 1.0);
}
