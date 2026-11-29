// Designed frames for the Brightday and Pearl pieces, rendered from HTML to PNG at each aspect.
// Usage (from the repo root): node spots/bd-pearl-assets/tools/design.mjs jobs.json
// jobs.json = [{ "kind": "bg|super|endcard|qcard|quote|title", "brand": "brightday|pearl", "aspect": "16x9|4x5|9x16|1x1", "out": "path.png", ...fields }]
//   bg      9:16 canvas: brand ground, headline in the top band, small logo in the foot (video sits in the 4:5 box between)
//   super   name and role (transparent)
//   endcard full frame: logo, line, url, general advice
//   qcard   full frame: eyebrow and question (interview cards)
//   quote   full frame static: pull quote with portrait image (img), name and role
//   title   transparent headline over picture (16:9 and 4:5 social)
import { chromium } from 'playwright-core'
import { readFileSync } from 'node:fs'

const A = 'spots/bd-pearl-assets'
const SIZE = { '16x9': [1920, 1080], '4x5': [1080, 1350], '9x16': [1080, 1920], '1x1': [1080, 1080] }
const b64 = (p, m) => `data:${m};base64,` + readFileSync(p).toString('base64')
const font = (f) => b64(`${A}/fonts/${f}`, 'font/ttf')
export const BOX_9x16 = { y: 400, h: 1350 }   // where the 4:5 picture sits on the 9:16 canvas (build.py uses the same)

const BRAND = {
  brightday: {
    ground: '#13355A', deep: '#0B2340', accent: '#F5157A', ink: '#FFFFFF', soft: 'rgba(255,255,255,.72)',
    head: 'Ubuntu', body: 'Work Sans', headW: 700,
    logo: b64('spots/brightday-every-stage/brand/brightday-logo-white-on-transparent.webp', 'image/webp'),
    url: 'brightday.com.au', line: 'Every stage. Every *decision*.',   // no comparative claims ('Better ...' removed 2026-11-29)
    ga: 'General advice only, not personal financial advice. Brightday Advisers AFSL 484139.',
    fonts: [['Ubuntu', 400, 'Ubuntu-400.ttf'], ['Ubuntu', 500, 'Ubuntu-500.ttf'], ['Ubuntu', 700, 'Ubuntu-700.ttf'],
            ['Work Sans', 400, 'WorkSans-400.ttf'], ['Work Sans', 500, 'WorkSans-500.ttf'], ['Work Sans', 600, 'WorkSans-600.ttf']],
  },
  pearl: {
    ground: '#281347', deep: '#170A2B', accent: '#D2B8AE', ink: '#FFFFFF', soft: 'rgba(255,255,255,.66)',
    head: 'Jost', body: 'Jost', headW: 300,
    logo: b64('spots/pearl-interview/brand/pearl-logo-on-dark.png', 'image/png'),
    url: 'pearlwealth.com.au', line: 'Empowering prosperity through innovative wealth solutions.',
    ga: 'General information only. It does not take into account your objectives, financial situation or needs.',
    fonts: [['Jost', 300, 'Jost-300.ttf'], ['Jost', 400, 'Jost-400.ttf'], ['Jost', 500, 'Jost-500.ttf']],
  },
}

// *word* marks the one accent word in a headline
const acc = (s, B) => s.replace(/\*([^*]+)\*/g, `<span style="color:${B.accent}">$1</span>`)

function css(B, w, h) {
  return B.fonts.map(([f, wt, file]) => `@font-face{font-family:'${f}';font-weight:${wt};src:url(${font(file)})}`).join('') + `
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:${w}px;height:${h}px;background:transparent;overflow:hidden;font-family:'${B.body}',sans-serif;color:${B.ink}}
.ground{position:absolute;inset:0;background:radial-gradient(ellipse 90% 70% at 30% 30%,${B.ground} 0%,${B.deep} 100%)}
.ga{position:absolute;left:0;right:0;text-align:center;color:${B.soft};font-weight:400;letter-spacing:.01em}`
}

