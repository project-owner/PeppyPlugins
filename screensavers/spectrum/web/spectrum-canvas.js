/* Copyright 2026 Peppy Player - Spectrum Canvas Lifecycle Controller */

var SpectrumCanvas = (function () {
    let activeSkin = null;
    let canvas = null;
    let ctx = null;
    let rafId = null;
    let isRunning = false;
    let dirty = false;
    let values = [];
    let toppingState = [];

    async function setSpectrumConfig(payload) {
        if (!payload || !payload.current) {
            return;
        }
        ensureCanvas(payload.width, payload.height);

        const skin = await SpectrumCache.getSkin(payload.folder, payload.current);
        if (skin && skin.ready) {
            activeSkin = skin;
            values = new Array(payload.size || 30).fill(0);
            toppingState = [];
            dirty = true;
            if (typeof isScreensaverRunning === "function" && isScreensaverRunning() && !isRunning) {
                start();
            }
            if (isRunning && canvas) {
                canvas.style.display = "block";
                syncCanvasPosition();
            }
        }

        SpectrumCache.prefetch(payload.folder, payload.next);
    }

    function ensureCanvas(width, height) {
        const panel = document.getElementById("panel");
        if (!panel) {
            return null;
        }
        const w = width || parseInt(panel.getAttribute("width"), 10) || 800;
        const h = height || parseInt(panel.getAttribute("height"), 10) || 480;

        if (!canvas) {
            canvas = document.createElement("canvas");
            canvas.id = "spectrum-canvas";
            canvas.style.position = "absolute";
            canvas.style.zIndex = "100";
            canvas.style.pointerEvents = "none";
            canvas.style.display = "none";
            document.body.appendChild(canvas);
            ctx = canvas.getContext("2d");
        }

        if (canvas.width !== w || canvas.height !== h) {
            canvas.width = w;
            canvas.height = h;
        }
        syncCanvasPosition();
        return canvas;
    }

    function syncCanvasPosition() {
        const screen = document.getElementById("screen");
        const panel = document.getElementById("panel");
        if (!canvas || !panel) {
            return;
        }
        const screenRect = screen ? screen.getBoundingClientRect() : { left: 0, top: 0 };
        const px = parseFloat(panel.getAttribute("x")) || 0;
        const py = parseFloat(panel.getAttribute("y")) || 0;
        const pw = parseFloat(panel.getAttribute("width")) || canvas.width;
        const ph = parseFloat(panel.getAttribute("height")) || canvas.height;

        canvas.style.left = (screenRect.left + px) + "px";
        canvas.style.top = (screenRect.top + py) + "px";
        canvas.style.width = pw + "px";
        canvas.style.height = ph + "px";
    }

    function start() {
        if (isRunning) {
            return;
        }
        ensureCanvas();
        if (canvas) {
            canvas.style.display = "block";
            syncCanvasPosition();
        }
        isRunning = true;
        dirty = true;
        renderLoop();
    }

    function stop() {
        isRunning = false;
        activeSkin = null;
        values = [];
        toppingState = [];
        dirty = false;
        if (rafId !== null) {
            cancelAnimationFrame(rafId);
            rafId = null;
        }
        if (canvas) {
            if (ctx) {
                ctx.clearRect(0, 0, canvas.width, canvas.height);
            }
            canvas.style.display = "none";
        }
    }

    function updateValues(data) {
        if (!Array.isArray(data.values)) {
            return;
        }
        values = data.values;
        if (activeSkin && activeSkin.ready) {
            SpectrumDraw.updateToppings(activeSkin.config, values, toppingState);
        }
        dirty = true;
    }

    function renderLoop() {
        if (!isRunning) {
            return;
        }
        if (dirty && activeSkin && activeSkin.ready && ctx) {
            const overlay = document.getElementById("overlay");
            if (overlay && overlay.getAttribute("fill-opacity") !== "0") {
                overlay.setAttribute("fill-opacity", "0");
            }
            SpectrumDraw.drawFrame(ctx, canvas, activeSkin, values, toppingState);
            dirty = false;
        }
        rafId = requestAnimationFrame(renderLoop);
    }

    return {
        setSpectrumConfig,
        updateValues,
        start,
        stop,
        syncCanvasPosition
    };
})();

if (window.PeppyScreensavers) {
    window.PeppyScreensavers.register("spectrum", {
        start: function () {
            SpectrumCanvas.start();
        },
        stop: function () {
            SpectrumCanvas.stop();
        },
        syncCanvasPosition: function () {
            SpectrumCanvas.syncCanvasPosition();
        },
        onMessage: function (d) {
            if (!d || !d.command) {
                return false;
            }
            if (d.command === "spectrum_config") {
                SpectrumCanvas.setSpectrumConfig(d);
                return true;
            }
            if (d.command === "spectrum") {
                SpectrumCanvas.updateValues(d);
                return true;
            }
            return false;
        }
    });
}
