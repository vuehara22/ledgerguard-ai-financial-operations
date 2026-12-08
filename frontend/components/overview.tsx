"use client"

import { Activity, ArrowDownRight, ArrowRight, ChartNoAxesCombined, CircleDollarSign, Clock3, Files, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react"
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { Dashboard, dateLabel, label, money } from "@/lib/api"
import { Empty } from "./data-ui"

const riskColors: Record<string, string> = {
  Critical: "#a73530",
  High: "#ca7850",
  Medium: "#b88a25",
  Low: "#7e9a92",
  Clear: "#0e765a",
}
const categoryPalette = ["#0c7458", "#54a88d", "#76b5a2", "#a7cfc2", "#c7e1d9"]

export function Overview({ data, start, go }: { data: Dashboard; start: () => void; go: (view: "risk" | "approvals" | "invoices") => void }) {
  const metrics = [
    { label: "Invoice volume", value: money(data.invoice_volume), note: "Gross invoice value", icon: CircleDollarSign },
    { label: "Invoices processed", value: data.invoices_processed.toLocaleString("en-US"), note: "Invoices with an audit result", icon: Files },
    { label: "Potential exposure", value: money(data.potential_exposure), note: "Counted once per invoice", icon: ShieldAlert, tone: "attention" },
    { label: "Reconciliation rate", value: `${new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 }).format(data.reconciliation_rate)}%`, note: "Fully matched audits", icon: ChartNoAxesCombined },
  ]

  const categories = [...data.exceptions_by_category].sort((first, second) => second.count - first.count)
  const largestCategory = Math.max(1, ...categories.map((category) => category.count))
  const supplierTotal = data.supplier_risk.reduce((sum, category) => sum + category.count, 0)
  const chartActivity = [...data.activity].sort((first, second) => first.date.localeCompare(second.date)).map(({ date, count }) => ({
    label: dateLabel(date),
    short: new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" }).format(new Date(date)),
    count,
  }))

  return (
    <div className="overview">
      <section className="overview-banner">
        <div className="overview-banner-grid" />
        <div className="overview-banner-text">
          <div className="banner-kicker"><Sparkles size={14} /> Guided financial audit</div>
          <h2>Follow an invoice from intake to decision.</h2>
          <p>Review a synthetic manufacturing invoice and investigate a duplicate request and changed supplier account.</p>
          <button className="button button-invert" onClick={start}>Start Guided Demo <ArrowRight size={16} /></button>
        </div>
        <div className="banner-shield" aria-hidden="true"><div><div><ShieldCheck size={80} strokeWidth={1.05} /></div></div></div>
      </section>
      <div className="metrics-grid">
        {metrics.map(({ label, value, note, icon: Icon, tone }) => <article className="metric panel" key={label}>
          <div className="metric-head"><span>{label}</span><span className={`metric-icon ${tone ?? ""}`}><Icon size={17} /></span></div>
          <strong>{value}</strong><small>{note}</small>
        </article>)}
      </div>
      <div className="secondary-metrics panel">
        <button onClick={() => go("risk")}><span className="icon-square"><ArrowDownRight size={17} /></span><span>Duplicate invoice exposure<strong>{money(data.duplicate_exposure)}</strong></span><ArrowRight size={16} className="secondary-arrow" /></button>
        <button onClick={() => go("approvals")}><span className="icon-square"><ShieldCheck size={17} /></span><span>Pending approvals<strong>{data.pending_approvals.toLocaleString("en-US")}</strong></span><ArrowRight size={16} className="secondary-arrow" /></button>
        <button onClick={() => go("invoices")}><span className="icon-square"><Clock3 size={17} /></span><span>Average measured processing time<strong>{data.average_processing_ms === null ? "—" : `${new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(data.average_processing_ms)} ms`}</strong></span><ArrowRight size={16} className="secondary-arrow" /></button>
      </div>
      <div className="dashboard-panels">
        <section className="panel activity-panel">
          <div className="panel-heading"><div><h2>Invoice processing activity</h2><p>Processed invoices by invoice date</p></div><Activity className="subtle-icon" size={20} /></div>
          {chartActivity.length ? <div className="activity-chart" role="img" aria-label="Area chart of processed invoice counts by date">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartActivity} margin={{ top: 15, right: 12, left: -22, bottom: 0 }}>
                <defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#42aa85" stopOpacity={0.25} /><stop offset="100%" stopColor="#42aa85" stopOpacity={0.025} /></linearGradient></defs>
                <CartesianGrid vertical={false} stroke="#e7edeb" strokeDasharray="4 4" />
                <XAxis dataKey="short" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#627370" }} minTickGap={20} tickMargin={9} />
                <YAxis tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#627370" }} allowDecimals={false} />
                <Tooltip contentStyle={{ borderRadius: 9, border: "1px solid #dfebe7" }} labelFormatter={(_, payload) => payload[0]?.payload.label ?? ""} formatter={(value) => [value, "Invoices"]} />
                <Area type="monotone" dataKey="count" stroke="#0d805f" strokeWidth={2.5} fill="url(#activityFill)" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div> : <Empty>Activity will appear after invoices are processed.</Empty>}
        </section>
        <section className="panel supplier-panel">
          <div className="panel-heading"><div><h2>Supplier risk distribution</h2><p>Suppliers by highest active risk level</p></div></div>
          {supplierTotal > 0 ? <>
            <div className="supplier-chart" role="img" aria-label={data.supplier_risk.map((item) => `${label(item.category)}: ${item.count}`).join(", ")}>
              <ResponsiveContainer width="100%" height="100%"><PieChart>
                <Pie data={data.supplier_risk} dataKey="count" nameKey="category" innerRadius={49} outerRadius={68} paddingAngle={3} stroke="none" isAnimationActive={false}>
                  {data.supplier_risk.map((item) => <Cell key={item.category} fill={riskColors[item.category] ?? "#87938e"} />)}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: 9, border: "1px solid #dfebe7" }} />
              </PieChart></ResponsiveContainer>
              <div className="supplier-total"><strong>{supplierTotal}</strong><small>Suppliers</small></div>
            </div>
            <ul className="chart-legend">{data.supplier_risk.map((item) => <li key={item.category}><span style={{ background: riskColors[item.category] ?? "#87938e" }} /> {label(item.category)} <strong>{item.count}</strong></li>)}</ul>
          </> : <Empty>No supplier risk data is available.</Empty>}
        </section>
      </div>
      <section className="panel exception-summary">
        <div className="panel-heading"><div><h2>Financial exceptions by category</h2><p>Counts may include several findings for a single invoice.</p></div><button className="button button-outline button-small" onClick={() => go("risk")}>View Risk Center <ArrowRight size={15} /></button></div>
        {categories.length ? <ul className="category-list">{categories.map((item, index) => <li key={item.category}>
          <span>{label(item.category)}</span><span className="category-track"><span style={{ width: `${100 * item.count / largestCategory}%`, background: categoryPalette[index % categoryPalette.length] }} /></span><strong>{item.count}</strong>
        </li>)}</ul> : <Empty icon="check">No financial exceptions have been recorded.</Empty>}
        <div className="evidence-count"><span><strong>{data.confirmed_rule_violations}</strong> confirmed rule violations</span><span><strong>{data.unverified_anomalies}</strong> unverified anomalies</span></div>
        <p className="panel-footnote">Potential exposure is a rule-based estimate for investigation, and actual savings depend on the outcome of review. Unverified anomalies are labeled in the Risk Center.</p>
      </section>
    </div>
  )
}
