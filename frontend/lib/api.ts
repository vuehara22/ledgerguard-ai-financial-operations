import { z } from "zod"

export type CategoryCount = { category: string; count: number }

export type Dashboard = {
  invoice_volume: string
  invoices_processed: number
  potential_exposure: string
  duplicate_exposure: string
  reconciliation_rate: number
  pending_approvals: number
  average_processing_ms: number | null
  supplier_risk: CategoryCount[]
  exceptions_by_category: CategoryCount[]
  activity: { date: string; count: number }[]
  confirmed_rule_violations: number
  unverified_anomalies: number
  estimated_savings: string | null
}

export const invoiceFields = z.object({
  number: z.string().trim().min(1).max(120),
  supplier: z.string().trim().min(1).max(120),
  date: z.iso.date(),
  po_number: z.string().trim().min(1).max(120),
  currency: z.literal("USD"),
  subtotal: z.string().regex(/^\d+(\.\d{1,2})?$/),
  tax: z.string().regex(/^\d+(\.\d{1,2})?$/),
  total: z.string().regex(/^\d+(\.\d{1,2})?$/),
  payment_terms: z.string().trim().min(1).max(120),
  account_ref: z.string().regex(/^SYN-ACCT-[0-9]{4,8}$/),
  items: z.array(z.object({
    sku: z.string().trim().min(1).max(120),
    quantity: z.union([z.string().regex(/^\d+(\.\d{1,4})?$/).refine((value) => Number(value) > 0), z.number().positive()]),
    unit_price: z.string().regex(/^\d+(\.\d{1,2})?$/),
  })).min(1).max(100),
})

export type InvoiceFields = z.infer<typeof invoiceFields>

export type Finding = {
  invoice_id: string
  rule_id: string
  category: string
  severity: string
  evidence: string
  evidence_type: string
  exposure: string
  recommended_action: string
  explanation: string
  detected_at: string
}

export type Approval = {
  id: string
  invoice_id: string
  number: string
  supplier: string
  total: string
  state: string
  exposure: string
  findings: Finding[]
  policy_references: PolicyResult["results"]
  review_history: Event[]
}

export type Event = {
  id: string
  timestamp: string
  actor: string
  invoice_id: string | null
  action: string
  previous_state: string | null
  new_state: string | null
  reason: string | null
  correlation_id: string
}

export type Invoice = InvoiceFields & {
  id: string
  status: string
  purchase_order?: Pick<InvoiceFields, "number" | "supplier" | "currency" | "subtotal" | "tax" | "total" | "items"> | null
  goods_receipt?: { number: string; po_number: string; items: Pick<InvoiceFields["items"][number], "sku" | "quantity">[] } | null
  findings?: Finding[]
  discrepancies?: Audit["discrepancies"]
  approval_id?: string | null
}

export type Audit = {
  id?: string
  invoice: Invoice
  status: string
  discrepancies: { field: string; expected: string; actual: string; difference: string; evidence: string; recommended_action: string }[]
  findings: Finding[]
  approval_id: string | null
  duration_ms: number | null
  stages?: { name: string; status: string; detail: string }[]
}

export type Vendor = { id: string; name: string; authorized: boolean; account_ref: string; payment_terms: string }
export type Sample = { id: string; number: string; supplier: string; description: string }
export type Extraction = InvoiceFields & { extracted_text: string }
export type PolicyResult = {
  method: "lexical"
  query: string
  answer: string
  abstained: boolean
  results: { id: string; title: string; version: string; section: string; excerpt: string; score: number }[]
}

export async function api<T>(path: string, payload?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, payload === undefined ? { cache: "no-store" } : {
    method: "POST",
    body: payload instanceof FormData ? payload : JSON.stringify(payload),
    headers: payload instanceof FormData ? undefined : { "Content-Type": "application/json" },
  })
  if (!response.ok) {
    let detail: unknown
    try {
      const error = await response.json()
      detail = error.detail
    } catch {
      detail = null
    }
    throw new Error(typeof detail === "string" ? detail : `The request could not be completed (HTTP ${response.status}).`)
  }
  return response.json() as Promise<T>
}

const dollar = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" })

export function money(value: string | number | null | undefined, currency = "USD") {
  if (value === null || value === undefined || value === "") return "—"
  try {
    return currency === "USD" ? dollar.format(Number(value)) : new Intl.NumberFormat("en-US", { style: "currency", currency }).format(Number(value))
  } catch {
    return `${currency} ${value}`
  }
}

export function label(value: string | null | undefined) {
  if (!value) return "—"
  if (!/^[A-Z0-9_-]+$/.test(value) && !value.includes("_")) return value
  return value.replace(/[_-]+/g, " ").toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function dateLabel(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }).format(date)
}
