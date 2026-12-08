"use client"

import { useState } from "react"
import { ArrowRight, CheckCircle2, ChevronRight, ClipboardList, FileCheck2, FileText, Fingerprint, GitCompareArrows, History, PackageCheck, Search, ShieldAlert } from "lucide-react"
import { Approval, Audit, Event, Finding, Invoice, PolicyResult, api, dateLabel, label, money } from "@/lib/api"
import { Badge, Empty, ErrorNotice, statusTone } from "./data-ui"

export function Findings({ findings, openInvoice }: { findings: Finding[]; openInvoice?: (id: string) => void }) {
  return findings.length ? <div className="findings-grid">
    {findings.map((finding, index) => <article className="finding" key={`${finding.invoice_id}-${finding.rule_id}-${index}`}>
      <div className="finding-top">
        <span className={`finding-icon ${statusTone(finding.severity)}`}><ShieldAlert size={19} /></span>
        <div><h3>{label(finding.category)}</h3><span className="mono">{finding.rule_id}</span></div>
        <Badge tone={statusTone(finding.severity)}>{label(finding.severity)}</Badge>
      </div>
      <p>{finding.explanation}</p>
      <dl className="finding-detail">
        <div><dt>Evidence</dt><dd>{finding.evidence}</dd></div>
        <div><dt>Classification</dt><dd>{label(finding.evidence_type)}</dd></div>
        <div><dt>Potential exposure</dt><dd>{money(finding.exposure)}</dd></div>
        <div><dt>Recommended action</dt><dd>{finding.recommended_action}</dd></div>
      </dl>
      <div className="finding-footer"><span>{dateLabel(finding.detected_at)}</span>{openInvoice && <button className="text-button" onClick={() => openInvoice(finding.invoice_id)}>View invoice <ChevronRight size={15} /></button>}</div>
    </article>)}
  </div> : <Empty icon="check">No findings to display.</Empty>
}

export function Comparison({ invoice, audit }: { invoice: Invoice; audit?: Audit }) {
  const po = invoice.purchase_order
  const receipt = invoice.goods_receipt
  const skuList = Array.from(new Set([...invoice.items.map((item) => item.sku), ...(po?.items ?? []).map((item) => item.sku), ...(receipt?.items ?? []).map((item) => item.sku)]))
  const entries = [
    { title: "Invoice", icon: FileText, ref: invoice.number, name: invoice.supplier, total: money(invoice.total, invoice.currency) },
    { title: "Purchase Order", icon: FileCheck2, ref: po?.number, name: po?.supplier, total: po ? money(po.total, po.currency) : undefined },
    { title: "Goods Receipt", icon: PackageCheck, ref: receipt?.number, name: receipt ? `PO ${receipt.po_number}` : undefined, total: receipt ? `${receipt.items.length} received line(s)` : undefined },
  ]

  return <>
    <section className="panel">
      <div className="panel-heading"><div><h2>Three-way comparison</h2><p>Inspect the invoice, purchase order, and receiving record.</p></div><GitCompareArrows size={21} className="subtle-icon" /></div>
      <div className="comparison-cards">
        {entries.map(({ title, icon: Icon, ref, name, total }) => <article key={title}>
          <span className="icon-square"><Icon size={19} /></span><h3>{title}</h3>
          <strong>{ref ?? "No record"}</strong><span>{name ?? "Source unavailable"}</span><span>{total ?? "—"}</span>
        </article>)}
      </div>
      <div className="table-scroll"><table><thead><tr><th>Item</th><th>Invoice qty.</th><th>PO qty.</th><th>Received qty.</th><th>Invoice price</th><th>PO price</th></tr></thead>
        <tbody>{skuList.map((sku) => {
          const item = invoice.items.find((line) => line.sku === sku)
          const expected = po?.items.find((line) => line.sku === sku)
          const received = receipt?.items.find((line) => line.sku === sku)
          return <tr key={sku}><th scope="row" className="mono">{sku}</th><td>{item?.quantity ?? "—"}</td><td>{expected?.quantity ?? "—"}</td><td>{received?.quantity ?? "—"}</td><td>{money(item?.unit_price, invoice.currency)}</td><td>{money(expected?.unit_price, po?.currency)}</td></tr>
        })}</tbody>
      </table></div>
    </section>
    {audit && <section className="panel">
      <div className="panel-heading"><div><h2>Matching result</h2><p>{audit.duration_ms === null ? "Latest stored reconciliation" : `Audit duration: ${audit.duration_ms.toLocaleString("en-US", { maximumFractionDigits: 2 })} ms`}</p></div><Badge tone={statusTone(audit.status)}>{label(audit.status)}</Badge></div>
      {audit.discrepancies.length ? <div className="table-scroll"><table><thead><tr><th>Field</th><th>Expected</th><th>Actual</th><th>Difference</th><th>Evidence</th><th>Next action</th></tr></thead><tbody>
        {audit.discrepancies.map((item, index) => <tr key={`${item.field}-${index}`}><th scope="row">{label(item.field)}</th><td>{item.expected}</td><td>{item.actual}</td><td>{item.difference}</td><td>{item.evidence}</td><td>{item.recommended_action}</td></tr>)}
      </tbody></table></div> : <Empty icon="check">No purchase order or receiving discrepancies were reported.</Empty>}
    </section>}
    {audit?.stages?.length ? <section className="panel">
      <div className="panel-heading"><div><h2>Audit execution</h2><p>Recorded stages and outcomes</p></div><ClipboardList size={20} className="subtle-icon" /></div>
      <ol className="stage-list">{audit.stages.map((stage) => <li key={stage.name}>
        <span className="stage-marker"><CheckCircle2 size={17} /></span><div><strong>{label(stage.name)}</strong><p>{stage.detail}</p></div><Badge tone={statusTone(stage.status)}>{label(stage.status)}</Badge>
      </li>)}</ol>
    </section> : null}
  </>
}

