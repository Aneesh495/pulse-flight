(function () {
  "use strict";

  const {WIDTH, HEIGHT, CENTER_X, PERIOD, gate, mix} = Flight;
  const marker = [49, 255, 176];
  const stars = Array.from({length: 210}, (_, i) => {
    const key = mix(i + 912);
    return {x: key % WIDTH, y: (key >>> 11) % HEIGHT, light: 0.15 + (key >>> 26) / 100};
  });

  function line(ctx, points, color, width = 1) {
    ctx.beginPath();
    ctx.moveTo(...points[0]);
    for (const point of points.slice(1)) ctx.lineTo(...point);
    ctx.lineWidth = width;
    ctx.strokeStyle = color;
    ctx.stroke();
  }

  function background(ctx, tick) {
    const sky = ctx.createLinearGradient(0, 0, WIDTH * 0.56, HEIGHT);
    sky.addColorStop(0, "#0b1219");
    sky.addColorStop(0.48, "#14242c");
    sky.addColorStop(1, "#253635");
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    const glow = ctx.createRadialGradient(768, 430, 80, 768, 430, 540);
    glow.addColorStop(0, "#47635969");
    glow.addColorStop(1, "#0d222200");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    const drift = Math.floor(tick / 4) % WIDTH;
    for (const star of stars) {
      const x = (star.x - drift + WIDTH) % WIDTH;
      ctx.fillStyle = "rgba(207,226,212," + star.light + ")";
      ctx.fillRect(x, star.y, star.light > 0.61 ? 2 : 1, 1);
    }
    ctx.save();
    ctx.translate(755, 850);
    ctx.rotate(-0.19);
    ctx.scale(1.45, 1);
    const radius = 414;
    const atmosphere = ctx.createRadialGradient(0, 0, 335, 0, 0, radius + 32);
    atmosphere.addColorStop(0, "#182d2b");
    atmosphere.addColorStop(0.76, "#497267");
    atmosphere.addColorStop(0.85, "#78968c88");
    atmosphere.addColorStop(1, "#72998a00");
    ctx.fillStyle = atmosphere;
    ctx.fillRect(-radius - 31, -radius - 31, (radius + 31) * 2, (radius + 31) * 2);
    ctx.beginPath();
    ctx.arc(0, 0, radius, 0, Math.PI * 2);
    ctx.clip();
    const planet = ctx.createLinearGradient(-420, -440, 360, -70);
    planet.addColorStop(0, "#a3b6a0");
    planet.addColorStop(0.24, "#516e62");
    planet.addColorStop(0.54, "#304c46");
    planet.addColorStop(1, "#182f30");
    ctx.fillStyle = planet;
    ctx.fillRect(-420, -420, 840, 840);
    for (let band = 0; band < 24; band++) {
      const key = mix(band + 182);
      const y = -412 + band * 13;
      ctx.fillStyle = band % 3 ? "#121e271e" : "#b1bfa617";
      ctx.beginPath();
      ctx.ellipse((key % 560) - 280, y, 130 + key % 296, 4 + key % 14, -.06, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
    ctx.strokeStyle = "#abc5bf19";
    ctx.setLineDash([3, 8]);
    for (let y = 64; y < HEIGHT; y += 64) line(ctx, [[0, y + .5], [WIDTH, y + .5]], "#abc5bf19");
    ctx.setLineDash([]);
    for (let y = 32; y < HEIGHT; y += 16) {
      ctx.fillStyle = y % 64 ? "#abc5bf37" : "#abc5bf86";
      ctx.fillRect(13, y, y % 64 ? 3 : 8, 1);
      ctx.fillRect(WIDTH - 19, y, y % 64 ? 3 : 8, 1);
    }
  }

  function obstruction(ctx, x, y, height, lip) {
    if (height <= 0) return;
    const body = ctx.createLinearGradient(x, 0, x + 52, 0);
    body.addColorStop(0, "#2d3533");
    body.addColorStop(0.25, "#58635a");
    body.addColorStop(0.28, "#394741");
    body.addColorStop(0.85, "#23312f");
    body.addColorStop(1, "#536257");
    ctx.fillStyle = body;
    ctx.fillRect(x, y, 52, height);
    ctx.strokeStyle = "#8c927d";
    ctx.strokeRect(x + 0.5, y + 0.5, 51, height - 1);
    ctx.fillStyle = "#161f20";
    ctx.fillRect(x + 17, y, 23, height);
    for (let side = y + 18; side < y + height - 18; side += 34) {
      line(ctx, [[x + 18, side], [x + 39, side + 17], [x + 18, side + 32]], "#6f807470", 2);
    }
    ctx.fillStyle = "#d89d56";
    ctx.fillRect(x, lip, 52, 7);
    ctx.fillStyle = "#ffe0a3";
    ctx.fillRect(x + 1, lip + 3, 50, 1);
    for (let segment = 5; segment < 47; segment += 9) {
      line(ctx, [[x + segment, lip + 6], [x + segment + 5, lip]], "#6d4a2e", 2);
    }
  }

  function drawGate(ctx, current, gap, showCell) {
    const {x, center, cell} = current;
    if (x + 52 < 0 || x > WIDTH) return;
    const top = center - gap, bottom = center + gap;
    obstruction(ctx, x, 0, top, top - 7);
    obstruction(ctx, x, bottom, HEIGHT - bottom, bottom);
    const glow = ctx.createLinearGradient(x, 0, x + 52, 0);
    glow.addColorStop(0, "#e3ab6b00");
    glow.addColorStop(.5, "#e3ab6b22");
    glow.addColorStop(1, "#e3ab6b00");
    ctx.fillStyle = glow;
    ctx.fillRect(x, top, 52, bottom - top);
    ctx.setLineDash([4, 7]);
    line(ctx, [[x + 26, top], [x + 26, bottom]], "#f1c89166");
    ctx.setLineDash([]);
    line(ctx, [[x + 20, center], [x + 32, center]], "#f1c891a0");
    if (showCell) {
      ctx.save();
      ctx.translate(x + 26, cell);
      ctx.strokeStyle = "#9dedc1";
      ctx.fillStyle = "#a7ffcf33";
      ctx.shadowColor = "#81f8bc";
      ctx.shadowBlur = 13;
      ctx.beginPath();
      ctx.moveTo(0, -18);
      ctx.lineTo(10, 0);
      ctx.lineTo(0, 18);
      ctx.lineTo(-10, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#c7ffe2";
      ctx.fillRect(-1, -4, 3, 8);
      ctx.restore();
    }
  }

  function craft(ctx, y, pulse, alive) {
    const x = CENTER_X;
    const trail = ctx.createLinearGradient(x - 95, 0, x - 5, 0);
    trail.addColorStop(0, "#ffd09e00");
    trail.addColorStop(1, pulse ? "#ffd58a" : "#e7aa7266");
    ctx.fillStyle = trail;
    ctx.fillRect(x - (pulse ? 93 : 43), y - 1, pulse ? 85 : 35, 3);
    ctx.fillStyle = alive ? "#ffe2a3" : "#ff8674";
    ctx.beginPath();
    ctx.moveTo(x - 8, y - 8);
    ctx.lineTo(x + 8, y - 1);
    ctx.lineTo(x + 8, y + 1);
    ctx.lineTo(x - 8, y + 8);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = "#394945";
    ctx.fillRect(x - 5, y - 2, 8, 5);
    line(ctx, [[x + 24, y - 5], [x + 33, y - 5]], "#e9f5df65");
    line(ctx, [[x + 24, y + 5], [x + 33, y + 5]], "#e9f5df65");
    if (alive) {
      ctx.fillStyle = "rgb(" + marker.join(",") + ")";
      ctx.fillRect(x - 1, y, 3, 1);
    }
  }

  function create(canvas) {
    const ctx = canvas.getContext("2d", {willReadFrequently: true, alpha: false});
    const sky = document.createElement("canvas");
    sky.width = WIDTH;
    sky.height = HEIGHT;
    const skyCtx = sky.getContext("2d", {alpha: false});
    let skyFrame = -1;
    function draw(cfg, state, pulse) {
      const chunk = Math.floor(state.tick / PERIOD), phase = state.tick % PERIOD;
      const index = Math.floor(state.tick / 4);
      if (index !== skyFrame) {
        skyFrame = index;
        background(skyCtx, state.tick);
      }
      ctx.drawImage(sky, 0, 0);
      const next = gate(cfg, chunk + 1, 0);
      next.x += cfg.scroll * (PERIOD - phase);
      drawGate(ctx, next, cfg.gap, cfg.mode !== "transit");
      drawGate(ctx, gate(cfg, chunk, phase), cfg.gap, cfg.mode !== "transit" && !state.taken);
      craft(ctx, Math.max(0, Math.min(HEIGHT - 1, state.y)), pulse, !state.cause);
    }
    function readMarker() {
      const pixels = ctx.getImageData(CENTER_X, 0, 1, HEIGHT).data;
      let row = -1;
      for (let i = 0; i < pixels.length; i += 4) {
        if (pixels[i] === marker[0] && pixels[i + 1] === marker[1] && pixels[i + 2] === marker[2]) {
          if (row !== -1) throw new Error("Craft marker ambiguous.");
          row = i / 4;
        }
      }
      return row;
    }
    return {draw, readMarker};
  }

  globalThis.FlightView = {create};
}());
