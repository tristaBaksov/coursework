import { useMemo, useState } from 'react'
import { getLang, t } from '../i18n'

/** Компактный SVG-график времени отклика. points: [{t: Date|string, v: number|null, down: bool}] */
export default function LineChart({ points, height = 220, unit = 'мс' }) {
  const [hover, setHover] = useState(null)
  const width = 760
  const pad = { l: 46, r: 12, t: 12, b: 26 }
  const data = useMemo(() => [...points].sort((a, b) => new Date(a.t) - new Date(b.t)), [points])
  const unitLabel = t(unit)

  if (!data.length) return <div className="empty small">{t('Нет данных для графика')}</div>

  const values = data.filter((p) => p.v !== null && p.v !== undefined).map((p) => Number(p.v))
  const max = Math.max(1, ...values) * 1.15
  const t0 = new Date(data[0].t).getTime()
  const t1 = Math.max(new Date(data[data.length - 1].t).getTime(), t0 + 1)
  const x = (t) => pad.l + ((new Date(t).getTime() - t0) / (t1 - t0)) * (width - pad.l - pad.r)
  const y = (v) => pad.t + (1 - v / max) * (height - pad.t - pad.b)

  let path = ''
  data.forEach((p, i) => {
    if (p.v === null || p.v === undefined) return
    const prev = data[i - 1]
    path += `${!prev || prev.v === null || prev.v === undefined ? 'M' : 'L'}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)} `
  })
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((k) => max * k)
  const fmtTime = (t) => new Date(t).toLocaleTimeString(getLang() === 'en' ? 'en-GB' : 'ru-RU', { hour: '2-digit', minute: '2-digit' })

  return (
    <svg className="chart" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none"
      onMouseLeave={() => setHover(null)}
      onMouseMove={(e) => {
        const box = e.currentTarget.getBoundingClientRect()
        const px = ((e.clientX - box.left) / box.width) * width
        let best = null
        data.forEach((p) => { if (!best || Math.abs(x(p.t) - px) < Math.abs(x(best.t) - px)) best = p })
        setHover(best)
      }}>
      {ticks.map((v) => (
        <g key={v}>
          <line className="grid-line" x1={pad.l} x2={width - pad.r} y1={y(v)} y2={y(v)} />
          <text className="axis" x={pad.l - 6} y={y(v) + 4} textAnchor="end">{Math.round(v)}</text>
        </g>
      ))}
      {data.filter((p) => p.down).map((p, i) => (
        <rect key={i} x={x(p.t) - 2} y={pad.t} width="4" height={height - pad.t - pad.b} fill="var(--down)" opacity=".18" />
      ))}
      <path d={path} fill="none" stroke="var(--accent)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      <text className="axis" x={pad.l} y={height - 6}>{fmtTime(data[0].t)}</text>
      <text className="axis" x={width - pad.r} y={height - 6} textAnchor="end">{fmtTime(data[data.length - 1].t)}</text>
      <text className="axis" x={4} y={pad.t + 4}>{unitLabel}</text>
      {hover && (
        <g>
          <line x1={x(hover.t)} x2={x(hover.t)} y1={pad.t} y2={height - pad.b} stroke="var(--text-3)" strokeDasharray="3 3" />
          {hover.v !== null && hover.v !== undefined && <circle cx={x(hover.t)} cy={y(hover.v)} r="4" fill="var(--accent)" />}
          <text className="axis" x={Math.min(x(hover.t) + 6, width - 170)} y={pad.t + 14} style={{ fill: 'var(--text)' }}>
            {fmtTime(hover.t)} — {hover.down ? t('недоступен') : `${Number(hover.v).toFixed(1)} ${unitLabel}`}
          </text>
        </g>
      )}
    </svg>
  )
}