function bg(B, j, w, h) {          // 9:16 canvas around the 4:5 picture box
  const { y, h: bh } = BOX_9x16
  return `<div class="ground"></div>
  <div style="position:absolute;left:70px;right:70px;top:0;height:${y}px;display:flex;flex-direction:column;justify-content:flex-end;padding-bottom:44px">
    ${j.eyebrow ? `<div style="font-family:'${B.body}';font-weight:500;font-size:28px;letter-spacing:.24em;text-transform:uppercase;color:${B.accent};margin-bottom:18px">${j.eyebrow}</div>` : ''}
    <div style="font-family:'${B.head}';font-weight:${B.headW};font-size:${j.size || 76}px;line-height:1.08;letter-spacing:-.01em">${acc(j.headline, B)}</div>
  </div>
  <div style="position:absolute;left:0;right:0;top:${y + bh}px;bottom:0;display:flex;align-items:center;justify-content:center">
    <img src="${B.logo}" style="height:${B === BRAND.pearl ? 70 : 64}px">
  </div>`
}

function sup(B, j, w, h, aspect) {
  const pos = { '16x9': 'left:110px;bottom:215px', '4x5': 'left:56px;bottom:70px', '9x16': `left:56px;top:${BOX_9x16.y + BOX_9x16.h - 150}px`, '1x1': 'left:56px;bottom:70px' }[aspect]
  const big = aspect === '16x9' ? 48 : 44
  return `<div style="position:absolute;${pos};padding:20px 34px 20px 28px;background:linear-gradient(90deg,${B.deep}e6,${B.deep}aa 70%,${B.deep}00);border-left:6px solid ${B.accent}">
    <div style="font-family:'${B.head}';font-weight:${B === BRAND.pearl ? 400 : 500};font-size:${big}px">${j.name}</div>
    <div style="font-weight:500;font-size:${Math.round(big * .46)}px;letter-spacing:.24em;text-transform:uppercase;color:${B.accent};margin-top:6px">${j.role}</div></div>`
}

function endcard(B, j, w, h) {
  const v = h > w, s = v ? .78 : Math.min(w, h * 1.4) / 1920
  return `<div class="ground"></div>
  <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 ${70 * s * 1.6}px">
    <img src="${B.logo}" style="width:${Math.round(w * (v ? .74 : .40))}px">
    <div style="font-family:'${B.head}';font-weight:${B === BRAND.pearl ? 300 : 500};font-size:${Math.round(52 * Math.max(s, .62))}px;text-align:center;margin-top:${Math.round(60 * Math.max(s, .7))}px;line-height:1.2">${acc(j.line || B.line, B)}</div>
    <div style="font-weight:500;font-size:${Math.round(38 * Math.max(s, .7))}px;letter-spacing:.12em;color:${B.accent};margin-top:${Math.round(30 * Math.max(s, .7))}px">${j.url || B.url}</div>
  </div>
  <div class="ga" style="bottom:${h > w ? 210 : 50}px;font-size:${h > w ? 24 : 21}px;padding:0 60px">${j.ga || B.ga}</div>`
}

function qcard(B, j, w, h) {
  const v = h > w
  return `<div class="ground"></div>
  <div style="position:absolute;left:${v ? 80 : 180}px;right:${v ? 80 : 400}px;top:50%;transform:translateY(-50%)">
    <div style="display:flex;align-items:center;gap:22px;color:${B.accent};font-weight:500;font-size:${v ? 30 : 26}px;letter-spacing:.3em;text-transform:uppercase;margin-bottom:38px"><i style="display:block;width:70px;height:2px;background:${B.accent}"></i>${j.eyebrow}</div>
    <div style="font-family:'${B.head}';font-weight:${B.headW};font-size:${v ? 88 : 92}px;line-height:1.08">${acc(j.question, B)}</div></div>`
}

function title(B, j, w, h, aspect) {
  const top = aspect === '16x9' ? 90 : 64
  return `<div style="position:absolute;left:${aspect === '16x9' ? 110 : 56}px;top:${top}px;max-width:${aspect === '16x9' ? 900 : 940}px;padding:22px 30px;background:${B.deep}d0;border-left:6px solid ${B.accent}">
    <div style="font-family:'${B.head}';font-weight:${B.headW};font-size:${j.size || 54}px;line-height:1.1">${acc(j.headline, B)}</div></div>`
}

