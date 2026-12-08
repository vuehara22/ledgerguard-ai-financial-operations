"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { ArrowLeft, ArrowRight, BookOpen, Building2, Calculator, Check, ChevronDown, ChevronRight, CircleHelp, ClipboardCheck, FileSearch, Files, GitCompareArrows, History, LayoutDashboard, Menu, RotateCcw, Search, ShieldAlert, ShieldCheck, Workflow, X } from "lucide-react"
import { Approval, Audit, Dashboard, Event, Finding, Invoice, PolicyResult, Sample, Vendor, api, dateLabel, label, money } from "@/lib/api"
import { Brand } from "./brand"
import { Badge, Empty, ErrorNotice, Loading, statusTone } from "./data-ui"
import { DocumentPanel } from "./document-panel"
import { Overview } from "./overview"
import { ApprovalDetail, Comparison, EventTable, Findings, PolicySearch, defaultQuestion } from "./review-panels"
import { RoiCalculator } from "./roi"

const operations = [
  { key: "overview", name: "Overview", icon: LayoutDashboard },
  { key: "invoices", name: "Invoice Inbox", icon: Files },
  { key: "documents", name: "Document Intelligence", icon: FileSearch },
  { key: "reconciliation", name: "Reconciliation", icon: GitCompareArrows },
  { key: "risk", name: "Risk Center", icon: ShieldAlert },
  { key: "suppliers", name: "Suppliers", icon: Building2 },
] as const
const governance = [
  { key: "policy", name: "Policy Intelligence", icon: BookOpen },
  { key: "approvals", name: "Approvals", icon: ClipboardCheck },
  { key: "audit", name: "Audit Trail", icon: History },
] as const
const resources = [{ key: "impact", name: "Business Impact", icon: Calculator }] as const
const navigation = [...operations, ...governance, ...resources]
type View = (typeof navigation)[number]["key"]
type Row = Invoice | Finding | Vendor | Approval | Event | Sample

const subtitles: Record<View, string> = {
  overview: "Monitor invoice processing, financial exposure, and outstanding reviews.",
  invoices: "Search synthetic invoices and open a record for review.",
  documents: "Extract and validate the fields that drive reconciliation.",
  reconciliation: "Compare invoice, purchase order, and goods receipt records.",
  risk: "Investigate rule violations and unverified anomalies.",
  suppliers: "Inspect supplier authorization, payment terms, and synthetic account references.",
  policy: "Retrieve versioned excerpts from the sandbox’s financial policies.",
  approvals: "Review evidence and record a decision in the sandbox.",
  audit: "Inspect operational and review events recorded in this sandbox.",
  impact: "Estimate recoverable leakage, team capacity, and implementation payback.",
}

const endpoints: Partial<Record<View, string>> = {
  invoices: "/invoices",
  documents: "/samples",
  reconciliation: "/invoices",
  risk: "/exceptions",
  suppliers: "/vendors",
  approvals: "/approvals",
  audit: "/audit-events",
}

const guideStages = [
  { view: "documents", label: "Extract invoice" },
  { view: "reconciliation", label: "Reconcile & investigate" },
  { view: "policy", label: "Retrieve policy" },
  { view: "approvals", label: "Record decision" },
  { view: "audit", label: "Inspect audit trail" },
  { view: "impact", label: "Estimate impact" },
] as const

