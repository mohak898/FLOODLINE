export function statusColor(state) {
  switch (state) {
    case 'normal':
      return '#22C55E'
    case 'rain_surge':
      return '#38BDF8'
    case 'watch':
      return '#F59E0B'
    case 'warning':
      return '#F97316'
    case 'critical':
      return '#EF4444'
    default:
      return '#8A97B5'
  }
}
