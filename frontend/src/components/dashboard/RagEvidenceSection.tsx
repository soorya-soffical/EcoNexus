import { useState } from "react";
import { BookOpen, ChevronDown, ChevronUp, FileText } from "lucide-react";
import type { CitationItem } from "../../types/pipeline";

interface GroupedDocument {
  docName: string;
  passages: CitationItem[];
  usedByDomains: string[];
}

export function RagEvidenceSection({ citations }: { citations: CitationItem[] }) {
  const [expandedDocs, setExpandedDocs] = useState<Record<string, boolean>>({});

  if (!citations || citations.length === 0) {
    return (
      <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft">
        <div className="flex items-center gap-2.5 text-base font-semibold text-ink">
          <BookOpen className="h-5 w-5 text-ocean" />
          Supporting Knowledge Base Evidence
        </div>
        <p className="text-sm text-mutedInk mt-2">
          No sustainability PDF passages were retrieved for this analysis. All figures below come from simulated operational telemetry.
        </p>
      </section>
    );
  }

  // Group retrieved chunks by unique source PDF name
  const groupedMap = new Map<string, GroupedDocument>();
  for (const item of citations) {
    const existing = groupedMap.get(item.doc_name);
    const domains = item.requested_by_domains || [];
    if (!existing) {
      groupedMap.set(item.doc_name, {
        docName: item.doc_name,
        passages: [item],
        usedByDomains: [...domains],
      });
    } else {
      existing.passages.push(item);
      for (const d of domains) {
        if (!existing.usedByDomains.includes(d)) {
          existing.usedByDomains.push(d);
        }
      }
    }
  }

  const groupedDocs = Array.from(groupedMap.values());

  const toggleDoc = (docName: string) => {
    setExpandedDocs((prev) => ({
      ...prev,
      [docName]: prev[docName] === undefined ? false : !prev[docName],
    }));
  };

  return (
    <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <BookOpen className="h-5 w-5 text-ocean" />
          <h2 className="text-base font-semibold text-ink">
            Retrieved Knowledge Base Evidence
          </h2>
        </div>
        <span className="text-xs text-mutedInk">
          {groupedDocs.length} source document{groupedDocs.length > 1 ? "s" : ""} ·{" "}
          {citations.length} cited passage{citations.length > 1 ? "s" : ""}
        </span>
      </div>

      <div className="space-y-3">
        {groupedDocs.map((doc) => {
          const isOpen = expandedDocs[doc.docName] ?? true;
          return (
            <div
              key={doc.docName}
              className="rounded-xl border border-borderSubtle bg-canvas/70 overflow-hidden"
            >
              <button
                type="button"
                onClick={() => toggleDoc(doc.docName)}
                aria-expanded={isOpen}
                className="w-full px-4 py-3.5 flex flex-wrap items-center justify-between gap-3 text-left hover:bg-softMint/30 transition-colors"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="h-8 w-8 rounded-lg bg-skyOcean/20 text-deepOcean flex items-center justify-center shrink-0">
                    <FileText className="h-4 w-4 text-ocean" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-ink truncate">
                      {doc.docName}
                    </div>
                    <div className="text-xs text-mutedInk">
                      {doc.passages.length} passage{doc.passages.length > 1 ? "s" : ""}
                      {doc.usedByDomains.length > 0 &&
                        ` · Referenced by ${doc.usedByDomains.join(", ")}`}
                    </div>
                  </div>
                </div>

                <span className="inline-flex items-center gap-1 text-xs font-medium text-ocean shrink-0">
                  {isOpen ? (
                    <>
                      Collapse <ChevronUp className="h-4 w-4" />
                    </>
                  ) : (
                    <>
                      Expand <ChevronDown className="h-4 w-4" />
                    </>
                  )}
                </span>
              </button>

              {isOpen && (
                <div className="px-4 pb-4 pt-1 space-y-2.5 border-t border-borderSubtle/70">
                  {doc.passages.map((p, idx) => (
                    <div
                      key={p.chunk_id}
                      className="p-3.5 rounded-xl bg-card border border-borderSubtle space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-deepOcean">
                          Passage {idx + 1} — Page {p.page_number}
                        </span>
                        <div className="flex items-center gap-2">
                          {p.requested_by_domains && p.requested_by_domains.length > 0 && (
                            <span className="px-2 py-0.5 rounded-full bg-softMint text-successGreen text-[11px] font-medium">
                              {p.requested_by_domains.join(", ")}
                            </span>
                          )}
                          <span className="px-2 py-0.5 rounded-full bg-canvas border border-borderSubtle text-mutedInk text-[11px]">
                            Relevance {Math.round(p.score * 100)}%
                          </span>
                        </div>
                      </div>
                      {p.text && (
                        <p className="text-xs text-ink/90 leading-relaxed">{p.text}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
