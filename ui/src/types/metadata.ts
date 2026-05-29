export interface RevisionInfo {
  revision_number: number;
  author: string | null;
  creator: string | null;
  producer: string | null;
  creation_date: string | null;
  mod_date: string | null;
}

export interface MetadataFields {
  author: string | null;
  creator: string | null;
  producer: string | null;
  creation_date: string | null;
  mod_date: string | null;
  revisions: RevisionInfo[];
}

export interface MetadataAnalysisResult {
  score: number;
  metadata_fields: MetadataFields;
  reasoning: string;
}
