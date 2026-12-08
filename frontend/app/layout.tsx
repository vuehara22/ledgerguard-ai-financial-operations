import type { Metadata } from "next"
import "./globals.css"

export const metadata: Metadata = {
  title: "LedgerGuard AI | Financial Operations",
  description: "Invoice intelligence, automated reconciliation, and financial risk detection for modern finance teams.",
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-US">
      <body>{children}</body>
    </html>
  )
}
