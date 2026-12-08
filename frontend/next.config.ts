import type { NextConfig } from "next"

const config: NextConfig = {
  poweredByHeader: false,
  output: process.env.LEDGERGUARD_STANDALONE === "1" ? "standalone" : undefined,
}

export default config
