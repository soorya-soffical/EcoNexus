export interface IndexedDocument {
  doc_id: string;
  filename: string;
  file_hash: string;
  page_count: number;
  chunk_count: number;
  uploaded_by_uid: string;
  uploaded_at: string;
  status: string;
}

export interface DocumentChunk {
  chunk_id: string;
  doc_id: string;
  doc_name: string;
  page_number: number;
  chunk_index: number;
  char_start: number;
  char_end: number;
  text: string;
}

export interface DocumentChunksResponse {
  doc_id: string;
  doc_name: string;
  page_count: number;
  total_chunks: number;
  chunks: DocumentChunk[];
}

export interface RetrievedChunk {
  chunk_id: string;
  doc_id: string;
  doc_name: string;
  page_number: number;
  chunk_index: number;
  score: number;
  text: string;
}

export interface VectorStoreInfo {
  collection: string;
  embedding_model: string;
  embedding_dimension: number;
  total_chunks: number;
}

export interface RagQueryResponse {
  query: string;
  answer: string;
  embedding_model?: string;
  embedding_dimension?: number;
  retrieved_chunks: RetrievedChunk[];
}
