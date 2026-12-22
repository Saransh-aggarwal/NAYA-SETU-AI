export type Source = { url: string; title: string; text: string };

export type Spec = {
  title: string;
  fields: string[];
  optional: string[];
  narrative: string;
  check: string;
  link: [string, string] | null;
  source: Source;
};

export type CaseState = {
  topic?: string | null;
  state?: string | null;
  dates?: string[];
  amounts?: string[];
  status?: string | null;
  facts?: string[];
};

export type CandidateTopic = { topic: string; title: string };

export type Chat = {
  id: string;
  question: string;
  answer: string;
  sources: Source[];
  issue?: string;
  topic?: string;
  context?: string;
  sections?: { heading: string; text: string }[];
  candidates?: CandidateTopic[];
  case_state?: CaseState;
  retrieval?: {
    confidence?: string;
    carried_over?: boolean;
    topic_switched?: boolean;
  };
  mode: string;
  vote?: "up" | "down";
};

export type Review = {
  original_id: string;
  text: string;
  suggestion: string;
  issues: string[];
  words: number;
};

export const TOPIC_TO_TEMPLATE: Record<string, string> = {
  consumer: "consumer_complaint",
  wages: "salary_notice",
  rti: "rti_application",
  police: "police_complaint",
  affidavit: "affidavit",
};