export function Workspace() {
  const parameters = useSearchParams()
  const route = parameters.get("view")
  const view = navigation.find(({ key }) => key === route)?.key ?? "overview"
  const heading = navigation.find(({ key }) => key === view)?.name ?? "Overview"
  const [dashboard, setDashboard] = useState<Dashboard>()
  const [ready, setReady] = useState(false)
  const [list, setList] = useState<{ view: View; rows: Row[] }>()
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [refresh, setRefresh] = useState(0)
  const [search, setSearch] = useState("")
  const [menu, setMenu] = useState(false)
  const [resetOpen, setResetOpen] = useState(false)
  const [guide, setGuide] = useState(false)
  const [guideProgress, setGuideProgress] = useState(-1)
  const [invoice, setInvoice] = useState<Invoice>()
  const [audit, setAudit] = useState<Audit>()
  const [policy, setPolicy] = useState<PolicyResult>()
  const [approval, setApproval] = useState<Approval>()
  const [events, setEvents] = useState<Event[]>([])

  const guideIndex = guideStages.findIndex((stage) => stage.view === view)

  const go = useCallback((next: View) => {
    const url = next === "overview" ? "/demo" : `/demo?view=${next}`
    if (location.pathname + location.search !== url) window.history.pushState(null, "", url)
    setMenu(false)
    setSearch("")
    setError("")
  }, [])

  useEffect(() => {
    const state = { live: true }
    async function load() {
      try {
        const value = await api<Dashboard>("/dashboard")
        if (state.live) {
          setDashboard(value)
          setReady(true)
        }
      } catch (cause) {
        if (state.live) setError(cause instanceof Error ? cause.message : "Could not load the dashboard.")
      }
    }
    void load()
    return () => { state.live = false }
  }, [refresh])

  useEffect(() => {
    const endpoint = endpoints[view]
    if (!ready || !endpoint) return
    const state = { live: true }
    async function load() {
      try {
        const rows = await api<Row[]>(endpoint as string)
        if (state.live) setList({ view, rows })
      } catch (cause) {
        if (state.live) setError(cause instanceof Error ? cause.message : "The requested records could not be loaded.")
      }
    }
    void load()
    return () => { state.live = false }
  }, [view, ready, refresh])

  async function operation(message: string, task: () => Promise<void>) {
    setBusy(message)
    setError("")
    try {
      await task()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The operation could not be completed.")
    } finally {
      setBusy("")
    }
  }

  async function runAudit(id: string) {
    await operation("Executing the financial audit…", async () => {
      const result = await api<Audit>("/audits/run", { invoice_id: id })
      setAudit(result)
      setInvoice(result.invoice)
      setApproval(undefined)
      if (guide) setGuideProgress((progress) => Math.max(progress, 1))
      go("reconciliation")
    })
  }

  async function selectInvoice(id: string) {
    await operation("Loading invoice…", async () => {
      setInvoice(await api<Invoice>(`/invoices/${id}`))
      setAudit(undefined)
      setApproval(undefined)
      go("reconciliation")
    })
  }

  async function reviewApproval(id: string) {
    await operation("Loading approval…", async () => {
      setApproval(await api<Approval>(`/approvals/${id}`))
      go("approvals")
    })
  }

  async function findPolicy() {
    await operation("Retrieving policy evidence…", async () => {
      setPolicy(await api<PolicyResult>("/policies/search", { query: defaultQuestion }))
      if (guide) setGuideProgress((progress) => Math.max(progress, 2))
      go("policy")
    })
  }

  async function reset() {
    await operation("Resetting the sandbox…", async () => {
      await api("/demo/reset", {})
      setInvoice(undefined)
      setAudit(undefined)
      setPolicy(undefined)
      setApproval(undefined)
      setEvents([])
      setGuide(false)
      setGuideProgress(-1)
      setList(undefined)
      setResetOpen(false)
      go("overview")
      setRefresh((value) => value + 1)
    })
  }

  function start() {
    setGuide(true)
    setGuideProgress(-1)
    setInvoice(undefined)
    setAudit(undefined)
    setApproval(undefined)
    setPolicy(undefined)
    go("documents")
  }

  function decisionSaved(next: Approval) {
    setApproval(next)
    setEvents(next.review_history)
    if (guide) setGuideProgress((progress) => Math.max(progress, 3))
  }

  const rows = list?.view === view ? list.rows : undefined
  const normalizedSearch = search.trim().toLowerCase()
  const matchingRows = useMemo(() => {
    const terms = normalizedSearch.split(/\s+/).filter(Boolean)
    if (!terms.length) return rows
    return rows?.filter((row) => terms.every((term) => JSON.stringify(row).toLowerCase().includes(term)))
  }, [rows, normalizedSearch])

  function navGroup(title: string, links: readonly (typeof navigation)[number][]) {
    return <div className="nav-group">
      <div className="nav-label">{title}</div>
      {links.map(({ key, icon: Icon, name }) => <Link className={`nav-item ${view === key ? "selected" : ""}`} aria-current={view === key ? "page" : undefined} href={key === "overview" ? "/demo" : `/demo?view=${key}`} key={key} onClick={(event) => {
        if (event.button === 0 && !(event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)) {
          event.preventDefault()
          if (key === "overview") {
            setRefresh((value) => value + 1)
          }
          go(key)
        }
      }}><Icon size={17} /> <span>{name}</span>{view === key && <span className="active-nav-mark" />}</Link>)}
    </div>
  }

  const approvalId = audit?.approval_id ?? invoice?.approval_id
  const findings = audit?.findings ?? invoice?.findings ?? []
  const resultToShow = audit ?? (invoice?.discrepancies?.length ? { invoice, status: invoice.status, discrepancies: invoice.discrepancies, findings, approval_id: invoice.approval_id ?? null, duration_ms: null } : undefined)

  return <div className="workspace">
    {menu && <button className="nav-backdrop" onClick={() => setMenu(false)} aria-label="Close workspace navigation" />}
    <aside className={`sidebar ${menu ? "sidebar-open" : ""}`} aria-label="Workspace navigation">
      <div className="sidebar-brand"><Brand /><button className="icon-button menu-close" aria-label="Close navigation" onClick={() => setMenu(false)}><X size={21} /></button></div>
      <nav>
        {navGroup("Operations", operations)}
        {navGroup("Governance", governance)}
        {navGroup("Resources", resources)}
        <Link className="nav-item architecture-link" href="/architecture"><Workflow size={17} /> <span>Architecture</span><ArrowRight size={13} className="nav-external" /></Link>
      </nav>
      <div className="sidebar-footer">
        <div className="sandbox-card"><span className="sandbox-icon"><ShieldCheck size={18} /></span><span><strong>Demo sandbox</strong><small>Synthetic data only</small></span></div>
        <Link href="/" className="nav-item back-link"><ArrowLeft size={16} /> Product website</Link>
      </div>
    </aside>
    <div className="workspace-body">
      <header className="workspace-topbar">
        <div className="breadcrumb"><button className="icon-button menu-open" aria-label="Open navigation" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={21} /></button><span>Workspace</span><ChevronRight size={14} /><strong>{heading}</strong></div>
        <div className="workspace-controls">
          <Link className="icon-button workspace-help" href="/architecture" title="Architecture" aria-label="View architecture"><CircleHelp size={19} /></Link>
          <div className="reset-control">
            <button className="sandbox-button" aria-expanded={resetOpen} onClick={() => setResetOpen((open) => !open)}><span className="live-dot" /> Sandbox <ChevronDown size={15} /></button>
            {resetOpen && <div className="reset-menu"><strong>Reset synthetic data?</strong><p>This removes uploads and review decisions from your current sandbox.</p><button className="button button-outline button-small" disabled={!!busy || !ready} onClick={() => void reset()}><RotateCcw size={15} /> Reset Demo</button></div>}
          </div>
        </div>
      </header>
      <main className="workspace-main">
        <div className="workspace-heading"><div><h1>{view === "overview" ? "Financial Operations Overview" : heading}</h1><p>{subtitles[view]}</p></div>{view === "overview" && <div className="environment-tag"><span className="live-dot" /> Synthetic dataset</div>}</div>
        {guide && view !== "overview" && <nav className="guide" aria-label="Guided audit steps">{guideStages.map((stage, index) => <button key={stage.view} className={`guide-step ${index === guideIndex ? "current" : ""} ${index <= guideProgress ? "finished" : ""}`} disabled={index > Math.max(guideIndex, guideProgress) || !!busy} aria-current={index === guideIndex ? "step" : undefined} onClick={() => go(stage.view)}><span>{index <= guideProgress ? <Check size={13} /> : index + 1}</span>{stage.label}</button>)}</nav>}
        {busy && <div className="busy-banner" role="status"><span className="live-dot" />{busy}</div>}
        {error && <ErrorNotice message={error} retry={!busy ? () => { setError(""); setRefresh((value) => value + 1) } : undefined} />}
        {!ready && !error && <Loading />}
        {ready && <div className="content-stack">
          {view === "overview" && dashboard && <Overview data={dashboard} start={start} go={go} />}
          {view === "invoices" && <section className="panel">
            <div className="panel-heading"><div><h2>All invoices</h2><p>{rows?.length ?? "—"} source records</p></div><button className="button button-primary button-small" onClick={() => go("documents")}>Open Document Intelligence <ArrowRight size={15} /></button></div>
            <SearchBox value={search} onChange={setSearch} label="Search invoices" />
            {matchingRows ? <InvoiceTable invoices={matchingRows as Invoice[]} onSelect={(id) => void selectInvoice(id)} /> : !error && <Loading />}
          </section>}
          {view === "documents" && (rows ? <DocumentPanel samples={rows as Sample[]} guided={guide} runSampleAudit={(id) => void runAudit(id)} onSubmitted={(item) => { setInvoice(item); setAudit(undefined); go("reconciliation") }} /> : !error && <Loading />)}
          {view === "reconciliation" && (invoice ? <>
            <section className="panel invoice-summary"><div className="panel-heading"><div><h2>{invoice.number}</h2><p>{invoice.supplier} · {dateLabel(invoice.date)}</p></div><Badge tone={statusTone(invoice.status)}>{label(invoice.status)}</Badge></div>
              <dl className="invoice-meta"><div><dt>Total</dt><dd>{money(invoice.total, invoice.currency)}</dd></div><div><dt>Purchase order</dt><dd>{invoice.po_number}</dd></div><div><dt>Payment terms</dt><dd>{invoice.payment_terms}</dd></div><div><dt>Account reference</dt><dd className="mono">{invoice.account_ref}</dd></div></dl>
              <div className="inline-actions"><button className="button button-primary" disabled={!!busy} onClick={() => void runAudit(invoice.id)}>{audit ? "Rerun Financial Audit" : "Run Financial Audit"} <ArrowRight size={16} /></button><button className="button button-outline" onClick={() => go("invoices")}>Invoice Inbox</button></div></section>
            <Comparison invoice={invoice} audit={resultToShow} />
            <section className="panel"><div className="panel-heading"><div><h2>Detected exceptions</h2><p>Review the rule evidence and potential impact before making a decision.</p></div><ShieldAlert size={21} className="subtle-icon" /></div><Findings findings={findings} />
              <div className="inline-actions section-actions"><button className="button button-primary" disabled={!!busy} onClick={() => void findPolicy()}>Find Policy Evidence <ArrowRight size={16} /></button>{!guide && approvalId && <button className="button button-outline" disabled={!!busy} onClick={() => void reviewApproval(approvalId)}>Review Approval</button>}</div>
            </section>
          </> : <section className="panel"><div className="panel-heading"><div><h2>Select an invoice to reconcile</h2><p>Open an existing invoice or submit a reviewed PDF.</p></div></div>{rows ? <InvoiceTable invoices={rows as Invoice[]} onSelect={(id) => void selectInvoice(id)} /> : !error && <Loading />}</section>)}
          {view === "risk" && <section className="panel"><div className="panel-heading"><div><h2>Financial exceptions</h2><p>Potential exposure values are estimates and can overlap across findings for a single invoice.</p></div></div><SearchBox value={search} onChange={setSearch} label="Search exceptions" />{matchingRows ? <Findings findings={matchingRows as Finding[]} openInvoice={(id) => void selectInvoice(id)} /> : !error && <Loading />}</section>}
          {view === "suppliers" && <section className="panel"><div className="panel-heading"><div><h2>Supplier directory</h2><p>{rows?.length ?? "—"} synthetic supplier records</p></div></div><SearchBox value={search} onChange={setSearch} label="Search suppliers" />{matchingRows ? <VendorTable vendors={matchingRows as Vendor[]} /> : !error && <Loading />}</section>}
          {view === "policy" && <><PolicySearch initialQuery={policy?.query} initialResult={policy} onResult={setPolicy} />{approvalId && <div className="inline-actions"><button className="button button-primary" disabled={!!busy} onClick={() => void reviewApproval(approvalId)}>Review Approval <ArrowRight size={16} /></button></div>}</>}
          {view === "approvals" && (approval ? <><div><button className="button button-outline button-small" onClick={() => setApproval(undefined)}><ArrowLeft size={15} /> All approvals</button></div>
            <ApprovalDetail key={approval.id} approval={approval} events={events} policy={approval.invoice_id === invoice?.id ? policy : undefined} onDecision={decisionSaved} viewAudit={() => { if (guide) setGuideProgress((progress) => Math.max(progress, 4)); go("audit") }} />
          </> : <section className="panel"><div className="panel-heading"><div><h2>Approval queue</h2><p>Open a review to inspect evidence and record a decision.</p></div></div><SearchBox value={search} onChange={setSearch} label="Search approvals" />{matchingRows ? <ApprovalTable approvals={matchingRows as Approval[]} onSelect={(id) => void reviewApproval(id)} /> : !error && <Loading />}</section>)}
          {view === "audit" && <section className="panel"><div className="panel-heading"><div><h2>Audit events</h2><p>Sandbox events are recorded with actor, reason, state, and correlation identifiers.</p></div>{guide && <button className="button button-primary button-small" onClick={() => { setGuideProgress(5); go("impact") }}>View Business Impact <ArrowRight size={15} /></button>}</div><SearchBox value={search} onChange={setSearch} label="Search audit events" />{matchingRows ? <EventTable events={matchingRows as Event[]} /> : !error && <Loading />}</section>}
          {view === "impact" && <RoiCalculator />}
        </div>}
      </main>
    </div>
  </div>
}

