// Application Info (Auto Apply's second tab): what WorkIt Auto Apply answers forms with, laid out as the website's
// (frontend/src/app/(seeker)/auto-apply/info): a menu beside one part at a time, each part its cards. The Answer Bank,
// which the student edits here, has the Needs you answers under it; the rest a form may need (profile.tsx) is to
// read. One read (GET /answers); each change answers the new view. Job-Site Sign-Up holds the email for new accounts
// and the general job-site password (sign-up.tsx), read from the bridge (App.accounts) and marked in the menu until set.
import { CheckIcon, ChatCenteredTextIcon, FolderSimpleIcon, GraduationCapIcon, IdentificationCardIcon, KeyIcon, NotebookIcon, PencilSimpleIcon, PlusIcon, StampIcon, TrashIcon, UserFocusIcon, XIcon, type Icon } from "@phosphor-icons/react";
import { useEffect, useLayoutEffect, useState, type FormEvent } from "react";

import { Action, Answer, Answers, AnswerBox, Card } from "./answer-card.tsx";
import type { App, Bridge, JobSiteAccounts } from "./bridge.ts";
import { answerText, parseAnswer, rows, sameQuestion, type BankRow, type BankView } from "./bank.ts";
import { factCards, type CardKey } from "./facts.ts";
import { FactCards, NeedsYouAnswers, StockAnswers, StyleCard } from "./profile.tsx";
import { topOnSwitch } from "./scroll.ts";
import { SignUp } from "./sign-up.tsx";
import { Button, cx } from "./ui.tsx";

// The menu, in the website's order (info/sections.ts) with its names and glyphs where it has the same part, then the
// parts only the window shows (the profile's contact and its experience, which a form asks for too): each profile
// card's part, and where on WorkIt its facts change. It opens on the first, as the website's does (2026-12-01; the
// Answer Bank led it until then). Job-Site Sign-Up is where the website has Workday Sign-Up, and is the window's own.
const BANK = "answer-bank";
export const SIGN_UP = "sign-up";
const PARTS: { key: string; label: string; Icon: Icon; cards: CardKey[]; where: string }[] = [
  { key: "work-authorization", label: "Work Authorization", Icon: StampIcon, cards: ["work-authorization"], where: "Application Info" },
  { key: "self-identification", label: "Self-Identification", Icon: UserFocusIcon, cards: ["self-identification"], where: "Application Info" },
  { key: "application-answers", label: "Application Answers", Icon: ChatCenteredTextIcon, cards: ["application-answers"], where: "Application Info" },
  { key: BANK, label: "Answer Bank", Icon: NotebookIcon, cards: [], where: "" },
  { key: "files", label: "Files & Writing", Icon: FolderSimpleIcon, cards: ["files"], where: "Documents and Application Info" },
  { key: SIGN_UP, label: "Job-Site Sign-Up", Icon: KeyIcon, cards: [], where: "" },
  { key: "contact", label: "Contact & Links", Icon: IdentificationCardIcon, cards: ["contact"], where: "My Profile" },
  { key: "experience", label: "Education & Work", Icon: GraduationCapIcon, cards: ["education", "experience"], where: "Experiences" },
];

