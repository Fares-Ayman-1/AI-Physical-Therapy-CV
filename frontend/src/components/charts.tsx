// Charts shared by the patient's progress page and the physiotherapist's pages (Recharts). Only lazy-loaded
// pages import this file, so the chart library is never part of the first download. Colours come from the
// design tokens; in Arabic time runs right to left and the value axis sits on the right.
import type { chartColors } from './chartColors'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

type Colors = ReturnType<typeof chartColors>
type Point = { x: number; y: number | null }

const tick = (colors: Colors) => ({ fill: colors.muted, fontSize: 12 })

/** Best angle per week, with the dashed target line. */
export function AngleChart({ points, target, rtl, colors, xLabel, yLabel, height = 220 }: {
  points: Point[]
  target: number | null
  rtl: boolean
  colors: Colors
  xLabel: (x: number) => string
  yLabel: (y: number) => string
  height?: number
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={points} margin={{ top: 12, bottom: 0, right: rtl ? 0 : 16, left: rtl ? 16 : 0 }}>
        <CartesianGrid stroke={colors.grid} vertical={false} />
        <XAxis dataKey="x" tickFormatter={xLabel} reversed={rtl} tick={tick(colors)} axisLine={false} tickLine={false} />
        <YAxis orientation={rtl ? 'right' : 'left'} domain={['dataMin - 10', 'dataMax + 10']} tickFormatter={yLabel} tick={tick(colors)} axisLine={false} tickLine={false} width={48} />
        <Tooltip formatter={(v) => yLabel(Number(v))} labelFormatter={(x) => xLabel(Number(x))} />
        {target !== null ? <ReferenceLine y={target} stroke={colors.target} strokeDasharray="6 6" strokeWidth={2} ifOverflow="extendDomain" /> : null}
        <Line type="monotone" dataKey="y" stroke={colors.rom} strokeWidth={3} dot={{ r: 4, fill: colors.rom }} connectNulls isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}

/** A small trend line without axes (accuracy). */
export function TrendLine({ points, domain, color, rtl, height = 90 }: { points: Point[]; domain: [number, number]; color: string; rtl: boolean; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={points} margin={{ top: 6, right: 8, bottom: 0, left: 8 }}>
        <XAxis dataKey="x" hide reversed={rtl} />
        <YAxis hide domain={domain} />
        <Line type="monotone" dataKey="y" stroke={color} strokeWidth={2.5} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}

/** Small bars without axes (pain per week). */
export function SmallBars({ points, domain, color, rtl, height = 90 }: { points: Point[]; domain: [number, number]; color: string; rtl: boolean; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={points} margin={{ top: 6, right: 8, bottom: 0, left: 8 }}>
        <XAxis dataKey="x" hide reversed={rtl} />
        <YAxis hide domain={domain} />
        <Bar dataKey="y" fill={color} radius={[4, 4, 0, 0]} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  )
}

/** The peak angle of every repetition: green correct, red with a mistake, and the target line. */
export function RepBars({ reps, target, rtl, colors, yLabel, height = 240 }: {
  reps: { n: number; angle: number; correct: boolean }[]
  target: number | null
  rtl: boolean
  colors: Colors
  yLabel: (y: number) => string
  height?: number
}) {
  const values = reps.map((r) => r.angle).concat(target ?? [])
  const low = Math.max(0, Math.floor((Math.min(...values) - 15) / 10) * 10)
  const high = Math.min(180, Math.ceil((Math.max(...values) + 5) / 10) * 10)
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={reps} margin={{ top: 12, bottom: 0, right: rtl ? 0 : 16, left: rtl ? 16 : 0 }}>
        <CartesianGrid stroke={colors.grid} vertical={false} />
        <XAxis dataKey="n" reversed={rtl} tick={tick(colors)} axisLine={false} tickLine={false} />
        <YAxis orientation={rtl ? 'right' : 'left'} domain={[low, high]} tickFormatter={yLabel} tick={tick(colors)} axisLine={false} tickLine={false} width={48} />
        <Tooltip formatter={(v) => yLabel(Number(v))} />
        {target !== null ? <ReferenceLine y={target} stroke={colors.target} strokeDasharray="6 6" strokeWidth={2} /> : null}
        <Bar dataKey="angle" radius={[4, 4, 0, 0]} isAnimationActive={false}>
          {reps.map((r) => (
            <Cell key={r.n} fill={r.correct ? colors.good : colors.error} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
