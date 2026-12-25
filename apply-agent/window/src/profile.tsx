// The rest of what a form may need (W11), as the Answers page's cards (answers.tsx): the student's Needs you answers,
// with Edit and Remove (each sent to WorkIt through the Answers tab: answers_tab.AnswersTab), then the profile, Stock
// answers and voice (the style card) WorkIt gave, to read. Those change on WorkIt's website, and the next Start reads
// them. The website's Application Info shows the same Needs you answers, with the same Edit and Remove
// (frontend/src/app/(seeker)/auto-apply/info/app-answers.tsx).
import {
  BuildingsIcon,
  ChatCenteredTextIcon,
  ChatsTeardropIcon,
  EyeIcon,
  EyeSlashIcon,
  FolderSimpleIcon,
  GraduationCapIcon,
  IdentificationCardIcon,
  PencilSimpleIcon,
  PenNibIcon,
  SealQuestionIcon,
  StampIcon,
  TrashIcon,
  UserFocusIcon,
  type Icon,
} from "@phosphor-icons/react";
import { useState, type FormEvent } from "react";

import { Action, Answer, Answers, AnswerBox, Card } from "./answer-card.tsx";
import type { Bridge } from "./bridge.ts";
import { answerText, words, type BankView } from "./bank.ts";
import type { CardKey, Entry, FactCard, Shown } from "./facts.ts";
import { cx } from "./ui.tsx";

// Shown only once it holds something, as the website's is.
export function NeedsYouAnswers({ view, onView, bridge }: { view: BankView; onView: (view: BankView) => void; bridge: Bridge }) {
  const [editing, setEditing] = useState<string | null>(null); // the question whose box is open
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const answered = [...(view.answered ?? [])].sort((a, b) => a.question.localeCompare(b.question));
  if (!answered.length) return null;

  const change = (edit: "save" | "delete", question: string, answer?: string) =>
    bridge.changeAnswered(edit, { question, answer }).then((next) => (setError(""), onView(next)), (err: Error) => {
      setError(err.message);
      throw err;
    });

  async function submit(e: FormEvent, question: string) {
    e.preventDefault();
    if (!text.trim()) return setError("Write an answer, or remove it.");
    setSaving(true);
    await change("save", question, text.trim()).then(() => setEditing(null), () => {});
    setSaving(false);
  }

  return (
    <Card
      Icon={SealQuestionIcon}
      title="Your Needs You Answers"
      about="Answers you gave in Needs you. WorkIt fills each one into every later form that asks it. An answer that fits a field on WorkIt is saved in that field, and shows in the other parts here. Remove one, and the next form that asks it asks you again."
      under={`${answered.length} ${answered.length === 1 ? "answer" : "answers"}`}
    >
      {editing === null && error && (
        <p role="alert" className="mt-4 text-note text-danger">
          {error}
        </p>
      )}
      <Answers>
        {answered.map((row) => (
          <Answer
            key={row.question}
            question={row.question}
            answer={answerText(row.answer) || "Skipped"}
            box={
              editing === row.question && (
                <AnswerBox text={text} onText={setText} error={error} saving={saving} onSave={(e) => submit(e, row.question)} onCancel={() => (setEditing(null), setError(""))} />
              )
            }
            actions={
              editing === null && (
                <>
                  <Action label={`Edit: ${row.question}`} tip="Edit" onClick={() => (setEditing(row.question), setText(answerText(row.answer)), setError(""))}>
                    <PencilSimpleIcon />
                  </Action>
                  <Action label={`Remove: ${row.question}`} tip="Remove" onClick={() => change("delete", row.question).catch(() => {})}>
                    <TrashIcon />
                  </Action>
                </>
              )
            }
          />
        ))}
      </Answers>
    </Card>
  );
}

// Each profile card's head: the website's title, line and glyph where it has the same card.
const HEADS: Record<CardKey, { Icon: Icon; title: string; about: string }> = {
  contact: { Icon: IdentificationCardIcon, title: "Contact & Links", about: "How employers reach you." },
  "work-authorization": { Icon: StampIcon, title: "Work Authorization", about: "Whether you can work here and under what status. Most applications ask." },
  "self-identification": { Icon: UserFocusIcon, title: "Voluntary Self-Identification", about: "The equal opportunity questions U.S. employers ask. Answering is optional." },
  "application-answers": { Icon: ChatCenteredTextIcon, title: "Application Answers", about: "The facts screening questions ask." },
  education: { Icon: GraduationCapIcon, title: "Education", about: "Your school, degree and grades." },
  experience: { Icon: BuildingsIcon, title: "Work Experience", about: "Your jobs and skills, for forms that ask for them beside your resume." },
  files: { Icon: FolderSimpleIcon, title: "Files", about: "What is attached to a form that asks for it." },
};

