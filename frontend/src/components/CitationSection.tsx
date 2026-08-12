import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type { Citation } from "../types/ballot";

const OFFICIAL_TITLES: Record<string, string> = {};

function titleFromId(id: string): string {
  return id.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const _BP: Record<string, string> = { HR: "House Bill", S: "Senate Bill", HRES: "House Resolution", SRES: "Senate Resolution", HJRES: "House Joint Resolution", SJRES: "Senate Joint Resolution", HB: "House Bill", SB: "Senate Bill", AB: "Assembly Bill" };

function extractBillName(text: string): string | null {
  if (!text) return null;
  let m = text.match(/cited as (?:the )?(.+?)(?:\.|$)/i) || text.match(/known as (?:the )?(.+?)(?:\.|$)/i);
  if (m && m[1]) return m[1].trim();
  m = text.match(/^The\s+(.+?\s+Act(?:\s+of\s+\d{4})?)(?:[,.\s])/i);
  if (m && m[1] && m[1].length > 5) return m[1].trim();
  return null;
}

function prettifyChunkId(id: string): string {
  const clean = id.replace(/\s*C\d+$/i, "").trim();
  const m = clean.match(/^(HR|S|HRES|SRES|HJRES|SJRES|HB|SB|AB)\s*(\d+)/i);
  if (m) return (_BP[m[1].toUpperCase()] || m[1]) + " " + m[2];
  return titleFromId(id);
}

function domainFrom(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "Source";
  }
}

function SourceLink({ url, catColor }: { url: string; catColor: string }) {
  const [hovered, setHovered] = useState(false);
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 5,
        fontSize: 11,
        fontWeight: 600,
        padding: "5px 11px",
        borderRadius: 99,
        flexShrink: 0,
        textDecoration: "none",
        letterSpacing: "0.02em",
        background: hovered ? catColor : `${catColor}14`,
        color: hovered ? "#FFFFFF" : catColor,
        transition: "background 0.18s ease, color 0.18s ease",
      }}
    >
      <span>{domainFrom(url)}</span>
      <motion.svg
        animate={{ x: hovered ? 3 : 0 }}
        transition={{ duration: 0.18, ease: "easeOut" }}
        style={{ width: 10, height: 10, flexShrink: 0 }}
        fill="none"
        stroke="currentColor"
        strokeWidth={2.5}
        viewBox="0 0 24 24"
      >
        <path strokeLinecap="round" strokeLinejoin="round" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
      </motion.svg>
    </a>
  );
}

