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
  // Marathi / Hindi
  "होय",
  "हो",
  "आहे",
  "हाँ",
  "हां",
  "जी हाँ",
  "है",
  // Bengali
  "হ্যাঁ",
  "হাঁ",
  "ঠিক",
  // Telugu
  "అవును",
  "ఉంది",
  // Tamil
  "ஆம்",
  "ஆமாம்",
  "சரி",
  // Gujarati
  "હા",
  "છે",
  "બરાબર",
];

const NO_TOKENS = [
  "no",
  "nope",
  "false",
  "not",
  // Marathi / Hindi
  "नाही",
  "नही",
  "नहीं",
  "ना",
  // Bengali
  "না",
  "নয়",
  // Telugu
  "కాదు",
  "లేదు",
  // Tamil
  "இல்லை",
  "வேண்டாம்",
  // Gujarati
  "ના",
  "નથી",
];

const REGIONAL_DIGITS: Record<string, string> = {
  // Devanagari (Marathi / Hindi)
  "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
  "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
  // Bengali
  "০": "0", "১": "1", "২": "2", "৩": "3", "৪": "4",
  "৫": "5", "৬": "6", "৭": "7", "৮": "8", "৯": "9",
  // Telugu
  "౦": "0", "౧": "1", "౨": "2", "౩": "3", "౪": "4",
  "౫": "5", "౬": "6", "౭": "7", "౮": "8", "౯": "9",
  // Tamil
  "௦": "0", "௧": "1", "௨": "2", "௩": "3", "௪": "4",
  "௫": "5", "௬": "6", "௭": "7", "௮": "8", "௯": "9",
  // Gujarati
  "૦": "0", "૧": "1", "૨": "2", "૩": "3", "૪": "4",
  "૫": "5", "૬": "6", "૭": "7", "૮": "8", "૯": "9",
};

const REGIONAL_DIGIT_RE = /[०-९০-৯౦-౯௦-௯૦-૯]/g;

export function normalizeDigits(input: string): string {
  return input.replace(REGIONAL_DIGIT_RE, (ch) => REGIONAL_DIGITS[ch] ?? ch);
}

/**
 * Deterministically map an edited voice transcript across all 7 Indian locales into an UNCONFIRMED candidate value.
 * Callers MUST display this for explicit citizen verification before calling POST /answers.
 */
export function parseVoiceTranscriptForQuestion(
  transcript: string,
  question: QuestionLike
): VoiceParsedCandidate | null {
  const cleaned = normalizeDigits(transcript).trim();
  if (!cleaned) return null;
  const lowered = cleaned.toLowerCase();

  // 1. Multiple-choice option matching across value + all localized option labels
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

  // 2. Boolean matching across en-IN / mr-IN / hi-IN / bn-IN / te-IN / ta-IN / gu-IN
  if (question.value_type === "boolean") {
    const words = lowered.split(/\s+/);
    if (NO_TOKENS.some((tok) => lowered === tok || words.includes(tok))) {
      return { value: false, displayLabel: "false", matched: true };
    }
    if (YES_TOKENS.some((tok) => lowered === tok || words.includes(tok))) {
      return { value: true, displayLabel: "true", matched: true };
    }
    return null;
  }

  // 3. Numeric normalization including pan-Indian thousand/lakh/crore multipliers
  if (question.value_type === "integer" || question.value_type === "number") {
    const compact = lowered.replace(/,/g, "");
    const match = compact.match(/(\d+(?:\.\d+)?)/);
    if (!match || !match[1]) return null;
    let num = Number.parseFloat(match[1]);
    if (!Number.isFinite(num)) return null;

    if (/(lakh|लाख|লক্ষ|লাখ|లక్ష|லட்சம்|લાખ)/.test(compact)) {
      num *= 100000;
    } else if (/(crore|करोड|करोड़|কোটি|కోటి|கோடி|કરોડ)/.test(compact)) {
      num *= 10000000;
    } else if (/(thousand|हजार|हज़ार|হাজার|వేల|ஆயிரம்|હજાર)/.test(compact)) {
      num *= 1000;
    }

    const finalVal = question.value_type === "integer" ? Math.round(num) : num;
    return {
      value: finalVal,
      displayLabel: String(finalVal),
      matched: true,
    };
  }

  // 4. Date YYYY-MM-DD or DD/MM/YYYY -> normalized YYYY-MM-DD
  if (question.value_type === "date") {
    const isoMatch = cleaned.match(/\b(\d{4}-\d{2}-\d{2})\b/);
    if (isoMatch?.[1]) {
      return {
        value: isoMatch[1],
        displayLabel: isoMatch[1],
        matched: true,
      };
    }
    const dmyMatch = cleaned.match(/\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b/);
    if (dmyMatch?.[1] && dmyMatch?.[2] && dmyMatch?.[3]) {
      const dd = dmyMatch[1].padStart(2, "0");
      const mm = dmyMatch[2].padStart(2, "0");
      const yyyy = dmyMatch[3];
      const normalized = `${yyyy}-${mm}-${dd}`;
      return {
        value: normalized,
        displayLabel: normalized,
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
