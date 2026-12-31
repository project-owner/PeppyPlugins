/* Copyright 2016-2026 Peppy Player peppy.player@gmail.com
 *
 * This file is part of Peppy Player.
 *
 * Peppy Player is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * Peppy Player is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with Peppy Player. If not, see <http://gnu.org>.
 */

var NewsCanvas = (function () {
    // --- Pure-JS QR Code Generator (Byte Mode, EC Level L, Versions 1..10) ---
    var QR_SPECS = Array.of(
        null,
        Array.of(17, 26, 7, 1),
        Array.of(32, 44, 10, 1),
        Array.of(53, 70, 15, 1),
        Array.of(78, 100, 20, 1),
        Array.of(106, 134, 26, 1),
        Array.of(134, 172, 18, 2),
        Array.of(154, 196, 20, 2),
        Array.of(192, 242, 24, 2),
        Array.of(230, 292, 30, 2),
        Array.of(271, 346, 18, 4)
    );

    var QR_ALIGN = Array.of(
        Array.of(),
        Array.of(),
        Array.of(6, 18),
        Array.of(6, 22),
        Array.of(6, 26),
        Array.of(6, 30),
        Array.of(6, 34),
        Array.of(6, 22, 38),
        Array.of(6, 24, 42),
        Array.of(6, 26, 46),
        Array.of(6, 28, 50)
    );

    var GF_EXP = new Uint8Array(512);
    var GF_LOG = new Uint8Array(256);
    (function () {
        var x = 1;
        for (var i = 0; i < 255; i++) {
            GF_EXP[i] = x;
            GF_LOG[x] = i;
            x <<= 1;
            if (x & 0x100) {
                x ^= 0x11D;
            }
        }
        for (var j = 255; j < 512; j++) {
            GF_EXP[j] = GF_EXP[j - 255];
        }
    })();

    function gfMul(a, b) {
        return (a === 0 || b === 0) ? 0 : GF_EXP[GF_LOG[a] + GF_LOG[b]];
    }

    function rsEncode(data, ecLen) {
        var poly = Array.of(1);
        for (var i = 0; i < ecLen; i++) {
            var next = new Array(poly.length + 1).fill(0);
            var f = GF_EXP[i];
            for (var j = 0; j < poly.length; j++) {
                next[j] ^= poly[j];
                next[j + 1] ^= gfMul(poly[j], f);
            }
            poly = next;
        }
        var res = data.concat(new Array(ecLen).fill(0));
        for (var k = 0; k < data.length; k++) {
            var coef = res[k];
            if (coef !== 0) {
                for (var m = 1; m < poly.length; m++) {
                    res[k + m] ^= gfMul(poly[m], coef);
                }
            }
        }
        return res.slice(data.length);
    }

    function makeQrMatrix(text) {
        var payload = new TextEncoder().encode(text);
        var ver = 0;
        for (var v = 1; v < QR_SPECS.length; v++) {
            if (payload.length <= QR_SPECS[v][0]) {
                ver = v;
                break;
            }
        }
        if (!ver) {
            return null;
        }

        var totalCw = QR_SPECS[ver][1];
        var ecPerBlock = QR_SPECS[ver][2];
        var numBlocks = QR_SPECS[ver][3];
        var dataCwTotal = totalCw - ecPerBlock * numBlocks;

        var bits = [];
        function pushBits(val, len) {
            for (var s = len - 1; s >= 0; s--) {
                bits.push((val >> s) & 1);
            }
        }

        pushBits(4, 4);
        pushBits(payload.length, ver <= 9 ? 8 : 16);
        for (var i = 0; i < payload.length; i++) {
            pushBits(payload[i], 8);
        }
        pushBits(0, Math.min(4, dataCwTotal * 8 - bits.length));
        while (bits.length % 8 !== 0) {
            bits.push(0);
        }

        var dataBytes = [];
        for (var b = 0; b < bits.length; b += 8) {
            var byteVal = 0;
            for (var bit = 0; bit < 8; bit++) {
                byteVal |= (bits[b + bit] << (7 - bit));
            }
            dataBytes.push(byteVal);
        }
        var pads = Array.of(0xEC, 0x11);
        while (dataBytes.length < dataCwTotal) {
            dataBytes.push(pads[dataBytes.length % 2]);
        }

        var shortLen = Math.floor(dataCwTotal / numBlocks);
        var longBlocks = dataCwTotal % numBlocks;
        var blocks = [];
        var ecBlocks = [];
        var pos = 0;
        for (var bi = 0; bi < numBlocks; bi++) {
            var bLen = shortLen + (bi >= numBlocks - longBlocks ? 1 : 0);
            var blk = dataBytes.slice(pos, pos + bLen);
            pos += bLen;
            blocks.push(blk);
            ecBlocks.push(rsEncode(blk, ecPerBlock));
        }

        var cw = [];
        for (var rIdx = 0; rIdx < shortLen + (longBlocks ? 1 : 0); rIdx++) {
            for (var bIdx = 0; bIdx < blocks.length; bIdx++) {
                if (rIdx < blocks[bIdx].length) {
                    cw.push(blocks[bIdx][rIdx]);
                }
            }
        }
        for (var eIdx = 0; eIdx < ecPerBlock; eIdx++) {
            for (var ebIdx = 0; ebIdx < ecBlocks.length; ebIdx++) {
                cw.push(ecBlocks[ebIdx][eIdx]);
            }
        }

        var size = 17 + 4 * ver;
        var mod = Array.from({ length: size }, function () {
            return new Uint8Array(size);
        });
        var resv = Array.from({ length: size }, function () {
            return new Uint8Array(size);
        });

        function setM(r, c, val, fn) {
            if (r >= 0 && r < size && c >= 0 && c < size) {
                mod[r][c] = val ? 1 : 0;
                if (fn !== false) {
                    resv[r][c] = 1;
                }
            }
        }

        var finders = Array.of(
            Array.of(0, 0),
            Array.of(0, size - 7),
            Array.of(size - 7, 0)
        );
        for (var fi0 = 0; fi0 < finders.length; fi0++) {
            var pt = finders[fi0];
            for (var dr = -1; dr <= 7; dr++) {
                for (var dc = -1; dc <= 7; dc++) {
                    var inO = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
                    var inI = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
                    var onB = dr === 0 || dr === 6 || dc === 0 || dc === 6;
                    setM(pt[0] + dr, pt[1] + dc, inO && (onB || inI), true);
                }
            }
        }

        var centers = QR_ALIGN[ver];
        for (var ai = 0; ai < centers.length; ai++) {
            for (var aj = 0; aj < centers.length; aj++) {
                var ar = centers[ai];
                var ac = centers[aj];
                if (resv[ar][ac]) {
                    continue;
                }
                for (var dr2 = -2; dr2 <= 2; dr2++) {
                    for (var dc2 = -2; dc2 <= 2; dc2++) {
                        setM(ar + dr2, ac + dc2, Math.max(Math.abs(dr2), Math.abs(dc2)) !== 1, true);
                    }
                }
            }
        }

        for (var t = 8; t < size - 8; t++) {
            setM(6, t, t % 2 === 0, true);
            setM(t, 6, t % 2 === 0, true);
        }
        setM(size - 8, 8, 1, true);

        for (var f = 0; f < 9; f++) {
            if (f !== 6) {
                resv[8][f] = 1;
                resv[f][8] = 1;
            }
        }
        for (var f2 = 0; f2 < 8; f2++) {
            resv[8][size - 1 - f2] = 1;
            resv[size - 1 - f2][8] = 1;
        }
        if (ver >= 7) {
            for (var vi = 0; vi < 6; vi++) {
                for (var vj = 0; vj < 3; vj++) {
                    resv[size - 11 + vj][vi] = 1;
                    resv[vi][size - 11 + vj] = 1;
                }
            }
        }

        var stream = [];
        for (var ci = 0; ci < cw.length; ci++) {
            for (var s = 7; s >= 0; s--) {
                stream.push((cw[ci] >> s) & 1);
            }
        }
        var idx = 0;
        var up = true;
        var col = size - 1;
        while (col > 0) {
            if (col === 6) {
                col--;
            }
            for (var step = 0; step < size; step++) {
                var r = up ? (size - 1 - step) : step;
                for (var dc3 = 0; dc3 >= -1; dc3--) {
                    var c = col + dc3;
                    if (!resv[r][c]) {
                        var bVal = idx < stream.length ? stream[idx++] : 0;
                        mod[r][c] = bVal ^ (((r + c) % 2 === 0) ? 1 : 0);
                    }
                }
            }
            up = !up;
            col -= 2;
        }

        if (ver >= 7) {
            var vBits = ver << 12;
            var rem = vBits;
            for (var vb = 17; vb >= 12; vb--) {
                if ((rem >> vb) & 1) {
                    rem ^= 0x1F25 << (vb - 12);
                }
            }
            var vInfo = vBits | rem;
            for (var k = 0; k < 18; k++) {
                var bit = (vInfo >> k) & 1;
                var vr = Math.floor(k / 3);
                var vc = size - 11 + (k % 3);
                mod[vr][vc] = bit;
                mod[vc][vr] = bit;
            }
        }

        var fmt = 0x77C4;
        var c1 = Array.of(
            Array.of(8, 0), Array.of(8, 1), Array.of(8, 2), Array.of(8, 3),
            Array.of(8, 4), Array.of(8, 5), Array.of(8, 7), Array.of(8, 8),
            Array.of(7, 8), Array.of(5, 8), Array.of(4, 8), Array.of(3, 8),
            Array.of(2, 8), Array.of(1, 8), Array.of(0, 8)
        );
        var c2 = Array.of(
            Array.of(size - 1, 8), Array.of(size - 2, 8), Array.of(size - 3, 8),
            Array.of(size - 4, 8), Array.of(size - 5, 8), Array.of(size - 6, 8),
            Array.of(size - 7, 8), Array.of(8, size - 8), Array.of(8, size - 7),
            Array.of(8, size - 6), Array.of(8, size - 5), Array.of(8, size - 4),
            Array.of(8, size - 3), Array.of(8, size - 2), Array.of(8, size - 1)
        );
        for (var fi = 0; fi < 15; fi++) {
            var fBit = (fmt >> (14 - fi)) & 1;
            mod[c1[fi][0]][c1[fi][1]] = fBit;
            mod[c2[fi][0]][c2[fi][1]] = fBit;
        }
        return mod;
    }

    // --- NewsCanvas State & Rendering ---
    var canvas = null;
    var ctx = null;
    var rafId = null;
    var isRunning = false;
    var lastFrameTime = 0;
    var loadingSpawned = false;

    var cfg = {
        fgColor: Array.of(0, 255, 65),
        bgColor: Array.of(0, 0, 0),
        depthLayers: 3,
        maxStreams: 18,
        baseSpeed: 4.2,
        minFontSize: 16,
        maxFontSize: 34,
        overlayShowQr: true,
        loadingText: "Loading..."
    };

    var articles = [];
    var streams = [];
    var layers = [];
    var overlayArticle = null;
    var overlayQrCanvas = null;

    function rgbStr(rgb, alpha) {
        if (alpha !== undefined) {
            return "rgba(" + rgb[0] + "," + rgb[1] + "," + rgb[2] + "," + alpha + ")";
        }
        return "rgb(" + rgb[0] + "," + rgb[1] + "," + rgb[2] + ")";
    }

    function initLayers(w, h) {
        layers = [];
        var resScale = Math.min(w / 800.0, h / 480.0);
        var minSz = Math.max(12, Math.round(cfg.minFontSize * 1.15 * resScale));
        var maxSz = Math.max(minSz + 6, Math.round(cfg.maxFontSize * 1.15 * resScale));
        var count = Math.max(2, cfg.depthLayers);

        for (var i = 0; i < count; i++) {
            var t = i / (count - 1);
            var fontSize = Math.round(minSz + t * (maxSz - minSz));
            var brightness = 0.32 + 0.68 * Math.pow(t, 1.3);
            var color = Array.of(
                Math.round(cfg.fgColor[0] * brightness),
                Math.round(cfg.fgColor[1] * brightness),
                Math.round(cfg.fgColor[2] * brightness)
            );
            var speed = (0.45 + 0.75 * t) * cfg.baseSpeed * Math.max(0.5, resScale);
            layers.push({
                index: i,
                fontSize: fontSize,
                font: fontSize + 'px "newfont", Arial, sans-serif',
                color: rgbStr(color),
                speed: speed
            });
        }
    }

    function ensureCanvas(width, height) {
        var panel = document.getElementById("panel");
        if (!panel) {
            return null;
        }
        var w = width || parseInt(panel.getAttribute("width"), 10) || 800;
        var h = height || parseInt(panel.getAttribute("height"), 10) || 480;

        if (!canvas) {
            canvas = document.createElement("canvas");
            canvas.id = "news-canvas";
            canvas.style.position = "absolute";
            canvas.style.zIndex = "100";
            canvas.style.cursor = "pointer";
            canvas.style.display = "none";
            canvas.addEventListener("mouseup", handleCanvasClick, false);
            document.body.appendChild(canvas);
            ctx = canvas.getContext("2d");
        }
        if (canvas.width !== w || canvas.height !== h) {
            canvas.width = w;
            canvas.height = h;
            initLayers(w, h);
        }
        syncCanvasPosition();
        return canvas;
    }

    function syncCanvasPosition() {
        var screen = document.getElementById("screen");
        var panel = document.getElementById("panel");
        if (!canvas || !panel) {
            return;
        }
        var screenRect = screen ? screen.getBoundingClientRect() : { left: 0, top: 0 };
        var px = parseFloat(panel.getAttribute("x")) || 0;
        var py = parseFloat(panel.getAttribute("y")) || 0;
        var pw = parseFloat(panel.getAttribute("width")) || canvas.width;
        var ph = parseFloat(panel.getAttribute("height")) || canvas.height;

        canvas.style.left = (screenRect.left + px) + "px";
        canvas.style.top = (screenRect.top + py) + "px";
        canvas.style.width = pw + "px";
        canvas.style.height = ph + "px";
    }

    function isPositionClear(cand, layerIdx, speed, initialSpread) {
        var vPad = 6;
        var hGap = 45;
        var candTop = cand.y - vPad;
        var candBot = cand.y + cand.h + vPad;

        for (var i = 0; i < streams.length; i++) {
            var other = streams[i];
            if (Math.abs(other.layer - layerIdx) > 1) {
                continue;
            }
            if (candBot <= other.y || candTop >= other.y + other.h) {
                continue;
            }
            if (initialSpread) {
                if (!(cand.x + cand.w + hGap < other.x || cand.x > other.x + other.w + hGap)) {
                    return false;
                }
            } else {
                if (cand.x < other.x + other.w + hGap) {
                    return false;
                }
                if (speed > other.speed) {
                    var timeToExit = (cand.x + cand.w) / Math.max(0.1, speed);
                    var otherRightAtExit = (other.x + other.w) - (other.speed * timeToExit);
                    if (otherRightAtExit + hGap > 0) {
                        return false;
                    }
                }
            }
        }
        return true;
    }

    function spawnStream(initialSpread) {
        if (!canvas || !ctx || layers.length === 0) {
            return null;
        }
        var hasArticles = articles.length > 0;
        if (!hasArticles && loadingSpawned) {
            return null;
        }

        var art = hasArticles
            ? articles[Math.floor(Math.random() * articles.length)]
            : {
                topic: "News",
                source: "Peppy Player",
                title: cfg.loadingText,
                summary: "",
                url: "",
                placeholder: true
            };

        var layerIdx = Math.floor(Math.random() * layers.length);
        var layer = layers[layerIdx];
        var speed = layer.speed * (0.92 + Math.random() * 0.16);

        ctx.font = layer.font;
        var w = Math.ceil(ctx.measureText(art.title).width);
        var h = Math.ceil(layer.fontSize * 1.25);
        var maxY = Math.max(4, canvas.height - h - 4);

        for (var attempt = 0; attempt < 20; attempt++) {
            var y = 4 + Math.floor(Math.random() * maxY);
            var x = initialSpread
                ? Math.floor(Math.random() * canvas.width)
                : canvas.width + 20 + Math.floor(Math.random() * 160);
            var cand = { x: x, y: y, w: w, h: h };
            if (isPositionClear(cand, layerIdx, speed, initialSpread)) {
                if (!hasArticles) {
                    loadingSpawned = true;
                }
                return {
                    article: art,
                    placeholder: Boolean(art.placeholder),
                    layer: layerIdx,
                    font: layer.font,
                    color: layer.color,
                    x: x,
                    y: y,
                    w: w,
                    h: h,
                    speed: speed
                };
            }
        }
        return null;
    }

    function buildQrCanvas(url, targetPx) {
        var matrix = makeQrMatrix(url);
        if (!matrix) {
            return null;
        }
        var quiet = 4;
        var n = matrix.length + quiet * 2;
        var cell = Math.max(2, Math.floor(targetPx / n));
        var sz = n * cell;
        var qCanvas = document.createElement("canvas");
        qCanvas.width = sz;
        qCanvas.height = sz;
        var qCtx = qCanvas.getContext("2d");
        qCtx.fillStyle = rgbStr(cfg.fgColor);
        qCtx.fillRect(0, 0, sz, sz);
        qCtx.fillStyle = rgbStr(cfg.bgColor);
        for (var r = 0; r < matrix.length; r++) {
            for (var c = 0; c < matrix.length; c++) {
                if (matrix[r][c]) {
                    qCtx.fillRect((c + quiet) * cell, (r + quiet) * cell, cell, cell);
                }
            }
        }
        return qCanvas;
    }

    function openOverlay(art) {
        overlayArticle = art;
        overlayQrCanvas = null;
        if (cfg.overlayShowQr && art && art.url && canvas) {
            var padY = Math.round(canvas.height * 0.08);
            var targetQr = Math.min(140, Math.round((canvas.height - 2 * padY) * 0.42));
            overlayQrCanvas = buildQrCanvas(art.url, targetQr);
        }
    }

    function closeOverlay() {
        overlayArticle = null;
        overlayQrCanvas = null;
    }

    function drawOverlay() {
        if (!overlayArticle || !canvas || !ctx) {
            return;
        }
        var w = canvas.width;
        var h = canvas.height;
        var padX = Math.round(w * 0.07);
        var padY = Math.round(h * 0.08);

        ctx.fillStyle = rgbStr(cfg.bgColor, 0.78);
        ctx.fillRect(0, 0, w, h);

        var qrW = overlayQrCanvas ? overlayQrCanvas.width : 0;
        if (overlayQrCanvas) {
            ctx.drawImage(overlayQrCanvas, w - qrW - 20, h - overlayQrCanvas.height - 20);
        }

        var scale = Math.max(0.65, h / 480.0);
        var fontSize = Math.max(12, Math.round(16 * scale));
        var lineH = Math.round(fontSize * 1.35);
        var textAreaW = w - 2 * padX - (qrW ? qrW + 16 : 0);
        var textAreaH = h - 2 * padY;
        var maxLines = Math.max(1, Math.floor(textAreaH / lineH));

        ctx.font = fontSize + 'px "newfont", Arial, sans-serif';
        var headerLines = Array.of(
            "[" + (overlayArticle.topic || "NEWS").toUpperCase() + "]  " + (overlayArticle.source || ""),
            overlayArticle.title || "",
            "------------------------------------"
        );
        var rawBlocks = headerLines.concat(Array.of(overlayArticle.summary || ""));
        var wrapped = [];

        for (var b = 0; b < rawBlocks.length; b++) {
            var words = rawBlocks[b].split(" ");
            var cur = "";
            for (var wi = 0; wi < words.length; wi++) {
                var test = cur ? (cur + " " + words[wi]) : words[wi];
                if (ctx.measureText(test).width <= textAreaW) {
                    cur = test;
                } else {
                    if (cur) {
                        wrapped.push(cur);
                    }
                    cur = words[wi];
                }
            }
            if (cur) {
                wrapped.push(cur);
            }
            wrapped.push("");
        }

        while (wrapped.length > 0 && wrapped[wrapped.length - 1] === "") {
            wrapped.pop();
        }
        if (wrapped.length > maxLines) {
            wrapped = wrapped.slice(0, maxLines);
            while (wrapped.length > 0 && wrapped[wrapped.length - 1] === "") {
                wrapped.pop();
            }
            if (wrapped.length > 0) {
                var last = wrapped[wrapped.length - 1].replace(/[ .]+$/, "");
                while (last && ctx.measureText(last + "...").width > textAreaW) {
                    last = last.slice(0, -1).trim();
                }
                wrapped[wrapped.length - 1] = last ? (last + "...") : "...";
            }
        }

        ctx.textBaseline = "top";
        for (var li = 0; li < wrapped.length; li++) {
            var bright = li < 2 ? Array.of(
                Math.min(255, Math.round(cfg.fgColor[0] * 1.15)),
                Math.min(255, Math.round(cfg.fgColor[1] * 1.15)),
                Math.min(255, Math.round(cfg.fgColor[2] * 1.15))
            ) : cfg.fgColor;
            ctx.fillStyle = rgbStr(bright);
            ctx.fillText(wrapped[li], padX, padY + li * lineH);
        }
    }

    function renderLoop(now) {
        if (!isRunning || !canvas || !ctx) {
            return;
        }
        if (!now) {
            now = performance.now();
        }
        if (!lastFrameTime) {
            lastFrameTime = now;
        }
        // Normalize speed to match Desktop Pygame's ~25 FPS tick (40ms per step)
        var dtScale = Math.min(3.0, Math.max(0.1, (now - lastFrameTime) / 40.0));
        lastFrameTime = now;

        var overlay = document.getElementById("overlay");
        if (overlay && overlay.getAttribute("fill-opacity") !== "0") {
            overlay.setAttribute("fill-opacity", "0");
        }

        ctx.fillStyle = rgbStr(cfg.bgColor);
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        var targetStreams = articles.length > 0 ? cfg.maxStreams : 1;
        if (streams.length < targetStreams) {
            var s = spawnStream(streams.length === 0);
            if (s) {
                streams.push(s);
            }
        }

        if (!overlayArticle) {
            var surviving = [];
            for (var i = 0; i < streams.length; i++) {
                var st = streams[i];
                st.x -= st.speed * dtScale;
                if (st.x + st.w > 0) {
                    surviving.push(st);
                }
            }
            streams = surviving;
        }

        var sorted = streams.slice().sort(function (a, b) {
            return a.layer - b.layer;
        });
        ctx.textBaseline = "top";
        for (var j = 0; j < sorted.length; j++) {
            var item = sorted[j];
            ctx.font = item.font;
            ctx.fillStyle = item.color;
            ctx.fillText(item.article.title, Math.round(item.x), item.y);
        }

        if (overlayArticle) {
            drawOverlay();
        }
        rafId = requestAnimationFrame(renderLoop);
    }

    function handleCanvasClick(e) {
        if (!isRunning || !canvas) {
            return;
        }
        e.stopPropagation();
        var rect = canvas.getBoundingClientRect();
        var x = (e.clientX - rect.left) * (canvas.width / Math.max(1, rect.width));
        var y = (e.clientY - rect.top) * (canvas.height / Math.max(1, rect.height));

        if (overlayArticle) {
            closeOverlay();
            return;
        }

        var nearToFar = streams.slice().sort(function (a, b) {
            return b.layer - a.layer;
        });
        for (var i = 0; i < nearToFar.length; i++) {
            var st = nearToFar[i];
            if (!st.placeholder && x >= st.x && x <= st.x + st.w && y >= st.y && y <= st.y + st.h) {
                openOverlay(st.article);
                return;
            }
        }

        if (typeof sendDataToServer === "function") {
            sendDataToServer({ command: "mouse", x: Math.round(x), y: Math.round(y), b: 1, d: 0 });
            sendDataToServer({ command: "mouse", x: Math.round(x), y: Math.round(y), b: 1, d: 1 });
        }
    }

    function setConfig(d) {
        if (!d) {
            return;
        }
        if (Array.isArray(d.fg_color)) {
            cfg.fgColor = d.fg_color;
        }
        if (Array.isArray(d.bg_color)) {
            cfg.bgColor = d.bg_color;
        }
        if (d.depth_layers) {
            cfg.depthLayers = Number(d.depth_layers);
        }
        if (d.max_streams) {
            cfg.maxStreams = Number(d.max_streams);
        }
        if (d.base_speed) {
            cfg.baseSpeed = Number(d.base_speed);
        }
        if (d.min_font_size) {
            cfg.minFontSize = Number(d.min_font_size);
        }
        if (d.max_font_size) {
            cfg.maxFontSize = Number(d.max_font_size);
        }
        if (typeof d.overlay_show_qr === "boolean") {
            cfg.overlayShowQr = d.overlay_show_qr;
        }
        if (d.loading_text) {
            cfg.loadingText = d.loading_text;
        }
        ensureCanvas(d.width, d.height);
        if (canvas) {
            initLayers(canvas.width, canvas.height);
        }
        if (!isRunning) {
            start();
        }
    }

    function setArticles(list) {
        if (Array.isArray(list)) {
            articles = list;
        }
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
        streams = [];
        loadingSpawned = false;
        lastFrameTime = 0;
        closeOverlay();
        isRunning = true;
        rafId = requestAnimationFrame(renderLoop);
    }

    function stop() {
        isRunning = false;
        loadingSpawned = false;
        lastFrameTime = 0;
        closeOverlay();
        streams = [];
        articles = [];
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

    return {
        setConfig: setConfig,
        setArticles: setArticles,
        start: start,
        stop: stop,
        syncCanvasPosition: syncCanvasPosition
    };
})();

if (window.PeppyScreensavers) {
    window.PeppyScreensavers.register("news", {
        stop: function () {
            NewsCanvas.stop();
        },
        syncCanvasPosition: function () {
            NewsCanvas.syncCanvasPosition();
        },
        onMessage: function (d) {
            if (!d || !d.command) {
                return false;
            }
            if (d.command === "news_config") {
                NewsCanvas.setConfig(d);
                return true;
            }
            if (d.command === "news_articles") {
                NewsCanvas.setArticles(d.articles);
                return true;
            }
            return false;
        }
    });
}
