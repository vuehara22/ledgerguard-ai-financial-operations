import { Suspense } from "react"
import { Workspace } from "@/components/workspace"
import { Loading } from "@/components/data-ui"

export const metadata = { title: "Financial Operations Workspace | LedgerGuard AI" }

export default function DemoPage() {
  return <Suspense fallback={<Loading />}><Workspace /></Suspense>
}
