/* Copyright 2026 Peppy Player - VU Meter Image Cache & Pre-fetcher */

var VuMeterCache = (function () {
    const cache = new Map(); // "folder/meterName" -> { key, name, config, bgr, indicator, fgr, ready }

    function loadImage(src) {
        return new Promise((resolve) => {
            if (!src) {
                resolve(null);
                return;
            }
            const img = new Image();
            img.onload = async () => {
                if (img.decode) {
                    try { await img.decode(); } catch (e) {}
                }
                resolve(img);
            };
            img.onerror = () => resolve(null);
            img.src = src;
        });
    }

    async function getSkin(folder, meterObj) {
        if (!meterObj || !meterObj.name || !meterObj.config) {
            return null;
        }
        const key = `${folder}/${meterObj.name}`;
        if (cache.has(key)) {
            return cache.get(key);
        }

        const cfg = meterObj.config;
        const baseUrl = `/screensaver/plugin/peppymeter/images/${encodeURIComponent(folder)}/`;

        const entry = {
            key,
            name: meterObj.name,
            config: cfg,
            bgr: null,
            indicator: null,
            fgr: null,
            ready: false
        };
        cache.set(key, entry);

        const [bgr, indicator, fgr] = await Promise.all([
            loadImage(cfg["bgr.filename"] ? baseUrl + encodeURIComponent(cfg["bgr.filename"]) : null),
            loadImage(cfg["indicator.filename"] ? baseUrl + encodeURIComponent(cfg["indicator.filename"]) : null),
            loadImage(cfg["fgr.filename"] ? baseUrl + encodeURIComponent(cfg["fgr.filename"]) : null)
        ]);

        entry.bgr = bgr;
        entry.indicator = indicator;
        entry.fgr = fgr;
        entry.ready = Boolean(bgr && indicator);
        return entry;
    }

    function prefetch(folder, meterObj) {
        if (!meterObj) {
            return;
        }
        const run = () => getSkin(folder, meterObj);
        if (window.requestIdleCallback) {
            requestIdleCallback(run);
        } else {
            setTimeout(run, 200);
        }
    }

    return { getSkin, prefetch };
})();