function SearchBox({ value, onChange, label: name }: { value: string; onChange: (value: string) => void; label: string }) {
  return <label className="workspace-search"><Search size={17} /><input aria-label={name} value={value} onChange={(event) => onChange(event.target.value)} placeholder={name} /></label>
}

function InvoiceTable({ invoices, onSelect }: { invoices: Invoice[]; onSelect: (id: string) => void }) {
  return invoices.length ? <div className="table-scroll"><table><thead><tr><th>Invoice</th><th>Supplier</th><th>Date</th><th>Purchase order</th><th className="amount">Total</th><th>Match status</th><th><span className="sr-only">Action</span></th></tr></thead><tbody>
    {invoices.map((item) => <tr key={item.id}><th scope="row"><button className="text-button mono" onClick={() => onSelect(item.id)}>{item.number}</button></th><td>{item.supplier}</td><td>{dateLabel(item.date)}</td><td className="mono">{item.po_number}</td><td className="amount">{money(item.total, item.currency)}</td><td><Badge tone={statusTone(item.status)}>{label(item.status)}</Badge></td><td><button className="icon-button" aria-label={`Open ${item.number}`} onClick={() => onSelect(item.id)}><ChevronRight size={17} /></button></td></tr>)}
  </tbody></table></div> : <Empty>No invoices match your search.</Empty>
}

