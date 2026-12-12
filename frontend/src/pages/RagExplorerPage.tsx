import {
  useCallback,
  useEffect,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import {
  FileText,
  Layers,
  MessageSquareText,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";
import type {
  DocumentChunk,
  DocumentChunksResponse,
  IndexedDocument,
  RagQueryResponse,
  VectorStoreInfo,
} from "../types/rag";

export function RagExplorerPage() {
  const { getIdToken } = useAuth();

  const [documents, setDocuments] = useState<IndexedDocument[]>([]);
  const [vectorInfo, setVectorInfo] = useState<VectorStoreInfo | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [pageFilter, setPageFilter] = useState<string>("");
  const [uploading, setUploading] = useState(false);
  const [loadingChunks, setLoadingChunks] = useState(false);

  const [queryText, setQueryText] = useState("");
  const [topK, setTopK] = useState(5);
  const [scopeToSelected, setScopeToSelected] = useState(false);
  const [querying, setQuerying] = useState(false);
  const [queryResult, setQueryResult] = useState<RagQueryResponse | null>(null);

  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    try {
      const token = await getIdToken();
      const data = await apiFetch<{
        documents: IndexedDocument[];
        vector_store?: VectorStoreInfo;
      }>("/api/rag/documents", {}, token);
      setDocuments(data.documents);
      if (data.vector_store) setVectorInfo(data.vector_store);
      if (data.documents.length > 0 && !selectedDocId) {
        setSelectedDocId(data.documents[0].doc_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  }, [getIdToken, selectedDocId]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    if (!selectedDocId) {
      setChunks([]);
      return;
    }
    let active = true;
    async function loadChunks() {
      setLoadingChunks(true);
      try {
        const token = await getIdToken();
        const query = pageFilter ? `?page=${pageFilter}` : "";
        const data = await apiFetch<DocumentChunksResponse>(
          `/api/rag/documents/${selectedDocId}/chunks${query}`,
          {},
          token
        );
        if (active) setChunks(data.chunks);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load chunks");
        }
      } finally {
        if (active) setLoadingChunks(false);
      }
    }
    loadChunks();
    return () => {
      active = false;
    };
  }, [getIdToken, selectedDocId, pageFilter]);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);
    setStatusMsg(null);
    setUploading(true);
    try {
      const token = await getIdToken();
      const formData = new FormData();
      formData.append("file", file);

      const res = await apiFetch<{
        doc_id: string;
        filename: string;
        page_count: number;
        chunk_count: number;
      }>("/api/rag/upload", { method: "POST", body: formData }, token);
      setStatusMsg(
        `Indexed "${res.filename}" (${res.page_count} pages, ${res.chunk_count} chunks).`
      );
      setSelectedDocId(res.doc_id);
      setPageFilter("");
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (docId: string) => {
    setError(null);
    setStatusMsg(null);
    try {
      const token = await getIdToken();
      await apiFetch(`/api/rag/documents/${docId}`, { method: "DELETE" }, token);
      if (selectedDocId === docId) {
        setSelectedDocId(null);
        setChunks([]);
      }
      await loadDocuments();
      setStatusMsg("Document and its ChromaDB vectors deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete document");
    }
  };

  const handleQuerySubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!queryText.trim()) return;
    setError(null);
    setQuerying(true);
    try {
      const token = await getIdToken();
      const res = await apiFetch<RagQueryResponse>(
        "/api/rag/query",
        {
          method: "POST",
          body: JSON.stringify({
            query: queryText.trim(),
            top_k: topK,
            doc_id: scopeToSelected && selectedDocId ? selectedDocId : null,
          }),
        },
        token
      );
      setQueryResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG query failed");
    } finally {
      setQuerying(false);
    }
  };

  const selectedDoc = documents.find((d) => d.doc_id === selectedDocId) || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-ink">RAG Explorer</h1>
          <p className="text-sm text-mutedInk mt-1">
            Upload sustainability PDFs, inspect page-attributed passages, and compare retrieved evidence with grounded answers.
          </p>
          {vectorInfo && (
            <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
              <span className="px-2.5 py-0.5 rounded-full bg-card border border-borderSubtle text-mutedInk">
                Collection: <span className="text-deepOcean font-medium">{vectorInfo.collection}</span>
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-card border border-borderSubtle text-mutedInk">
                Embedding: <span className="text-successGreen font-medium">{vectorInfo.embedding_model} ({vectorInfo.embedding_dimension}d)</span>
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-card border border-borderSubtle text-mutedInk">
                Indexed Passages: <span className="text-ink font-semibold">{vectorInfo.total_chunks}</span>
              </span>
            </div>
          )}
        </div>

        <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-ocean hover:bg-deepOcean text-white font-medium text-sm cursor-pointer shadow-soft transition-colors">
          <Upload className="h-4 w-4" />
          {uploading ? "Indexing PDF..." : "Upload Sustainability PDF"}
          <input
            type="file"
            accept=".pdf,application/pdf"
            disabled={uploading}
            onChange={handleUpload}
            className="hidden"
          />
        </label>
      </div>

      {error && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      {statusMsg && (
        <div className="p-4 rounded-2xl bg-softMint border border-seafoam text-sm text-deepOcean">
          {statusMsg}
        </div>
      )}

      {/* Semantic Retrieval & Grounded Q&A */}
      <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Search className="h-4 w-4 text-ocean" />
            Semantic Retrieval & Grounded Q&A
          </div>
          <div className="flex items-center gap-4 text-xs text-mutedInk">
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={scopeToSelected}
                disabled={!selectedDoc}
                onChange={(e) => setScopeToSelected(e.target.checked)}
                className="rounded border-borderSubtle text-ocean"
              />
              <span>
                Selected doc only{selectedDoc ? ` (${selectedDoc.filename})` : ""}
              </span>
            </label>
            <label className="flex items-center gap-1.5">
              <span>Top K:</span>
              <select
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                className="bg-canvas border border-borderSubtle rounded-lg px-2 py-1 text-ink"
              >
                {[3, 5, 8, 10].map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        <form onSubmit={handleQuerySubmit} className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            placeholder="Ask a question grounded in your uploaded sustainability PDFs..."
            className="flex-1 bg-canvas border border-borderSubtle rounded-xl px-4 py-2.5 text-sm text-ink placeholder:text-mutedInk focus:outline-none focus:border-ocean"
          />
          <button
            type="submit"
            disabled={querying || !queryText.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-ocean hover:bg-deepOcean disabled:opacity-50 text-white font-medium text-sm transition-colors shrink-0"
          >
            <Sparkles className="h-4 w-4" />
            {querying ? "Retrieving..." : "Search & Answer"}
          </button>
        </form>

        {queryResult && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2">
            <div className="bg-canvas border border-borderSubtle rounded-xl p-4 space-y-3">
              <div className="text-xs font-semibold text-deepOcean flex items-center gap-2">
                <Layers className="h-3.5 w-3.5 text-ocean" />
                Retrieved Evidence ({queryResult.retrieved_chunks.length} passages)
              </div>
              {queryResult.retrieved_chunks.length === 0 ? (
                <p className="text-xs text-mutedInk py-4">
                  No matching passages found in ChromaDB.
                </p>
              ) : (
                <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
                  {queryResult.retrieved_chunks.map((c, idx) => (
                    <div
                      key={c.chunk_id}
                      className="p-3 rounded-xl bg-card border border-borderSubtle space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        <span className="text-deepOcean font-semibold">
                          #{idx + 1} · {c.doc_name} (Page {c.page_number})
                        </span>
                        <span className="px-2 py-0.5 rounded-full bg-softMint text-successGreen font-medium">
                          {(c.score * 100).toFixed(1)}% match
                        </span>
                      </div>
                      <p className="text-xs text-ink/90 leading-relaxed">{c.text}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="bg-canvas border border-borderSubtle rounded-xl p-4 space-y-3">
              <div className="text-xs font-semibold text-deepOcean flex items-center gap-2">
                <MessageSquareText className="h-3.5 w-3.5 text-successGreen" />
                Grounded Answer
              </div>
              <div className="text-sm text-ink leading-relaxed whitespace-pre-wrap">
                {queryResult.answer}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Documents & Chunk Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <FileText className="h-4 w-4 text-ocean" />
            Indexed Documents ({documents.length})
          </div>

          {documents.length === 0 ? (
            <p className="text-xs text-mutedInk py-6 text-center">
              No sustainability PDFs indexed yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {documents.map((doc) => (
                <div
                  key={doc.doc_id}
                  onClick={() => {
                    setSelectedDocId(doc.doc_id);
                    setPageFilter("");
                  }}
                  className={`p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between gap-2 ${
                    selectedDocId === doc.doc_id
                      ? "bg-softMint/70 border-seafoam"
                      : "bg-canvas border-borderSubtle hover:border-ocean"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-ink truncate">
                      {doc.filename}
                    </div>
                    <div className="text-[11px] text-mutedInk mt-1">
                      {doc.page_count} pages · {doc.chunk_count} passages
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(doc.doc_id);
                    }}
                    title="Delete document"
                    className="p-1.5 rounded-lg text-mutedInk hover:text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-2 bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Layers className="h-4 w-4 text-ocean" />
              Passage Inspector
              {selectedDoc && (
                <span className="text-xs text-mutedInk font-normal">
                  — {selectedDoc.filename}
                </span>
              )}
            </div>

            {selectedDoc && (
              <select
                value={pageFilter}
                onChange={(e) => setPageFilter(e.target.value)}
                className="bg-canvas border border-borderSubtle rounded-lg px-3 py-1.5 text-xs text-ink focus:outline-none focus:border-ocean"
              >
                <option value="">All Pages ({selectedDoc.page_count})</option>
                {Array.from({ length: selectedDoc.page_count }, (_, i) => i + 1).map(
                  (p) => (
                    <option key={p} value={String(p)}>
                      Page {p}
                    </option>
                  )
                )}
              </select>
            )}
          </div>

          {loadingChunks ? (
            <div className="text-xs text-mutedInk py-8 text-center">
              Loading passages from ChromaDB...
            </div>
          ) : chunks.length === 0 ? (
            <div className="text-xs text-mutedInk py-8 text-center">
              {selectedDoc
                ? "No passages found for the selected page filter."
                : "Select an indexed document to inspect its passages."}
            </div>
          ) : (
            <div className="space-y-3 max-h-[540px] overflow-y-auto pr-1">
              {chunks.map((chunk) => (
                <div
                  key={chunk.chunk_id}
                  className="p-3.5 rounded-xl bg-canvas border border-borderSubtle space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <span className="px-2.5 py-0.5 rounded-full bg-softMint text-deepOcean font-semibold">
                      Page {chunk.page_number} · Passage #{chunk.chunk_index + 1}
                    </span>
                    <span className="text-mutedInk font-mono">
                      chars {chunk.char_start}–{chunk.char_end}
                    </span>
                  </div>
                  <p className="text-xs text-ink/90 leading-relaxed whitespace-pre-wrap">
                    {chunk.text}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
