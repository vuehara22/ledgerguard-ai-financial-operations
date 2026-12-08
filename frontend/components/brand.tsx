import { ShieldCheck } from "lucide-react"
import Link from "next/link"

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="LedgerGuard AI home">
      <span className="brand-icon"><ShieldCheck aria-hidden size={21} strokeWidth={1.9} /></span>
      <span>LedgerGuard <span className="brand-ai">AI</span></span>
    </Link>
  )
}
