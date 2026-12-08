import Link from "next/link"
import { ArrowLeft, ArrowRight, Database, FileCheck2, Scale, ShieldCheck } from "lucide-react"
import { Brand } from "@/components/brand"

export default function ArchitecturePage() {
  return (
    <div className="landing">
      <header className="landing-header"><div className="landing-container landing-nav"><Brand /><Link href="/demo" className="button button-primary">Open demo <ArrowRight size={16} /></Link></div></header>
      <main className="landing-container architecture-page">
        <Link className="muted-link" href="/"><ArrowLeft size={16} /> Product overview</Link>
        <h1>LedgerGuard AI Architecture</h1>
        <p>Next.js provides the workspace and same-origin API proxy. FastAPI owns validation, document extraction, reconciliation, and review. SQLAlchemy persists the sandbox’s financial records and review history.</p>
        <div className="landing-card-grid architecture-grid">
          <article className="landing-card"><span><FileCheck2 size={23} /></span><h3>Document extraction</h3><p>Deterministic field extraction accepts supported PDF layouts. Reviewers inspect the extracted values before submission. Uploaded document text is handled as data.</p></article>
          <article className="landing-card"><span><Scale size={23} /></span><h3>Financial controls</h3><p>Decimal-based rules compare the invoice, purchase order, goods receipt, and supplier account reference. Ranked lexical retrieval supplies policy excerpts with citations.</p></article>
          <article className="landing-card"><span><ShieldCheck size={23} /></span><h3>Review and audit</h3><p>Sandbox review decisions record a reason and state transition. Unresolved critical findings block approval. The system supports financial review without executing payments.</p></article>
          <article className="landing-card"><span><Database size={23} /></span><h3>Data boundaries</h3><p>SQLite holds synthetic operational records. A production rollout requires verified identity and roles, monitoring, retention controls, and managed database infrastructure.</p></article>
        </div>
        <section id="source"><h2>Source code</h2><p>The full stack is available in the local project workspace. The owner controls repository publication.</p>{process.env.NEXT_PUBLIC_REPOSITORY_URL && <a className="button button-outline" href={process.env.NEXT_PUBLIC_REPOSITORY_URL}>View Source Code <ArrowRight size={16} /></a>}</section>
      </main>
    </div>
  )
}