function LegalTextToggle({ chunkText, catColor }: { chunkText: string; catColor: string }) {
  const [showLegal, setShowLegal] = useState(false);
  if (!chunkText) return null;
  return (
    <div style={{ marginTop: 10 }}>
      <button
        type="button"
        onClick={() => setShowLegal((p) => !p)}
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 4,
          fontSize: 10,
          fontWeight: 600,
          letterSpacing: "0.05em",
          textTransform: "uppercase",
          color: showLegal ? catColor : "#A8A09A",
          background: showLegal ? `${catColor}10` : "transparent",
          border: `1px solid ${showLegal ? catColor + "40" : "rgba(180,155,120,0.22)"}`,
          borderRadius: 99,
          padding: "3px 10px",
          cursor: "pointer",
          transition: "all 0.18s ease",
        }}
      >
        <svg style={{ width: 9, height: 9 }} fill="none" stroke="currentColor" strokeWidth={2.5} viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        {showLegal ? "Hide legal text" : "Show original text"}
      </button>

      <AnimatePresence initial={false}>
        {showLegal && (
          <motion.div
            key="legal"
            initial={{ height: 0, opacity: 0, marginTop: 0 }}
            animate={{ height: "auto", opacity: 1, marginTop: 10 }}
            exit={{ height: 0, opacity: 0, marginTop: 0 }}
            transition={{ duration: 0.22, ease: "easeInOut" }}
            style={{ overflow: "hidden" }}
          >
            <div
              style={{
                background: "rgba(180,155,120,0.06)",
                border: "1px solid rgba(180,155,120,0.2)",
                borderRadius: 10,
                padding: "12px 14px",
                borderLeft: `3px solid ${catColor}55`,
              }}
            >
              <p
                style={{
                  fontSize: 11.5,
                  color: "#78716C",
                  lineHeight: 1.8,
                  fontFamily: "var(--font-serif, Georgia, \"Times New Roman\", serif)",
                  fontStyle: "italic",
                }}
              >
                {chunkText}
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

interface Props {
  citations: Citation[];
  catColor?: string;
}

const WARM_BORDER = "1px solid rgba(180,155,120,0.22)";
const CARD_SHADOW = "0 1px 2px rgba(60,40,20,0.04), 0 6px 18px rgba(60,40,20,0.07), 0 24px 48px rgba(60,40,20,0.04)";

export function CitationSection({ citations, catColor = "#2563EB" }: Props) {
  const [open, setOpen] = useState(false);

  if (!citations || citations.length === 0) return null;

  return (
    <div style={{ borderRadius: 20, overflow: "hidden", border: WARM_BORDER, background: "#FFFFFF", boxShadow: CARD_SHADOW }}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between"
        style={{ padding: "18px 24px", transition: "background 0.15s" }}
        onMouseEnter={(e) => (e.currentTarget.style.background = "#FAFAF9")}
        onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
      >
        <div className="flex items-center gap-3">
          <div
            style={{
              width: 30,
              height: 30,
              borderRadius: 9,
              flexShrink: 0,
              background: `${catColor}14`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <svg style={{ width: 13, height: 13, color: catColor }} fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
            </svg>
          </div>
          <span style={{ fontSize: 13, fontWeight: 700, color: "#1C1917", letterSpacing: "-0.01em" }}>Sources &amp; Citations</span>
          <span
            style={{
              fontSize: 11,
              fontWeight: 600,
              color: "#78716C",
              background: "rgba(180,155,120,0.12)",
              padding: "2px 8px",
              borderRadius: 99,
            }}
          >
            {citations.length}
          </span>
        </div>
        <motion.svg
          animate={{ rotate: open ? 180 : 0 }}
          transition={{ duration: 0.22, ease: "easeOut" }}
          style={{ width: 14, height: 14, color: "#A8A09A", flexShrink: 0 }}
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </motion.svg>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="body"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.28, ease: "easeInOut" }}
            style={{ overflow: "hidden", borderTop: "1px solid rgba(180,155,120,0.16)" }}
          >
            {citations.map((c, i) => {
              const _rawTitle =
                OFFICIAL_TITLES[c.chunk_id] ??
                extractBillName(c.plain_translation) ??
                extractBillName(c.chunk_text) ??
                prettifyChunkId(c.chunk_id ?? `source-${i + 1}`);
              const title = _rawTitle.length > 80 ? _rawTitle.slice(0, 77) + "..." : _rawTitle;
              const relevance = Math.round((c.relevance_score ?? 0) * 100);

              return (
                <motion.div
                  key={c.chunk_id ?? i}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.045, duration: 0.28, ease: "easeOut" }}
                  style={{
                    padding: "20px 24px",
                    borderBottom: i < citations.length - 1 ? "1px solid rgba(180,155,120,0.12)" : "none",
                  }}
                >
                  <p style={{ fontSize: 13.5, fontWeight: 700, letterSpacing: "-0.01em", color: "#1C1917", lineHeight: 1.45, marginBottom: 8 }}>
                    {title}
                  </p>

                  {c.plain_translation && (
                    <p style={{ fontSize: 13, color: "#78716C", lineHeight: 1.85, marginBottom: 12 }}>{c.plain_translation}</p>
                  )}

                  {c.chunk_text && c.chunk_text !== c.plain_translation && <LegalTextToggle chunkText={c.chunk_text} catColor={catColor} />}

                  <div className="flex items-center justify-between gap-4 flex-wrap" style={{ marginTop: 14 }}>
                    <div className="flex items-center gap-2" style={{ minWidth: 0, flex: "1 1 120px", maxWidth: 240 }}>
                      <span style={{ fontSize: 10, color: "#B8B0A8", flexShrink: 0, letterSpacing: "0.04em" }}>relevance</span>
                      <div style={{ flex: 1, height: 3, borderRadius: 99, overflow: "hidden", background: `${catColor}12` }}>
                        <motion.div
                          style={{ height: "100%", borderRadius: 99, background: catColor, opacity: 0.5 }}
                          initial={{ width: "0%" }}
                          animate={{ width: `${relevance}%` }}
                          transition={{ delay: i * 0.045 + 0.08, duration: 0.7, ease: "easeOut" }}
                        />
                      </div>
                      <span style={{ fontSize: 10, color: "#B8B0A8", fontVariantNumeric: "tabular-nums", flexShrink: 0, width: 26, textAlign: "right" }}>
                        {relevance}%
                      </span>
                    </div>
                    {c.source_url && <SourceLink url={c.source_url} catColor={catColor} />}
                  </div>
                </motion.div>
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
