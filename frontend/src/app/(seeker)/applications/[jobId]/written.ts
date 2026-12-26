/** One answer the application went out with: `ai` when WorkIt wrote it. */
export type SentAnswer = { question: string; answer: string | string[]; ai: boolean };

/** From this many words an answer is something the student wrote, where a
 *  name, an address or a link is something they filled in. */
const WRITTEN = 12;

export const isWritten = ({ answer }: SentAnswer) =>
  typeof answer === "string" && answer.trim().split(/\s+/).length >= WRITTEN;

/**
 * The form's questions as What You Sent lists them. What the student wrote
 * comes first, since they read it again before an interview, then the rest
 * in the form's order: a form asks about eighteen questions, and most are a
 * name, an email or a Yes. A cover letter (`letters`, by its text) is left
 * out: it is one of the documents.
 */
export function questionsOf(answers: SentAnswer[], letters: string[]) {
  const asked = answers.filter(
    ({ answer }) => typeof answer !== "string" || !letters.includes(answer),
  );
  return [...asked.filter(isWritten), ...asked.filter((a) => !isWritten(a))];
}
