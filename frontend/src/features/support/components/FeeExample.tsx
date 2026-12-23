import { escrowExample } from '../content'

const taka = (amount: number) => `৳${Math.round(amount).toLocaleString('en-IN')}`

type RowProps = { label: string; value: string; strong?: boolean }

function Row({ label, value, strong = false }: RowProps) {
  return (
    <div className={`flex items-center justify-between gap-4 py-3 ${strong ? 'font-semibold' : 'text-[#526d65]'}`}>
      <dt>{label}</dt>
      <dd className={strong ? 'text-[#063830]' : ''}>{value}</dd>
    </div>
  )
}

/** A worked example of where the money goes for one job. */
export function FeeExample() {
  const { budget, gatewayChargeRate, commissionRate } = escrowExample
  const gatewayCharge = budget * gatewayChargeRate
  const commission = budget * commissionRate

  return (
    <div className="grid gap-5 md:grid-cols-2">
      <section aria-labelledby="client-pays" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
        <h3 id="client-pays" className="text-lg font-semibold">The client pays</h3>
        <dl className="mt-3 divide-y divide-[#d7e2de] text-sm">
          <Row label="Job budget (held in escrow)" value={taka(budget)} />
          <Row label={`Payment processing (${gatewayChargeRate * 100}%)`} value={taka(gatewayCharge)} />
          <Row label="Total at checkout" value={taka(budget + gatewayCharge)} strong />
        </dl>
      </section>
      <section aria-labelledby="worker-receives" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
        <h3 id="worker-receives" className="text-lg font-semibold">The worker receives</h3>
        <dl className="mt-3 divide-y divide-[#d7e2de] text-sm">
          <Row label="Agreed price" value={taka(budget)} />
          <Row label={`GIG commission (${commissionRate * 100}%)`} value={`−${taka(commission)}`} />
          <Row label="Paid on approval" value={taka(budget - commission)} strong />
        </dl>
      </section>
    </div>
  )
}
