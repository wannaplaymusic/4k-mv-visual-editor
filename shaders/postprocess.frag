#version 300 es
precision highp float;

out vec4 fragColor;
in vec2 vUv;

uniform sampler2D u_mainScene;
uniform sampler2D u_bloomTexture;
uniform float u_bloomIntensity;
uniform float u_vignetteStrength;
uniform int u_toneMapperMode;     // 0: AgX (default), 1: Khronos PBR Neutral, 2: ACES
uniform float u_frameIndex;       // 用於 R2 時空抖動偏移

vec3 acesFilm(vec3 x) {
    float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

vec3 agxTonemap(vec3 val) {
    const mat3 agx_mat = mat3(
        0.842479062253094,  0.0423282422610123, 0.0423756549057051,
        0.0784335999999992, 0.878468636469772,  0.0784336,
        0.0792237451477643, 0.0791661274605434, 0.879142973793104
    );
    const mat3 agx_mat_inv = mat3(
         1.19687900512017,   -0.0528968517574562, -0.0529716355144438,
        -0.0980208811401368,  1.15190312990417,   -0.0980434501171241,
        -0.0990297440797205, -0.0989611768448433,  1.15107367264116
    );
    vec3 v = agx_mat * max(val, vec3(1e-6));
    v = clamp((log2(v) + 12.47393) / (4.026069 + 12.47393), 0.0, 1.0);
    vec3 v2 = v * v;
    vec3 v4 = v2 * v2;
    vec3 s = 15.5 * v4 * v2 - 40.14 * v4 * v + 31.96 * v4 - 6.868 * v2 * v + 0.4298 * v2 + 0.1191 * v - 0.00232;
    return clamp(agx_mat_inv * clamp(s, 0.0, 1.0), 0.0, 1.0);
}

vec3 pbrNeutralTonemap(vec3 color) {
    const float startCompression = 0.76;
    const float desaturation = 0.15;
    float x = min(color.r, min(color.g, color.b));
    float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
    color -= offset;
    float peak = max(color.r, max(color.g, color.b));
    if (peak < startCompression) return clamp(color, 0.0, 1.0);
    float d = 1.0 - startCompression;
    float newPeak = 1.0 - d * d / (peak + d - startCompression);
    color *= newPeak / peak;
    float g = 1.0 - 1.0 / (desaturation * (peak - newPeak) + 1.0);
    return clamp(mix(color, vec3(newPeak), g), 0.0, 1.0);
}

float interleavedGradientNoiseR2(vec2 pos, float frameIdx) {
    vec2 shifted = pos + fract(vec2(frameIdx * 0.7548777, frameIdx * 0.5698403)) * 256.0;
    return fract(52.9829189 * fract(dot(shifted, vec2(0.06711056, 0.00583715))));
}

void main() {
    vec3 color = texture(u_mainScene, vUv).rgb;
    vec3 bloom = texture(u_bloomTexture, vUv).rgb;

    color += bloom * u_bloomIntensity;
    if (u_toneMapperMode == 1) {
        color = pbrNeutralTonemap(color);
    } else if (u_toneMapperMode == 2) {
        color = acesFilm(color);
    } else {
        color = agxTonemap(color);
    }

    float vig = smoothstep(0.8, 0.2, length(vUv - 0.5) * u_vignetteStrength);
    color *= vig;

    // 終端量化前 R2 時空藍噪聲級距微擾 (1/256)，嚴禁進入 Feedback FBO
    float dither = interleavedGradientNoiseR2(gl_FragCoord.xy, u_frameIndex);
    color = clamp(color + (dither - 0.5) / 256.0, 0.0, 1.0);
    fragColor = vec4(color, 1.0);
}
