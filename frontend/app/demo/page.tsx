import { Suspense } from "react"
import { Workspace } from "@/components/workspace"
import { Showcase } from "@/components/showcase"
import { Loading } from "@/components/data-ui"

export const metadata = { title: "Financial Operations Workspace | LedgerGuard AI" }

export default function DemoPage() {
  if (process.env.LEDGERGUARD_SHOWCASE === "1") return <Showcase />
  return <Suspense fallback={<Loading />}><Workspace /></Suspense>
}
