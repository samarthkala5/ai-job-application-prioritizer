/*
 * Display rounding that matches Python, which rounds exact ties to the even
 * digit. JavaScript rounds them up, so 0.625 would show as 63% here and 62%
 * in the Streamlit app.
 */
function halfEven(y: number): number {
  const low = Math.floor(y);
  if (y - low === 0.5) return low % 2 === 0 ? low : low + 1;
  return Math.round(y);
}

/** Python's round(value * 100). */
export const percent = (value: number): number => halfEven(value * 100);

/** Python's f"{value:.2f}", or "n/a". */
export function twoDecimals(value: number | null | undefined): string {
  if (value === null || value === undefined) return "n/a";
  // The only exact binary ties at two decimals are odd multiples of 0.125.
  const tie = Number.isInteger(value * 8) && !Number.isInteger(value * 4);
  return tie ? (halfEven(value * 100) / 100).toFixed(2) : value.toFixed(2);
}

/** Only web links are clickable. */
export const safeUrl = (url: string): string | undefined =>
  /^https?:\/\//.test(url) ? url : undefined;
