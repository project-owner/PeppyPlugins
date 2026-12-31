/* Copyright 2026 Peppy Player - VU Meter Canvas Lifecycle Controller */

var VuMeterCanvas = (function () {
    let activeSkin = null;
    let canvas = null;
    let ctx = null;
    let rafId = null;
    let isRunning = false;
    let targetContainer = null;

    let targetLeft = 0, targetRight = 0, targetMono = 0;
    let currentLeft = 0, currentRight = 0, currentMono = 0;

    function isHostActive() {
        if (targetContainer) {
            return Boolean(targetContainer.isConnected && targetContainer.offsetParent !== null);
        }
        return typeof isScreensaverRunning === "function" && isScreensaverRunning();
    }

    async function setMeterConfig(payload) {
        if (!payload || !payload.current) {
            return;
        }
        ensureCanvas(payload.width, payload.height);

        const skin = await VuMeterCache.getSkin(payload.folder, payload.current);
        if (skin && skin.ready) {
            activeSkin = skin;
            if (isHostActive() && !isRunning) {
                start();
            }
            if (isRunning && canvas) {
                canvas.style.display = "block";
                syncCanvasPosition();
            }
        }

        VuMeterCache.prefetch(payload.folder, payload.next);
    }

    function ensureCanvas(width, height) {
        if (!canvas) {
            canvas = document.createElement("canvas");
            canvas.id = "vumeter-canvas";
            canvas.style.pointerEvents = "none";
            canvas.style.display = "none";
            ctx = canvas.getContext("2d");
        }

        if (targetContainer) {
            const w = width || targetContainer.clientWidth || 800;
            const h = height || targetContainer.clientHeight || 480;
            if (canvas.width !== w || canvas.height !== h) {
                canvas.width = w;
                canvas.height = h;
            }
            if (canvas.parentNode !== targetContainer) {
                targetContainer.appendChild(canvas);
            }
            syncCanvasPosition();
            return canvas;
        }

        const panel = document.getElementById("panel");
        if (!panel) {
            return null;
        }
        const w = width || parseInt(panel.getAttribute("width"), 10) || 800;
        const h = height || parseInt(panel.getAttribute("height"), 10) || 480;

        if (canvas.parentNode !== document.body) {
            document.body.appendChild(canvas);
        }
        if (canvas.width !== w || canvas.height !== h) {
            canvas.width = w;
            canvas.height = h;
        }
        syncCanvasPosition();
        return canvas;
    }

    function syncCanvasPosition() {
        if (!canvas) {
            return;
        }

        if (targetContainer) {
            canvas.style.position = "relative";
            canvas.style.left = "0px";
            canvas.style.top = "0px";
            canvas.style.width = "100%";
            canvas.style.height = "100%";
            canvas.style.zIndex = "10";
            return;
        }

        const screen = document.getElementById("screen");
        const panel = document.getElementById("panel");
        if (!panel) {
            return;
        }
        const screenRect = screen ? screen.getBoundingClientRect() : { left: 0, top: 0 };
        const px = parseFloat(panel.getAttribute("x")) || 0;
        const py = parseFloat(panel.getAttribute("y")) || 0;
        const pw = parseFloat(panel.getAttribute("width")) || canvas.width;
        const ph = parseFloat(panel.getAttribute("height")) || canvas.height;

        canvas.style.position = "absolute";
        canvas.style.zIndex = "100";
        canvas.style.left = (screenRect.left + px) + "px";
        canvas.style.top = (screenRect.top + py) + "px";
        canvas.style.width = pw + "px";
        canvas.style.height = ph + "px";
    }

    function attachTo(containerEl) {
        targetContainer = containerEl || null;
        if (targetContainer) {
            ensureCanvas();
            if (activeSkin && activeSkin.ready && !isRunning) {
                start();
            } else if (canvas && isRunning) {
                canvas.style.display = "block";
                syncCanvasPosition();
            }
        }
    }

    function detach() {
        targetContainer = null;
        stop();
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
        renderLoop();
    }

    function stop() {
        isRunning = false;
        activeSkin = null;
        targetLeft = targetRight = targetMono = 0;
        currentLeft = currentRight = currentMono = 0;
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

    function updateLevels(data) {
        if (typeof data.left === "number") targetLeft = Math.max(0, Math.min(100, data.left));
        if (typeof data.right === "number") targetRight = Math.max(0, Math.min(100, data.right));
        if (typeof data.mono === "number") targetMono = Math.max(0, Math.min(100, data.mono));
    }

    function hasActiveSkin() {
        return Boolean(activeSkin && activeSkin.ready);
    }

    function renderLoop() {
        if (!isRunning) {
            return;
        }
        if (activeSkin && activeSkin.ready && ctx) {
            if (!targetContainer) {
                const overlay = document.getElementById("overlay");
                if (overlay && overlay.getAttribute("fill-opacity") !== "0") {
                    overlay.setAttribute("fill-opacity", "0");
                }
            }

            currentLeft += (targetLeft - currentLeft) * 0.45;
            currentRight += (targetRight - currentRight) * 0.45;
            currentMono += (targetMono - currentMono) * 0.45;

            VuMeterDraw.drawFrame(ctx, canvas, activeSkin, currentLeft, currentRight, currentMono);
        }
        rafId = requestAnimationFrame(renderLoop);
    }

    return {
        setMeterConfig,
        updateLevels,
        start,
        stop,
        syncCanvasPosition,
        hasActiveSkin,
        attachTo,
        detach
    };
})();

if (window.PeppyScreensavers) {
    window.PeppyScreensavers.register("peppymeter", {
        start: function () {
            VuMeterCanvas.start();
        },
        stop: function () {
            VuMeterCanvas.stop();
        },
        syncCanvasPosition: function () {
            VuMeterCanvas.syncCanvasPosition();
        },
        onMessage: function (d) {
            if (!d || !d.command) {
                return false;
            }
            if (d.command === "vumeter_config") {
                VuMeterCanvas.setMeterConfig(d);
                return true;
            }
            if (d.command === "vumeter") {
                VuMeterCanvas.updateLevels(d);
                return true;
            }
            return false;
        }
    });
}
