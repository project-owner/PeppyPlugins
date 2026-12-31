/* Copyright 2026 Peppy Player - Spectrum Canvas 2D Drawing Engine */

var SpectrumDraw = (function () {
    function rgbaStr(c) {
        if (!c || c.length < 3) return "rgba(0,0,0,0)";
        const a = c.length >= 4 ? c[3] / 255 : 1;
        return `rgba(${c[0]},${c[1]},${c[2]},${a})`;
    }

    function createGradient(ctx, x, y, w, h, colors) {
        const grad = ctx.createLinearGradient(x, y, x, y + h);
        const n = colors.length;
        if (n === 1) {
            grad.addColorStop(0, rgbaStr(colors[0]));
            grad.addColorStop(1, rgbaStr(colors[0]));
            return grad;
        }
        for (let i = 0; i < n; i++) {
            grad.addColorStop(i / (n - 1), rgbaStr(colors[i]));
        }
        return grad;
    }

    function updateToppings(cfg, values, toppingState) {
        const barH = cfg["bar.height"];
        const originY = (cfg["origin.y"] || 0) + (cfg["spectrum.y"] || 0);
        const topH = cfg["topping.height"];
        const topStep = cfg["topping.step"];
        if (!topH || !topStep) return;

        for (let i = 0; i < values.length; i++) {
            const h = Math.max(0, Math.min(barH, values[i] || 0));
            const cY = Math.min(originY, Math.round(originY - h));

            if (toppingState[i] === undefined) {
                toppingState[i] = { y: cY, visible: false };
            } else {
                const t = toppingState[i];
                if (cY > t.y + topStep + topH) {
                    t.y += topStep;
                    t.visible = true;
                } else {
                    t.y = cY - topH - topStep;
                    t.visible = false;
                }
            }
        }
    }

    function drawBackground(ctx, canvas, skin) {
        const cfg = skin.config;
        const sx = cfg["spectrum.x"] || 0;
        const sy = cfg["spectrum.y"] || 0;
        const type = cfg["bgr.type"];

        ctx.clearRect(0, 0, canvas.width, canvas.height);

        if (type === "color" && cfg["bgr.color"]) {
            ctx.fillStyle = rgbaStr(cfg["bgr.color"]);
            ctx.fillRect(0, 0, canvas.width, canvas.height);
        } else if (type === "gradient" && cfg["bgr.gradient"]) {
            ctx.fillStyle = createGradient(ctx, 0, 0, canvas.width, canvas.height, cfg["bgr.gradient"]);
            ctx.fillRect(0, 0, canvas.width, canvas.height);
        } else if (type === "image" && skin.bgr) {
            ctx.drawImage(skin.bgr, sx, sy);
        } else if (type === "image.extended" && skin.bgr) {
            ctx.drawImage(skin.bgr, sx, sy, canvas.width, canvas.height);
        }
    }

    function drawBarShape(ctx, type, color, gradient, img, x, y, w, h, fullH, isReflection) {
        if (h <= 0) return;

        if (type === "color" && color) {
            ctx.fillStyle = rgbaStr(color);
            ctx.fillRect(x, y, w, h);
        } else if (type === "gradient" && gradient) {
            const topY = isReflection ? y : y - (fullH - h);
            ctx.fillStyle = createGradient(ctx, x, topY, w, fullH, gradient);
            ctx.fillRect(x, y, w, h);
        } else if (type === "image" && img) {
            const srcY = isReflection ? 0 : Math.max(0, img.height - h);
            const srcH = Math.min(img.height, h);
            ctx.drawImage(img, 0, srcY, img.width, srcH, x, y, w, h);
        } else if (type === "image.extended" && img) {
            const ratioY = img.height / fullH;
            const srcH = Math.max(1, h * ratioY);
            const srcY = isReflection ? 0 : Math.max(0, img.height - srcH);
            ctx.drawImage(img, 0, srcY, img.width, srcH, x, y, w, h);
        }
    }

    function drawFrame(ctx, canvas, skin, values, toppingState) {
        const cfg = skin.config;
        drawBackground(ctx, canvas, skin);

        const barW = cfg["bar.width"];
        const barH = cfg["bar.height"];
        const barGap = cfg["bar.gap"];
        const originX = (cfg["origin.x"] || 0) + (cfg["spectrum.x"] || 0);
        const originY = (cfg["origin.y"] || 0) + (cfg["spectrum.y"] || 0);
        const refType = cfg["reflection.type"];
        const refGap = cfg["reflection.gap"] || 0;
        const topH = cfg["topping.height"];

        for (let i = 0; i < values.length; i++) {
            const h = Math.max(0, Math.min(barH, values[i] || 0));
            const x = originX + i * (barW + barGap);
            const y = originY - h;

            drawBarShape(ctx, cfg["bar.type"], cfg["bar.color"], cfg["bar.gradient"], skin.bar, x, y, barW, h, barH, false);

            if (refType && h > 0) {
                drawBarShape(
                    ctx, refType, cfg["reflection.color"], cfg["reflection.gradient"],
                    skin.reflection, x, originY + refGap, barW, h, barH, true
                );
            }

            if (topH && toppingState[i] && toppingState[i].visible) {
                const topY = toppingState[i].y;
                const sliceOffset = Math.max(0, barH - (originY - topY) + 1);
                if (cfg["bar.type"] === "color" && cfg["bar.color"]) {
                    ctx.fillStyle = rgbaStr(cfg["bar.color"]);
                    ctx.fillRect(x, topY, barW, topH);
                } else if (cfg["bar.type"] === "gradient" && cfg["bar.gradient"]) {
                    ctx.fillStyle = createGradient(ctx, x, originY - barH, barW, barH, cfg["bar.gradient"]);
                    ctx.fillRect(x, topY, barW, topH);
                } else if (skin.bar) {
                    const sy = Math.max(0, Math.min(skin.bar.height - topH, sliceOffset));
                    ctx.drawImage(skin.bar, 0, sy, skin.bar.width, topH, x, topY, barW, topH);
                }
            }
        }

        if (skin.fgr) {
            ctx.drawImage(skin.fgr, cfg["spectrum.x"] || 0, cfg["spectrum.y"] || 0);
        }
    }

    return { updateToppings, drawFrame };
})();
