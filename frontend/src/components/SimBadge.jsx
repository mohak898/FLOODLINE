export default function SimBadge({ isSimulated }) {
  if (!isSimulated) {
    return (
      <span className="rounded bg-[#22C55E]/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#22C55E] border border-[#22C55E]/40">
        REAL
      </span>
    )
  }
  return (
    <span className="rounded bg-[#8A97B5]/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#8A97B5] border border-[#8A97B5]/40">
      SIMULATED
    </span>
  )
}