export const defaultQuestion = "What happens when a supplier changes its bank account?"

const questions = [
  defaultQuestion,
  "Can an invoice above $25,000 be approved by one manager?",
  "Is a purchase order mandatory?",
  "What is the permitted unit price variance?",
  "Can payment be approved without a goods receipt?",
]

export function PolicySearch({ initialQuery = "", initialResult, onResult }: { initialQuery?: string; initialResult?: PolicyResult; onResult: (result: PolicyResult) => void }) {
  const [query, setQuery] = useState(initialQuery)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function search(question: string) {
    if (!question.trim()) return
    setQuery(question)
    setBusy(true)
    setError("")
    try {
      onResult(await api<PolicyResult>("/policies/search", { query: question.trim() }))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Policy retrieval could not be completed.")
    } finally {
      setBusy(false)
    }
  }
  return <div className="content-stack">
    <section className="panel">
      <div className="panel-heading"><div><h2>Find policy evidence</h2><p>Search synthetic finance policies using ranked lexical retrieval.</p></div><Fingerprint size={21} className="subtle-icon" /></div>
      <form className="search-form" onSubmit={(event) => { event.preventDefault(); void search(query) }}>
        <label className="field"><span>Policy question</span><input maxLength={300} value={query} onChange={(event) => setQuery(event.target.value)} placeholder={defaultQuestion} required /></label>
        <button type="submit" className="button button-primary" disabled={busy}><Search size={16} /> {busy ? "Searching…" : "Search Policies"}</button>
      </form>
      <div className="chips">{questions.map((question) => <button key={question} className="chip" type="button" disabled={busy} onClick={() => void search(question)}>{question}</button>)}</div>
      {error && <ErrorNotice message={error} />}
    </section>
    {initialResult && <section className="panel">
      <div className="panel-heading"><div><h2>Policy evidence</h2><p>Deterministic response based on retrieved excerpts.</p></div><Badge tone={initialResult.abstained ? "warning" : "success"}>{initialResult.abstained ? "Insufficient evidence" : "Lexical retrieval"}</Badge></div>
      <p className="policy-answer">{initialResult.answer}</p>
      <div className="policy-sources">{initialResult.results.map((result) => <article key={`${result.id}-${result.section}`}>
        <h3>{result.title}</h3><p className="policy-ref">{result.id} · Version {result.version} · {result.section}</p><blockquote>{result.excerpt}</blockquote>
      </article>)}</div>
    </section>}
  </div>
}

const actions = [
  { value: "approve", name: "Approve" },
  { value: "reject", name: "Reject" },
  { value: "escalate", name: "Escalate" },
  { value: "resolve", name: "Resolve" },
] as const
type Decision = (typeof actions)[number]["value"]

