import type { CSSProperties } from "react";
import type { Bill } from "../types/bill";
import { billCallNumber } from "../utils/billLabel";
import { hueForTopic } from "../utils/tagHue";
import { BillSummaryPanel } from "./BillSummaryPanel";

interface BillCardProps {
  bill: Bill;
  index: number;
}

export function BillCard({ bill, index }: BillCardProps) {
  const style = { "--stagger": index } as CSSProperties;

  return (
    <article className="bill-card" style={style}>
      <div className="bill-card__top">
        <span className="bill-card__call-number">{billCallNumber(bill)}</span>
        {bill.policy_area && (
          <span className={`tag tag-hue-${hueForTopic(bill.policy_area)}`}>
            {bill.policy_area}
          </span>
        )}
      </div>

      <h3 className="bill-card__title">{bill.title}</h3>

      <dl className="bill-card__meta">
        {bill.sponsor_name && (
          <div className="bill-card__meta-row">
            <dt>Sponsor</dt>
            <dd>
              {bill.sponsor_name}
              {bill.sponsor_state ? ` · ${bill.sponsor_state}` : ""}
            </dd>
          </div>
        )}
        {bill.latest_action_text && (
          <div className="bill-card__meta-row">
            <dt>Latest action</dt>
            <dd>
              {bill.latest_action_text}
              {bill.latest_action_date ? ` — ${bill.latest_action_date}` : ""}
            </dd>
          </div>
        )}
      </dl>

      <div className="bill-card__actions">
        <a className="bill-card__link" href={bill.url} target="_blank" rel="noopener noreferrer">
          View on congress.gov <span aria-hidden="true">→</span>
        </a>
      </div>

      <BillSummaryPanel bill={bill} />
    </article>
  );
}
