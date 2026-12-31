/* Copyright 2026 Peppy Player - VU Meter Canvas 2D Drawing Engine */

var VuMeterDraw = (function () {
    function isTrue(val) {
        return val === true || String(val).toLowerCase() === "true";
    }

    function drawFrame(ctx, canvas, skin, leftVol, rightVol, monoVol) {
        const cfg = skin.config;
        const meterX = cfg["meter.x"] || 0;
        const meterY = cfg["meter.y"] || 0;

        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(skin.bgr, meterX, meterY);

        if (cfg["meter.type"] === "circular") {
            drawCircularMeter(ctx, skin.indicator, cfg, meterX, meterY, leftVol, rightVol, monoVol);
        } else if (cfg["meter.type"] === "linear") {
            drawLinearMeter(ctx, skin.indicator, cfg, leftVol, rightVol, monoVol);
        }

        if (skin.fgr) {
            ctx.drawImage(skin.fgr, 0, 0);
        }
    }

    function drawCircularMeter(ctx, img, cfg, meterX, meterY, leftVol, rightVol, monoVol) {
        const dist = cfg["distance"] || 0;
        if (cfg["channels"] === 1) {
            drawNeedle(
                ctx, img,
                (cfg["mono.origin.x"] || 0) + meterX,
                (cfg["mono.origin.y"] || 0) + meterY,
                dist, cfg["start.angle"], cfg["stop.angle"], false, monoVol
            );
        } else {
            drawNeedle(
                ctx, img,
                (cfg["left.origin.x"] || 0) + meterX,
                (cfg["left.origin.y"] || 0) + meterY,
                dist,
                cfg["left.start.angle"] ?? cfg["start.angle"],
                cfg["left.stop.angle"] ?? cfg["stop.angle"],
                isTrue(cfg["left.needle.flip"]),
                leftVol
            );
            drawNeedle(
                ctx, img,
                (cfg["right.origin.x"] || 0) + meterX,
                (cfg["right.origin.y"] || 0) + meterY,
                dist,
                cfg["right.start.angle"] ?? cfg["start.angle"],
                cfg["right.stop.angle"] ?? cfg["stop.angle"],
                isTrue(cfg["right.needle.flip"]),
                rightVol
            );
        }
    }

    function drawNeedle(ctx, img, originX, originY, distance, startAngle, stopAngle, flip, volume) {
        const w = img.width;
        const h = img.height;
        const angle = startAngle + (stopAngle - startAngle) * (volume / 100.0);

        ctx.save();
        ctx.translate(originX, originY);
        ctx.rotate((-angle * Math.PI) / 180);
        if (flip) {
            ctx.scale(-1, 1);
        }
        ctx.drawImage(img, -w / 2, -(h / 2 + distance));
        ctx.restore();
    }

    function drawLinearMeter(ctx, img, cfg, leftVol, rightVol, monoVol) {
        if (cfg["channels"] === 1) {
            drawLinearChannel(ctx, img, cfg, cfg["mono.x"] || 0, cfg["mono.y"] || 0, monoVol, true, false);
        } else {
            drawLinearChannel(ctx, img, cfg, cfg["left.x"] || 0, cfg["left.y"] || 0, leftVol, true, isTrue(cfg["flip.left.x"]));
            drawLinearChannel(ctx, img, cfg, cfg["right.x"] || 0, cfg["right.y"] || 0, rightVol, false, isTrue(cfg["flip.right.x"]));
        }
    }

    function drawLinearChannel(ctx, img, cfg, originX, originY, volume, isLeft, flipX) {
        const w = img.width;
        const h = img.height;
        const posReg = cfg["position.regular"] || 0;
        const stepReg = cfg["step.width.regular"] || 0;
        const posOvr = cfg["position.overload"] || 0;
        const stepOvr = cfg["step.width.overload"] || 0;
        const totalSteps = posReg + posOvr + 1;
        const step = 100 / totalSteps;

        const n = Math.min(totalSteps - 1, Math.floor(volume / step));
        let maskLen = n <= posReg
            ? n * stepReg
            : (posReg * stepReg) + ((n - posReg) * stepOvr);
        if (maskLen <= 0) maskLen = 1;

        const dir = cfg["direction"] || "left-right";
        const single = cfg["indicator.type"] === "single";

        if (single) {
            let dx = originX, dy = originY;
            if (dir === "bottom-top") dy = originY - maskLen;
            else if (dir === "top-bottom") dy = originY + maskLen;
            else if (dir === "center-edges") dx = isLeft ? originX - maskLen : originX + maskLen;
            else if (dir === "edges-center") dx = isLeft ? originX + maskLen : originX - maskLen;
            else dx = originX + maskLen;

            drawFlippedSlice(ctx, img, 0, 0, w, h, dx, dy, flipX);
        } else {
            let sx = 0, sy = 0, sw = w, sh = h;
            let dx = originX, dy = originY;

            if (dir === "left-right") {
                sw = Math.min(w, maskLen);
            } else if (dir === "bottom-top") {
                sh = Math.min(h, maskLen);
                sy = h - sh;
                dy = originY + (h - sh);
            } else if (dir === "top-bottom") {
                sh = Math.min(h, maskLen);
            } else if (dir === "edges-center") {
                sw = Math.min(w, maskLen);
                if (!isLeft) {
                    sx = w - sw;
                    if (flipX) {
                        dx = originX - sw;
                    } else {
                        dx = originX + (w - sw);
                    }
                }
            } else if (dir === "center-edges") {
                sw = Math.min(w, maskLen);
                if (isLeft) {
                    sx = w - sw;
                    dx = originX - sw;
                }
            }

            drawFlippedSlice(ctx, img, sx, sy, sw, sh, dx, dy, flipX);
        }
    }

    function drawFlippedSlice(ctx, img, sx, sy, sw, sh, dx, dy, flipX) {
        if (!flipX) {
            ctx.drawImage(img, sx, sy, sw, sh, dx, dy, sw, sh);
            return;
        }
        // Flip the full indicator image horizontally first, then crop (sx, sy, sw, sh)
        // just like Pygame's pygame.transform.flip(img, True, False) + subsurface crop
        const w = img.width;
        const flippedSx = w - sx - sw;
        ctx.save();
        ctx.translate(dx + sw, dy);
        ctx.scale(-1, 1);
        ctx.drawImage(img, flippedSx, sy, sw, sh, 0, 0, sw, sh);
        ctx.restore();
    }

    return { drawFrame };
})();
