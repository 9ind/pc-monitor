"use strict";

function renderUsageChart(canvas, labels, values) {
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 800;
  const height = 240;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  canvas.style.height = `${height}px`;
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);
  context.clearRect(0, 0, width, height);

  const left = 42;
  const bottom = height - 30;
  const top = 18;
  const chartHeight = bottom - top;
  context.strokeStyle = "#cbd5e1";
  context.beginPath();
  context.moveTo(left, top);
  context.lineTo(left, bottom);
  context.lineTo(width - 8, bottom);
  context.stroke();
  context.font = "12px Segoe UI";
  context.fillStyle = "#64748b";
  [0, 30, 60].forEach((value) => {
    const y = bottom - (value / 60) * chartHeight;
    context.fillText(String(value), 14, y + 4);
    context.strokeStyle = "#e2e8f0";
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(width - 8, y);
    context.stroke();
  });
  const slot = (width - left - 10) / values.length;
  values.forEach((value, index) => {
    const barHeight = Math.max(0, Math.min(60, value)) / 60 * chartHeight;
    const centerX = left + index * slot + slot / 2;
    context.fillStyle = "#22c55e";
    context.fillRect(left + index * slot + 2, bottom - barHeight, Math.max(1, slot - 4), barHeight);
    context.textAlign = "center";
    if (value > 0) {
      context.fillStyle = "#16a34a";
      context.fillText(String(value), centerX, Math.max(12, bottom - barHeight - 6));
    }
    context.fillText(labels[index], centerX, height - 10);
  });
}
