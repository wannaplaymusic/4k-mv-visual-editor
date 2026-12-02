/**
 * VisualStudio Pro Universal Audio-Reactive Bridge
 * 兼容專案中 1496 個模組的所有音訊聯覺變數
 */

(function() {
    window.isBeat = false;
    window.beatEnergy = 0.5;
    window.audioLow = 0.5;
    window.audioMid = 0.5;
    window.audioHigh = 0.5;
    window.sub_bass = 0.5;
    window.bass = 0.5;
    window.mid = 0.5;
    window.high = 0.5;
    // 4-Stem 獨立神經/物理音軌
    window.drums = 0.5;
    window.vocals = 0.5;
    window.stem_bass = 0.5;
    window.other = 0.5;
    // OKLCH 感知均勻色彩與五度圈
    window.chordHue = 180;
    window.currentChordColor = '#0ea5e9';
    window.oklchPrimary = '#38bdf8';
    window.oklchAccent = '#f43f5e';
    window.stereoWidth = 0.5;
    window.live_centroid = 1000;
    window.simulatedMouseX = 540;

    // 通用音訊參數代理 (Universal Audio Proxy) - 使用 ?? 防止 0.0 被 falsy 跳回 0.5
    window.audioParams = new Proxy({}, {
        get: function(target, prop) {
            if (prop === 'bass' || prop === 'sub_bass' || prop === 'low') return window.sub_bass ?? window.bass ?? 0.5;
            if (prop === 'mid' || prop === 'voice' || prop === 'vocal') return window.vocals ?? window.mid ?? 0.5;
            if (prop === 'high' || prop === 'treble') return window.high ?? 0.5;
            if (prop === 'drums' || prop === 'drum' || prop === 'perc') return window.drums ?? 0.5;
            if (prop === 'vocals' || prop === 'lead') return window.vocals ?? window.mid ?? 0.5;
            if (prop === 'other' || prop === 'ambient') return window.other ?? 0.5;
            if (prop === 'beat' || prop === 'isBeat') return window.isBeat ?? false;
            if (prop === 'energy' || prop === 'beatEnergy') return window.beatEnergy ?? 0.5;
            if (prop === 'chordColor' || prop === 'chordHex') return window.currentChordColor ?? window.oklchPrimary ?? '#0ea5e9';
            if (prop === 'oklchPrimary') return window.oklchPrimary ?? '#38bdf8';
            if (prop === 'oklchAccent') return window.oklchAccent ?? '#f43f5e';
            if (prop === 'chordHue') return window.chordHue ?? 180;
            return target[prop] ?? 0.5;
        }
    });

    // 一歐元自適應濾波器 (One Euro Filter, Casiez et al. CHI 2012)
    class OneEuroFilter {
        constructor(minCutoff = 1.0, beta = 0.08, dCutoff = 1.0) {
            this.minCutoff = minCutoff;
            this.beta = beta;
            this.dCutoff = dCutoff;
            this.xPrev = null;
            this.dxPrev = 0.0;
            this.tPrev = null;
        }
        _alpha(cutoff, dt) {
            const tau = 1.0 / (2.0 * Math.PI * Math.max(1e-6, cutoff));
            return 1.0 / (1.0 + tau / Math.max(1e-6, dt));
        }
        filter(x, dt = 1.0 / 60.0) {
            const safeDt = Math.max(1e-4, dt);
            if (this.xPrev === null) {
                this.xPrev = x;
                this.dxPrev = 0.0;
                return x;
            }
            const dx = (x - this.xPrev) / safeDt;
            const aD = this._alpha(this.dCutoff, safeDt);
            const dxHat = aD * dx + (1.0 - aD) * this.dxPrev;
            const cutoff = this.minCutoff + this.beta * Math.abs(dxHat);
            const a = this._alpha(cutoff, safeDt);
            const xHat = a * x + (1.0 - a) * this.xPrev;
            this.xPrev = xHat;
            this.dxPrev = dxHat;
            return xHat;
        }
    }
    window.OneEuroFilter = OneEuroFilter;

    // 形態動力學 (Morphodynamics) 遙測與安全底限
    window.morphodynamics = {
        smoothness: 0.65,
        continuity: 0.65,
        symmetry: 0.5,
        convergence: 0.5,
        spectralSpread: 0.3,
        safetyFloor: 0.2
    };

    // 心理聲學與非線性控制因子遙測 (Psychoacoustics & Director Pivots)
    window.psychoacoustics = {
        tristimulus: [0.5, 0.3, 0.2],
        oddToEvenRatio: 1.0,
        inharmonicity: 0.0,
        roughness: 0.0,
        hcdf: 0.0,
        tonnetz6D: [0, 0, 0, 0, 0, 0],
        hpcpEntropy: 0.3,
        midRms: 0.5,
        sideRms: 0.2,
        phaseCoherence: 1.0,
        logAttackTime: -1.0,
        rqaEntropy: 0.3,
        loopStability: 0.5,
        directorState: 'CALM_FLOW'
    };

    // 雙向延遲極性補償環形緩衝 (處理無線/藍牙監聽導致畫面搶跑 Inverted Latency Polarity)
    let _syncOffsetMs = 0.0;
    const _syncQueue = [];
    window.setAudioSyncOffsetMs = function(ms) {
        _syncOffsetMs = Math.max(0.0, Math.min(500.0, Number(ms) || 0.0));
        if (_syncOffsetMs === 0.0) _syncQueue.length = 0;
    };
    window.getAudioSyncOffsetMs = function() {
        return _syncOffsetMs;
    };

    const _euroFilters = {
        sub_bass: new OneEuroFilter(1.2, 0.12),
        bass: new OneEuroFilter(1.2, 0.12),
        mid: new OneEuroFilter(1.0, 0.08),
        high: new OneEuroFilter(1.4, 0.14)
    };
    let _lastTelemetryTs = (typeof performance !== 'undefined') ? performance.now() : Date.now();

    window.getSafeAudioFloor = function(val, floor = 0.2) {
        const v = Math.max(0.0, Math.min(1.0, Number(val ?? 0.0)));
        const f = Math.max(0.0, Math.min(0.95, Number(floor)));
        return f + (1.0 - f) * v;
    };

    // 提供給 Python 調用的即時聲學特徵更新函數
    window.updateAudioTelemetry = function(rawData) {
        if (!rawData) return;
        const nowTs = (typeof performance !== 'undefined') ? performance.now() : Date.now();
        const dt = Math.min(0.1, Math.max(0.001, (nowTs - _lastTelemetryTs) / 1000.0));
        _lastTelemetryTs = nowTs;

        // 若啟用正毫秒延遲補償，自環形緩衝提取對應歷史幀
        let data = rawData;
        if (_syncOffsetMs > 0.0) {
            _syncQueue.push({ ts: nowTs, payload: rawData });
            if (_syncQueue.length > 256) _syncQueue.shift();
            const targetTs = nowTs - _syncOffsetMs;
            let chosen = _syncQueue[0].payload;
            for (let i = 0; i < _syncQueue.length; i++) {
                if (_syncQueue[i].ts <= targetTs) chosen = _syncQueue[i].payload;
                else break;
            }
            data = chosen;
        }

        const useOneEuro = data.use_one_euro !== false;
        if (typeof data.sub_bass !== 'undefined') {
            window.sub_bass = useOneEuro ? _euroFilters.sub_bass.filter(data.sub_bass, dt) : data.sub_bass;
        }
        if (typeof data.bass !== 'undefined') {
            window.bass = useOneEuro ? _euroFilters.bass.filter(data.bass, dt) : data.bass;
        }
        if (typeof data.mid !== 'undefined') {
            window.mid = useOneEuro ? _euroFilters.mid.filter(data.mid, dt) : data.mid;
        }
        if (typeof data.high !== 'undefined') {
            window.high = useOneEuro ? _euroFilters.high.filter(data.high, dt) : data.high;
        }
        // 4-Stem 注入
        window.drums = (typeof data.drums !== 'undefined') ? data.drums : window.drums;
        window.vocals = (typeof data.vocals !== 'undefined') ? data.vocals : window.vocals;
        window.stem_bass = (typeof data.stem_bass !== 'undefined') ? data.stem_bass : window.stem_bass;
        window.other = (typeof data.other !== 'undefined') ? data.other : window.other;
        window.isBeat = Boolean(data.is_beat);
        window.beatEnergy = (typeof data.drums !== 'undefined') ? (data.drums * 0.6 + (data.bass ?? 0.5) * 0.4) : (data.bass ?? 0.5);
        window.chordHue = (typeof data.chord_hue !== 'undefined') ? data.chord_hue : window.chordHue;
        window.currentChordColor = data.chord_color || window.currentChordColor;
        window.oklchPrimary = data.oklch_primary || window.oklchPrimary;
        window.oklchAccent = data.oklch_accent || window.oklchAccent;
        if (typeof data.stereo_width !== 'undefined') window.stereoWidth = data.stereo_width;
        if (typeof data.centroid !== 'undefined') window.live_centroid = data.centroid;
        // 形態動力學 (Morphodynamics) 注入
        if (typeof data.u_smoothness !== 'undefined') window.morphodynamics.smoothness = data.u_smoothness;
        if (typeof data.u_continuity !== 'undefined') window.morphodynamics.continuity = data.u_continuity;
        if (typeof data.u_symmetry !== 'undefined') window.morphodynamics.symmetry = data.u_symmetry;
        if (typeof data.u_convergence !== 'undefined') window.morphodynamics.convergence = data.u_convergence;
        if (typeof data.spectral_spread !== 'undefined') window.morphodynamics.spectralSpread = data.spectral_spread;
        // 心理聲學與導演支點注入
        if (typeof data.tristimulus_1 !== 'undefined') {
            window.psychoacoustics.tristimulus = [data.tristimulus_1, data.tristimulus_2 ?? 0, data.tristimulus_3 ?? 0];
        }
        if (typeof data.odd_to_even_ratio !== 'undefined') window.psychoacoustics.oddToEvenRatio = data.odd_to_even_ratio;
        if (typeof data.inharmonicity !== 'undefined') window.psychoacoustics.inharmonicity = data.inharmonicity;
        if (typeof data.roughness_norm !== 'undefined') window.psychoacoustics.roughness = data.roughness_norm;
        if (typeof data.hcdf !== 'undefined') window.psychoacoustics.hcdf = data.hcdf;
        if (Array.isArray(data.tonnetz_6d)) window.psychoacoustics.tonnetz6D = data.tonnetz_6d;
        if (typeof data.hpcp_entropy !== 'undefined') window.psychoacoustics.hpcpEntropy = data.hpcp_entropy;
        if (typeof data.mid_rms !== 'undefined') window.psychoacoustics.midRms = data.mid_rms;
        if (typeof data.side_rms !== 'undefined') window.psychoacoustics.sideRms = data.side_rms;
        if (typeof data.phase_coherence !== 'undefined') window.psychoacoustics.phaseCoherence = data.phase_coherence;
        if (typeof data.log_attack_time !== 'undefined') window.psychoacoustics.logAttackTime = data.log_attack_time;
        if (typeof data.rqa_entropy !== 'undefined') window.psychoacoustics.rqaEntropy = data.rqa_entropy;
        if (typeof data.loop_stability !== 'undefined') window.psychoacoustics.loopStability = data.loop_stability;
        if (typeof data.director_state !== 'undefined') window.psychoacoustics.directorState = data.director_state;

        window.audioLow = window.sub_bass;
        window.audioMid = window.mid;
        window.audioHigh = window.high;
        window.simulatedMouseX = (window.sub_bass ?? 0.5) * (window.innerWidth || 1080);

        // 轉發給 Studio Rack 三大引擎的 onAudioFrame 生命週期鉤子
        if (typeof window.onAudioFrame === 'function') {
            window.onAudioFrame(window.bass, window.mid, window.high, window.beatEnergy, window.isBeat ? 1.0 : 0.0);
        }
    };

    // AST 熱修補支援函數
    window.updateVisualParam = function(paramName, paramVal) {
        window[paramName] = paramVal;
    };

    // 輔助聯覺函數
    window.getHarmonicColor = function(offsetDeg, alpha) {
        offsetDeg = offsetDeg ?? 0;
        alpha = (typeof alpha !== 'undefined') ? alpha : 1.0;
        let h = ((window.chordHue ?? 0) + offsetDeg) % 360;
        return `hsla(${Math.round(h)}, 80%, 55%, ${alpha})`;
    };

    window.getAudioPulse = function(scale) {
        scale = (typeof scale !== 'undefined') ? scale : 1.0;
        return 1.0 + (window.sub_bass ?? 0.5) * 0.4 * scale + (window.isBeat ? 0.3 * scale : 0.0);
    };

    // 重拍手動觸發
    let _beatTimeoutId = null;
    window.triggerBeat = function() {
        window.isBeat = true;
        window.sub_bass = 1.0;
        window.bass = 1.0;
        if (_beatTimeoutId !== null) clearTimeout(_beatTimeoutId);
        _beatTimeoutId = setTimeout(function() {
            window.isBeat = false;
            _beatTimeoutId = null;
        }, 120);
    };

    console.log("[AudioBridge] Universal Audio-Reactive Bridge Initialized.");
})();
