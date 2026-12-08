import Link from "next/link"
import { ArrowDown, ArrowDownRight, ArrowRight, BadgeCheck, BookOpen, ChevronRight, CircleAlert, ClipboardCheck, FileCheck2, FileText, Fingerprint, Layers3, LockKeyhole, ScanLine, ShieldCheck, Workflow } from "lucide-react"
import { Brand } from "@/components/brand"

const portfolioUrl = "https://valeriauehara.com/"
const repositoryUrl = process.env.NEXT_PUBLIC_REPOSITORY_URL

const controls = [
  { label: "Invoice intelligence", icon: ScanLine, description: "Extract document fields, review source values, and validate line items before they enter the reconciliation workflow." },
  { label: "Three-way matching", icon: Layers3, description: "Compare each invoice with the purchase order and goods receipt using explainable rules and configurable tolerances." },
  { label: "Risk detection", icon: Fingerprint, description: "Identify duplicate invoices, supplier account changes, and other exceptions. Inspect the evidence behind every finding." },
  { label: "Human approval", icon: ClipboardCheck, description: "Escalate or reject exceptions with a documented reason and review the resulting audit history." },
]

export default function LandingPage() {
  const showcase = process.env.LEDGERGUARD_SHOWCASE === "1"
  const demoLabel = showcase ? "Explore the Demo" : "Launch Interactive Demo"

  return (
    <div className="landing" id="top">
      <header className="landing-header">
        <div className="landing-container landing-nav">
          <Brand />
          <nav aria-label="Main navigation" className="landing-nav-links">
            <a href="#capabilities">Capabilities</a>
            <a href="#workflow">Workflow</a>
            <Link href="/architecture">Architecture</Link>
          </nav>
          <Link className="button button-outline" href="/demo">Open demo <ArrowRight size={16} /></Link>
        </div>
      </header>
      <main>
        <section className="landing-hero">
          <div className="landing-container landing-hero-inner">
            <div className="landing-hero-copy">
              <div className="landing-eyebrow"><ShieldCheck size={16} /> Financial operations intelligence</div>
              <h1>Stop financial leakage before money leaves your business.</h1>
              <p>AI-powered invoice intelligence, automated reconciliation and financial risk detection designed for modern finance teams.</p>
              <div className="landing-actions">
                <Link className="button button-primary" href="/demo">{demoLabel} <ArrowRight size={18} /></Link>
                <Link className="button button-outline" href="/architecture">Explore Architecture</Link>
              </div>
              <div className="landing-demo-note"><span className="live-dot" /> Functional portfolio prototype · Synthetic financial data</div>
            </div>
            <div className="landing-visual" aria-label="Illustration of an invoice review">
              <div className="visual-grid" />
              <div className="visual-title"><ShieldCheck size={17} /> LEDGERGUARD AI <span>INVOICE REVIEW</span></div>
              <div className="visual-invoice">
                <div className="visual-invoice-top"><span className="visual-file"><FileText size={22} /></span><div><strong>Industrial Parts Invoice</strong><small>Illustrative review desk</small></div><span className="badge danger">Review required</span></div>
                <div className="visual-sources"><span><FileText size={15} /> Invoice</span><span><FileCheck2 size={15} /> Purchase order</span><span><BadgeCheck size={15} /> Goods receipt</span></div>
                <div className="visual-exception"><CircleAlert size={17} /><div><strong>Duplicate invoice detected</strong><small>Invoice number and supplier matched</small></div><ChevronRight size={17} /></div>
                <div className="visual-exception"><Fingerprint size={17} /><div><strong>Supplier account changed</strong><small>Independent verification required</small></div><ChevronRight size={17} /></div>
              </div>
              <div className="visual-caption"><LockKeyhole size={14} /> Payment authorization remains with your team.</div>
            </div>
          </div>
        </section>
        <section className="landing-container landing-problem">
          <div className="landing-section-label"><ArrowDownRight size={16} /> The accounts payable problem</div>
          <h2>Exceptions hide in everyday invoices.</h2>
          <p>When invoice checks span email, purchase orders, and receiving records, teams can miss a duplicate request, an unauthorized rate increase, or a changed supplier account. LedgerGuard AI brings the records and the evidence into one review workflow.</p>
        </section>
        <section id="capabilities" className="landing-capabilities">
          <div className="landing-container">
            <h2>Controls built for finance teams.</h2>
            <div className="landing-card-grid">
              {controls.map(({ label, icon: Icon, description }) => <article key={label} className="landing-card"><span><Icon size={23} /></span><h3>{label}</h3><p>{description}</p></article>)}
            </div>
          </div>
        </section>
        <section id="workflow" className="landing-container landing-workflow">
          <div>
            <div className="landing-section-label"><Workflow size={16} /> From invoice to decision</div>
            <h2>See how a financial audit works.</h2>
            <p>Follow a synthetic manufacturing invoice from PDF extraction through a documented human decision.</p>
            <Link className="button button-primary" href="/demo">{demoLabel} <ArrowRight size={17} /></Link>
          </div>
          <ol>
            <li><ScanLine size={21} /> <div><h3>Ingest and verify</h3><p>Review extracted details and confirm the supplier reference.</p></div></li>
            <li><Layers3 size={21} /> <div><h3>Reconcile and investigate</h3><p>Compare the source records and retrieve supporting policy language.</p></div></li>
            <li><ClipboardCheck size={21} /> <div><h3>Record a decision</h3><p>Capture the action and rationale in the sandbox audit trail.</p></div></li>
          </ol>
        </section>
        <section className="landing-impact">
          <div className="landing-container impact-grid">
            <div><BookOpen size={23} /><h2>Estimate the business impact.</h2><p>Model recoverable leakage, finance team capacity, operating costs, and illustrative payback with your own assumptions.</p><Link href={showcase ? "/demo#impact" : "/demo?view=impact"}>Open Business Impact <ArrowRight size={17} /></Link></div>
            <div><ShieldCheck size={23} /><h2>Review the control boundaries.</h2><p>Deterministic reconciliation, documented approval rules, and synthetic account references keep the prototype focused on decision support.</p><Link href="/architecture">Explore Architecture <ArrowRight size={17} /></Link></div>
          </div>
        </section>
        <section className="landing-container landing-contact">
          <div><h2>Discuss your implementation.</h2><p>Custom financial automation implementations start at USD 10,000, subject to discovery and project scope.</p></div>
          <a className="button button-primary" href={process.env.NEXT_PUBLIC_CONTACT_URL || portfolioUrl}>Discuss Your Implementation <ArrowRight size={17} /></a>
        </section>
      </main>
      <footer className="landing-container landing-footer">
        <Brand />
        <div><a href={portfolioUrl}>Valeria Uehara</a>{repositoryUrl ? <a href={repositoryUrl}>View Source Code</a> : <Link href="/architecture#source">View Source Code</Link>}<a href="#top" aria-label="Back to top"><ArrowDown size={16} style={{ transform: "rotate(180deg)" }} /></a></div>
      </footer>
    </div>
  )
}
