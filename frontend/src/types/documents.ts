/** API types of the documents (rag-infra) module. The envelopes come from `types/messaging`. */

export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export interface DocumentItem {
  id: string;
  group_id: string;
  group_name: string;
  filename: string;
  size_bytes: number;
  status: DocumentStatus;
  error: string | null;
  chunk_count: number;
  processed_chunks: number;
  created_at: string;
  updated_at: string;
}
