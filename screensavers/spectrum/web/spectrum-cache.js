/* Copyright 2026 Peppy Player - Spectrum Image Cache & Pre-fetcher */

var SpectrumCache = (function () {
    const cache = new Map();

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

    function scaleToCanvas(img, w, h) {
        if (!img || !w || !h) return img;
        if (img.width === w && img.height === h) return img;
        const off = document.createElement("canvas");
        off.width = w;
        off.height = h;
        const octx = off.getContext("2d");
        octx.drawImage(img, 0, 0, w, h);
        return off;
    }

    async function getSkin(folder, specObj) {
        if (!specObj || specObj.index === undefined || !specObj.config) {
            return null;
        }
        const key = `${folder}/${specObj.index}`;
        if (cache.has(key)) {
            return cache.get(key);
        }

        const cfg = specObj.config;
        const baseUrl = `/screensaver/plugin/spectrum/images/${encodeURIComponent(folder)}/`;
        const entry = {
            key,
            index: specObj.index,
            config: cfg,
            bgr: null,
            bar: null,
            reflection: null,
            fgr: null,
            ready: false
        };
        cache.set(key, entry);

        const needBgr = cfg["bgr.type"] === "image" || cfg["bgr.type"] === "image.extended";
        const needBar = cfg["bar.type"] === "image" || cfg["bar.type"] === "image.extended";
        const needRef = cfg["reflection.type"] === "image" || cfg["reflection.type"] === "image.extended";

        const [bgr, rawBar, rawRef, fgr] = await Promise.all([
            needBgr && cfg["bgr.filename"] ? loadImage(baseUrl + encodeURIComponent(cfg["bgr.filename"])) : null,
            needBar && cfg["bar.filename"] ? loadImage(baseUrl + encodeURIComponent(cfg["bar.filename"])) : null,
            needRef && cfg["reflection.filename"] ? loadImage(baseUrl + encodeURIComponent(cfg["reflection.filename"])) : null,
            cfg["fgr.filename"] ? loadImage(baseUrl + encodeURIComponent(cfg["fgr.filename"])) : null
        ]);

        const barW = cfg["bar.width"];
        const barH = cfg["bar.height"];

        entry.bgr = bgr;
        entry.bar = scaleToCanvas(rawBar, barW, barH);
        entry.reflection = scaleToCanvas(rawRef, barW, barH);
        entry.fgr = fgr;
        entry.ready = (!needBgr || Boolean(bgr)) && (!needBar || Boolean(rawBar));
        return entry;
    }

    function prefetch(folder, specObj) {
        if (!specObj) {
            return;
        }
        const run = () => getSkin(folder, specObj);
        if (window.requestIdleCallback) {
            requestIdleCallback(run);
        } else {
            setTimeout(run, 200);
        }
    }

    return { getSkin, prefetch };
})();