function VendorTable({ vendors }: { vendors: Vendor[] }) {
  return vendors.length ? <div className="table-scroll"><table><thead><tr><th>Supplier</th><th>Vendor ID</th><th>Authorization</th><th>Synthetic account reference</th><th>Payment terms</th></tr></thead><tbody>
    {vendors.map((item) => <tr key={item.id}><th scope="row">{item.name}</th><td className="mono">{item.id}</td><td><Badge tone={item.authorized ? "success" : "danger"}>{item.authorized ? "Authorized" : "Unauthorized"}</Badge></td><td className="mono">{item.account_ref}</td><td>{item.payment_terms}</td></tr>)}
  </tbody></table></div> : <Empty>No suppliers match your search.</Empty>
}

function ApprovalTable({ approvals, onSelect }: { approvals: Approval[]; onSelect: (id: string) => void }) {
  return approvals.length ? <div className="table-scroll"><table><thead><tr><th>Invoice</th><th>Supplier</th><th className="amount">Invoice total</th><th className="amount">Potential exposure</th><th>Review state</th><th><span className="sr-only">Action</span></th></tr></thead><tbody>
    {approvals.map((item) => <tr key={item.id}><th scope="row"><button className="text-button mono" onClick={() => onSelect(item.id)}>{item.number}</button></th><td>{item.supplier}</td><td className="amount">{money(item.total)}</td><td className="amount">{money(item.exposure)}</td><td><Badge tone={statusTone(item.state)}>{label(item.state)}</Badge></td><td><button className="icon-button" aria-label={`Review ${item.number}`} onClick={() => onSelect(item.id)}><ChevronRight size={17} /></button></td></tr>)}
  </tbody></table></div> : <Empty>No approvals match your search.</Empty>
}
