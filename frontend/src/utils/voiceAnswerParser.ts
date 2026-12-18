import type { QuestionFieldDoc } from "../types/catalogue";
import type { PrioritizedQuestionItem } from "../types/eligibility";

type QuestionLike = Pick<
  PrioritizedQuestionItem | QuestionFieldDoc,
  "value_type" | "options" | "min_value" | "max_value"
>;

export interface VoiceParsedCandidate {
  value: string | number | boolean;
  displayLabel: string;
  matched: boolean;
}

const YES_TOKENS = [
  "yes",
  "yeah",
  "yep",
  "true",
  "correct",
  "होय",
  "हो",
  "आहे",
  "हाँ",
  "हां",
  "जी हाँ",
  "है",
];

const NO_TOKENS = [
  "no",
  "nope",
  "false",
  "not",
  "नाही",
  "नही",
  "नहीं",
  "ना",
];

const DEVANAGARI_DIGITS: Record<string, string> = {
  "०": "0",
  "१": "1",
  "२": "2",
  "३": "3",
  "४": "4",
  "५": "5",
  "६": "6",
  "७": "7",
  "८": "8",
  "९": "9",
};

function normalizeDigits(input: string): string {
  return input.replace(/[०-९]/g, (ch) => DEVANAGARI_DIGITS[ch] ?? ch);
}

/**
 * Deterministically map an edited voice transcript into an UNCONFIRMED candidate value.
 * Callers MUST display this for explicit citizen verification before calling POST /answers.
 */
export function parseVoiceTranscriptForQuestion(
  transcript: string,
  question: QuestionLike
): VoiceParsedCandidate | null {
  const cleaned = normalizeDigits(transcript).trim();
  if (!cleaned) return null;
  const lowered = cleaned.toLowerCase();

  // 1. Multiple-choice option matching across value + Marathi/Hindi/English option labels
  if (question.options.length > 0) {
    for (const opt of question.options) {
      if (
        lowered === opt.value.toLowerCase() ||
        lowered.includes(opt.value.toLowerCase()) ||
        Object.values(opt.labels).some(
          (lbl) =>
            lowered === lbl.toLowerCase() ||
            lowered.includes(lbl.toLowerCase()) ||
            lbl.toLowerCase().includes(lowered)
        )
      ) {
        return {
          value: opt.value,
          displayLabel: opt.value,
          matched: true,
        };
      }
    }
    return null;
  }

  // 2. Boolean matching across mr-IN / hi-IN / en-IN
  if (question.value_type === "boolean") {
    if (NO_TOKENS.some((tok) => lowered === tok || lowered.split(/\s+/).includes(tok))) {
      return { value: false, displayLabel: "false", matched: true };
    }
    if (YES_TOKENS.some((tok) => lowered === tok || lowered.split(/\s+/).includes(tok))) {
      return { value: true, displayLabel: "true", matched: true };
    }
    return null;
  }

  // 3. Numeric normalization including Indian lakh/crore multipliers
  if (question.value_type === "integer" || question.value_type === "number") {
    const compact = lowered.replace(/,/g, "");
    const match = compact.match(/(\d+(?:\.\d+)?)/);
    if (!match || !match[1]) return null;
    let num = Number.parseFloat(match[1]);
    if (!Number.isFinite(num)) return null;

    if (/(lakh|लाख)/.test(compact)) {
      num *= 100000;
    } else if (/(crore|करोड|करोड़)/.test(compact)) {
      num *= 10000000;
    } else if (/(thousand|हजार|हज़ार)/.test(compact)) {
      num *= 1000;
    }

    const finalVal = question.value_type === "integer" ? Math.round(num) : num;
    return {
      value: finalVal,
      displayLabel: String(finalVal),
      matched: true,
    };
  }

  // 4. Date YYYY-MM-DD extraction
  if (question.value_type === "date") {
    const isoMatch = cleaned.match(/\b(\d{4}-\d{2}-\d{2})\b/);
    const dateVal = isoMatch?.[1];
    if (dateVal) {
      return {
        value: dateVal,
        displayLabel: dateVal,
        matched: true,
      };
    }
    return null;
  }

  // 5. Text value
  return {
    value: cleaned,
    displayLabel: cleaned,
    matched: true,
  };
}