function quote(B, j, w, h, aspect) {
  // portrait image fills one side (or the top on tall formats); quote set large on the brand ground
  const v = h > w
  const img = j.img ? b64(j.img, j.img.endsWith('.png') ? 'image/png' : 'image/jpeg') : null
  const sq = aspect === '1x1', ph = aspect === '9x16' ? .5 : .5
  const pic = v ? `left:0;right:0;top:0;height:${Math.round(h * ph)}px` : `right:0;top:0;bottom:0;width:${sq ? 44 : 46}%`
  const txt = v ? `left:70px;right:70px;top:${Math.round(h * ph) + 40}px` : `left:${sq ? 60 : 110}px;top:0;bottom:0;width:${sq ? 52 : 48}%;display:flex;flex-direction:column;justify-content:center`
  const qs = j.size || (sq ? 50 : aspect === '9x16' ? 70 : aspect === '4x5' ? 58 : 66)
  return `<div class="ground"></div>
  ${img ? `<div style="position:absolute;${pic};background:url(${img}) ${j.focus || '50% 30%'}/cover"></div><div style="position:absolute;${pic};background:linear-gradient(${v ? '180deg' : '90deg'},${v ? 'transparent 60%' : B.deep + ' 0%,transparent 35%'},${v ? B.deep : 'transparent'} 100%)"></div>` : ''}
  <div style="position:absolute;${txt}">
    ${j.noquote ? '' : `<div style="font-family:'${B.head}';font-weight:${B.headW};font-size:${Math.round(qs * 1.9)}px;line-height:.6;color:${B.accent}">&ldquo;</div>`}
    <div style="font-family:'${B.head}';font-weight:${B.headW};font-size:${qs}px;line-height:1.12;margin-top:6px">${acc(j.quote, B)}</div>
    <div style="margin-top:44px;font-family:'${B.head}';font-weight:${B === BRAND.pearl ? 400 : 500};font-size:36px">${j.name}</div>
    <div style="font-weight:500;font-size:19px;letter-spacing:.24em;text-transform:uppercase;color:${B.accent};margin-top:8px">${j.role}</div>
  </div>
  <img src="${B.logo}" style="position:absolute;${v ? 'left:70px;bottom:64px' : `left:${sq ? 60 : 110}px;bottom:${sq ? 46 : 56}px`};height:${B === BRAND.pearl ? (sq ? 40 : 54) : (sq ? 36 : 48)}px">
  <div class="ga" style="bottom:${v ? 26 : 16}px;font-size:${v ? 17 : 13}px;${v ? '' : `left:${sq ? 60 : 110}px;right:auto;text-align:left`}">${B.ga}</div>`
}

function text(B, j, w, h) {        // one line of type on a transparent frame, centred at y (for code-built animations)
  return `<div style="position:absolute;left:0;right:0;top:${j.y}px;text-align:center;font-family:'${j.font || B.body}';font-weight:${j.weight || 300};font-size:${j.size}px;letter-spacing:${j.spacing || '.12em'};color:${j.color || '#fff'}">${j.text}</div>`
}

function statement(B, j, w, h, aspect) {   // a short line set large over picture, lower part of frame
  const pos = { '16x9': 'left:110px;bottom:150px;max-width:1150px', '4x5': 'left:56px;right:56px;bottom:110px', '9x16': `left:56px;right:56px;top:${BOX_9x16.y + BOX_9x16.h - 400}px`, '1x1': 'left:56px;right:56px;bottom:90px' }[aspect]
  return `<div style="position:absolute;${pos}">
    ${j.eyebrow ? `<div style="display:inline-block;background:${B.accent};color:#fff;font-weight:600;font-size:22px;letter-spacing:.2em;text-transform:uppercase;padding:8px 14px;margin-bottom:14px">${j.eyebrow}</div><br>` : ''}
    <div style="display:inline;background:${B.deep}e0;box-decoration-break:clone;-webkit-box-decoration-break:clone;padding:6px 18px;font-family:'${B.head}';font-weight:${B.headW};font-size:${j.size || (aspect === '16x9' ? 64 : 60)}px;line-height:1.42">${acc(j.text, B)}</div></div>`
}

const KIND = { bg, super: sup, endcard, qcard, title, quote, text, statement }
const jobs = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const br = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/opt/pw-browsers/chromium' })
const pg = await (await br.newContext()).newPage()
for (const j of jobs) {
  const B = BRAND[j.brand], [w, h] = SIZE[j.aspect]
  await pg.setViewportSize({ width: w, height: h })
  await pg.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>${css(B, w, h)}</style></head><body>${KIND[j.kind](B, j, w, h, j.aspect)}</body></html>`, { waitUntil: 'load' })
  await pg.evaluate(async () => { await document.fonts.ready })
  await pg.screenshot({ path: j.out, omitBackground: true })
}
await br.close()
console.log(`rendered ${jobs.length} frames`)
