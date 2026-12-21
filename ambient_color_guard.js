/**
 * Ambient Color Guard (SAVAP v3.2 Auteur Visual Sandbox Color Proxy)
 * ====================================================================
 * 專為 Ambient / Drone / Meditative 曲風打造的運行時色彩攔截與重塑代理：
 * 1. 攔截 p5.js 與 Canvas 2D 底層繪圖 API (fill, stroke, background, color, fillStyle, strokeStyle)
 * 2. 杜絕個別視覺模組中寫死的高飽和原色、螢光色與刺眼閃爍
 * 3. 支援分鏡級別臨時指定調色盤 (Per-Shot Module Palette Dynamic Override)
 * 4. 具備純淨莫蘭迪 (Morandi) 柔化、Turrell 光場色溫調和與感知色度夾持
 */

(function(window) {
  'use strict';

  if (window.__ambientColorGuardInjected) {
    return;
  }
  window.__ambientColorGuardInjected = true;

  // 全域 Ambient 色彩守護組態
  const config = {
    enabled: false,             // 預設關閉，由 Ambient 曲風或導演系統動態激活
    chromaLimit: 0.068,         // v2 統一感知等距色度硬頂 (<= 0.068)
    maxSaturation: 0.38,        // HSL 飽和度上限 (0.0 ~ 1.0)
    maxLightness: 0.88,         // 抑制爆發性純白高光 (0.0 ~ 1.0)
    minLightness: 0.08,         // 抑制死黑 (0.0 ~ 1.0)
    palette: null,              // 導演系統指派的當前調色盤 (Hex 色系陣列)
    paletteRgb: null,           // 解析後的 RGB 陣列
    targetHue: null,            // 導演指定的主色相 (0 ~ 360)
    mode: 'clamp_and_blend',    // 'clamp_only' | 'clamp_and_blend' | 'snap_to_palette' | 'monochrome' | 'darkroom_bpp'
    blendRatio: 0.45,           // 模組原色與導演調色盤的混合權重
    darkroomSat: 0.30,          // Edition B++ 暗房彩度保留倍率 (0.0 ~ 1.0)
    darkroomChromaLimit: 0.036, // Edition B++ OKLCH 色度硬上限
    lumaContrast: 1.16,         // Edition B++ 暗房反差斜率
    obsidianFloor: [5, 5, 7],   // #050507 Obsidian Void 底色
    phosphorCeiling: [228, 230, 232] // 防溢光冷磷光高光上限
  };

  window.__AMBIENT_COLOR_GUARD = config;

  // 1. 色彩解析與轉換小工具 (RGB <-> HSL)
  function parseRgbFromArgs(args) {
    if (!args || args.length === 0) return null;
    let r = 0, g = 0, b = 0, a = 255;

    if (args.length === 1) {
      const v = args[0];
      if (typeof v === 'number') {
        r = g = b = v;
      } else if (typeof v === 'string') {
        const parsed = parseCssColor(v);
        if (parsed) return parsed;
      } else if (typeof v === 'object' && v !== null && v.levels) {
        // p5.Color 物件
        return { r: v.levels[0], g: v.levels[1], b: v.levels[2], a: v.levels[3] };
      }
    } else if (args.length === 2) {
      if (typeof args[0] === 'number') {
        r = g = b = args[0];
        a = args[1];
      }
    } else if (args.length >= 3) {
      if (typeof args[0] === 'number') {
        r = args[0];
        g = args[1];
        b = args[2];
        if (args.length >= 4 && typeof args[3] === 'number') {
          a = args[3];
        }
      }
    }
    return { r, g, b, a };
  }

  function parseCssColor(str) {
    str = String(str).trim();
    if (str.startsWith('#')) {
      let hex = str.slice(1);
      if (hex.length === 3 || hex.length === 4) hex = hex.split('').map(c => c + c).join('');
      if (hex.length === 6) {
        const num = parseInt(hex, 16);
        return { r: (num >> 16) & 255, g: (num >> 8) & 255, b: num & 255, a: 255 };
      }
      if (hex.length === 8) {
        const num = parseInt(hex, 16);
        return { r: (num >>> 24) & 255, g: (num >>> 16) & 255, b: (num >>> 8) & 255, a: num & 255 };
      }
    } else if (str.startsWith('rgb')) {
      const match = str.match(/rgba?\((\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,\s\/]+([\d.%]+))?\)/);
      if (match) {
        return {
          r: parseInt(match[1], 10),
          g: parseInt(match[2], 10),
          b: parseInt(match[3], 10),
          a: match[4] !== undefined ? parseFloat(match[4]) * (match[4].includes('%') ? 2.55 : (parseFloat(match[4]) <= 1 ? 255 : 1)) : 255
        };
      }
    } else if (str.startsWith('hsl')) {
      const match = str.match(/hsla?\(\s*([\d.]+)(?:deg)?[,\s]+([\d.]+)%[,\s]+([\d.]+)%(?:[,\s\/]+([\d.%]+))?\s*\)/);
      if (match) {
        const rgb = hslToRgb(parseFloat(match[1]), parseFloat(match[2]) / 100.0, parseFloat(match[3]) / 100.0);
        const rawA = match[4];
        const a = rawA !== undefined ? parseFloat(rawA) * (rawA.includes('%') ? 2.55 : (parseFloat(rawA) <= 1 ? 255 : 1)) : 255;
        return { r: rgb.r, g: rgb.g, b: rgb.b, a };
      }
    }
    return null;
  }

  function rgbToHsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    let h = 0, s = 0, l = (max + min) / 2;

    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      switch (max) {
        case r: h = (g - b) / d + (g < b ? 6 : 0); break;
        case g: h = (b - r) / d + 2; break;
        case b: h = (r - g) / d + 4; break;
      }
      h /= 6;
    }
    return { h: h * 360, s, l };
  }

  function hslToRgb(h, s, l) {
    h = (h % 360 + 360) % 360 / 360;
    let r, g, b;
    if (s === 0) {
      r = g = b = l;
    } else {
      const hue2rgb = (p, q, t) => {
        if (t < 0) t += 1;
        if (t > 1) t -= 1;
        if (t < 1/6) return p + (q - p) * 6 * t;
        if (t < 1/2) return q;
        if (t < 2/3) return p + (q - p) * (2/3 - t) * 6;
        return p;
      };
      const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
      const p = 2 * l - q;
      r = hue2rgb(p, q, h + 1/3);
      g = hue2rgb(p, q, h);
      b = hue2rgb(p, q, h - 1/3);
    }
    return {
      r: Math.round(r * 255),
      g: Math.round(g * 255),
      b: Math.round(b * 255)
    };
  }

  // 1.5 真感知等距色彩空間轉換 (Björn Ottosson sRGB <-> Linear <-> Oklab <-> OKLCH + 色度壓縮)
  function srgbToLinear(c) {
    const v = c / 255.0;
    return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  }

  function linearToSrgbByte(v) {
    const clamped = Math.max(0, Math.min(1, v));
    const s = clamped <= 0.0031308 ? 12.92 * clamped : 1.055 * Math.pow(clamped, 1.0 / 2.4) - 0.055;
    return Math.round(Math.max(0, Math.min(1, s)) * 255);
  }

  function rgbToOklab(r, g, b) {
    const lr = srgbToLinear(r), lg = srgbToLinear(g), lb = srgbToLinear(b);
    const l = Math.cbrt(0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb);
    const m = Math.cbrt(0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb);
    const s = Math.cbrt(0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb);
    return {
      L: 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
      a: 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
      b: 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    };
  }

  function oklabToLinearRgb(L, a, b) {
    const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
    const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
    const s_ = L - 0.0894841775 * a - 1.2914855480 * b;
    const l = l_ * l_ * l_, m = m_ * m_ * m_, s = s_ * s_ * s_;
    return {
      r: +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      g: -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      b: -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    };
  }

  function rgbToOklch(r, g, b) {
    const lab = rgbToOklab(r, g, b);
    const C = Math.sqrt(lab.a * lab.a + lab.b * lab.b);
    let h = Math.atan2(lab.b, lab.a) * (180.0 / Math.PI);
    if (h < 0) h += 360.0;
    return { L: lab.L, C, h };
  }

  function oklchToRgb(L, C, h) {
    const rad = (h * Math.PI) / 180.0;
    const cosH = Math.cos(rad), sinH = Math.sin(rad);
    // 二分色度壓縮 (MINDE-style Gamut Mapping)：色相不偏移，僅平滑收斂色度至 sRGB 邊界
    let lo = 0.0, hi = Math.max(0.0, C), best = oklabToLinearRgb(L, hi * cosH, hi * sinH);
    const inGamut = (rgb) => rgb.r >= -1e-4 && rgb.r <= 1.0001 && rgb.g >= -1e-4 && rgb.g <= 1.0001 && rgb.b >= -1e-4 && rgb.b <= 1.0001;
    if (!inGamut(best)) {
      for (let iter = 0; iter < 10; iter++) {
        const mid = 0.5 * (lo + hi);
        const cand = oklabToLinearRgb(L, mid * cosH, mid * sinH);
        if (inGamut(cand)) { lo = mid; best = cand; } else { hi = mid; }
      }
      best = oklabToLinearRgb(L, lo * cosH, lo * sinH);
    }
    return {
      r: linearToSrgbByte(best.r),
      g: linearToSrgbByte(best.g),
      b: linearToSrgbByte(best.b)
    };
  }

  config.rgbToOklch = rgbToOklch;
  config.oklchToRgb = oklchToRgb;

  // 2. 核心重塑函數：真 OKLCH 感知等距色度夾持與明度分層景深重映射 (v3.0 True OKLCH + Edition B++ Darkroom)
  function transformColorForAmbient(r, g, b, a, isBackground) {
    if (!config.enabled) return { r, g, b, a };

    const lch = rgbToOklch(r, g, b);

    // Edition B++ 瑞士暗房模式：Obsidian Void #050507 底色 + Leica 低飽和微對比 + 防溢光冷磷光上限
    if (config.mode === 'darkroom_bpp') {
      const floor = Array.isArray(config.obsidianFloor) && config.obsidianFloor.length === 3 ? config.obsidianFloor : [5, 5, 7];
      const ceil = Array.isArray(config.phosphorCeiling) && config.phosphorCeiling.length === 3 ? config.phosphorCeiling : [228, 230, 232];
      const clampDarkroom = (rgb) => ({
        r: Math.max(floor[0], Math.min(ceil[0], rgb.r)),
        g: Math.max(floor[1], Math.min(ceil[1], rgb.g)),
        b: Math.max(floor[2], Math.min(ceil[2], rgb.b)),
        a
      });

      if (isBackground) {
        if (lch.L <= 0.28) {
          return { r: floor[0], g: floor[1], b: floor[2], a };
        }
        const bgL = Math.max(0.05, Math.min(0.24, 0.05 + (lch.L - 0.28) * 0.22));
        const bgC = Math.min(lch.C * 0.16, 0.014);
        return clampDarkroom(oklchToRgb(bgL, bgC, lch.h));
      }

      const contrast = typeof config.lumaContrast === 'number' ? config.lumaContrast : 1.16;
      const satScale = typeof config.darkroomSat === 'number' ? config.darkroomSat : 0.30;
      const cCap = typeof config.darkroomChromaLimit === 'number' ? config.darkroomChromaLimit : 0.036;
      const targetL = Math.max(0.04, Math.min(0.91, 0.46 + (lch.L - 0.46) * contrast));
      const targetC = Math.min(lch.C * satScale, cCap);
      return clampDarkroom(oklchToRgb(targetL, targetC, lch.h));
    }

    // 純單色暗房模式 (Leica Monochrom)
    if (config.mode === 'monochrome') {
      const floor = Array.isArray(config.obsidianFloor) && config.obsidianFloor.length === 3 ? config.obsidianFloor : [5, 5, 7];
      const ceil = Array.isArray(config.phosphorCeiling) && config.phosphorCeiling.length === 3 ? config.phosphorCeiling : [228, 230, 232];
      if (isBackground && lch.L <= 0.25) {
        return { r: floor[0], g: floor[1], b: floor[2], a };
      }
      const monoL = Math.max(config.minLightness, Math.min(config.maxLightness, lch.L));
      const monoRgb = oklchToRgb(monoL, 0.0, 0.0);
      return {
        r: Math.max(floor[0], Math.min(ceil[0], monoRgb.r)),
        g: Math.max(floor[1], Math.min(ceil[1], monoRgb.g)),
        b: Math.max(floor[2], Math.min(ceil[2], monoRgb.b)),
        a
      };
    }

    const maxChroma = isBackground ? Math.min(config.chromaLimit * 0.68, 0.055) : config.chromaLimit;
    let targetC = Math.min(lch.C, maxChroma);
    let targetL = Math.max(config.minLightness, Math.min(config.maxLightness, lch.L));
    let targetH = lch.h;

    // 若導演系統指派了調色盤 (Oklab 線性混合避免灰泥色偏)
    if (config.paletteRgb && config.paletteRgb.length > 0) {
      if (config.mode === 'snap_to_palette' || config.mode === 'clamp_and_blend') {
        const palLen = config.paletteRgb.length;
        const isShadowLayer = Boolean(isBackground || targetL < 0.45);
        const startIdx = isShadowLayer ? 0 : Math.floor(palLen / 2);
        const endIdx = isShadowLayer ? Math.max(1, Math.ceil(palLen / 2)) : palLen;

        let bestColor = config.paletteRgb[startIdx];
        let minDiff = 999;
        for (let i = startIdx; i < endIdx; i++) {
          const palLch = rgbToOklch(config.paletteRgb[i].r, config.paletteRgb[i].g, config.paletteRgb[i].b);
          const diff = Math.abs(palLch.L - targetL);
          if (diff < minDiff) {
            minDiff = diff;
            bestColor = config.paletteRgb[i];
          }
        }

        if (config.mode === 'snap_to_palette') {
          return { r: bestColor.r, g: bestColor.g, b: bestColor.b, a };
        } else {
          const ratio = isBackground ? 0.68 : (isShadowLayer ? 0.62 : 0.48);
          const labSrc = rgbToOklab(r, g, b);
          const labPal = rgbToOklab(bestColor.r, bestColor.g, bestColor.b);
          const mixL = Math.max(config.minLightness, Math.min(config.maxLightness, labSrc.L * (1 - ratio) + labPal.L * ratio));
          const mixA = labSrc.a * (1 - ratio) + labPal.a * ratio;
          const mixB = labSrc.b * (1 - ratio) + labPal.b * ratio;
          const mixC = Math.min(Math.sqrt(mixA * mixA + mixB * mixB), maxChroma);
          let mixH = Math.atan2(mixB, mixA) * (180.0 / Math.PI);
          if (mixH < 0) mixH += 360.0;
          const clamped = oklchToRgb(mixL, mixC, mixH);
          return { r: clamped.r, g: clamped.g, b: clamped.b, a };
        }
      }
    }

    // 若設定了目標色相微漂移 (最短弧角插值)
    if (config.targetHue !== null) {
      let diffH = ((config.targetHue - targetH + 540) % 360) - 180;
      targetH = (targetH + diffH * 0.6 + 360) % 360;
    }

    const clampedRgb = oklchToRgb(targetL, targetC, targetH);
    return { r: clampedRgb.r, g: clampedRgb.g, b: clampedRgb.b, a };
  }

  config.transformColorForAmbient = transformColorForAmbient;

  // 3. Monkey-Patching p5.js 色彩 API（支援 RGB 與 HSB / HSL 模式無損攔截）
  function patchP5ColorAPI() {
    if (typeof p5 === 'undefined' || !p5.prototype) return;

    const _origColor = p5.prototype.color;
    const _origFill = p5.prototype.fill;
    const _origStroke = p5.prototype.stroke;
    const _origBackground = p5.prototype.background;

    function resolveAndTransformP5Color(ctx, args, isBackground) {
      if (_origColor) {
        try {
          const c = _origColor.apply(ctx, args);
          if (c && Array.isArray(c.levels) && c.levels.length >= 3) {
            const trans = transformColorForAmbient(c.levels[0], c.levels[1], c.levels[2], c.levels[3] !== undefined ? c.levels[3] : 255, isBackground);
            c.levels[0] = trans.r;
            c.levels[1] = trans.g;
            c.levels[2] = trans.b;
            if (Array.isArray(c._array) && c._array.length >= 3) {
              c._array[0] = trans.r / 255;
              c._array[1] = trans.g / 255;
              c._array[2] = trans.b / 255;
            }
            if ('hsba' in c) c.hsba = null;
            if ('hsla' in c) c.hsla = null;
            return { p5Color: c, trans };
          }
        } catch (e) {}
      }
      const parsed = parseRgbFromArgs(args);
      if (parsed) {
        const trans = transformColorForAmbient(parsed.r, parsed.g, parsed.b, parsed.a, isBackground);
        return { p5Color: null, trans };
      }
      return null;
    }

    p5.prototype.fill = function(...args) {
      if (!config.enabled && !window.isAmbientMode) return _origFill.apply(this, args);
      const res = resolveAndTransformP5Color(this, args, false);
      if (res) {
        if (res.p5Color) return _origFill.call(this, res.p5Color);
        return _origFill.call(this, res.trans.r, res.trans.g, res.trans.b, res.trans.a);
      }
      return _origFill.apply(this, args);
    };

    p5.prototype.stroke = function(...args) {
      if (!config.enabled && !window.isAmbientMode) return _origStroke.apply(this, args);
      const res = resolveAndTransformP5Color(this, args, false);
      if (res) {
        if (res.p5Color) return _origStroke.call(this, res.p5Color);
        return _origStroke.call(this, res.trans.r, res.trans.g, res.trans.b, res.trans.a);
      }
      return _origStroke.apply(this, args);
    };

    p5.prototype.background = function(...args) {
      if (!config.enabled && !window.isAmbientMode) return _origBackground.apply(this, args);
      const res = resolveAndTransformP5Color(this, args, true);
      if (res) {
        if (res.p5Color) return _origBackground.call(this, res.p5Color);
        return _origBackground.call(this, res.trans.r, res.trans.g, res.trans.b, res.trans.a);
      }
      return _origBackground.apply(this, args);
    };

    p5.prototype.color = function(...args) {
      if (!config.enabled && !window.isAmbientMode) return _origColor.apply(this, args);
      const res = resolveAndTransformP5Color(this, args, false);
      if (res) {
        if (res.p5Color) return res.p5Color;
        return _origColor.call(this, res.trans.r, res.trans.g, res.trans.b, res.trans.a);
      }
      return _origColor.apply(this, args);
    };
  }

  // 4. Monkey-Patching Canvas 2D API (守護非 p5.js 或混合原生 Canvas 繪圖、漸層與陰影發光)
  function patchCanvas2DAPI() {
    if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype) {
      ['fillStyle', 'strokeStyle', 'shadowColor'].forEach(propName => {
        const desc = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, propName);
        if (desc && desc.set) {
          const _origSet = desc.set;
          Object.defineProperty(CanvasRenderingContext2D.prototype, propName, {
            set: function(val) {
              if ((config.enabled || window.isAmbientMode) && typeof val === 'string') {
                const parsed = parseCssColor(val);
                if (parsed) {
                  const trans = transformColorForAmbient(parsed.r, parsed.g, parsed.b, parsed.a, false);
                  val = `rgba(${trans.r}, ${trans.g}, ${trans.b}, ${(trans.a / 255).toFixed(3)})`;
                }
              }
              return _origSet.call(this, val);
            },
            get: desc.get,
            configurable: true
          });
        }
      });
    }

    if (typeof CanvasGradient !== 'undefined' && CanvasGradient.prototype && CanvasGradient.prototype.addColorStop) {
      const _origAddColorStop = CanvasGradient.prototype.addColorStop;
      CanvasGradient.prototype.addColorStop = function(offset, colorStr) {
        if ((config.enabled || window.isAmbientMode) && typeof colorStr === 'string') {
          const parsed = parseCssColor(colorStr);
          if (parsed) {
            const trans = transformColorForAmbient(parsed.r, parsed.g, parsed.b, parsed.a, false);
            colorStr = `rgba(${trans.r}, ${trans.g}, ${trans.b}, ${(trans.a / 255).toFixed(3)})`;
          }
        }
        return _origAddColorStop.call(this, offset, colorStr);
      };
    }
  }

  // 5. 對外介面：供 Qt Python 或導演系統隨時呼叫
  window.setAmbientColorOverride = function(opts) {
    if (!opts) return;
    if (typeof opts.enabled === 'boolean') config.enabled = opts.enabled;
    if (typeof opts.maxSaturation === 'number') config.maxSaturation = opts.maxSaturation;
    if (typeof opts.chromaLimit === 'number') config.chromaLimit = opts.chromaLimit;
    if (typeof opts.maxLightness === 'number') config.maxLightness = opts.maxLightness;
    if (typeof opts.minLightness === 'number') config.minLightness = opts.minLightness;
    if (typeof opts.mode === 'string') config.mode = opts.mode;
    if (typeof opts.targetHue === 'number') config.targetHue = opts.targetHue;
    if (typeof opts.blendRatio === 'number') config.blendRatio = opts.blendRatio;
    if (typeof opts.darkroomSat === 'number') config.darkroomSat = opts.darkroomSat;
    if (typeof opts.darkroomChromaLimit === 'number') config.darkroomChromaLimit = opts.darkroomChromaLimit;
    if (typeof opts.lumaContrast === 'number') config.lumaContrast = opts.lumaContrast;
    if (Array.isArray(opts.obsidianFloor) && opts.obsidianFloor.length === 3) config.obsidianFloor = opts.obsidianFloor;
    if (Array.isArray(opts.phosphorCeiling) && opts.phosphorCeiling.length === 3) config.phosphorCeiling = opts.phosphorCeiling;

    if (Array.isArray(opts.palette)) {
      config.palette = opts.palette;
      config.paletteRgb = opts.palette.map(c => {
        const rgb = parseCssColor(c) || { r: 120, g: 140, b: 160, a: 255 };
        return {
          ...rgb,
          hsl: rgbToHsl(rgb.r, rgb.g, rgb.b)
        };
      });
    }
  };

  // 立即掛載補丁
  patchP5ColorAPI();
  patchCanvas2DAPI();

  // 若 DOM 載入時 p5 尚未初始化，再次嘗試掛載
  if (typeof document !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
      patchP5ColorAPI();
      patchCanvas2DAPI();
    });
  }
})(typeof window !== 'undefined' ? window : this);
