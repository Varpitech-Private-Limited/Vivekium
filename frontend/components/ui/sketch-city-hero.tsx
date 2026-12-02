"use client"

import * as React from "react"

import "./sketch-city-hero.css"

/**
 * Sketch City Hero: a two-line headline, a stats line, and a hand-drawn
 * panorama of mixed world cities that bleeds off the right and bottom edges.
 * The drawing is two layers (pale skyline behind, inked streets in front) that
 * follow the pointer and the scroll a little, unless the visitor prefers
 * reduced motion. Text and drawing are visible at once: there is no entrance.
 *
 * Adapted for this product: the component's own header is removed (the site
 * navigation owns it), the web font link is removed (fonts are self-hosted and
 * the CSP refuses a font CDN), colours read the product tokens, the drawing is
 * Vivekium's own corporate district (scripts/draw-hero-city.mjs), and there are
 * slots for an eyebrow, a tagline, a note and the calls to action.
 */

export interface SketchCityStat {
  value: number
  label: string
}

export interface SketchCityHeroProps {
  /** Two lines. */
  headline: [string, string]
  stats?: SketchCityStat[]
  /** Above the headline. */
  eyebrow?: string
  /** Under the headline. */
  tagline?: string
  blurb?: string
  /** Under the actions. */
  note?: string
  /** Buttons or links under the blurb. */
  actions?: React.ReactNode
  /** Numbers. */
  accent?: string
  /** Must be a definite length: percentages collapse on a page with no height chain. */
  height?: string
  /** Where skyline.webp and streets.webp live. */
  imageBase?: string
  className?: string
}

const IMG_BASE = "/hero-city/"

// #region layout
/** The drawing is 1536 x 1024. */
export const ART_W = 1536
export const ART_H = 1024
/** Below this stage width the copy stacks above the drawing. */
export const STACK_BELOW = 720

/**
 * The drawing's skyline: the topmost drawn pixel (of 1024) in each of 48
 * equal columns, measured from the two layers together. Everything above it
 * is open sky, which is where the copy may sit.
 */
export const SKY = [
  759, 782, 787, 746, 746, 764, 764, 800, 800, 789, 756, 771, 686, 686, 716, 635, 635, 635, 606, 441, 435, 421, 405, 399,
  405, 413, 365, 349, 314, 239, 238, 237, 171, 151, 150, 128, 128, 148, 148, 137, 105, 171, 114, 15, 114, 98, 83, 69,
]

export interface Rect {
  l: number
  t: number
  r: number
  b: number
}

/** True when no text rect (plus clearance) reaches below the skyline of a drawing placed at x, y, scale s. */
export function clearOfText(x: number, y: number, s: number, text: Rect[], pad: number) {
  const col = (ART_W / SKY.length) * s
  for (const t of text) {
    const i0 = Math.max(0, Math.floor((t.l - pad - x) / col))
    const i1 = Math.min(SKY.length - 1, Math.floor((t.r + pad - x) / col))
    for (let i = i0; i <= i1; i++) if (y + SKY[i] * s < t.b + pad) return false
  }
  return true
}

/**
 * Where the drawing sits inside its stage (all in CSS px).
 *
 * Stacked (narrow), it fills the stage height, spires and all, and shows
 * the streets right of centre; the copy is above it in the flow.
 *
 * Wide, it sits on the bottom edge and bleeds off the right. Of every scale
 * and rightward bleed that keeps all the copy in open sky (with pad px of
 * clearance) and crops at most a sliver off the tallest spire, it takes the
 * one that shows the most drawing.
 */
export function artBox(stageW: number, stageH: number, stacked: boolean, text: Rect[] = [], pad = 16) {
  if (stacked) {
    const s = stageH / (ART_H * 0.97)
    const w = ART_W * s
    return { s, w, h: ART_H * s, x: Math.min(0, stageW * 0.5 - w * 0.62), y: stageH - ART_H * s }
  }
  const sHi = Math.min((stageH * 1.04) / ART_H, (stageW * 1.12) / ART_W)
  const sLo = (stageH * 0.42) / ART_H
  let best = { s: sLo, w: ART_W * sLo, h: ART_H * sLo, x: stageW - ART_W * sLo, y: stageH - ART_H * sLo }
  let bestArea = -1
  for (let s = sHi; s >= sLo; s -= 0.005) {
    const w = ART_W * s
    const h = ART_H * s
    const y = stageH - h
    if (y < -0.05 * h) continue
    for (let bleed = 0; bleed <= w * 0.45; bleed += 4) {
      const x = stageW - w + bleed
      if (!clearOfText(x, y, s, text, pad)) continue
      const area = (Math.min(stageW, x + w) - Math.max(0, x)) * (stageH - Math.max(0, y))
      if (area > bestArea + 1) {
        bestArea = area
        best = { s, w, h, x, y }
      }
      break // more bleed only shows less
    }
  }
  return best
}

