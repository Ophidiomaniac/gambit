export function indiaDay(value:string|Date):string {
  if(typeof value==="string" && /^\d{4}-\d{2}-\d{2}$/.test(value))return value;
  const timestamp=value instanceof Date?value.getTime():Date.parse(/[zZ]|[+-]\d{2}:?\d{2}$/.test(value)?value:value+"Z");
  return new Date(timestamp+330*60000).toISOString().slice(0,10);
}