export function FactCards({ cards }: { cards: FactCard[] }) {
  return cards.map((card) => <Facts key={card.key} card={card} />);
}

// Self-Identification stays hidden until Show, as on the website.
function Facts({ card }: { card: FactCard }) {
  const concealed = card.key === "self-identification";
  const [shown, setShown] = useState(!concealed);
  const grouped = card.groups.some((g) => g.title);
  return (
    <Card
      {...HEADS[card.key]}
      actions={
        concealed && (
          <Action label={`${shown ? "Hide" : "Show"} Self-Identification Answers`} tip={shown ? "Hide Answers" : "Show Answers"} aria-expanded={shown} onClick={() => setShown(!shown)}>
            {shown ? <EyeSlashIcon /> : <EyeIcon />}
          </Action>
        )
      }
    >
      {!shown ? (
        <p className="mt-4 text-ink-muted">Hidden so they stay private on a shared screen.</p>
      ) : (
        <div className={cx("mt-5", grouped && "divide-y divide-border border-t border-border")}>
          {card.groups.map((group) => (
            <div key={group.title} className={cx(grouped && "py-5 last:pb-0")}>
              {group.title && <h3 className="mb-3 font-semibold text-ink">{group.title}</h3>}
              <dl className="grid grid-cols-2 gap-x-10 gap-y-5">
                {group.facts.map((fact) => (
                  <Fact key={fact.label} {...fact} />
                ))}
              </dl>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

// A fact reads its value first: its name small and grey over it. A long one, or a list of records, takes both columns.
function Fact({ label, value, records }: Shown) {
  return (
    <div className={cx("min-w-0 select-text", (records || value.length > 60) && "col-span-2")}>
      <dt className="text-note text-ink-meta">{label}</dt>
      <dd className="mt-0.5 break-words whitespace-pre-line text-ink">
        {records ? (
          <ul className="mt-1.5 grid gap-4">
            {records.map((record, i) => (
              <Record key={i} {...record} />
            ))}
          </ul>
        ) : /^https?:\/\//.test(value) ? (
          // The student's own browser: pywebview opens a target=_blank there.
          <a href={value} title={value} target="_blank" rel="noreferrer noopener" className="block truncate underline underline-offset-2 hover:text-brand">
            {value.replace(/^https?:\/\/(www\.)?/, "")}
          </a>
        ) : (
          value
        )}
      </dd>
    </div>
  );
}

function Record({ name, line, dates, text }: Entry) {
  return (
    <li className="rounded-card bg-surface px-4 py-3">
      <div className="flex items-baseline justify-between gap-4">
        <p className="min-w-0 font-medium">{name}</p>
        {dates && <p className="shrink-0 text-note text-ink-meta">{dates}</p>}
      </div>
      {line && <p className="text-ink-muted">{line}</p>}
      {text && (
        <ul className="mt-1.5 list-disc pl-5 text-ink-muted">
          {text.split("\n").map((bullet, i) => (
            <li key={i}>{bullet}</li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function StockAnswers({ view }: { view: BankView }) {
  if (!view.stock?.length) return null;
  return (
    <Card Icon={ChatsTeardropIcon} title="Stock Answers" about="Answers you wrote once, which essays are written from.">
      <Answers>
        {view.stock.map((s) => (
          <Answer key={s.key} question={words(s.key)} answer={s.answer} />
        ))}
      </Answers>
    </Card>
  );
}

export function StyleCard({ voice }: { voice: string }) {
  if (!voice) return null;
  return (
    <Card Icon={PenNibIcon} title="Style Card" about="How you write, which every essay written for you follows. Change it on WorkIt, under Writing Samples.">
      <p className="mt-4 whitespace-pre-line text-ink-muted select-text">{voice}</p>
    </Card>
  );
}
