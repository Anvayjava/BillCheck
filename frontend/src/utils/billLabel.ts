const BILL_TYPE_LABELS: Record<string, string> = {
  hr: "H.R.",
  s: "S.",
  hjres: "H.J.Res.",
  sjres: "S.J.Res.",
  hconres: "H.Con.Res.",
  sconres: "S.Con.Res.",
  hres: "H.Res.",
  sres: "S.Res.",
};

export function billCallNumber(bill: { bill_type: string; number: number }): string {
  return `${BILL_TYPE_LABELS[bill.bill_type] ?? bill.bill_type.toUpperCase()} ${bill.number}`;
}
