import type { AreaSelection, Division } from './types'

/** Finds the division and district that contain `areaId`. */
export function findAreaSelection(divisions: Division[], areaId: number | null): AreaSelection {
  for (const division of divisions) {
    for (const district of division.districts) {
      if (district.areas.some((area) => area.id === areaId)) {
        return { divisionId: division.id, districtId: district.id, areaId }
      }
    }
  }
  return { divisionId: null, districtId: null, areaId: null }
}

/** "Dhanmondi, Dhaka" for display, or null when no area is set. */
export function describeArea(divisions: Division[], areaId: number | null) {
  for (const division of divisions) {
    for (const district of division.districts) {
      const area = district.areas.find((candidate) => candidate.id === areaId)
      if (area) return `${area.name}, ${district.name}`
    }
  }
  return null
}
