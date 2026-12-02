// Numbers are stored with 3 decimals and shown with 2.
const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const plain = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const money = (value: number) => dollars.format(value);
export const num = (value: number) => plain.format(value);
export const pct = (share: number) => `${plain.format(share * 100)}%`;
export const signedMoney = (value: number) => (value > 0 ? "+" : value < 0 ? "−" : "") + money(Math.abs(value));

// LLM calls cost fractions of a cent, so cost keeps 4 decimals (like the DB keeps 6).
const cents = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 4, maximumFractionDigits: 4 });
export const cost = (value: number) => cents.format(value);
