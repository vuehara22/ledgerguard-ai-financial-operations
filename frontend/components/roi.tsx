"use client"

import { useState } from "react"
import { ArrowUpRight, Calculator, Info } from "lucide-react"
import { money } from "@/lib/api"

const inputs = [
  { key: "monthlyVolume", label: "Monthly invoice volume", initial: 2500, max: 10_000_000 },
  { key: "averageAmount", label: "Average invoice amount", initial: 1600, max: 10_000_000, prefix: "$" },
  { key: "exceptionRate", label: "Estimated exception rate", initial: 2.5, max: 100, suffix: "%" },
  { key: "manualMinutes", label: "Average manual processing time", initial: 6, max: 1440, suffix: "min" },
  { key: "hourlyCost", label: "Hourly finance team cost", initial: 45, max: 10_000, prefix: "$" },
  { key: "recoverableRate", label: "Estimated recoverable exception percentage", initial: 12, max: 100, suffix: "%" },
  { key: "timeReduction", label: "Estimated time reduction", initial: 40, max: 100, suffix: "%" },
  { key: "implementation", label: "Implementation investment", initial: 10_000, max: 100_000_000, prefix: "$" },
  { key: "monthlyCost", label: "Monthly operating cost", initial: 800, max: 100_000_000, prefix: "$" },
] as const

type InputKey = (typeof inputs)[number]["key"]
const initialValues = Object.fromEntries(inputs.map((field) => [field.key, String(field.initial)])) as Record<InputKey, string>

export function RoiCalculator() {
  const [values, setValues] = useState(initialValues)
  const number = (key: InputKey) => Number(values[key])
  const valid = inputs.every(({ key, max }) => values[key] !== "" && number(key) >= 0 && number(key) <= max)
  const annualVolume = number("monthlyVolume") * 12
  const leakage = annualVolume * number("averageAmount") * number("exceptionRate") / 100 * number("recoverableRate") / 100
  const hours = annualVolume * number("manualMinutes") / 60 * number("timeReduction") / 100
  const capacity = hours * number("hourlyCost")
  const operatingCost = number("monthlyCost") * 12
  const benefit = leakage + capacity - operatingCost
  const payback = benefit > 0 ? number("implementation") / (benefit / 12) : null

  return (
    <div className="impact-layout">
      <section className="panel">
        <div className="panel-heading"><div><h2>Operating assumptions</h2><p>Enter estimated AP workload and costs.</p></div><Calculator size={22} className="subtle-icon" /></div>
        <div className="roi-inputs">
          {inputs.map((input) => <label key={input.key}>
            <span>{input.label}</span>
            <span className="input-wrap">
              {"prefix" in input && <span>{input.prefix}</span>}
              <input type="number" min="0" max={input.max} step="any" value={values[input.key]} onChange={(event) => setValues({ ...values, [input.key]: event.target.value })} />
              {"suffix" in input && <span>{input.suffix}</span>}
            </span>
          </label>)}
        </div>
        <button type="button" className="button button-outline button-small" onClick={() => setValues(initialValues)}>Restore illustrative assumptions</button>
      </section>
      <section className="panel roi-output">
        <div className="panel-heading"><div><h2>Illustrative annual impact</h2><p>Based on the assumptions entered.</p></div><ArrowUpRight size={22} className="subtle-icon" /></div>
        {valid ? <>
          <div className="roi-highlight"><span>Estimated net annual benefit</span><strong>{money(benefit)}</strong></div>
          <dl className="summary-list">
            <div><dt>Annual invoice volume</dt><dd>{annualVolume.toLocaleString("en-US")} invoices</dd></div>
            <div><dt>Potential recoverable financial leakage</dt><dd>{money(leakage)}</dd></div>
            <div><dt>Annual labor capacity recovered</dt><dd>{hours.toLocaleString("en-US", { maximumFractionDigits: 1 })} hours</dd></div>
            <div><dt>Value of recovered team capacity</dt><dd>{money(capacity)}</dd></div>
            <div><dt>Annual operating cost</dt><dd>{money(operatingCost)}</dd></div>
            <div><dt>Illustrative implementation payback</dt><dd>{payback === null ? "No payback at this benefit" : `${payback.toLocaleString("en-US", { maximumFractionDigits: 1 })} months`}</dd></div>
          </dl>
        </> : <p className="error-notice" role="alert">Enter a valid nonnegative estimate for every input. Percentages must be between 0 and 100.</p>}
        <details className="formula"><summary>View calculation formulas</summary><ul>
          <li>Annual invoice volume = monthly volume × 12.</li>
          <li>Recoverable leakage = annual volume × average invoice amount × exception rate × recoverable percentage.</li>
          <li>Recovered hours = annual volume × manual minutes ÷ 60 × time reduction.</li>
          <li>Net annual benefit = recoverable leakage + (recovered hours × hourly cost) − annual operating cost.</li>
          <li>Payback months = implementation investment ÷ (net annual benefit ÷ 12), when the benefit is positive.</li>
        </ul></details>
        <div className="calculation-note"><Info size={18} /><span>These hypothetical estimates do not guarantee savings. Recovered hours represent available team capacity. Avoid counting that capacity again as cash savings.</span></div>
      </section>
    </div>
  )
}
