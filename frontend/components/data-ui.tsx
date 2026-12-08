import { AlertTriangle, CheckCircle2, CircleHelp, FileText, LoaderCircle } from "lucide-react"

export function Badge({ children, tone = "neutral" }: { children: React.ReactNode; tone?: "neutral" | "success" | "warning" | "danger" }) {
  return <span className={`badge ${tone}`}><span className="badge-dot" />{children}</span>
}

export function statusTone(status: string): "neutral" | "success" | "warning" | "danger" {
  if (/^(critical|high|exception|rejected)$/i.test(status)) return "danger"
  if (/^(matched|approved|resolved|completed|authorized)$/i.test(status)) return "success"
  if (/pending|review|escalated|partial|medium|unverified/i.test(status)) return "warning"
  return "neutral"
}

export function Empty({ children, icon = "file" }: { children: React.ReactNode; icon?: "file" | "help" | "check" }) {
  const Icon = icon === "help" ? CircleHelp : icon === "check" ? CheckCircle2 : FileText
  return <div className="empty"><Icon size={23} /> <div>{children}</div></div>
}

export function Loading() {
  return <div className="empty" role="status"><LoaderCircle className="spin" size={22} /> Loading workspace…</div>
}

export function ErrorNotice({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="error-notice" role="alert"><AlertTriangle size={18} /><div>{message}</div>{retry && <button className="button button-outline button-small" onClick={retry}>Retry</button>}</div>
}
