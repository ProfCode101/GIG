import type { AreaSelection, Division } from '../types'

const selectClass =
  'mt-2 block h-[50px] w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76] disabled:bg-[#f2f6f5] disabled:text-[#7c938c]'

type AreaSelectProps = {
  divisions: Division[]
  value: AreaSelection
  onChange: (value: AreaSelection) => void
}

function toId(value: string) {
  return value ? Number(value) : null
}

export function AreaSelect({ divisions, value, onChange }: AreaSelectProps) {
  const division = divisions.find((candidate) => candidate.id === value.divisionId)
  const district = division?.districts.find((candidate) => candidate.id === value.districtId)

  return (
    <fieldset>
      <legend className="text-sm font-semibold">Area</legend>
      <p id="profile-area-help" className="mt-1 text-xs text-[#526d65]">
        Used to match you with nearby gigs. Only the area is shown on your profile, never your address.
      </p>
      <div className="mt-1 grid gap-3 sm:grid-cols-3">
        <div>
          <label htmlFor="profile-division" className="text-xs font-semibold text-[#526d65]">
            Division
          </label>
          <select
            id="profile-division"
            value={value.divisionId ?? ''}
            onChange={(event) => onChange({ divisionId: toId(event.target.value), districtId: null, areaId: null })}
            className={selectClass}
          >
            <option value="">Select division</option>
            {divisions.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="profile-district" className="text-xs font-semibold text-[#526d65]">
            District
          </label>
          <select
            id="profile-district"
            value={value.districtId ?? ''}
            onChange={(event) => onChange({ ...value, districtId: toId(event.target.value), areaId: null })}
            disabled={!division}
            className={selectClass}
          >
            <option value="">Select district</option>
            {division?.districts.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="profile-area" className="text-xs font-semibold text-[#526d65]">
            Area
          </label>
          <select
            id="profile-area"
            value={value.areaId ?? ''}
            onChange={(event) => onChange({ ...value, areaId: toId(event.target.value) })}
            disabled={!district}
            aria-describedby="profile-area-help"
            className={selectClass}
          >
            <option value="">Select area</option>
            {district?.areas.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </fieldset>
  )
}