/**
 * Layer offsets in CSS px. The skyline may move at most 13 drawing px against
 * the streets (that is how far it is painted underneath them), so every
 * offset is scaled by the drawing's scale.
 */
export function layerOffsets(px: number, py: number, scroll: number, t: number, s: number) {
  const k = Math.min(s, 1)
  const drift = Math.sin(t / 2200) * 2.5
  return {
    sky: { x: (-px * 7 + drift) * k, y: (-py * 3 + scroll * 7) * k },
    street: { x: -px * 2.5 * k, y: -py * 1.5 * k },
  }
}
// #endregion layout

const fmt = (n: number) => n.toLocaleString("en-US")

const prefersReduced = () =>
  typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches

const NO_STATS: SketchCityStat[] = []

export default function SketchCityHero({
  headline,
  stats = NO_STATS,
  eyebrow,
  tagline,
  blurb,
  note,
  actions,
  accent = "hsl(var(--teal-700))",
  height = "100svh",
  imageBase = IMG_BASE,
  className,
}: SketchCityHeroProps) {
  const rootRef = React.useRef<HTMLElement>(null)
  const stageRef = React.useRef<HTMLDivElement>(null)
  const skyRef = React.useRef<HTMLDivElement>(null)
  const streetRef = React.useRef<HTMLDivElement>(null)
  const copyRef = React.useRef<HTMLDivElement>(null)
  const [box, setBox] = React.useState({ s: 0, w: 0, h: 0, x: 0, y: 0 })
  const boxRef = React.useRef(box)
  boxRef.current = box

  // Lay the drawing out at its on-screen size (never scaled up with transforms).
  React.useEffect(() => {
    const root = rootRef.current
    const stage = stageRef.current
    const copy = copyRef.current
    if (!root || !stage || !copy) return
    let alive = true
    // The copy's text, in stage coordinates, as laid out: the intro animations
    // translate it, so read layout offsets rather than painted boxes.
    const textRects = () => {
      const dx = copy.offsetLeft - stage.offsetLeft
      const dy = copy.offsetTop - stage.offsetTop
      const cr = copy.getBoundingClientRect()
      const rects: Rect[] = []
      copy.querySelectorAll<HTMLElement>(".sch-word").forEach((w) => {
        const right = w.offsetLeft + w.offsetWidth - (/\s$/.test(w.textContent || "") ? w.offsetHeight * 0.25 : 0)
        rects.push({ l: w.offsetLeft + dx, t: w.offsetTop + dy, r: right + dx, b: w.offsetTop + w.offsetHeight * 0.92 + dy })
      })
      copy.querySelectorAll("p").forEach((p) => {
        const pr = p.getBoundingClientRect()
        const range = document.createRange()
        range.selectNodeContents(p)
        Array.from(range.getClientRects()).forEach((r) => {
          if (r.width < 1) return
          const t = r.top - pr.top + p.offsetTop
          rects.push({ l: r.left - cr.left + dx, t: t + dy, r: r.right - cr.left + dx, b: t + r.height + dy })
        })
      })
      copy.querySelectorAll<HTMLElement>(".sch-actions").forEach((a) => {
        rects.push({
          l: a.offsetLeft + dx,
          t: a.offsetTop + dy,
          r: a.offsetLeft + a.offsetWidth + dx,
          b: a.offsetTop + a.offsetHeight + dy,
        })
      })
      return rects
    }
    const measure = () => {
      if (!alive) return
      const stacked = root.offsetWidth < STACK_BELOW
      setBox(artBox(stage.offsetWidth, stage.offsetHeight, stacked, stacked ? [] : textRects()))
    }
    measure()
    // The web fonts change the copy's width once they arrive: measure again.
    document.fonts?.ready.then(measure, measure)
    const ro = new ResizeObserver(measure)
    ro.observe(stage)
    ro.observe(root)
    ro.observe(copy)
    return () => {
      alive = false
      ro.disconnect()
    }
  }, [])

  // Parallax: eased pointer and scroll, skyline moving more than the streets.
  React.useEffect(() => {
    const root = rootRef.current
    if (!root || prefersReduced() || typeof IntersectionObserver === "undefined") return
    let raf = 0
    let visible = true
    let last = performance.now()
    const target = { x: 0, y: 0 }
    const cur = { x: 0, y: 0, scroll: 0 }
    const onMove = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return
      const r = root.getBoundingClientRect()
      target.x = Math.max(-1, Math.min(1, ((e.clientX - r.left) / r.width - 0.5) * 2))
      target.y = Math.max(-1, Math.min(1, ((e.clientY - r.top) / r.height - 0.5) * 2))
    }
    const onLeave = () => {
      target.x = 0
      target.y = 0
    }
    const frame = (now: number) => {
      const dt = Math.min(now - last, 64)
      last = now
      const r = root.getBoundingClientRect()
      const scrollTarget = Math.max(0, Math.min(1, -r.top / Math.max(r.height, 1)))
      const ease = 1 - Math.pow(1 - 0.075, dt / 16.67)
      cur.x += (target.x - cur.x) * ease
      cur.y += (target.y - cur.y) * ease
      cur.scroll += (scrollTarget - cur.scroll) * ease
      const s = boxRef.current.s || 1
      const o = layerOffsets(cur.x, cur.y, cur.scroll, now, s)
      if (skyRef.current) skyRef.current.style.transform = "translate3d(" + o.sky.x.toFixed(2) + "px," + o.sky.y.toFixed(2) + "px,0)"
      if (streetRef.current) streetRef.current.style.transform = "translate3d(" + o.street.x.toFixed(2) + "px," + o.street.y.toFixed(2) + "px,0)"
      if (visible && !document.hidden) raf = requestAnimationFrame(frame)
      else raf = 0
    }
    const wake = () => {
      if (!raf && visible && !document.hidden) {
        last = performance.now()
        raf = requestAnimationFrame(frame)
      }
    }
    const io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting
      wake()
    })
    io.observe(root)
    root.addEventListener("pointermove", onMove)
    root.addEventListener("pointerleave", onLeave)
    document.addEventListener("visibilitychange", wake)
    raf = requestAnimationFrame(frame)
    return () => {
      cancelAnimationFrame(raf)
      io.disconnect()
      root.removeEventListener("pointermove", onMove)
      root.removeEventListener("pointerleave", onLeave)
      document.removeEventListener("visibilitychange", wake)
    }
  }, [])

  const words = headline.map((line) => line.split(/(?<= )/))

  const rootStyle = { height, ["--sch-accent" as string]: accent } as React.CSSProperties
  const imgStyle = { width: box.w, height: box.h, maxWidth: "none" } as React.CSSProperties

  return (
    <section ref={rootRef} className={"sch-root" + (className ? " " + className : "")} style={rootStyle} aria-label={headline.join(" ")}>
      <div className="sch-body">
        <div ref={stageRef} className="sch-stage" aria-hidden="true">
          {box.w > 0 && (
            <div className="sch-art" style={{ left: box.x, top: box.y, width: box.w, height: box.h }}>
              <div ref={skyRef} className="sch-layer sch-sky">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={imageBase + "skyline.webp"} alt="" width={Math.round(box.w)} height={Math.round(box.h)} style={imgStyle} draggable={false} />
              </div>
              <div ref={streetRef} className="sch-layer sch-ink">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={imageBase + "streets.webp"} alt="" width={Math.round(box.w)} height={Math.round(box.h)} style={imgStyle} draggable={false} />
              </div>
            </div>
          )}
        </div>

        <div ref={copyRef} className="sch-copy">
          {eyebrow && <p className="sch-eyebrow">{eyebrow}</p>}
          <h1 className="sch-h1">
            {words.map((line, li) => (
              <span key={li} className="sch-line">
                {line.map((w, wi) => (
                  <span key={wi} className="sch-word">
                    {w}
                  </span>
                ))}
                {li < words.length - 1 ? " " : null}
              </span>
            ))}
          </h1>
          {tagline && <p className="sch-tagline">{tagline}</p>}
          {stats.length > 0 && (
            <p className="sch-stats">
              {stats.map((st, i) => (
                <React.Fragment key={st.label}>
                  <span className="sch-num">{fmt(st.value)}</span>{" "}
                  {st.label}
                  {i < stats.length - 1 ? ", " : "."}
                </React.Fragment>
              ))}
            </p>
          )}
          {blurb && (
            <p className="sch-blurb">
              {blurb}
            </p>
          )}
          {actions && (
            <div className="sch-actions">
              {actions}
            </div>
          )}
          {note && <p className="sch-note">{note}</p>}
        </div>
      </div>
    </section>
  )
}
