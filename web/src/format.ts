export function rupees(n: number): string {
  if (n >= 10000000) return `₹${+(n / 10000000).toFixed(2)} crore`;
  if (n >= 100000) return `₹${+(n / 100000).toFixed(2)} lakh`;
  return `₹${n.toLocaleString("en-IN")}`;
}

export function listNames(names: string[], max = 2): string {
  if (names.length <= max) return names.join(" and ");
  return `${names.slice(0, max).join(", ")} and ${names.length - max} more`;
}

export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
