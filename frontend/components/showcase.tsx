import Image from "next/image"
import Link from "next/link"
import { ArrowLeft, ArrowRight, Download } from "lucide-react"
import { Brand } from "@/components/brand"
import { RoiCalculator } from "@/components/roi"

const findings = [
  {
    title: "Duplicate invoice",
    evidence: "An earlier invoice matches the supplier and invoice number.",
    action: "Check the earlier invoice and stop a second payment request.",
  },
  {
    title: "Supplier bank account change",
    evidence: "The synthetic invoice account ends in 9001. The approved reference ends in 0001.",
    action: "Hold the invoice and verify the change through a known supplier contact.",
  },
]

export function Showcase() {
  return (
    <div className="landing">
      <header className="landing-header">
        <div className="landing-container landing-nav" style={{ flexWrap: "wrap" }}>
          <Brand />
          <a href={process.env.NEXT_PUBLIC_CONTACT_URL ?? "https://valeriauehara.com/"} className="button button-primary">Discuss a Pilot <ArrowRight size={16} /></a>
        </div>
      </header>
      <main className="landing-container architecture-page">
        <Link className="muted-link" href="/"><ArrowLeft size={16} /> Product overview</Link>
        <h1>Follow a duplicate invoice through review</h1>
        <p>This walkthrough shows a completed LedgerGuard AI audit using synthetic data. Explore the recorded findings, download the sample invoice, and model the opportunity for your team.</p>
        <section className="panel">
          <div className="panel-heading">
            <div><h2>Alder Industrial Supply</h2><p>Invoice INV-26080 · Purchase order PO-24000</p></div>
            <a href="/showcase/sample-invoice.pdf" download className="button button-outline"><Download size={16} /> Download sample PDF</a>
          </div>
          <div className="roi-highlight"><span>Potential exposure across both findings</span><strong>$2,175.02</strong></div>
          <p>The engine counts the invoice exposure once and blocks approval while critical findings remain open.</p>
          <div className="landing-card-grid architecture-grid">
            {findings.map((finding) => (
              <article className="landing-card" key={finding.title}>
                <h3>{finding.title}</h3><p>{finding.evidence}</p><p>{finding.action}</p>
              </article>
            ))}
          </div>
        </section>
        <section aria-labelledby="workspace-capture" style={{ marginBlock: "3rem" }}>
          <h2 id="workspace-capture">Financial operations workspace</h2>
          <p>Captured from the working prototype. The dashboard summarizes the synthetic invoice dataset before the guided audit.</p>
          <Image src="/showcase/dashboard.png" width={1512} height={1000} alt="LedgerGuard AI dashboard with invoice volume, reconciliation rate, risk distribution, and processing activity" unoptimized style={{ width: "100%", height: "auto", borderRadius: "12px" }} />
        </section>
        <section id="impact" aria-labelledby="impact-title">
          <h2 id="impact-title">Estimate your potential business impact</h2>
          <RoiCalculator />
        </section>
      </main>
    </div>
  )
}
