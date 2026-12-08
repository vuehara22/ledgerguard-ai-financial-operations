"use client"

import { ChangeEvent, useRef, useState } from "react"
import { ArrowRight, Download, FileSearch, FileText, ScanLine, UploadCloud } from "lucide-react"
import { api, Extraction, Invoice, InvoiceFields, invoiceFields, Sample } from "@/lib/api"
import { Empty, ErrorNotice } from "./data-ui"

const fields = [
  ["number", "Invoice number"], ["supplier", "Supplier name"], ["date", "Invoice date"], ["po_number", "Purchase order number"],
  ["currency", "Currency"], ["subtotal", "Subtotal"], ["tax", "Tax"], ["total", "Total"], ["payment_terms", "Payment terms"],
  ["account_ref", "Synthetic payment account reference"],
] as const

export function DocumentPanel({ samples, guided, runSampleAudit, onSubmitted }: { samples: Sample[]; guided: boolean; runSampleAudit: (sampleId: string) => void; onSubmitted: (invoice: Invoice) => void }) {
  const [sample, setSample] = useState<Sample>()
  const [extraction, setExtraction] = useState<Extraction>()
  const [values, setValues] = useState<InvoiceFields>()
  const [error, setError] = useState("")
  const [busy, setBusy] = useState("")
  const uploadInput = useRef<HTMLInputElement>(null)
  const featured = samples.find((item) => item.id === "sample-risk") ?? samples[0]

  function openSample(item: Sample) {
    setSample(item)
    setError("")
    setValues(undefined)
    setExtraction(undefined)
  }

  async function extract(path: string, file?: File) {
    setError("")
    setExtraction(undefined)
    setValues(undefined)
    setBusy(file ? "Uploading…" : "Extracting…")
    try {
      let result: Extraction
      if (file) {
        const payload = new FormData()
        payload.append("file", file)
        result = await api<Extraction>(path, payload)
      } else {
        result = await api<Extraction>(path)
      }
      const { extracted_text: text, ...data } = result
      setExtraction({ ...data, extracted_text: text })
      setValues(data)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The document could not be extracted.")
    } finally {
      setBusy("")
    }
  }

  function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ""
    if (!file) return
    setSample(undefined)
    setValues(undefined)
    setExtraction(undefined)
    if (!/\.pdf$/i.test(file.name) || (file.type && file.type !== "application/pdf")) {
      setError("Choose a PDF file for extraction.")
      return
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("The PDF exceeds the 5 MiB upload limit.")
      return
    }
    void extract("/invoices/upload", file)
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!values) return
    const validated = invoiceFields.safeParse(values)
    if (!validated.success) {
      setError("Review required fields, the YYYY-MM-DD invoice date, USD currency, the synthetic account reference, and numeric amounts before submitting.")
      return
    }
    if (sample) {
      runSampleAudit(sample.id)
      return
    }
    setError("")
    setBusy("Submitting…")
    try {
      onSubmitted(await api<Invoice>("/invoices/submit", validated.data))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The reviewed document could not be submitted.")
    } finally {
      setBusy("")
    }
  }

  return <div className="content-stack">
    <section className="panel">
      <div className="panel-heading"><div><h2>{guided ? "Open the guided sample" : "Choose an invoice document"}</h2><p>Use a synthetic sample or upload a supported text-based PDF of up to 5 MiB.</p></div><FileSearch size={22} className="subtle-icon" /></div>
      <div className="document-options">
        <article><span className="icon-square"><FileText size={21} /></span><h3>Sample invoice</h3><p>{featured?.description ?? "Load the manufacturing invoice used in the guided audit."}</p>
          <button className="button button-primary" type="button" disabled={!featured || !!busy} onClick={() => featured && openSample(featured)}>Open Sample Invoice <ArrowRight size={16} /></button>
          {samples.filter((item) => item.id !== featured?.id).length > 0 && <label className="field sample-picker"><span>Other samples</span><select value={samples.some((item) => item.id !== featured?.id && item.id === sample?.id) ? sample?.id : ""} disabled={!!busy} onChange={(event) => { const item = samples.find(({ id }) => id === event.target.value); if (item) openSample(item) }}><option value="" disabled>Choose a sample</option>{samples.filter((item) => item.id !== featured?.id).map((item) => <option key={item.id} value={item.id}>{item.number} · {item.supplier}</option>)}</select></label>}
        </article>
        <article><span className="icon-square"><UploadCloud size={21} /></span><h3>Upload a PDF</h3><p>Use only synthetic or redacted documents in this demonstration. Scanned PDFs require manual review.</p>
          <input ref={uploadInput} type="file" className="sr-only" accept=".pdf,application/pdf" aria-label="Invoice PDF file" onChange={upload} />
          <button className="button button-outline" type="button" disabled={!!busy} onClick={() => uploadInput.current?.click()}><UploadCloud size={16} /> Upload PDF</button>
        </article>
      </div>
    </section>
    {sample && <section className="panel sample-panel">
      <div className="panel-heading"><div><h2>{sample.number}</h2><p>{sample.supplier}</p></div><a className="button button-outline button-small" href={`/api/v1/samples/${sample.id}/pdf`} download><Download size={16} /> Download Sample PDF</a></div>
      <button className="button button-primary" onClick={() => void extract(`/samples/${sample.id}/extract`)} disabled={!!busy}><ScanLine size={17} /> {busy || "Extract Invoice Fields"}</button>
    </section>}
    {busy && <p className="calculation-note" role="status">{busy}</p>}
    {error && <ErrorNotice message={error} />}
    {values && <section className="panel">
      <div className="panel-heading"><div><h2>Extracted invoice fields</h2><p>{sample ? "Review the values extracted from the synthetic sample." : "Verify the extracted values before submitting to reconciliation."}</p></div></div>
      <form className="content-stack" onSubmit={(event) => void submit(event)}>
        <div className="roi-inputs">
          {fields.map(([key, name]) => <label className="field" key={key}><span>{name}</span><input value={values[key]} readOnly={!!sample} required onChange={(event) => setValues({ ...values, [key]: event.target.value })} /></label>)}
        </div>
        <h3>Invoice line items</h3>
        <div className="table-scroll"><table><thead><tr><th>Item</th><th>Quantity</th><th>Unit price</th></tr></thead><tbody>{values.items.map((item, index) => <tr key={index}>
          {(["sku", "quantity", "unit_price"] as const).map((key) => <td key={key}><input aria-label={`Line ${index + 1} ${key.replace("_", " ")}`} readOnly={!!sample} required value={item[key]} onChange={(event) => {
            const items = values.items.map((line, lineIndex) => lineIndex === index ? { ...line, [key]: event.target.value } : line)
            setValues({ ...values, items })
          }} /></td>)}
        </tr>)}</tbody></table></div>
        {extraction?.extracted_text && <details className="formula"><summary>View extracted source text</summary><pre className="extracted-text">{extraction.extracted_text}</pre></details>}
        <div><button type="submit" className="button button-primary" disabled={!!busy}>{sample ? "Run Financial Audit" : "Submit for Reconciliation"} <ArrowRight size={16} /></button></div>
      </form>
    </section>}
    {!sample && !values && !busy && !error && <Empty>Extracted fields will appear after you select a document.</Empty>}
  </div>
}
