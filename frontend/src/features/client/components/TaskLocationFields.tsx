import type { TaskArea } from '../types'

type TaskLocationFieldsProps = {
  areas: TaskArea[]
  isRemote: boolean
  areaId: string
  onAreaChange: (areaId: string) => void
  onLocationChange: (isRemote: boolean) => void
}

const locationOption = 'flex cursor-pointer items-center gap-2 rounded-xl border border-[#d7e2de] px-4 py-3 text-sm font-semibold has-checked:border-[#239f76] has-checked:bg-[#e6f6f1] has-disabled:cursor-not-allowed has-disabled:opacity-60'

export function TaskLocationFields({ areas, isRemote, onLocationChange, areaId, onAreaChange }: TaskLocationFieldsProps) {
  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-semibold">Location</legend>
      <div className="mt-2 flex flex-wrap gap-3">
        <label className={locationOption}>
          <input type="radio" name="location" checked={isRemote} onChange={() => onLocationChange(true)} className="accent-[#137a59]" />
          Remote
        </label>
        <label className={locationOption}>
          <input type="radio" name="location" checked={!isRemote} onChange={() => onLocationChange(false)} disabled={areas.length === 0} className="accent-[#137a59]" />
          On-site
        </label>
      </div>
      {!isRemote && (
        <label className="block text-sm font-semibold">
          Area
          <select name="area_id" className="mt-2 block h-[50px] w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm font-normal focus-visible:outline-2 focus-visible:outline-[#239f76]" value={areaId} onChange={(event) => onAreaChange(event.target.value)} required>
            <option value="" disabled>Choose an area</option>
            {areas.map(({ id, name_en }) => <option key={id} value={id}>{name_en}</option>)}
          </select>
        </label>
      )}
      {areas.length === 0 && <p className="text-xs text-[#526d65]">No on-site areas are currently available.</p>}
    </fieldset>
  )
}
