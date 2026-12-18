const inrFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

export function formatPaiseToRupees(paise: number): string {
  const negative = paise < 0;
  const wholeRupees = Math.floor(Math.abs(paise) / 100);
  const formatted = inrFormatter.format(wholeRupees);
  return negative ? `-₹${formatted}` : `₹${formatted}`;
}
