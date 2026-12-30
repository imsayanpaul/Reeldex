export const stats = [
  ['saves', 'Reels saved'], ['tools', 'Unique tools'], ['topics', 'Topics'], ['creators', 'Creators'],
  ['stars', 'Starred saves'], ['revisits', 'Repeat opens'],
];

export function monthLabel(month, short = false) {
  return new Date(month + '-01T12:00Z').toLocaleDateString('en-US', {
    timeZone: 'UTC', month: short ? 'short' : 'long', year: 'numeric',
  });
}

export function stepMonth(month, step) {
  const [year, mm] = month.split('-').map(Number);
  return new Date(Date.UTC(year, mm - 1 + step, 1)).toISOString().slice(0, 7);
}

// A deliberately narrow interface. No account data or content strings reach the renderer.
export function cardData(month, ongoing, counts, selected) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) throw new Error('Invalid month');
  const rows = stats.filter(([key]) => selected.includes(key) && Number.isSafeInteger(counts[key]) && counts[key] >= 0)
    .map(([key, label]) => ({ label, value: counts[key].toLocaleString('en-US') }));
  return { month: monthLabel(month, true).toUpperCase(), ongoing: !!ongoing, rows };
}

// Draw the folded R locally so the export works without fetching an image.
function paintMark(ctx, x, y, size) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(size / 100, size / 100);
  const fold = ctx.createLinearGradient(24, 17, -8, 79);
  fold.addColorStop(0, '#476cef');
  fold.addColorStop(1, '#e8faff');
  ctx.fillStyle = fold;
  ctx.fill(new Path2D('M10 37Q10 27 24 17L39 20V69Q39 80 29 85L10 94Z'));
  ctx.fillStyle = '#fff';
  ctx.fill(new Path2D('M10 37C10 13 26 1 45 11L82 31Q102 42 82 53L61 65L83 91H54L27 58Q23 53 29 50L60 35L37 23Q19 14 10 37Z'));
  ctx.restore();
}

export function paintStory(canvas, { month, ongoing, rows }) {
  const ctx = canvas.getContext('2d');
  const white = '#fafaf6', ink = '#0b0c11', blue = '#1f4bff';
  const text = (value, x, y, size, color, max, weight = 800) => {
    ctx.fillStyle = color;
    ctx.font = weight + ' ' + size + 'px Archivo, Arial, sans-serif';
    ctx.fillText(value, x, y, max);
  };
  const rule = (x, y, w, h, color) => {
    ctx.fillStyle = color;
    ctx.fillRect(x, y, w, h);
  };
  rule(0, 0, 1080, 1920, ink);
  for (let i = 0; i < 1920; i += 90) {
    rule(0, i, 1080, 1, '#23242b');
    rule(i, 0, 1, 1920, '#23242b');
  }
  text('ReelDex', 76, 192, 58, white, 330);
  text('MY MONTH', 748, 187, 37, '#b7bcd0', 260);
  rule(76, 237, 928, 3, '#4b4e58');
  ctx.fillStyle = blue;
  ctx.beginPath();
  if (ctx.roundRect) ctx.roundRect(62, 294, 956, 784, 48);
  else ctx.rect(62, 294, 956, 784);
  ctx.fill();
  paintMark(ctx, 786, 344, 166);
  text(month, 116, 430, 98, white, 555, 900);
  if (ongoing) text('IN PROGRESS', 121, 491, 35, white, 510, 700);
  if (!rows.length) return;
  const [hero, ...others] = rows;
  text(hero.value, 98, 882, 374, white, 842, 900);
  text(hero.label.toUpperCase(), 120, 1002, 70, white, 830);
  if (others.length) {
    const height = Math.min(196, 600 / others.length);
    others.forEach(({ label, value }, i) => {
      const y = 1140 + i * height;
      rule(78, y, 924, 2, '#474953');
      text(label, 78, y + height * .66, 48, white, 550, 600);
      ctx.textAlign = 'right';
      text(value, 1000, y + height * .68, Math.min(88, height * .62), '#94a9ff', 350);
      ctx.textAlign = 'left';
    });
  }
  // End mark fills the negative space when just one or two metrics are selected.
  const bottom = 1140 + Math.min(600, 196 * others.length);
  if (bottom < 1600) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(78, bottom + 12, 924, 1725 - bottom);
    ctx.clip();
    ctx.strokeStyle = blue;
    ctx.lineWidth = 9;
    for (let i = -6; i < 24; i++) {
      ctx.beginPath();
      ctx.moveTo(78 + i * 54, 1730);
      ctx.lineTo(78 + i * 54 + 330, bottom);
      ctx.stroke();
    }
    ctx.restore();
  }
}
