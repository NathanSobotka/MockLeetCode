/** A round axis maximum (1, 2, 5 x 10^n) at or above `v`; at least 2 so a
 * single small value doesn't fill the whole plot. */
export function niceMax(v: number): number {
  if (v <= 2) return 2
  const exp = Math.floor(Math.log10(v))
  const base = 10 ** exp
  for (const m of [1, 2, 5, 10]) {
    if (m * base >= v) return m * base
  }
  return 10 * base
}

/** Index of the x position closest to `x` (xs ascending). For crosshair hover. */
export function nearestIndex(xs: number[], x: number): number {
  if (!xs.length) return -1
  let lo = 0
  let hi = xs.length - 1
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1
    if (xs[mid] <= x) lo = mid
    else hi = mid
  }
  return Math.abs(xs[lo] - x) <= Math.abs(xs[hi] - x) ? lo : hi
}
