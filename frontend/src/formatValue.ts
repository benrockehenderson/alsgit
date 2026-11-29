export function formatValue(name: string | undefined, raw: string): string {
  const value = Number(raw);
  if (raw.trim() === "" || !Number.isFinite(value)) return raw;
  if (name === "Volume") {
    if (value <= 0) return "-inf dB";
    return `${(20 * Math.log10(value)).toFixed(1)} dB`;
  }
  return String(Number(value.toFixed(3)));
}