// `opens`: the part to open on, for a button that leads to it (Set Password); none, the first.
export function AnswersPage({ bridge, opens = "" }: { bridge: Bridge; opens?: string }) {
  const [view, setView] = useState<BankView | Error | null>(null);
  const [picked, setPicked] = useState(opens || PARTS[0].key);
  const [toTop] = useState(() => topOnSwitch(window));
  useLayoutEffect(() => toTop(picked), [toTop, picked]);
  const [reading, setReading] = useState(false);
  const read = () => {
    setReading(true);
    bridge.bank().then(setView, setView).finally(() => setReading(false));
  };
  useEffect(read, [bridge]);
  // The general job-site password's state, from Settings' accounts: no part while the window keeps no accounts.
  const [accounts, setAccounts] = useState<{ app: App; view: JobSiteAccounts } | null>(null);
  const readAccounts = () =>
    void bridge.app
      .then(async (app) => {
        const view = await app.accounts?.();
        setAccounts(view && typeof view.rule === "string" ? { app, view } : null);
      })
      .catch(() => setAccounts(null));
  useEffect(readAccounts, [bridge]);

  const got = view && !(view instanceof Error) ? view : null;
  const cards = factCards(got?.profile);
  const writing = !!got && (!!got.stock?.length || !!got.voice);
  // Job-Site Sign-Up's password is on this Mac, so its part shows while WorkIt's answers can't be read too. No part
  // shows till they come or fail: this Mac answers first, so Sign-Up showed alone, then gave way to the first part as
  // they came, and its box lost what the student typed (round 13 of KAN-1005's review).
  const parts = view === null ? [] : PARTS.filter((p) => (p.key === SIGN_UP ? !!accounts : !!got && (p.key === BANK || cards.some((c) => p.cards.includes(c.key)) || (p.key === "files" && writing))));
  const part = parts.find((p) => p.key === picked) ?? parts[0];
  const failed = view instanceof Error ? view.message : (got?.bank_note ?? "") || (got?.profile_note ?? "");
  return (
    <>
      {/* Auto Apply's Application Info tab (progress.tsx's frame draws the h1 and the tabs), with no heading of its
          own, as the website's. */}
      {failed && (
        <div role="alert" className="mb-6 flex items-center gap-4 rounded-card border border-border-surface bg-panel px-4 py-3 text-ink-meta">
          <p className="min-w-0 flex-1">{failed}</p>
          <Button disabled={reading} onClick={read}>
            {reading ? "Trying…" : "Try Again"}
          </Button>
        </div>
      )}
      {view === null && <p className="mt-4 animate-pulse text-ink-meta">Reading your answers…</p>}
      {part && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 @min-[44rem]/main:grid-cols-[14rem_minmax(0,1fr)] @min-[44rem]/main:gap-8">
          {/* Beside the part, or over it in half a screen or less (KAN-860), where it would leave the part no room. */}
          <nav aria-label="Your answers" className="self-start @min-[44rem]/main:sticky @min-[44rem]/main:top-[calc(var(--top-bar)+1.5rem)]">
            <ul className="flex flex-wrap gap-1 @min-[44rem]/main:grid">
              {parts.map(({ key, label, Icon }) => (
                <li key={key}>
                  <button
                    aria-current={key === part.key ? "page" : undefined}
                    onClick={() => setPicked(key)}
                    className={cx(
                      "flex w-full cursor-pointer items-center gap-2.5 rounded-control px-3 py-2 text-left whitespace-nowrap transition-colors",
                      key === part.key ? "bg-brand-tint font-semibold text-brand" : "font-medium text-ink-muted hover:bg-hover hover:text-ink",
                    )}
                  >
                    <Icon className="size-4.5 shrink-0" />
                    {label}
                    {key === SIGN_UP && accounts && !accounts.view.chosen && (
                      <span title="Required: set your general job-site password" className="ml-auto size-2 shrink-0 rounded-full bg-danger">
                        <span className="sr-only">(required)</span>
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <div className="min-w-0">
            {/* Kept mounted, only hidden, so an answer being edited survives a look at another part. */}
            {got && (
              <div hidden={part.key !== BANK}>
                <div className="grid gap-4">
                  <AnswerBank view={got} onView={setView} bridge={bridge} />
                  <NeedsYouAnswers view={got} onView={setView} bridge={bridge} />
                </div>
              </div>
            )}
            {part.key === SIGN_UP && accounts && <SignUp app={accounts.app} view={accounts.view} profileEmail={profileEmail(got)} saved={readAccounts} />}
            {got && part.key !== BANK && part.key !== SIGN_UP && (
              <div key={part.key} className="grid gap-4">
                <FactCards cards={cards.filter((c) => part.cards.includes(c.key))} />
                {part.key === "files" && <StockAnswers view={got} />}
                {part.key === "files" && <StyleCard voice={got.voice ?? ""} />}
                <p className="px-1 text-note text-ink-meta">From WorkIt, read again at each Start. Change it on WorkIt, in {part.where}.</p>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}

const INTRO =
  "Your answers to the short questions forms ask once, such as how you heard about a company. WorkIt fills each one " +
  "into every later form that asks it, from the extension and from this app. Answers WorkIt AI drafted show " +
  "Needs Review until you check them.";

const UNDO_FOR = 8_000; // how long a removed answer's Undo stays, as the website's toast does

// The student's Answer bank, as the website's card (answer-bank.tsx there): each change goes to WorkIt and answers the
// new view (answers_tab.AnswersTab). Edit and Add save the student's own words; Reviewed takes a draft's flag off;
// Remove deletes at once, with Undo for an answer of their own (a draft is drafted again the next time a form asks). A
// save WorkIt's rule keeps out says why and keeps the text.
// The profile's email, which Job-Site Sign-Up shows while the student has chosen no other for new accounts.
const profileEmail = (got: BankView | null) => got?.profile?.find((s) => s.section === "identity")?.facts.find(([key]) => key === "email")?.[1] || undefined;

function AnswerBank({ view, onView, bridge }: { view: BankView; onView: (view: BankView) => void; bridge: Bridge }) {
  const [editing, setEditing] = useState<string | null>(null); // the question whose box is open; "" for Add
  const [question, setQuestion] = useState("");
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [removed, setRemoved] = useState<BankRow | null>(null);
  const [held, setHeld] = useState(false); // the pointer or the keyboard is on the Undo: it stays
  useEffect(() => {
    if (!removed || held) return;
    const t = setTimeout(() => setRemoved(null), UNDO_FOR);
    return () => clearTimeout(t);
  }, [removed, held]);
  const list = rows(view);
  const drafts = list.filter((row) => !row.own).length;

  const change = (edit: "save" | "add" | "review" | "delete", body: { question: string; answer?: string | string[] }) =>
    bridge.changeBank(edit, body).then((next) => (setError(""), onView(next)));

  function open(row: BankRow | null) {
    setEditing(row ? row.question : "");
    setQuestion("");
    setText(row ? answerText(row.answer) : "");
    setError("");
    setRemoved(null);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const row = list.find((r) => r.question === editing);
    const asked = row ? row.question : question.trim();
    const answer = parseAnswer(text, Array.isArray(row?.answer));
    if (!asked) return setError("Write the question first.");
    if (answer === "") return setError("Write an answer, or remove it.");
    if (!row && list.some((r) => sameQuestion(r.question, asked))) return setError("That question is already in your Answer bank: edit it there.");
    setSaving(true);
    await change(row ? "save" : "add", { question: asked, answer }).then(
      () => setEditing(null),
      (err: Error) => setError(err.message),
    );
    setSaving(false);
  }

  const act = (edit: "review" | "delete", row: BankRow) =>
    change(edit, { question: row.question }).then(
      () => (setHeld(false), setRemoved(edit === "delete" ? row : null)),
      (err: Error) => setError(err.message),
    );
  const undo = (row: BankRow) =>
    change("add", { question: row.question, answer: row.answer }).then(
      () => setRemoved(null),
      (err: Error) => setError(err.message),
    );

  const box = (row?: BankRow) => (
    <AnswerBox
      text={text}
      onText={setText}
      question={row ? undefined : { value: question, onChange: setQuestion }}
      hint={Array.isArray(row?.answer) ? "Separate the options with semicolons. Leave it empty for none of them." : undefined}
      error={error}
      saving={saving}
      onSave={submit}
      onCancel={() => (setEditing(null), setError(""))}
    />
  );
  // Until the bank has come from WorkIt it takes no change (answers_tab), so Add waits with it.
  const adds = editing === null && !view.bank_note;

  return (
    <>
      <Card
        Icon={NotebookIcon}
        title="Answer Bank"
        about={INTRO}
        under={list.length > 0 && `${list.length} ${list.length === 1 ? "answer" : "answers"}${drafts ? ` · ${drafts} to review` : ""}`}
        actions={
          adds &&
          list.length > 0 && (
            <Action label="Add Answer" tip="Add" onClick={() => open(null)}>
              <PlusIcon />
            </Action>
          )
        }
      >
        {adds && !list.length && (
          <Button className="mt-4" onClick={() => open(null)}>
            <PlusIcon className="size-4" /> Add Answer
          </Button>
        )}
        {editing === null && error && (
          <p role="alert" className="mt-4 text-note text-danger">
            {error}
          </p>
        )}
        {editing === "" && box()}
        {list.length > 0 && (
          <Answers>
            {list.map((row) => (
              <Answer
                key={row.question}
                question={row.question}
                answer={row.none ? "None of these" : answerText(row.answer)}
                badge={row.own ? undefined : "Needs Review"}
                box={editing === row.question && box(row)}
                actions={
                  editing === null && (
                    <>
                      {!row.own && (
                        <Action label={`Mark Reviewed: ${row.question}`} tip="Reviewed" onClick={() => act("review", row)}>
                          <CheckIcon />
                        </Action>
                      )}
                      <Action label={`Edit: ${row.question}`} tip="Edit" onClick={() => open(row)}>
                        <PencilSimpleIcon />
                      </Action>
                      <Action label={`Remove: ${row.question}`} tip="Remove" onClick={() => act("delete", row)}>
                        <TrashIcon />
                      </Action>
                    </>
                  )
                }
              />
            ))}
          </Answers>
        )}
      </Card>
      {removed && (
        <div
          role="status"
          onPointerEnter={() => setHeld(true)}
          onPointerLeave={() => setHeld(false)}
          onFocus={() => setHeld(true)}
          onBlur={() => setHeld(false)}
          className="rise fixed right-4 bottom-4 z-40 flex max-w-md items-center gap-3 rounded-card bg-ink py-2.5 pr-2 pl-4 text-on-brand shadow-lift"
        >
          <p className="min-w-0 flex-1">{removed.own ? "The answer is removed." : "The answer is removed. WorkIt drafts it again the next time a form asks."}</p>
          {removed.own && (
            <button className="h-9 cursor-pointer rounded-control border border-on-brand/50 px-3 text-label hover:bg-on-brand/12" onClick={() => undo(removed)}>
              Undo
            </button>
          )}
          <button aria-label="Close" className="grid size-7 shrink-0 cursor-pointer place-items-center rounded-full text-on-brand/80 hover:text-on-brand" onClick={() => setRemoved(null)}>
            <XIcon className="size-3.5" />
          </button>
        </div>
      )}
    </>
  );
}
