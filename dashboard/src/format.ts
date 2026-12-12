const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});
export const usd = (amount: number) => dollars.format(amount);
export const date = (day: string) =>
  new Date(day + "T00:00:00").toLocaleDateString("en-US", {
    dateStyle: "medium",
  });
export const title = (value: string) =>
  value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");

export const timestamp = (iso: string) =>
  new Date(iso).toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  });