export function ApprovalDetail({ approval, events, policy, onDecision, viewAudit }: { approval: Approval; events: Event[]; policy?: PolicyResult; onDecision: (value: Approval) => void; viewAudit: () => void }) {
  const [decision, setDecision] = useState<Decision | null>(null)
  const [reason, setReason] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const state = label(approval.state)
  const isPending = /^Pending Review$/i.test(state)
  const isEscalated = /^Escalated$/i.test(state)
  const hasCritical = approval.findings.some((finding) => /critical/i.test(finding.severity))
  const available = actions.filter(({ value }) => isPending ? value !== "resolve" : isEscalated ? value === "resolve" || value === "reject" || value === "approve" : false)
  const history = approval.review_history ?? events.filter((event) => event.invoice_id === approval.invoice_id && event.new_state)
  const references = Array.from(new Map([...(approval.policy_references ?? []), ...(policy?.results ?? [])]
    .map((result) => [`${result.id}-${result.section}`, result])).values())

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!decision || !reason.trim()) return
    setError("")
    setBusy(true)
    try {
      const result = await api<Approval>(`/approvals/${approval.id}/decision`, { decision, reason: reason.trim() })
      onDecision(result)
      setDecision(null)
      setReason("")
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The review decision could not be saved.")
    } finally {
      setBusy(false)
    }
  }

  return <div className="content-stack">
    <section className="panel">
      <div className="panel-heading"><div><h2>{approval.number}</h2><p>{approval.supplier} · {money(approval.total)}</p></div><Badge tone={statusTone(state)}>{state}</Badge></div>
      <dl className="summary-list"><div><dt>Potential exposure</dt><dd>{money(approval.exposure)}</dd></div></dl>
      {hasCritical && <p className="inline-warning"><ShieldAlert size={18} /> Critical findings prevent approval while they remain unresolved.</p>}
      {available.length > 0 ? <form className="decision-form" onSubmit={(event) => void submit(event)}>
        <div className="decision-options">{available.map(({ value, name }) => <button type="button" className={`button ${decision === value ? "button-primary" : "button-outline"}`} key={value} aria-pressed={decision === value} disabled={busy || (value === "approve" && hasCritical)} onClick={() => setDecision(value)}>{name}</button>)}</div>
        {decision && <><label className="field"><span>Decision reason</span><textarea required minLength={5} maxLength={400} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Describe the evidence or follow-up required." /></label><button type="submit" className="button button-primary" disabled={busy || reason.trim().length < 5}>{busy ? "Saving…" : "Submit Decision"} <ArrowRight size={16} /></button></>}
      </form> : <p className="calculation-note"><CheckCircle2 size={18} /> This sandbox review has a recorded decision.</p>}
      {error && <ErrorNotice message={error} />}
    </section>
    <section className="panel"><div className="panel-heading"><div><h2>Supporting findings</h2><p>Evidence and recommended action for this invoice.</p></div></div><Findings findings={approval.findings} /></section>
    {references?.length ? <section className="panel"><div className="panel-heading"><div><h2>Retrieved policy references</h2><p>{policy?.query ?? "Policies linked to the audit findings."}</p></div></div><ul className="policy-brief">{references.map((item) => <li key={`${item.id}-${item.section}`}><strong>{item.title} · Version {item.version}</strong><p>{item.excerpt}</p></li>)}</ul></section> : null}
    <section className="panel">
      <div className="panel-heading"><div><h2>Review history</h2><p>Decisions recorded for this invoice.</p></div><button className="button button-outline button-small" onClick={viewAudit}><History size={16} /> View Audit Trail</button></div>
      <EventTable events={history} />
    </section>
  </div>
}

export function EventTable({ events }: { events: Event[] }) {
  return events.length ? <div className="table-scroll"><table><thead><tr><th>Event</th><th>Invoice ID</th><th>Actor</th><th>State transition</th><th>Reason</th><th>Time (UTC)</th><th>Correlation</th></tr></thead>
    <tbody>{events.map((event) => <tr key={event.id}>
      <th scope="row"><strong>{label(event.action)}</strong><small className="mono detail-sub" title={event.id}>{event.id.slice(0, 12)}</small></th>
      <td className="mono">{event.invoice_id ?? "—"}</td><td>{event.actor}</td>
      <td>{event.previous_state || event.new_state ? `${label(event.previous_state)} → ${label(event.new_state)}` : "—"}</td><td>{event.reason ?? "—"}</td>
      <td><time dateTime={event.timestamp}>{event.timestamp.replace("T", " ").slice(0, 19)}</time></td><td className="mono" title={event.correlation_id}>{event.correlation_id.slice(0, 12)}</td>
    </tr>)}</tbody></table></div> : <Empty icon="help">No events have been recorded for this view.</Empty>
}
