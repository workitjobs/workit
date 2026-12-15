"""The submit guard: an in-page script on every rehearsal page, and a
Playwright route under it, the second line of defence behind a rehearsal
never calling a Filler's submit (it also stops Claude fill, which drives the
page itself, from sending a form).

It runs mostly in the page: a Python route handler can't answer while the
Worker's thread waits on `claude -p`, so a route would hold every request of
a page Claude drives. In each frame, before the page's own code, it blocks:

- a click on a button whose words send: submit, send, finish or complete
  anywhere in them ("Review and Submit", "Continue & Submit", "Complete
  application"), or apply on a form's button ("Apply"; a job page's Apply
  link that opens the form is no form's, nor is a posting's Apply button
  whose form holds only a hidden token, once, on the Posting's own page
  before anything is answered on it: TAL.net's opens the form). Workday's Review Submit has no
  known endpoint, so this is its guard; every Filler's submit is such a
  click;
- a POST form's native submission (`form.submit()`, or a submit event's
  default action; the page's own submit handlers still run, so a "Next"
  that saves a step goes on);
- a submit event, page handlers and all, from a Submit/Send button, or with
  no button (a script's `requestSubmit()`, a page's own Enter key) from a form
  that has one: a form whose script sends the application itself;
- the final application request of each job system, by fetch (a Request
  object's body read too), XHR or beacon:
  Greenhouse `POST <board>/jobs/<id>`, Lever `POST .../<posting>/apply`,
  Ashby's submit mutation (KAN-791: each body to Ashby read as its GraphQL server
  reads it, JSON, a batch, a form or multipart body, and each operation's query
  parsed; a mutation whose root field or name says submit is the application,
  and a body to its GraphQL the guard can't read is blocked), BambooHR `POST /careers/<id>/add`,
  Workable `POST /api/v1/jobs/<shortcode>/apply`, Jobvite
  `POST <company>/job/<id>/submitApplication` (Enter in any field of its last
  step sends it, which the click guard alone can't stop), and on any job
  system (Claude fill's above all) a non-GET whose path ends in `/apply` or
  has a segment that names a submit (`/submit/123` too).

A worker (dedicated, shared or service) runs none of the page's script, so
while the guard is on the page makes none (KAN-791): a Worker or SharedWorker
from any URL (blob: and data: too), a service worker's registration and a
worklet's module are refused, and a dedicated worker made while the page was
lifted ends as the guard comes back on. As the rehearsal's guard goes on a CDP
Worker (guard, on_open, rearm), its context's shared workers are closed and its
service workers unregistered (_end_workers). Under that, the route stops the
requests of the page, its dedicated workers and its service workers (Playwright
routes no shared worker's): a non-GET whose URL names a submit (ROUTED) is
aborted. Only those URLs are routed, matched
by Playwright itself, so every other request goes straight through even
while the Worker's thread is in `claude -p`; one that matches waits there
until the thread is back, unsent, then is aborted (a GET goes on then). A
page URL (Greenhouse's posting, Lever's and Jobvite's `/apply`) is never
routed, so a page Claude opens doesn't wait.

A link's ping (hyperlink auditing, a POST no script sees) never leaves a
guarded page: the guard takes it off as the link is clicked, and no script
can set one back while the page is guarded.

A file goes only to the form's own site (KAN-795, apply.upload_origin): in a frame of another site (not the top
frame's origin, nor a job system's embedded form), a file input opens no picker while the guard is on, by a click on
it or its label, or a script's click() or showPicker(), so Claude's upload tool has no chooser there; the guard notes
it, and Claude fill hands the form over.

Everything else goes through: résumé uploads, Ashby's per-answer saves,
Lever's résumé parse, Workday's Save and Continue, a Next that saves its
step, and another site's widget posting hidden fields into its own iframe
(LinkedIn's Apply with LinkedIn on Microsoft's form, KAN-711). A blocked attempt shows a small WorkIt card on the page (BLOCKED_CARD),
once the page has had a click or key: one its own script makes first (a
cookie banner, analytics) is blocked without one.

The drive guard (DriveGuard) is the same script on every page Claude fill
drives, in a live run too, so Haiku can't send the form though its prompt
fails: it also blocks a sign-in other than Google's (another site's, and a
sign-in or create-account form's own button or submission), a payment,
withdrawing or deleting the application, account or profile (a file's
Delete goes on), ticking an opt-in to texts or marketing, and, while Claude
drives, every click, tap or key in a captcha's own frame (an "I'm not a
robot" box, its picture challenge): Apply never touches a captcha, and
Lisul's own clicks there go through once Claude stops. Unlike the
rehearsal's, it is lifted for Claude fill's own submit click, and says what
it blocked, so Claude fill makes a blocked attempt a Handoff (but for a
click on the submit button Claude names on the form's last step: nothing
went, and the form is left filled). Plain code's
click on a sign-in or account page's button (apply.account_pages) goes
through it, and that button's POST form through a rehearsal's guard too; a
button that sends, a form that has one, and the application request stay
blocked. Only that press counts (KAN-710): on the element plain code armed,
in its frame, never a frame inside it or another form a script posts. On a rehearsal's page it hears what
the rehearsal's guard blocked too, so a click Claude makes there that would
send the form is the same Handoff, and still sends nothing.

What a page can't reach (KAN-710, PR 477's review): the guards' state (lifted, held, the account, profile and
upload allowances, Ask's, the Posting's Apply's vouch) lives in each guard's closure, set only by control(): an event named with this run's
token, sent from an isolated world or an init script, which no page sees. The guard tells Apply of Lisul's presses
in its own voice (a console line, or the worker extension's event, with the token). It reads with built-ins taken
before any page code, and a listener of its that throws blocks. A request's URL, method and body are read once, and
what was judged is what is sent (KAN-783): fetch sends the one Request it made and judged, an XHR keeps what its
open() was given only once the browser took it, an XHR opened by no open() of the guard's is not sent while the guard
is on, and an XHR's or a beacon's body the browser would turn into text is turned into text once, by the guard. The
reads that run outside these built-ins (PROFILE_DIALOG, evaluated on its own by Claude fill, and send_click.ELEMENT,
Ask's read) go through apply.natives, the same kind of built-ins; the drive guard takes them for Ask as it starts,
and an evaluation on its own takes them as it runs. Each form post is judged again as it leaves, with
the URL and entries it really carries; URLs resolve against the document's base; a button that holds a frame is
never pressed. The drive guard's init script goes on at on_open, before each page's first load, in a live run and a
rehearsal (and before guard()'s reload), lifted and deaf to any lift until a DriveGuard arms it, in every page of the
context (a pop-up opened before it too: PR 477's third review); a copy put into a page that skipped it, after its
code, takes no lift or allowance (LATE). XHR's and the beacon's form data is read by its entries, and a body to Ashby
that can't be read at once (a Blob, a document) is not sent. A pop-up's copy (KAN-796) starts
armed where no control can reach it (a pop-up's first document hears no event while the init scripts run), reads the
document its window holds now, and puts its listeners back after a document.open or write; DriveGuard arms its page's
pop-ups too, and a pop-up that won't hear it is a Handoff. Claude fill's own submit click lifts its page alone. What no guard can tell: a page's plain fetch, or a form's own hidden field, to a URL that names no
submit is a save to any guard (a CDP Worker routes only URLs that name a submit; a plain Worker's rules block the
final URLs); while plain code attaches the résumé, the form that holds it may post (iCIMS parses its whole profile
form, Submit and all), and a frame with scripts off runs no guard.

Once a rehearsed link has ended, its page is held open for Lisul and lift()
takes both guards off: Apply no longer drives it, so his own Submit goes
through, and a purple WorkIt card says so, with a Fill again button. The page tells
Apply when he clicks a button that sends, so a rehearsal can keep his
submission in the Tracker. A rehearsal paused mid-form is lifted the same
way while Lisul fixes its page; Resume puts both guards back on with
rearm(), without a reload, so his fixes stay, before Apply drives it again."""

import json
import re
import secrets
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from urllib.parse import urlsplit

from playwright.sync_api import Page, Route

from apply import captcha, send_click, upload_origin
from apply.model import Handoff
from apply.natives import NATIVES

# The final requests the route stops, from the page or a worker: a path segment that names a
# submit (Jobvite's .../submitApplication among them), Ashby's ApiSubmit, BambooHR's and Workable's.
ROUTED = re.compile(
    r"^https?://[^/?#]+/(?:[^?#]*/)?[^/?#]*submit[^/?#]*(?:[/?#].*)?$"
    r"|^https?://[^/?#]*ashbyhq\.com/.*[?&]op=ApiSubmit"
    r"|^https?://[^/?#]*bamboohr\.com/careers/\d+/add/?(?:[?#].*)?$"
    r"|^https?://apply\.workable\.com/api/v1/jobs/\w+/apply/?(?:[?#].*)?$",
    re.IGNORECASE,
)

# Whether an open pop-up is a profile step before the application (Microsoft's "Create your profile",
# KAN-647), and nothing an application could be: titled as making or finishing a profile, with
# nothing in it that only an application asks (a file, an essay, a box or a choice to tick, a
# password), and no form field of the page's own behind it. Claude fill and the guards both use it.
PROFILE_BODY = r"""(dialog) => {
  const ids = $words($attr(dialog, 'aria-labelledby'));
  let by = '';
  for (let i = 0; i < ids.length; i++) { const n = $byId(ids[i]); by += (i ? ' ' : '') + (n ? $text(n) : ''); }
  const heading = $one(dialog, 'h1, h2, h3, [role=heading]');
  const title = $trim($attr(dialog, 'aria-label') || by || (heading ? $text(heading) : ''));
  if (!$re(/\b(?:create|complete|build|set\s*up|finish)\b[^.]{0,30}\bprofile\b/i, title)) return false;
  if ($re(/\b(?:appl(?:y|ying|ication)|job|position|role)\b/i, title)) return false;
  if ($one(dialog, 'input[type=file], textarea, input[type=checkbox], [role=checkbox], input[type=radio], '
    + '[role=radio], input[type=password]')) return false;
  const shown = (n) => $type(n) !== 'hidden' && $type(n) !== 'search' && $shown(n);
  return !$any($all(document, 'input, select, textarea'), (n) => !$contains(dialog, n) && shown(n)
    && !$up(n, '[role=search], [role=dialog], [aria-modal=true], dialog'));
}"""
# Evaluated on its own (claude_fill), outside the guards: through apply.natives, taken as it runs (KAN-783). The
# guards judge a pop-up with their own copy (profileDialog), read with the built-ins they took before page code.
PROFILE_DIALOG = "(dialog) => {" + NATIVES + "  return (" + PROFILE_BODY + ")(dialog);\n}"

_TEMPLATE = r"""
(() => {
  // --- the built-ins the guard reads with (KAN-710): taken here, before any page code, so a page that later puts
  // its own getAttribute, RegExp test or eventPhase on a prototype changes nothing the guard reads. The guard never
  // calls a method through the page's objects (a field named getAttribute shadows a form's own), and a guard listener
  // that throws blocks what it was judging.
  const W = window, apply = Reflect.apply, gopd = Object.getOwnPropertyDescriptor;
  const defineProp = Object.defineProperty, ownP = Object.prototype.hasOwnProperty, parse = JSON.parse, json = JSON.stringify;
  const Str = String, Num = Number, Custom = CustomEvent, URL_ = URL, TypeErr = TypeError, DOMExc = DOMException;
  const fn = (proto, name) => { const f = proto[name]; return (self, ...args) => apply(f, self, args); };
  const get = (proto, name) => { const g = gopd(proto, name).get; return (self) => apply(g, self, []); };
  // The window's document as it is now, never the one the guard started in (KAN-796): a pop-up's first document
  // (window.open's about:blank) gives its window to the page it loads next, same-origin, and no init script runs again
  // there, so this copy is that page's guard.
  const windowDoc = gopd(W, 'document').get, doc = () => apply(windowDoc, W, []);
  const getter = (cls, name) => { try { return get(cls.prototype, name); } catch (e) { return null; } };
  const has = (o, k) => o !== null && typeof o === 'object' && apply(ownP, o, [k]);
  const exec = RegExp.prototype.exec;
  const test = (re, s) => typeof s === 'string' && apply(exec, re, [s]) !== null;
  const match = (re, s) => typeof s === 'string' ? apply(exec, re, [s]) : null;
  const SP = Str.prototype;
  const trim = fn(SP, 'trim'), slice = fn(SP, 'slice'), lower = fn(SP, 'toLowerCase'), upper = fn(SP, 'toUpperCase');
  const startsWith = fn(SP, 'startsWith'), endsWith = fn(SP, 'endsWith'), lastIndexOf = fn(SP, 'lastIndexOf');
  const text = (s) => typeof s === 'string' ? s : '';
  const any = (a, f) => { for (let i = 0; i < a.length; i++) if (f(a[i])) return true; return false; };
  const every = (a, f) => { for (let i = 0; i < a.length; i++) if (!f(a[i])) return false; return true; };
  const find = (a, f) => { for (let i = 0; i < a.length; i++) if (f(a[i])) return a[i]; return undefined; };
  const push = (a, x) => { a[a.length] = x; return a; };
  const WORD = /\S+/g;
  const wordList = (s) => {  // its words, split on white space
    const out = [];
    WORD.lastIndex = 0;
    for (let m = match(WORD, s); m !== null; m = match(WORD, s)) push(out, m[0]);
    return out;
  };
  const EP = Element.prototype, NP = Node.prototype, DP = Document.prototype, HP = HTMLElement.prototype, EvP = Event.prototype;
  const tagGet = get(EP, 'tagName');
  const isEl = (x) => { if (x === null || typeof x !== 'object') return false; try { tagGet(x); return true; } catch (e) { return false; } };
  const tag = (el) => isEl(el) ? tagGet(el) : '';
  const closest = fn(EP, 'closest'), matches = fn(EP, 'matches'), qs = fn(EP, 'querySelector'), qsa = fn(EP, 'querySelectorAll');
  const attr = fn(EP, 'getAttribute'), hasAttr = fn(EP, 'hasAttribute'), removeAttr = fn(EP, 'removeAttribute');
  const setAttr = fn(EP, 'setAttribute'), appendTo = fn(NP, 'appendChild'), make = fn(DP, 'createElement');
  const nextEl = get(EP, 'nextElementSibling'), contains = fn(NP, 'contains'), textOf = get(NP, 'textContent');
  const parentEl = get(NP, 'parentElement');
  const docQs = fn(DP, 'querySelector'), docQsa = fn(DP, 'querySelectorAll'), byId = fn(DP, 'getElementById');
  const byName = fn(DP, 'getElementsByName'), bodyOf = get(DP, 'body');
  const innerTextGet = get(HP, 'innerText');
  const innerText = (el) => { try { return text(innerTextGet(el)); } catch (e) { try { return text(textOf(el)); } catch (e2) { return ''; } } };
  const checkVis = EP.checkVisibility ? fn(EP, 'checkVisibility') : null;
  const seen = (el) => !checkVis || checkVis(el);
  const nlLen = get(NodeList.prototype, 'length'), nlItem = fn(NodeList.prototype, 'item');
  const hcLen = get(HTMLCollection.prototype, 'length'), hcItem = fn(HTMLCollection.prototype, 'item');
  const nodes = (nl) => { const out = []; const n = nlLen(nl); for (let i = 0; i < n; i++) out[i] = nlItem(nl, i); return out; };
  const items = (hc) => { const out = []; const n = hcLen(hc); for (let i = 0; i < n; i++) out[i] = hcItem(hc, i); return out; };
  const all = (scope, selector) => nodes(scope === doc() ? docQsa(doc(), selector) : qsa(scope, selector));
  const one = (scope, selector) => scope === doc() ? docQs(doc(), selector) : qs(scope, selector);
  const up = (el, selector) => isEl(el) ? closest(el, selector) : null;
  const read = (gets, el, or) => {
    for (let i = 0; i < gets.length; i++) { if (gets[i]) { try { return gets[i](el); } catch (e) {} } }
    return or;
  };
  const CONTROLS_OF = [HTMLButtonElement, HTMLInputElement, HTMLSelectElement, HTMLTextAreaElement, HTMLFieldSetElement,
                       HTMLOutputElement, HTMLObjectElement];
  const formGets = [], typeGets = [];
  for (let i = 0; i < CONTROLS_OF.length; i++) {
    push(formGets, getter(CONTROLS_OF[i], 'form'));
    push(typeGets, getter(CONTROLS_OF[i], 'type'));
  }
  const valueGets = [getter(HTMLInputElement, 'value'), getter(HTMLButtonElement, 'value')];
  const ownForm = (el) => read(formGets, el, null);  // a control's own form, a form= one too
  const formOf = (el) => ownForm(el) || up(el, 'form');
  const typeOf = (el) => text(read(typeGets, el, ''));
  const valueOf = (el) => text(read(valueGets, el, ''));
  const filesGet = get(HTMLInputElement.prototype, 'files'), filesLen = get(FileList.prototype, 'length');
  const chosen = (input) => { try { const f = filesGet(input); return !!f && filesLen(f) > 0; } catch (e) { return false; } };
  const elementsGet = get(HTMLFormElement.prototype, 'elements');
  const isForm = (x) => { try { elementsGet(x); return true; } catch (e) { return false; } };
  const fields = (form) => items(elementsGet(form));
  const targetGet = get(EvP, 'target'), phaseGet = get(EvP, 'eventPhase');
  const prevent = fn(EvP, 'preventDefault'), stopNow = fn(EvP, 'stopImmediatePropagation');
  const submitterGet = get(SubmitEvent.prototype, 'submitter'), detailGet = get(Custom.prototype, 'detail');
  const listen = fn(EventTarget.prototype, 'addEventListener'), dispatch = fn(EventTarget.prototype, 'dispatchEvent');
  // Each of the guard's own listeners on the window, so they are there again at once after a document.open() (or a
  // write to a finished document, which opens it), which erases every listener on the window (KAN-796).
  const ons = [];
  const on = (type, f) => { push(ons, [type, f]); listen(W, type, f, true); };
  const relisten = () => { for (let i = 0; i < ons.length; i++) listen(W, ons[i][0], ons[i][1], true); };
  const perf = performance, perfNow = fn(Performance.prototype, 'now');
  const now = () => perfNow(perf);
  const con = console, warnFn = con.warn, debugFn = con.debug;
  const warn = (s) => apply(warnFn, con, [s]);
  const hrefGet = get(URL_.prototype, 'href'), originGet = get(URL_.prototype, 'origin');
  const resolve = (url, base) => { try { return hrefGet(new URL_(url, base)); } catch (e) { return null; } };
  const originOf = (url) => { try { return originGet(new URL_(url)); } catch (e) { return null; } };
  const pageURL = () => location.href, pageOrigin = () => location.origin;
  // What a relative URL is relative to, as the browser reads it (KAN-710): the document's base (a <base href>, or
  // the creator's for a new frame's about:blank), never the page's own address.
  const docURL = get(DP, 'URL'), baseOf = get(NP, 'baseURI'), ownerDoc = get(NP, 'ownerDocument');
  const base = () => text(baseOf(doc())) || pageURL();

  // The guard's own state (KAN-710): in this closure, never on window, so no page script reads or sets it. Apply
  // changes it only by @CONTROL@, an event named with a token of this run that only Apply's own scripts know: sent
  // from an isolated world (a CDP isolated world, or the worker extension's), or by an init script before any page
  // code. The guard hears it first, at the window, and stops it there.
  const S = {lifted: false, held: false, paused: false, note: null, account: null, profile: false, upload: false,
             asking: false, askTick: false, driving: false, touchUntil: 0, touchAt: null, applied: null, appliedDismissed: false,
             start: false, signIn: false};
  // The Posting's Apply that went through (KAN-725, below): the button, and whether its one post has left.
  // startSent: a post of it was let go (the guard's copy, or a form's submit()); startGone: one has left as a navigation.
  let starting = null, startSent = false, startGone = false;
  // Its install mark, so a second copy in the same document stands down: visible to the page, so named with a random
  // value of its own that says nothing of the control's, the touch's or the tell's (PR 477's second review).
  const MARK = '__@KEY@Guard@MARK@', LATE = @LATE@;
  // The drive guard on_open puts on each page (a live run's, and a rehearsal's): lifted, as no guard, until a
  // DriveGuard arms it (`arm`, by the control, and its init script on each document after), so a Filler's own submit
  // in a live run goes on as ever. Until then (`fresh`) it takes no lift either: a rehearsal's rearm() of a page no
  // DriveGuard drove leaves it as it was. `arm` reaches every page of the context, so a pop-up the page opened before
  // the DriveGuard is armed too (KAN-710, PR 477's third review).
  // Not where no control can come (KAN-796): in a pop-up's first document (window.open's about:blank, which a
  // same-origin page then takes over with no init script run again) Chrome runs no event listener while the init
  // scripts run, so the control each of DriveGuard's init scripts sends is lost there. Where an event to a listener
  // of its own goes unheard, the copy starts armed and takes lifts as any copy does: it fails closed.
  const quiet = (() => {
    const probe = new EventTarget();
    let heard = false;
    listen(probe, 'apply-probe', () => { heard = true; });
    dispatch(probe, new Event('apply-probe'));
    return !heard;
  })();
  let fresh = @AT_OPEN@ && !quiet;
  if (fresh) S.lifted = true;
  if (apply(ownP, W, [MARK])) return;
  defineProp(W, MARK, {value: true});
  const onControl = [];  // what else hears a control: the note, below
  on('@CONTROL@', (event) => {
    stopNow(event);
    let cmd = null;
    try { cmd = parse(detailGet(event)); } catch (e) { return; }
    if (cmd === null || typeof cmd !== 'object') return;
    if (has(cmd, 'query')) {  // Apply's tests ask: is this state on? The answer is the event's ack
      if (S[Str(cmd.query)] === true || (cmd.query === 'account' && S.account !== null)) prevent(event);
      return;
    }
    // A copy put into a page already open (LATE: after the page's own code, which may have heard this event's name)
    // only ever blocks more: it takes no lift and no allowance (PR 477's second review).
    if (LATE && ((has(cmd, 'lift') && cmd.lift !== null) || (has(cmd, 'renote') && cmd.renote !== null)
      || any(['account', 'profile', 'upload', 'start', 'askTick', 'optSms', 'optMarketing', 'signIn'], (k) => has(cmd, k) && !!cmd[k]))) return;
    if (has(cmd, 'arm') && cmd.arm === true && fresh) { fresh = false; S.lifted = false; }
    if (has(cmd, 'lift') && !fresh) {
      const n = cmd.lift;
      S.lifted = n !== null && typeof n === 'object';
      S.held = S.lifted && has(n, 'held') && !!n.held;
      S.note = S.lifted ? n : null;
    }
    if (has(cmd, 'renote') && S.lifted && cmd.renote !== null && typeof cmd.renote === 'object') {
      S.held = has(cmd.renote, 'held') && !!cmd.renote.held;
      S.note = cmd.renote;
    }
    if (has(cmd, 'pause')) S.paused = cmd.pause === true;
    if (has(cmd, 'account')) {
      const at = targetGet(event);
      S.account = cmd.account === true ? true : cmd.account === 'element' && isEl(at) ? at : null;
    }
    const FLAGS = ['profile', 'upload', 'asking', 'askTick', 'driving', 'appliedDismissed', 'start', 'optSms', 'optMarketing', 'signIn'];
    for (let i = 0; i < FLAGS.length; i++) if (has(cmd, FLAGS[i])) S[FLAGS[i]] = cmd[FLAGS[i]] === true;
    if (has(cmd, 'applied')) S.applied = typeof cmd.applied === 'string' ? cmd.applied : null;
    for (let i = 0; i < onControl.length; i++) { try { onControl[i](cmd); } catch (e) {} }
    prevent(event);  // heard
  });
  // What the guard tells Apply (Lisul's press of a Submit, his Fill again, his Dismiss): in its own voice, which a
  // page can neither forge nor hear. Its words are strings and booleans, each written by JSON alone.
  const tell = (name, ...args) => {
    let said = '[' + json(Str(name)) + ',[';
    for (let i = 0; i < args.length; i++) said += (i ? ',' : '') + json(typeof args[i] === 'boolean' ? args[i] : Str(args[i]));
    said += ']]';@TELL@
  };
  // A captcha's own frame is Lisul's to do (apply.captcha): nothing in it is the application. By its path alone
  // (reCAPTCHA's /recaptcha/) only on reCAPTCHA's own host (KAN-791): a page can serve that path from its own site or
  // any other, and such a frame ran no guard, so it posted the application, or the page did through its fetch and Worker.
  const host = location.hostname, path = location.pathname;
  const onHost = (hosts) => any(hosts, (h) => host === h || endsWith(host, '.' + h));
  if (onHost(@CAPTCHA_HOSTS@) || (onHost(@CAPTCHA_PATH_HOSTS@) && any(@CAPTCHA_PATHS@, (p) => startsWith(path, p)))) {
@CAPTCHA@
    return;
  }
  // Lifted, Lisul's page lets everything through, unless Apply holds its Submit (a legal answer the review
  // found wrong): then a button or request that sends is blocked still, and the held note says why. Paused: Apply
  // types an emailed code on his page (apply.email_code), with the guard on meanwhile.
  const held = () => @HELD@;
  const lifted = () => S.lifted && !S.paused && !held();
  const blocked = W.__@KEY@Blocked = [];
  let touched = false;  // a real click or key on the page: Apply's or Lisul's
  const note = (what) => {
    try {
      push(blocked, what);
      if (held()) {  // Lisul's own Submit on a held page: the held note says why, with its Dismiss button
        warn('@NAME@ held ' + what);
        showNote();
        return;
      }
      warn('@NAME@ blocked ' + what);@PORT_SAID@
      // The page's own script, with no click or key on it yet (a cookie banner, analytics): blocked, unshown.
      if (!touched) return;
      let box = doc().getElementById('@BOX@');
      if (!box) {
        box = doc().createElement('div');
        box.id = '@BOX@';
        box.setAttribute('role', 'status');
        box.setAttribute('data-tone', 'fix');
        box.style.cssText = @BLOCKED_CSS@;  // a WorkIt card (BLOCKED_CARD), under a captcha's challenge
        (doc().body || doc().documentElement).appendChild(box);
      }
      box.textContent = @BLOCKED_WORDS@;  // what it blocked is in the console line above, never on the page
    } catch (e) {}
  };
  // A guard listener that throws blocks what it was judging, as a page that could make it throw would want it not to.
  const judged = (f) => function (event) {
    try {
      return apply(f, this, [event]);
    } catch (e) {
      try { prevent(event); stopNow(event); } catch (e2) {}
      note('what the guard could not read (' + Str(e && e.message) + ')');
    }
  };
  // Plain code's own press (KAN-710): Apply arms the account click (true, or on a CDP Worker the element it
  // presses, in that element's frame alone), then presses. Only a press that lands in this frame on that element
  // counts: a trusted click, or on a plain Worker an untrusted one right after the worker extension marks its press.
  // A frame inside the pressed element, a page's own click, or a click before the arming never counts.
  const armed = () => S.account;
  let press = null;  // {event, target, by, form}: the last press of Apply's (or, on a held page, Lisul's)
  // The forms that had a button that sends as the last press went down (KAN-868): a page's pointerdown or mousedown
  // handler can rename or take away a Submit before the click, which is when a press is recorded. The guard's own
  // listener runs before any of the page's, so this is the form as it stood (pointerdown's, then mousedown's: each
  // adds, as mousedown comes once a pointerdown handler may have renamed it). It only ever adds to what is blocked.
  let downSending = [];
  const wentDown = judged(() => {
    const now_ = sendingForms();
    for (let i = 0; i < now_.length; i++) if (!any(downSending, (f) => f === now_[i])) push(downSending, now_[i]);
  });
  on('pointerdown', wentDown);
  on('mousedown', wentDown);
  let userClick = null;  // the click in dispatch that is Apply's or Lisul's own
  const user = (event) => event.isTrusted || event === userClick;
  on('click', judged((event) => {
    // On a plain Worker, the extension's press: the click it dispatches right after its touch on that same element (PR
    // 477's second review: a touch on the window let a page's own click in a pointerdown handler count instead).
    userClick = event.isTrusted || (S.touchAt !== null && now() < S.touchUntil && targetGet(event) === S.touchAt) ? event : null;
    S.touchUntil = 0;
    S.touchAt = null;
    const at = armed();
    if (!userClick) return;
    const target = targetGet(event);
    press = isEl(target) && (!at || at === true || contains(at, target))
      ? {event, target, by: at, form: ownForm(up(target, 'button, input')) || up(target, 'form'), sending: sentAll()}
      : null;
    downSending = [];  // each press's own: what went down before this click is in its record now
  }));
  // Plain code's press is on: armed, and the press came under this same arming.
  const accountClick = () => !!press && !!press.by && press.by === armed();
  // A form's submission is the press's own: the pressed button sends it (by), or the pressed element's own form goes
  // on (a Next whose handler calls form.submit() or requestSubmit(), or checks its step by fetch first). A Next that
  // is in no form posts, while its press is being dispatched, only a form that shows a field of the step (KAN-710):
  // never another form a script posts meanwhile (one of hidden fields only), nor a form in a frame inside it.
  const pressed = (form, by) => !!press && ((isEl(by) && contains(by, press.target)) || (!!form && form === press.form)
    || (!press.form && phaseGet(press.event) !== 0 && !!form && any(fields(form), (n) =>
      !test(/^(hidden|submit|button|reset|image)$/i, typeOf(n)) && test(/^(INPUT|SELECT|TEXTAREA)$/, tag(n)) && seen(n))));
  const fromPress = (form, by) => accountClick() && pressed(form, by);
  // The forms that had a button that sends as the press landed (KAN-710): the press's own handlers may rename or take
  // away a form's Submit, then post it, but a form that had one is never a step's.
  const sendingForms = () => { const out = [], forms = all(doc(), 'form'); for (let i = 0; i < forms.length; i++) if (formSends(forms[i])) push(out, forms[i]); return out; };
  // Those as the press went down, and as it landed.
  const sentAll = () => { const out = sendingForms(); for (let i = 0; i < downSending.length; i++) push(out, downSending[i]); return out; };
  const hadSends = (form) => formSends(form) || (!!press && any(press.sending, (f) => f === form));
  const password = (form) => !!form && !!one(form, 'input[type=password]');
  // A sign-in or new account's form: one with a password box, which no application's final button is in.
  const accountForm = (el) => password(formOf(el));
  // Lisul's press on a lifted page was a sign-in, account or code step's, never the application's Submit (KAN-688,
  // KAN-781): Workday's Sign in with email names its button Submit, and Oracle's code step is a form of six digit
  // boxes (autocomplete off) with a "Send New Code" button. Read from the button's own form, never the words alone.
  // A sign-in step's form holds nothing an application asks:
  // - a login: password boxes, and at most one other box beside them (the email or username);
  // - a code step: a one-time-code box (by its autocomplete) or a row of four or more one-digit boxes,
  //   and no other box;
  // and the page shows no answer field (a file, a long answer, a list, a choice). A box named for a code (an access,
  // security or PIN code: an Indian address's postal code) is an application's box, never a sign-in's on its own.
  // The one exception: a button whose words name the code ("Send New Code", "Verify"), and no submit, finish,
  // complete or application, in a form with a one-time-code box or a row of digit boxes (Oracle's inline code step,
  // on the application's own form). A press whose words name the application, or on no form, is always his Submit.
  // A confirmation page after any press of his still ends Resume (rehearsal._Kept.hold).
  // Read with the built-ins taken first, as the rest of the guard (KAN-710).
  const CODE_PRESS = /\b(code|passcode|otp|verify|verification)\b/i;
  // Words that send the application: submit, finish, complete, apply, or a send that sends no code ("Verify and Send").
  const NOT_AUTH = /\b(submit|finish|complete|appl(?:y|ying|ication))\b|\bsend\b(?!\s+(?:(?:me|a|an)\s+)*(?:new|another)?\s*(?:code|passcode|otp|verification))/i;
  const NAMES_APPLY = /\bappl(?:y|ying|ication)\b/i, NOT_TYPED = /^(hidden|checkbox|radio|submit|button|reset|image|file)$/;
  const DIGIT_NAME = /digit|pin-code/i, CHOICE_TYPE = /^(file|radio)$/;
  const autoGet = getter(HTMLInputElement, 'autocomplete'), maxLengthGet = getter(HTMLInputElement, 'maxLength');
  const inputModeGet = getter(HTMLElement, 'inputMode');
  const shownBox = (n) => typeOf(n) !== 'hidden' && seen(n);
  const typedBox = (n) => !test(NOT_TYPED, typeOf(n));
  // One box of a code's row: one character long, or numeric and named a digit (Oracle's has no maxlength).
  const digitBox = (n) => read([maxLengthGet], n, -1) === 1 || (text(read([inputModeGet], n, '')) === 'numeric'
    && test(DIGIT_NAME, text(attr(n, 'id')) + ' ' + text(attr(n, 'class')) + ' ' + text(attr(n, 'aria-label'))));
  // A file box or a choice is often drawn hidden behind a styled control; a long answer or a list is counted only when
  // shown (a captcha's hidden response box is a textarea).
  const answerField = (n) => test(CHOICE_TYPE, typeOf(n)) || attr(n, 'role') === 'radio' || shownBox(n);
  const signInStep = (el) => {
    const words = wordsOf(el);
    if (test(NAMES_APPLY, words)) return false;
    const form = formOf(el);
    if (!form) return false;  // a button on no form is the application's, as before (KAN-688)
    const boxes = [], codes = [], digits = [], passwords = [], inputs = all(form, 'input');
    for (let i = 0; i < inputs.length; i++) {
      const n = inputs[i];
      if (!typedBox(n) || !shownBox(n)) continue;
      push(boxes, n);
      if (text(read([autoGet], n, '')) === 'one-time-code') push(codes, n);
      if (digitBox(n)) push(digits, n);
      if (typeOf(n) === 'password') push(passwords, n);
    }
    const row = digits.length >= 4 ? digits : [];
    const code = codes.length > 0 || row.length > 0;
    if (code && test(CODE_PRESS, words) && !test(NOT_AUTH, words)) return true;
    if (any(all(doc(), 'input[type=file], input[type=radio], [role=radio], textarea, select, '
      + '[contenteditable]:not([contenteditable=false])'), answerField)) return false;
    let rest = 0;
    for (let i = 0; i < boxes.length; i++) {
      const n = boxes[i];
      if (typeOf(n) !== 'password' && !any(codes, (c) => c === n) && !any(row, (r) => r === n)) rest++;
    }
    if (passwords.length) return rest <= 1;
    return code && rest === 0;
  };
  // Plain code's click on the button of a profile step before the application (Microsoft's
  // "Create your profile" pop-up names its button Submit, live: KAN-647).
  const profileClick = () => S.profile;
  // Whether an open pop-up is a profile step before the application, as apply.submit_guard.PROFILE_DIALOG says.
  const PROFILE_TITLE = /\b(?:create|complete|build|set\s*up|finish)\b[^.]{0,30}\bprofile\b/i;
  const NOT_PROFILE = /\b(?:appl(?:y|ying|ication)|job|position|role)\b/i;
  const ASKS = 'input[type=file], textarea, input[type=checkbox], [role=checkbox], input[type=radio], [role=radio], input[type=password]';
  const profileDialog = (dialog) => {
    const ids = wordList(text(attr(dialog, 'aria-labelledby')));
    let by = '';
    for (let i = 0; i < ids.length; i++) { const n = byId(doc(), ids[i]); by += (i ? ' ' : '') + (n ? innerText(n) : ''); }
    const heading = qs(dialog, 'h1, h2, h3, [role=heading]');
    const title = trim(text(attr(dialog, 'aria-label')) || by || (heading ? innerText(heading) : ''));
    if (!test(PROFILE_TITLE, title) || test(NOT_PROFILE, title) || qs(dialog, ASKS)) return false;
    const shown = (n) => typeOf(n) !== 'hidden' && typeOf(n) !== 'search' && seen(n);
    return !any(all(doc(), 'input, select, textarea'), (n) => !contains(dialog, n) && shown(n)
      && !closest(n, '[role=search], [role=dialog], [aria-modal=true], dialog'));
  };
  // Only a button that names no application, in a pop-up that is a profile step and no more.
  const profileStep = (el) => {
    const dialog = up(el, '[role=dialog], [aria-modal=true], dialog[open]');
    return !!dialog && !test(/\bappl(?:y|ying|ication)\b/i, wordsOf(el)) && profileDialog(dialog);
  };
  const FINAL_URLS = [
    /^https?:\/\/[^\/]*greenhouse\.io\/(?:embed\/job_app|[^\/?#]+\/jobs\/\d+\/?(?:[?#].*)?$)/i,
    /^https?:\/\/jobs\.lever\.co\/[^\/]+\/[0-9a-f-]{36}\/apply\/?(?:[?#].*)?$/i,
    /^https?:\/\/[^\/]*ashbyhq\.com\/.*[?&]op=ApiSubmit/i,
    /^https?:\/\/[^\/]*bamboohr\.com\/careers\/\d+\/add\/?(?:[?#].*)?$/i,
    /^https?:\/\/apply\.workable\.com\/api\/v1\/jobs\/\w+\/apply\/?(?:[?#].*)?$/i,
    // Any job system's, Jobvite's .../submitApplication among them: a path ending in .../apply,
    // or with a segment that names a submit anywhere in it (.../submit/123).
    /^https?:\/\/[^\/?#]+\/(?:[^?#]*\/)?[^\/?#]*submit[^\/?#]*(?:[\/?#].*)?$/i,
    /^https?:\/\/[^\/?#]+\/(?:[^?#]*\/)?apply\/?(?:[?#].*)?$/i,
  ];
  const KNOWN_FINAL = [];  // all but the last: a job system's final URL known by more than its name
  for (let i = 0; i < FINAL_URLS.length - 1; i++) push(KNOWN_FINAL, FINAL_URLS[i]);
  // A page's own click logging, which the any-job-system rules above would take for its submit:
  // Eightfold's (Netflix, Lockheed Martin) sends POST /api/user_interaction/submit as each page loads.
  const NOT_FINAL = [/^https?:\/\/[^\/?#]+\/api\/user_interaction\//i];
  const FINAL_BODIES = [/"operationName"\s*:\s*"ApiSubmit/];
  // Ashby's submit, read as its server reads it (KAN-791): one regex on the body's operationName let through escaped
  // JSON, a submit named only in its query, a batch, and a form or multipart body. A body to Ashby is read as JSON (an
  // object or a batch), a form's fields or a multipart body's (operations, query, operationName); each operation's
  // query is parsed as GraphQL. A mutation whose root field names a submit (submitMultipleFormsAction,
  // submitSingleApplicationFormAction: under an alias, through a fragment or an inline one too), or an operation
  // whose name does, is the application. A body to Ashby's GraphQL that can't be read so is blocked: not JSON, a
  // duplicate key, an operation with no query text (a persisted query's hash), a query that isn't GraphQL.
  // Everything here is the guard's own: its lists and maps have no prototype, so a page's setter on one runs nowhere.
  const ASHBY = /^https?:\/\/[^\/?#]*ashbyhq\.com\//i, ASHBY_GQL = /^https?:\/\/[^\/?#]*ashbyhq\.com\/[^?#]*graphql/i;
  const SUBMIT = /submit/i, indexOf = fn(SP, 'indexOf');
  const bag = () => ({__proto__: null, n: 0});
  const put = (b, x) => { b[b.n] = x; b.n = b.n + 1; };
  const own = (o, k) => apply(ownP, o, [k]);
  const unreadable = () => { throw new TypeErr('not a GraphQL request'); };
  const sticky = (re, s, i) => { re.lastIndex = i; const m = match(re, s); return m === null ? null : m[0]; };
  // JSON as a server's JSON.parse reads it, but a duplicate key, which two servers may read two ways, is unreadable.
  const J_STR = /"(?:[^"\\\u0000-\u001f]|\\(?:["\\\/bfnrt]|u[0-9a-fA-F]{4}))*"/y;
  const J_NUM = /-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y, J_WS = /[ \t\n\r]*/y;
  const readJSON = (s) => {
    let i = 0;
    const ws = () => { i += sticky(J_WS, s, i).length; };
    const str = () => { const t = sticky(J_STR, s, i); if (t === null) unreadable(); i += t.length; return parse(t); };
    const value = (depth) => {
      if (depth > 64) unreadable();
      ws();
      const c = s[i];
      if (c === '{') {
        i++;
        const o = {__proto__: null};
        ws();
        if (s[i] === '}') { i++; return {k: 'o', o}; }
        for (;;) {
          ws();
          const key = str();
          if (own(o, key)) unreadable();
          ws();
          if (s[i] !== ':') unreadable();
          i++;
          o[key] = value(depth + 1);
          ws();
          if (s[i] === ',') { i++; continue; }
          if (s[i] === '}') { i++; return {k: 'o', o}; }
          unreadable();
        }
      }
      if (c === '[') {
        i++;
        const b = bag();
        ws();
        if (s[i] === ']') { i++; return {k: 'a', b}; }
        for (;;) {
          put(b, value(depth + 1));
          ws();
          if (s[i] === ',') { i++; continue; }
          if (s[i] === ']') { i++; return {k: 'a', b}; }
          unreadable();
        }
      }
      if (c === '"') return {k: 's', v: str()};
      if (startsWith(s, 'true', i)) { i += 4; return {k: 'true'}; }
      if (startsWith(s, 'false', i)) { i += 5; return {k: 'false'}; }
      if (startsWith(s, 'null', i)) { i += 4; return {k: 'null'}; }
      const t = sticky(J_NUM, s, i);
      if (t === null) unreadable();
      i += t.length;
      return {k: 'x'};
    };
    const v = value(0);
    ws();
    if (i !== s.length) unreadable();
    return v;
  };
  // GraphQL's tokens: names, punctuators, and the strings and numbers that say nothing here. Anything else: not GraphQL.
  const G_NAME = /[_A-Za-z][_0-9A-Za-z]*/y, G_NUM = /-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
  const G_STR = /"(?:[^"\\\n\r]|\\.)*"/y, G_BLOCK = /"{3}(?:[^"\\]|\\"{3}|\\|"(?!"{2}))*"{3}/y;
  const PUNCT = '!$&()[]{}:=@|';
  const gqlTokens = (s) => {
    const out = bag();
    for (let i = 0; i < s.length; ) {
      const c = s[i];
      if (c === ' ' || c === '\t' || c === '\n' || c === '\r' || c === ',' || c === '﻿') { i++; continue; }
      if (c === '#') { while (i < s.length && s[i] !== '\n' && s[i] !== '\r') i++; continue; }
      if (c === '.') { if (slice(s, i, i + 3) !== '...') unreadable(); put(out, {k: 'p', v: '...'}); i += 3; continue; }
      if (indexOf(PUNCT, c) >= 0) { put(out, {k: 'p', v: c}); i++; continue; }
      let t;
      if (c === '"') {
        t = sticky(G_BLOCK, s, i) || sticky(G_STR, s, i);
        if (t === null) unreadable();
        put(out, {k: 'v', v: ''});
      } else if ((t = sticky(G_NAME, s, i)) !== null) {
        put(out, {k: 'n', v: t});
      } else if ((t = sticky(G_NUM, s, i)) !== null) {
        put(out, {k: 'v', v: ''});
      } else {
        unreadable();
      }
      i += t.length;
    }
    return out;
  };
  // Whether a query document holds a mutation that reaches a submit: its name, or a root field's (aliased, in an
  // inline fragment, or in a fragment it spreads at its root).
  const gqlSubmits = (query) => {
    const t = gqlTokens(query);
    let p = 0;
    const peek = () => p < t.n ? t[p] : null;
    const next = () => { if (p >= t.n) unreadable(); const tok = t[p]; p++; return tok; };
    const isP = (tok, c) => tok !== null && tok.k === 'p' && tok.v === c;
    const nameOf = (tok) => tok !== null && tok.k === 'n' ? tok.v : null;
    const group = (open, close) => {  // at `open`: past its match
      let depth = 0;
      do { const tok = next(); if (isP(tok, open)) depth++; else if (isP(tok, close)) depth--; } while (depth > 0);
    };
    const directives = () => {
      while (isP(peek(), '@')) { next(); if (nameOf(next()) === null) unreadable(); if (isP(peek(), '(')) group('(', ')'); }
    };
    const roots = (fields, spreads) => {  // a selection set's root fields, and the fragments it spreads
      if (!isP(next(), '{')) unreadable();
      while (!isP(peek(), '}')) {
        const tok = next();
        if (isP(tok, '...')) {
          const n = nameOf(peek());
          if (n !== null && n !== 'on') { next(); put(spreads, n); directives(); continue; }
          if (n === 'on') { next(); if (nameOf(next()) === null) unreadable(); }
          directives();
          roots(fields, spreads);  // an inline fragment's fields are the root's
          continue;
        }
        let n = nameOf(tok);
        if (n === null) unreadable();
        if (isP(peek(), ':')) { next(); n = nameOf(next()); if (n === null) unreadable(); }
        put(fields, n);
        if (isP(peek(), '(')) group('(', ')');
        directives();
        if (isP(peek(), '{')) group('{', '}');
      }
      next();
    };
    const mutations = bag(), fragments = {__proto__: null};
    while (p < t.n) {
      const tok = peek(), kw = nameOf(tok);
      if (isP(tok, '{')) { roots(bag(), bag()); continue; }  // a query's shorthand
      next();
      if (kw === 'query' || kw === 'mutation' || kw === 'subscription') {
        const name = nameOf(peek());
        if (name !== null) next();
        if (isP(peek(), '(')) group('(', ')');
        directives();
        const fields = bag(), spreads = bag();
        roots(fields, spreads);
        if (kw === 'mutation') put(mutations, {name: name || '', fields, spreads});
      } else if (kw === 'fragment') {
        const name = nameOf(next());
        if (name === null || nameOf(next()) !== 'on' || nameOf(next()) === null) unreadable();
        directives();
        const fields = bag(), spreads = bag();
        roots(fields, spreads);
        fragments[name] = {fields, spreads};
      } else {
        unreadable();
      }
    }
    const seen = {__proto__: null};
    const reaches = (fields, spreads) => {
      for (let i = 0; i < fields.n; i++) if (test(SUBMIT, fields[i])) return true;
      for (let i = 0; i < spreads.n; i++) {
        const name = spreads[i];
        if (seen[name] === true) continue;
        seen[name] = true;
        const f = fragments[name];
        if (f === undefined) unreadable();
        if (reaches(f.fields, f.spreads)) return true;
      }
      return false;
    };
    for (let i = 0; i < mutations.n; i++) {
      const m = mutations[i];
      if (test(SUBMIT, m.name) || reaches(m.fields, m.spreads)) return true;
    }
    return false;
  };
  // One operation of a JSON body: its query text and its name, or unreadable.
  const jsonOp = (v, ops) => {
    if (v.k !== 'o') unreadable();
    const q = own(v.o, 'query') ? v.o.query : null, name = own(v.o, 'operationName') ? v.o.operationName : null;
    if (q === null || q.k !== 's' || (name !== null && name.k !== 's' && name.k !== 'null')) unreadable();
    put(ops, {query: q.v, name: name !== null && name.k === 's' ? name.v : ''});
  };
  const jsonOps = (s, ops) => {
    const v = readJSON(s);
    if (v.k !== 'a') return jsonOp(v, ops);
    if (v.b.n === 0) unreadable();
    for (let i = 0; i < v.b.n; i++) jsonOp(v.b[i], ops);
  };
  // A form's or a multipart body's fields: operations (JSON, the multipart spec's), query and operationName.
  const fieldOps = (fields, ops) => {
    let names = '', found = false;
    for (let i = 0; i < fields.n; i++) {
      const f = fields[i];
      if (f.name !== 'operations' && f.name !== 'query' && f.name !== 'operationName') continue;
      if (typeof f.value !== 'string') unreadable();  // a file the guard can't read at once
      found = true;
      if (f.name === 'operations') jsonOps(f.value, ops);
      else if (f.name === 'query') put(ops, {query: f.value, name: ''});
      else names += ' ' + f.value;
    }
    if (!found) unreadable();
    put(ops, {query: '', name: names});  // every name the form gives, judged once
  };
  const USP = URLSearchParams, uspEntries = fn(USP.prototype, 'entries');
  const uspNext = (() => { try { return fn(Object.getPrototypeOf(uspEntries(new USP(''))), 'next'); } catch (e) { return null; } })();
  const formFields = (s) => {
    const out = bag(), it = uspEntries(new USP(s));
    for (let r = uspNext(it); !r.done; r = uspNext(it)) put(out, {name: r.value[0], value: r.value[1]});
    return out;
  };
  const MP_NAME = /;\s*name="([^"]*)"/i;
  const multipartFields = (s) => {
    const eol = indexOf(s, '\r\n');
    if (eol < 3) unreadable();
    const boundary = '\r\n' + slice(s, 0, eol), out = bag();
    for (let at = eol + 2; ; ) {
      const head = indexOf(s, '\r\n\r\n', at);
      if (head < 0) unreadable();
      const end = indexOf(s, boundary, head + 4);
      if (end < 0) unreadable();
      const name = match(MP_NAME, slice(s, at, head));
      put(out, {name: name === null ? '' : name[1], value: slice(s, head + 4, end)});
      at = end + boundary.length;
      if (slice(s, at, at + 2) === '--') return out;
      if (slice(s, at, at + 2) !== '\r\n') unreadable();
      at += 2;
    }
  };
  const isFormData = (b) => { try { fdHas(b, ''); return true; } catch (e) { return false; } };
  const formDataFields = (b) => {
    const out = bag(), it = fdEntries(b);
    for (let r = fdNext(it); !r.done; r = fdNext(it)) put(out, {name: r.value[0], value: r.value[1]});
    return out;
  };
  // A body (text, or a FormData) to Ashby: 'submit', 'unreadable', or '' (a request that sends no application).
  const ashbyBody = (b) => {
    try {
      const ops = bag();
      if (typeof b !== 'string') fieldOps(formDataFields(b), ops);
      else {
        const s = trim(b);
        if (startsWith(s, '{') || startsWith(s, '[')) jsonOps(s, ops);
        else if (startsWith(b, '--')) fieldOps(multipartFields(b), ops);
        else fieldOps(formFields(b), ops);
      }
      for (let i = 0; i < ops.n; i++) if (test(SUBMIT, ops[i].name) || gqlSubmits(ops[i].query)) return 'submit';
      return '';
    } catch (e) {
      return 'unreadable';
    }
  };
  // An Ashby request's URL alone: GraphQL in its query string (a GET's) is judged as a form's fields.
  const searchOf = get(URL_.prototype, 'search');
  const ashbyURL = (href) => {
    let q;
    try { q = slice(searchOf(new URL_(href)), 1); } catch (e) { return false; }
    return ashbyBody(q) === 'submit';
  };
  // A non-GET to Ashby: a body that sends its submit, or one to its GraphQL the guard can't read. `body` undefined is
  // a request that carries none the guard was given (a form's post, a ping): to Ashby's GraphQL, never one of its own.
  const ashbyFinal = (href, body) => {
    if (!test(ASHBY, href) || body === null) return false;
    if (body === undefined) return test(ASHBY_GQL, href);
    const said = ashbyBody(body);
    return said === 'submit' || (said === 'unreadable' && test(ASHBY_GQL, href));
  };
  const SENDS = /\b(submit|send|finish|complete)\b/i;
  const APPLY = /\bapply\b/i;
  const READS = /^(GET|HEAD|OPTIONS)$/i;
  for (const kind of ['pointerdown', 'keydown']) on(kind, (event) => { if (event.isTrusted) touched = true; });@PORT_TOUCH@
@NOTE@
  const isFinal = (method, url, body) => {
    if (lifted()) return false;
    const href = resolve(text(url), base()) || text(url);
    if (test(READS, text(method) || 'GET')) return test(ASHBY_GQL, href) && ashbyURL(href);
    // The Posting's Apply went through: nothing else is posted to its own site from the page (KAN-725), its
    // other hosts included (an API on another subdomain).
    if (starting !== null) { try { if (site(hostGet(new URL_(href))) === site(location.hostname)) return true; } catch (e) { return true; } }
    if (any(NOT_FINAL, (r) => test(r, href))) return false;
    return any(FINAL_URLS, (r) => test(r, href)) || any(FINAL_BODIES, (r) => test(r, body)) || ashbyFinal(href, body);
  };

  // A button's words as a person reads them (KAN-710): its text, its value, its labels, its title, an image's alt, or
  // what the browser writes on a submit or image button with none ("Submit").
  const wordsOf = (el) => {
    const ids = wordList(text(attr(el, 'aria-labelledby')));
    let labelled = '';
    for (let i = 0; i < ids.length; i++) { const n = byId(doc(), ids[i]); if (n) labelled += ' ' + innerText(n); }
    const images = all(el, 'img[alt], svg title, [role=img][aria-label]');
    let pictured = '';
    for (let i = 0; i < images.length; i++) pictured += ' ' + (text(attr(images[i], 'alt')) || text(attr(images[i], 'aria-label')) || innerText(images[i]));
    const type = tag(el) === 'INPUT' ? lower(typeOf(el)) : '';
    const said = [innerText(el), type ? valueOf(el) : '', text(attr(el, 'aria-label')), labelled, text(attr(el, 'title')), pictured,
                  type === 'image' ? text(attr(el, 'alt')) : '', type === 'submit' || type === 'image' ? 'Submit' : ''];
    return find(said, (w) => !!trim(w)) || '';
  };
  // A button that sends: its words say so, or say apply on a form's button (a job page's Apply link is no form's).
  const sends = (el) => {
    const words = wordsOf(el);
    return test(SENDS, words) || (test(APPLY, words) && !!formOf(el));
  };

  // --- a posting's Apply that only opens the application (KAN-725), in the guard's closure like the rest
  // TAL.net's posting puts its Apply (a submit input) in a POST form of its anti-forgery token alone, bound for
  // .../opp/<id>/apply/<lang>, which answers with the application's first page (candidate/eform/...). Plain code
  // vouches for the page by the control (DriveGuard.let_start_click: S.start) only at Claude fill's first drive, on
  // the Posting's own URL. No page script can set it: a page's window.__applyStartClick is nothing to the guard.
  // Only on a job system whose posting's Apply is known to open the form alone (TAL.net's, live): elsewhere a
  // posting's Apply may apply at once from a profile the site holds, in any words.
  const START_HOSTS = [/(^|\.)tal\.net$/i];
  const hostGet = get(URL_.prototype, 'hostname');
  const site = (h) => {  // a host's site, near enough (more blocked, never less)
    const i = lastIndexOf(h, '.'), j = i > 0 ? lastIndexOf(h, '.', i - 1) : -1;
    return slice(h, j + 1);
  };
  const startClick = () => S.start && any(START_HOSTS, (r) => test(r, location.hostname));
  // Anything done on the page takes the word back: a key, an input or change, a click on anything but that Apply or
  // a cookie banner's button, or the page changing its URL by script (a one-page app turning into the form). In a
  // frame it takes back the top page's too, by an event any page may send: it can only take the word away.
  const UNVOUCH = '__@KEY@Unvouch';
  on(UNVOUCH, (event) => { stopNow(event); S.start = false; });
  const unvouch = () => {
    S.start = false;
    try { const top = apply(topGet, W, []); if (top !== W) dispatch(top, new Custom(UNVOUCH)); } catch (e) {}
  };
  const COOKIES = /\b(accept|reject|decline|allow|deny|cookies?|consent|close|dismiss|got it|ok(ay)?)\b/i;
  const cookieButton = (el) => {
    if (!el || !test(COOKIES, wordsOf(el))) return false;
    for (let at = parentEl(el), i = 0; at && i < 5; at = parentEl(at), i++) {
      const said = innerText(at);
      if (said.length > 3000) return false;
      if (test(/\bcookies?\b/i, said)) return true;
    }
    return false;
  };
  // Only Apply's own press of it: a trusted click, or a plain Worker's marked one; a page's own click is no word.
  const opensBy = (el, event) => user(event) && opens(el);
  for (const kind of ['keydown', 'input', 'change', 'click']) on(kind, (event) => {
    try {  // what the guard can't read takes the word back, and blocks nothing
      if (kind === 'click') {
        const control = up(struck(event), 'button, input, a, [role=button]');
        if (control && (cookieButton(control) || opensBy(control, event))) return;
      }
    } catch (e) {}
    unvouch();
  });
  // A URL changed by script: the Navigation API hears pushState and replaceState whoever's copy calls them.
  if (W.navigation) listen(W.navigation, 'navigate', () => { S.start = false; });
  for (const kind of ['popstate', 'hashchange']) on(kind, () => { S.start = false; });
  const TOKEN = /token|csrf|xsrf|nonce|authenticity|viewstate|eventvalidation/i;  // a form's anti-forgery token
  // ...whose name says nothing else: a hidden "finalSubmitToken" or "submit_token" tells the server to send.
  const NOT_TOKEN = /submit|final|send|finish|complete|confirm|apply|answer|draft|commit/i;
  const tokenField = (n) => typeOf(n) === 'hidden' && test(TOKEN, text(attr(n, 'name'))) && !test(NOT_TOKEN, text(attr(n, 'name')));
  // A page that shows an application of the applicant's already (a draft the site kept, its review), or one that
  // applies with a profile the site holds: its Apply may send.
  const DRAFT = /\b(review (and|&) (submit|apply)|review (your|my) (application|answers)|application (summary|preview)|your answers|(continue|resume|finish) (your|my) application|(saved|your|my) draft|draft application|declaration|signed in as|(apply|applying) with (your|my|a|the|saved) (saved )?(profile|resume|cv|details)|quick apply|one[- ]click apply|easy apply)\b/i;
  // A heading that names an application, its review, summary or draft: no posting's (TAL.net's names the job).
  const HEADED = /\b(review|summary|draft|confirm\w*|(your|my) application|application (form|details))\b/i;
  const tickedGet = get(HTMLInputElement.prototype, 'checked'), indexGet = get(HTMLSelectElement.prototype, 'selectedIndex');
  const areaGet = get(HTMLTextAreaElement.prototype, 'value'), titleGet = get(DP, 'title');
  // A field holding an answer, as an application's would: shown, and typed in, ticked, chosen or given a file.
  const filled = (n) => {
    const type = lower(typeOf(n)), t = tag(n);
    if (test(/^(hidden|submit|button|reset|image)$/, type) || !seen(n)) return false;
    if (t === 'SELECT') return indexGet(n) > 0;
    if (t === 'TEXTAREA') return trim(text(areaGet(n))) !== '';
    if (type === 'checkbox' || type === 'radio') return tickedGet(n);
    if (type === 'file') return chosen(n);
    return trim(valueOf(n)) !== '';
  };
  // The form, as it is now: a hidden token and buttons only, bound for the page's own origin and no final URL.
  const tokenOnly = (form, by) => {
    if (!every(fields(form), (n) => tokenField(n) || tag(n) === 'FIELDSET'
      || test(/^(submit|button|reset)$/, typeOf(n)))) return false;
    const href = postTarget(form, by);
    return originOf(href) === pageOrigin() && !any(FINAL_URLS, (r) => test(r, href));
  };
  // Only on the Posting's own page under plain code's word, in the top frame, and once: its words say apply and
  // nothing that sends, its form is a token alone, nothing on the page holds an answer, and the page shows no draft,
  // review or saved-profile apply.
  const opens = (el) => {
    const form = formOf(el), words = wordsOf(el);
    if (!startClick() || apply(topGet, W, []) !== W || !form || inShadow(form) || test(SENDS, words) || !test(APPLY, words)) return false;
    const body = bodyOf(doc());
    if (!tokenOnly(form, el) || test(DRAFT, body ? innerText(body) : '')) return false;
    let heads = text(titleGet(doc()));
    const hs = all(doc(), 'h1, h2, h3, h4, [role=heading], legend');
    for (let i = 0; i < hs.length; i++) heads += ' ' + innerText(hs[i]);
    if (test(HEADED, heads)) return false;
    return !any(all(doc(), 'input, select, textarea'), filled)
      && !any(all(doc(), '[contenteditable]:not([contenteditable=false])'), (n) => !!trim(innerText(n)));
  };
  // What the Apply's one post may carry: its form's hidden fields and the button's own name, nothing else.
  const startEntries = (form, by) => {
    const out = [], own = fields(form);
    for (let i = 0; i < own.length; i++) {
      const name = text(attr(own[i], 'name'));
      if (typeOf(own[i]) === 'hidden' && name) push(out, [name, valueOf(own[i])]);
    }
    const name = text(attr(by, 'name'));
    if (name) push(out, [name, valueOf(by)]);
    return out;
  };
  // A post that is that one, as it leaves (each guard judges it, whichever made it): to the form's own target, with
  // those entries alone, while the form is a token still.
  const startPost = (href, sent) => {
    if (starting === null || startGone) return false;
    const form = formOf(starting);
    if (!form || inShadow(form) || !tokenOnly(form, starting) || href !== postTarget(form, starting)) return false;
    const kept = startEntries(form, starting), want = [];
    for (let i = 0; i < kept.length; i++) push(want, kept[i][0] + '=' + kept[i][1]);
    return sent.length === want.length && every(sent, (e) => any(want, (w) => w === e)) && every(want, (w) => any(sent, (e) => e === w));
  };
  // Sent as Apply's own copy of the form, its token and the button's name alone, so no handler of the page's (its
  // submit or formdata event) can add to it after this check.
  const sendStart = (form, by) => {
    startSent = true;  // once: no other copy of it posts after this one (PR 477's second review)
    const copy = make(doc(), 'form');
    setAttr(copy, 'method', 'post');
    setAttr(copy, 'action', postTarget(form, by));
    setAttr(copy, 'hidden', '');  // an attribute, not a style: a page's CSP may refuse style attributes (TAL.net's does)
    const kept = startEntries(form, by);
    for (let i = 0; i < kept.length; i++) {
      const input = make(doc(), 'input');
      setAttr(input, 'type', 'hidden');
      setAttr(input, 'name', kept[i][0]);
      setAttr(input, 'value', kept[i][1]);
      appendTo(copy, input);
    }
    appendTo(bodyOf(doc()) || doc().documentElement, copy);
    reading = true;  // no page handler of its formdata event runs
    try { apply(submit, copy, []); } finally { reading = false; }
  };

  // Clicks on a submit button, before any of the page's handlers.
  on('click', judged((event) => {
    const target = up(targetGet(event), 'button, input[type=submit], input[type=button], [role=button], a');
    if (!target) return;
    if (lifted()) {  // Lisul's page: his click goes through, and Apply hears of one that sends
      // Saying whether it was a sign-in, account or code step's (signInStep, KAN-781): that press sends no
      // application, so Resume still goes on after it. Only his own press: a trusted click, or a plain Worker's
      // press from the tile.
      if (sends(target) && user(event)) tell('__applyLisulPressed', slice(trim(wordsOf(target)), 0, 80),
        signInStep(target));
      return;
    }
    if (opensBy(target, event)) {  // the Posting's Apply, once (KAN-725)
      unvouch();
      starting = target;
      return;
    }
    if (!sends(target)) return;
    // Plain code's own click on an account form's button: Workday names its button "Submit" in its
    // Sign in with email view (Sonos's, live), and that click only signs in.
    if (accountClick() && accountForm(target)) return;
    if (profileClick() && profileStep(target)) return;
    prevent(event);
    stopNow(event);
    note('the "' + slice(trim(wordsOf(target)), 0, 40) + '" click');
  }));
@EXTRA@

  // Named with its method and link, so a Handoff (and the Trace) says which request it was.
  const named = (method, url) => 'the application request (' + upper(text(method) || 'POST') + ' ' + slice(text(url), 0, 160) + ')';
  // A link's ping (hyperlink auditing): the browser POSTs to each of its URLs as it follows the link, and no
  // script sees it. Nothing Apply does needs one, so a guarded page sends none (KAN-710): each link's ping is
  // taken off as it is clicked, before the page's handlers, and no script can put one back while it is guarded.
  const unping = (el) => {
    const link = up(el, 'a, area');
    if (!link || lifted() || !hasAttr(link, 'ping')) return;
    const urls = wordList(text(attr(link, 'ping')));
    removeAttr(link, 'ping');
    const final = find(urls, (u) => isFinal('POST', u));
    if (final !== undefined) note(named('POST', final) + ' of a link');
  };
  // The element really clicked: one in a shadow root too, which the window hears as its host (KAN-710).
  const composedPath = fn(EvP, 'composedPath');
  const struck = (event) => { const path = composedPath(event); return path.length ? path[0] : targetGet(event); };
  on('click', judged((event) => unping(struck(event))));
  on('auxclick', judged((event) => unping(struck(event))));
  // A link a script clicks where no window hears it (one in no document, or in a shadow root): its ping comes off too.
  const clickOf = HP.click;
  HP.click = function () { if (!lifted()) { try { unping(this); } catch (e) { return; } } return apply(clickOf, this, []); };
  const dispatchOf = EventTarget.prototype.dispatchEvent, eventType = get(EvP, 'type');
  EventTarget.prototype.dispatchEvent = function (event) {
    if (!lifted() && isEl(this)) { try { const t = eventType(event); if (t === 'click' || t === 'auxclick') unping(this); } catch (e) {} }
    return apply(dispatchOf, this, [event]);
  };
  // document.open() erases every listener on the window, the guard's too, and a write to a finished document opens it
  // (KAN-796): an opener wrote its form into a pop-up's about:blank so, and its Submit sent. After each, the guard's
  // listeners go back on. Only on this document: another realm's document (a frame's or the opener's, called with
  // another document) is refused while the guard is on, as that document's guard would never hear it.
  for (const name of ['open', 'write', 'writeln']) {
    const was = DP[name];
    DP[name] = function (...args) {
      if (this !== doc() && !lifted()) throw new DOMExc('Apply guard: not this document', 'SecurityError');
      try { return apply(was, this, args); } finally { relisten(); }
    };
  }
  const PING = (name) => { const n = Str(name); return lower(slice(n, lastIndexOf(n, ':') + 1)) === 'ping'; };
  const pings = (el, name) => !lifted() && PING(name) && isEl(el) && matches(el, 'a, area');
  for (const [proto, method, at] of [[EP, 'setAttribute', 0], [EP, 'setAttributeNS', 1], [EP, 'toggleAttribute', 0]]) {
    const was = proto[method];
    proto[method] = function (...args) {
      if (args.length > at) args[at] = Str(args[at]);  // read once: what is checked is what is set
      if (pings(this, args[at])) return method === 'toggleAttribute' ? false : undefined;
      return apply(was, this, args);
    };
  }
  const attrName = get(Attr.prototype, 'name');
  for (const method of ['setAttributeNode', 'setAttributeNodeNS']) {
    const was = EP[method];
    EP[method] = function (node) {
      let name = '';
      try { name = attrName(node); } catch (e) {}
      return pings(this, name) ? null : apply(was, this, [node]);
    };
  }
  for (const method of ['setNamedItem', 'setNamedItemNS']) {
    const was = NamedNodeMap.prototype[method];
    NamedNodeMap.prototype[method] = function (node) {
      let name = '';
      try { name = attrName(node); } catch (e) {}
      return PING(name) && !lifted() ? null : apply(was, this, [node]);
    };
  }
  for (const proto of [HTMLAnchorElement.prototype, HTMLAreaElement.prototype]) {
    const was = gopd(proto, 'ping');
    if (was && was.set) defineProp(proto, 'ping', {...was, set(value) { if (!lifted()) return; apply(was.set, this, [value]); }});
  }

  // Native submission of a POST form.
  // The form has a button that sends: any of its buttons, a hidden one or one outside it (form=) too (KAN-710).
  // Any button: a button, a submit, image or button input, or what a script makes one (role=button) (KAN-710).
  const BUTTONS = 'button, input[type=submit], input[type=image], input[type=button], [role=button]';
  const formSends = (form) => any(all(form, BUTTONS), (n) => buttonSends(n)) || any(fields(form), (n) => buttonSends(n));
  const buttonSends = (n) => (tag(n) === 'BUTTON' || test(/^(submit|image|button)$/i, typeOf(n)) || attr(n, 'role') === 'button') && sends(n);
  const methodOf = (form, submitter) =>
    lower((isEl(submitter) && text(attr(submitter, 'formmethod'))) || text(attr(form, 'method')) || 'get');
  const posts = (form, submitter) => methodOf(form, submitter) === 'post';
  // A form whose submit only its own handlers can send by (GET, an unknown method, or a dialog's: a dialog's submit
  // event runs the page's handlers all the same, round 2 of KAN-868's review).
  const gets = (form, submitter) => !posts(form, submitter);
  // A sign-in or account step (iCIMS's email step, KAN-703): its only boxes are an email or user name, passwords,
  // ticks and hidden ones, and the page shows no other answer box, in or out of the form (a textarea or file box
  // anywhere, or a shown box another form doesn't hold: round 2 of KAN-868's review put the answers outside the
  // form, or moved them out as the Next was pressed). Its GET submit goes on as before (KAN-868).
  const LOGIN_BOX = /e-?mail|user|login|account/i;
  const iframeDoc = get(HTMLIFrameElement.prototype, 'contentDocument'), frameDoc = get(HTMLFrameElement.prototype, 'contentDocument');
  const frameDocOf = (f) => (tag(f) === 'IFRAME' ? iframeDoc : frameDoc)(f);
  // A form with a password box that plain code's sign-in posts: a POST form, as ever, or one that doesn't POST only
  // under Apply's own sign-in press and as a sign-in step (round 5 of KAN-868's review: an application that makes an
  // account as it applies, a GET form with a password box, went through every path's account click).
  const passwordStep = (form, by) => posts(form, by) || (S.signIn === true && loginForm(form));
  const knownRoots = [];  // every shadow root the guard heard, closed ones too: a sign-in step's page check reads them
  // A bot trap beside a sign-in form (Workday's "beecatcher", a 1-pixel "website" box on every tenant, KAN-886): an
  // empty text box no person sees that says it is one ("This input is for robots only"). It holds no answer, so it
  // doesn't make the page an application's. A box with a value, now or in its markup, one a person sees, or one that
  // doesn't say it is a trap (a dropdown's see-through typing box beside its hidden answer) still does.
  const TRAP = /robot|\bbots?\b|human|honey ?pot|beecatcher|leave (?:this |it )?(?:blank|empty)/i;
  const labelsOf = get(HTMLInputElement.prototype, 'labels');
  const trapSays = (n) => {
    let said = text(attr(n, 'data-automation-id')) + ' ' + text(attr(n, 'aria-label'));
    const found = labelsOf(n), labels = found ? nodes(found) : [];
    for (let i = 0; i < labels.length; i++) { try { said += ' ' + text(textOf(labels[i])); } catch (e) { /* says nothing */ } }
    return test(TRAP, said);
  };
  const trap = (n) => tag(n) === 'INPUT' && test(/^(text|email|url|tel|search)$/, lower(typeOf(n))) && valueOf(n) === ''
    && text(attr(n, 'value')) === '' && !visibly(n) && trapSays(n);
  // A shut pop-up's empty long-answer box: Oracle's AI Assist "Work Summary" dialog, hidden on every Candidate
  // Experience page beside its email step (Honeywell's, live). No person sees it or the pop-up around it, and it holds
  // no text, now or in its markup, so it holds no answer. One a person sees, one with text, or one in no pop-up counts.
  const areaValueGet = getter(HTMLTextAreaElement, 'value');
  const shutBox = (n) => {
    if (tag(n) !== 'TEXTAREA' || trim(text(read([areaValueGet], n, '?'))) !== '' || trim(text(textOf(n))) !== ''
      || visibly(n)) return false;
    const pop = up(n, '[role=dialog], dialog, [aria-modal=true]');
    return !!pop && !visibly(pop);
  };
  // A shut cookie preference center's box: OneTrust's, left in the page once its banner is closed (Emerson's Oracle
  // site, live 2026-11-27), with a tick per cookie group and an empty vendor search box. No person sees it, and a tick
  // there is a cookie's, never an answer. Only a tick or an empty box, in OneTrust's own center no one sees, counts.
  const cookieBox = (n) => {
    const center = up(n, '#onetrust-pc-sdk');
    if (!center || visibly(center) || visibly(n) || tag(n) !== 'INPUT') return false;
    const kind = lower(typeOf(n));
    return kind === 'checkbox' || (test(/^(text|search)$/, kind) && valueOf(n) === '' && text(attr(n, 'value')) === '');
  };
  const loginForm = (form) => {
    const all_ = fields(form);
    let named = false;
    for (let i = 0; i < all_.length; i++) {
      const n = all_[i], kind = lower(typeOf(n));
      if (test(/^(hidden|password|checkbox|submit|button|reset|image)$/, kind) || tag(n) === 'FIELDSET' || tag(n) === 'BUTTON') continue;
      if (trap(n)) continue;  // a bot trap in the form itself (Oracle's honeypot box beside its email)
      if (tag(n) !== 'INPUT' || !test(/^(email|text)$/, kind)) return false;
      if (kind !== 'email' && !test(LOGIN_BOX, text(attr(n, 'name')) + ' ' + text(attr(n, 'id')) + ' ' + text(attr(n, 'autocomplete'))
        + ' ' + text(attr(n, 'aria-label')))) return false;
      if (named) return false;  // one such box: a second is a field of something else
      named = true;
    }
    if (!named) return false;
    if (any(all(doc(), 'textarea, input[type=file], [contenteditable]:not([contenteditable=false]), [role=textbox], '
      + '[role=combobox], [role=listbox], [role=radiogroup], [role=checkbox], [role=radio]'), (n) => !shutBox(n))) return false;
    const boxes = all(doc(), 'input, select');
    for (let i = 0; i < boxes.length; i++) {
      const n = boxes[i];
      if (test(/^(hidden|password|submit|button|reset|image)$/, lower(typeOf(n)))) continue;
      if (formOf(n) === form || trap(n) || cookieBox(n)) continue;
      return false;  // an answer box elsewhere, shown or not, a radio or tick too (round 3)
    }
    // An answer box in an open shadow root, which the document's own query doesn't reach (round 3). A closed one
    // can't be read: the residual of this exemption, with answers a script holds.
    const BOX = 'input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea, [contenteditable]';
    // Every root the guard has heard, closed ones too, and each frame of the page's own origin (round 4).
    for (let i = 0; i < knownRoots.length; i++) { try { if (qs(knownRoots[i], BOX)) return false; } catch (e) { return false; } }
    const frames = all(doc(), 'iframe, frame');
    for (let i = 0; i < frames.length; i++) {
      let doc = null;
      try { doc = frameDocOf(frames[i]); } catch (e) { continue; }  // another site's frame: null, its own document
      try { if (doc && docQs(doc, BOX)) return false; } catch (e) { return false; }
    }
    const hosts = all(doc(), '*');
    for (let i = 0; i < hosts.length; i++) {
      let root = null;
      try { root = apply(openRootOf.get, hosts[i], []); } catch (e) {}
      if (root && qs(root, 'input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea, [contenteditable]')) return false;
    }
    return true;
  };
  // A submit that would send the application (by its Submit/Send button, or with no
  // button, as a script's requestSubmit() or a page's own Enter key does, from a form
  // that has one) reaches none of the page's handlers. A "Next" goes on.
  // A POST to a job system's final application URL (a CDP Worker routes none of those page URLs): never let
  // through by plain code's account, step or profile click (KAN-639, KAN-647), as a fetch to it never is.
  // Its target as the browser makes it (KAN-710), read by attribute (a field named "action" shadows form.action): a
  // submit button's formaction, else the form's action, relative to the form's base; an empty one (formaction="" too)
  // is the form's own document's URL.
  const submitButton = (el) => isEl(el) && (tag(el) === 'BUTTON' ? typeOf(el) === 'submit' : test(/^(submit|image)$/i, typeOf(el)));
  const postTarget = (form, by) => {
    const action = submitButton(by) && hasAttr(by, 'formaction') ? text(attr(by, 'formaction')) : text(attr(form, 'action'));
    return action === '' ? text(docURL(ownerDoc(form))) : resolve(action, text(baseOf(form))) || action;
  };
  // Any job system's final URL by its name alone (a path ending in /apply, the last of FINAL_URLS), not a known one.
  const byNameAlone = (form, by, at) => {
    const href = at || postTarget(form, by);
    return !any(KNOWN_FINAL, (r) => test(r, href));
  };
  // The page itself says steps remain after this one ("Step 2 of 5", a step list past the current step), and
  // the form has no button that sends. Then a POST to a path ending in /apply is a step, not the last (KAN-656).
  // No page saying so, or "Step 5 of 5", stays blocked: a step's Next there hands off, and nothing is sent.
  // Only what a person sees says so (KAN-710): text of no size, a list clipped to nothing or off the page says nothing.
  const STEP_OF = /\bstep\s*(\d+)\s*(?:of|\/)\s*(\d+)\b/i;
  const rectOf = fn(EP, 'getBoundingClientRect'), styleOf = W.getComputedStyle, styleValue = fn(CSSStyleDeclaration.prototype, 'getPropertyValue');
  const rectGets = {}, RECT = ['left', 'top', 'right', 'bottom', 'width', 'height'];
  for (let i = 0; i < RECT.length; i++) rectGets[RECT[i]] = get(DOMRectReadOnly.prototype, RECT[i]);
  const box = (el) => { const r = rectOf(el), out = {}; for (let i = 0; i < RECT.length; i++) out[RECT[i]] = rectGets[RECT[i]](r); return out; };
  const css = (el, name) => text(styleValue(apply(styleOf, W, [el]), name));
  const offX = gopd(W, 'pageXOffset').get, offY = gopd(W, 'pageYOffset').get, min = Math.min, max = Math.max;
  const scrollX = () => apply(offX, W, []), scrollY = () => apply(offY, W, []);
  const visibly = (el) => {
    if (!isEl(el) || (checkVis && !checkVis(el, {checkOpacity: true, checkVisibilityCSS: true}))) return false;
    const r = box(el);
    if (r.width < 2 || r.height < 6 || r.right + scrollX() <= 0 || r.bottom + scrollY() <= 0) return false;
    if (Num(slice(css(el, 'font-size'), 0, -2)) < 8) return false;
    for (let at = parentEl(el); at; at = parentEl(at)) {  // an ancestor that clips it to nothing hides it
      if (css(at, 'overflow-x') === 'visible' && css(at, 'overflow-y') === 'visible') continue;
      const c = box(at);
      if (min(r.right, c.right) - max(r.left, c.left) < 2 || min(r.bottom, c.bottom) - max(r.top, c.top) < 6) return false;
    }
    return true;
  };
  const childNodesOf = get(NP, 'childNodes'), nodeTypeOf = get(NP, 'nodeType'), nodeValueOf = get(NP, 'nodeValue');
  const ownText = (el) => {
    let said = '';
    const kids = nodes(childNodesOf(el));
    for (let i = 0; i < kids.length; i++) if (nodeTypeOf(kids[i]) === 3) said += text(nodeValueOf(kids[i]));
    return said;
  };
  const moreSteps = (form) => {
    if (formSends(form)) return false;
    const body = bodyOf(doc()), said = match(STEP_OF, body ? innerText(body) : '');
    if (said) {  // the step said where it shows: in an element of its own text that a person sees
      const els = all(doc(), 'body *');
      for (let i = 0; i < els.length && i < 5000; i++) {
        const own = match(STEP_OF, ownText(els[i]));
        if (own && visibly(els[i])) return Num(own[1]) < Num(own[2]);
      }
      return false;
    }
    const at = docQs(doc(), '[aria-current=step]'), next = at && nextEl(closest(at, 'li') || at);
    return !!next && visibly(at) && visibly(next);
  };
  // A step's Next only (KAN-710): the button plain code pressed, never a script's post or a step list's link.
  const postsFinal = (form, by, href) => posts(form, by) && isFinal('POST', href || postTarget(form, by))
    && !(byNameAlone(form, by, href) && isEl(by) && !!press && contains(by, press.target) && moreSteps(form));
  // A profile pop-up posting to its own page, on a URL final by its name alone: the pop-up is proven no application.
  const profileOwnPage = (form, by, href) => !(submitButton(by) && attr(by, 'formaction')) && !attr(form, 'action')
    && byNameAlone(form, by, href);
  // A sign-in relay's own post (an SSO, OIDC or SAML hand-off: Amazon's idp.federate "Signing you in...", live):
  // the page's script posts it before any click or key on the page, its fields are all hidden (a token, a
  // state), no button of it sends, and it is bound for no final URL. Nothing of an application is in it.
  const hiddenOnly = (form) => {
    const all_ = fields(form);
    return any(all_, (n) => typeOf(n) === 'hidden') && every(all_, (n) => typeOf(n) === 'hidden' || tag(n) === 'FIELDSET'
      || (test(/^(submit|button|reset)$/, typeOf(n)) && !sends(n)));
  };
  // A relay page is only that post (KAN-710): a page that shows a field of its own is a form, whose script may
  // post the application's hidden copy (TAL.net's submit=1) before any click. So a relay is the top page's own,
  // posted into itself, once the whole page has loaded (a field after the relay's script hasn't parsed yet before),
  // never a frame's: a frame doesn't know the fields of the page around it.
  const topGet = gopd(W, 'top').get, readyOf = get(DP, 'readyState');
  const fieldShown = () => any(all(doc(), 'input, select, textarea'), (n) =>
    !test(/^(hidden|submit|button|reset|image)$/i, typeOf(n)) && seen(n));
  const intoItself = (form, by) => {
    const target = (submitButton(by) && hasAttr(by, 'formtarget') ? text(attr(by, 'formtarget')) : text(attr(form, 'target')));
    return target === '' || lower(target) === '_self';
  };
  const relayLike = (form, by, href) => !touched && apply(topGet, W, []) === W && posts(form, by) && intoItself(form, by)
    && !postsFinal(form, by, href) && hiddenOnly(form);
  const relay = (form, by, href) => relayLike(form, by, href) && readyOf(doc()) !== 'loading' && !fieldShown();
  // Another site's widget loading itself into its own frame on the page, click or no click: LinkedIn's Apply
  // with LinkedIn on Microsoft's form (live, KAN-711) posts a form of hidden fields (its key, the job's code)
  // to linkedin.com into the iframe it just made, as the form loads. Bound for another site and no final URL,
  // into a frame of this page (its target names an iframe here), with nothing of the application in it.
  const frameLoad = (form, by, href) => {
    const target = (isEl(by) && text(attr(by, 'formtarget'))) || text(attr(form, 'target'));
    if (!target || startsWith(target, '_') || !posts(form, by) || postsFinal(form, by, href) || !hiddenOnly(form)) return false;
    const away = originOf(href || postTarget(form, by)) !== pageOrigin();
    return away && any(nodes(byName(doc(), target)), (n) => test(/^I?FRAME$/, tag(n)));
  };
  // Plain code's résumé attach (apply.attach): the page's own script posting the file it was just given, as iCIMS
  // posts its résumé to be parsed by a native submission (KAN-691). Only a form that holds a chosen file, sent by no
  // button that sends, and never to a final URL; outside the attach's window it is blocked as ever.
  const uploadPost = (form, by, href) => S.upload && !(isEl(by) && sends(by))
    && any(all(form, 'input[type=file]'), chosen) && !postsFinal(form, by, href);
  // A blocked form submission named by where it went, its frame target and what sent it (a button's words, else a
  // script), so a Handoff and the Trace tell a page's own post from the application (KAN-679).
  const formNamed = (form, by) => {
    try {
      const href = text(postTarget(form, by));
      const target = (isEl(by) && text(attr(by, 'formtarget'))) || text(attr(form, 'target'));
      const words = isEl(by) ? slice(trim(innerText(by) || valueOf(by) || text(attr(by, 'aria-label'))), 0, 40) : '';
      return 'a form submission (' + (posts(form, by) ? 'POST ' : 'GET ') + slice(href, 0, 160) + (target ? ', into frame ' + slice(target, 0, 60) : '')
        + ', by ' + (words ? 'the "' + words + '" button' : 'a script') + ')';
    } catch (e) {
      return 'a form submission';
    }
  };
  // The form the guard last let post, and whether by plain code's press: the navigation it makes comes a task later
  // (a script's form.submit()), when the press's dispatch is over, and may name another element its source.
  let posting = null;
  const judgeSubmit = judged((event) => {
    if (lifted()) return;
    const form = targetGet(event), by = submitterGet(event);
    if (!isForm(form)) return;
    // Only the Posting's Apply's own form, once, and only as it is now (no field or target added since): the guard
    // sends its copy, and no handler of the page's hears this submission (KAN-725).
    if (starting !== null && by === starting && !startSent && form === formOf(by) && !inShadow(form) && tokenOnly(form, by)) {
      prevent(event);
      stopNow(event);
      return sendStart(form, by);
    }
    posting = {form, by, press: fromPress(form, by)};
    if (readyOf(doc()) === 'loading' && relayLike(form, by)) {  // a relay's post as the page loads: judged once it has
      prevent(event);
      listen(doc(), 'DOMContentLoaded', () => {
        if (!relay(form, by)) return note(formNamed(form, by));
        posting = {form, by: null, press: false};
        apply(submit, form, []);
      });
      return;
    }
    if (!inShadow(form) && (relay(form, by) || frameLoad(form, by) || uploadPost(form, by))) return;
    // Plain code's sign-in, as above, but never a POST bound for the final URL: an application that makes an
    // account as it applies has a password box too (KAN-681).
    const apply_ = fromPress(form, by);
    if (apply_ && password(form) && !postsFinal(form, by) && passwordStep(form, by)) return;
    if (profileClick() && profileStep(by || form) && (!postsFinal(form, by) || profileOwnPage(form, by))) return;  // plain code's profile step, as above
    const final = by ? sends(by) : formSends(form);
    // A held page is Lisul's but for its Submit: a Next goes on. A button that says nothing that sends, in a form
    // that has a Submit, goes on only by his own press of it, never by a script's requestSubmit() (KAN-710).
    if (held() && !final && (!by || !formSends(form) || (!!press && contains(by, press.target)))) return;
    // Plain code's press posts a step: never a form that has a button that sends, whatever its submitter says
    // (another language, Done, a hidden one), nor one bound for the final URL (KAN-710).
    const step = apply_ && !postsFinal(form, by) && !hadSends(form) && !inShadow(form);
    // A GET form's submit reaches none of the page's handlers, whatever pressed it (KAN-868). Its own submit handler
    // is how it sends (a React form's onSubmit posts the application by fetch, to any URL), so it can't be told from
    // a step by where it goes, and the review of KAN-868 sent it past every test of the form's buttons: a Submit the
    // press renamed or took away, one outside the form, a <div> of no role, words only in CSS. Only a POST form was
    // judged, and the adversarial review of KAN-861 sent the application this way past both guards. So a wizard
    // whose Next submits a GET form is a step no code presses: a Handoff, and the student's press on the held page.
    // A sign-in step goes on only under plain code's own sign-in press (apply.account_pages, `signIn`), never a Next's
    // account click: a page alone can't be told from an app dressed as one (round 3 of the review: answers kept in
    // script, and plain code's Next arms the account click too).
    const scripted = gets(form, by) && !(apply_ && S.signIn === true && loginForm(form));
    if (final || scripted) stopNow(event);
    if (final || scripted || (posts(form, by) && !step)) {
      prevent(event);
      note(formNamed(form, by));
    }
  });
  on('submit', judgeSubmit);
  // A press that would submit a form that doesn't POST is cancelled at the window, before the press reaches the page
  // (round 4 of KAN-868's review): a listener of the page's own on a shadow root, added before the guard heard that
  // root (by a script inside it), heard the submit first, so the submit event can't be the only place it is stopped.
  // A sign-in step under plain code's own sign-in press goes on, as at the submit; a held page's own press too.
  const wouldSubmit = (event) => {
    const path = composedPath(event);
    const at = path.length ? path[0] : targetGet(event);
    const button = up(at, 'button, input');
    if (!button || !submitButton(button)) return null;
    const form = formOf(button);
    return form && !posts(form, button) ? {form, button} : null;
  };
  // What the submit judge lets go on, judged as the press comes: the Posting's Apply (KAN-725), plain code's sign-in
  // with a password, a profile step's own click (KAN-647), and a sign-in step under plain code's sign-in press.
  const pressAllowed = (form, button) => (starting !== null && button === starting)
    || (fromPress(form, button) && password(form) && !postsFinal(form, button) && passwordStep(form, button))
    || (profileClick() && profileStep(button))
    || (fromPress(form, button) && S.signIn === true && loginForm(form));
  on('click', judged((event) => {
    if (lifted() || held()) return;
    const found = wouldSubmit(event);
    if (!found) return;
    if (pressAllowed(found.form, found.button)) return;
    prevent(event);
    note(formNamed(found.form, found.button));
  }));
  // A form in a shadow root: its submit event stays in the root (it isn't composed), so the guard hears it at each
  // root a script makes, and at each one a press passes through (one the page wrote, KAN-710). Such a form is never a
  // step's, a relay or an upload's: the guard can't be sure what of it the window misses. Its post is judged as it
  // leaves (the navigate check) all the same.
  const heardRoots = new WeakSet(), wsHas = fn(WeakSet.prototype, 'has'), wsAdd = fn(WeakSet.prototype, 'add');
  const hearRoot = (root) => {
    if (!wsHas(heardRoots, root)) { wsAdd(heardRoots, root); push(knownRoots, root); listen(root, 'submit', judgeSubmit, true); }
  };
  // A root the page wrote (a declarative shadow root) that no press passes through: heard as a script submits a form
  // in it, or dispatches an event there (a submit event of its own making), before that event is (KAN-868: a Next
  // outside the root called the form's requestSubmit(), and its submit stayed in the root, unjudged).
  const hearRootOf = (node) => { try { const root = rootOf(node); if (isRoot(root)) hearRoot(root); } catch (e) {} };
  // A listener the page adds for submit, anywhere: the guard hears that node's root first, so its own listener there
  // comes before the page's whatever way the page reached the root (round 5 of KAN-868's review: code inside a
  // declarative root walked parentNode up to it, past every wrapped getter).
  const pageListen = EventTarget.prototype.addEventListener;
  defineProp(EventTarget.prototype, 'addEventListener', {value: function addEventListener(...args) {
    try { if (lower(Str(args[0])) === 'submit') { if (isRoot(this)) hearRoot(this); else hearRootOf(this); } } catch (e) {}
    return apply(pageListen, this, args);
  }, writable: true, configurable: true});
  const pageRequestSubmit = HTMLFormElement.prototype.requestSubmit;
  if (typeof pageRequestSubmit === 'function') defineProp(HTMLFormElement.prototype, 'requestSubmit', {value: function requestSubmit(...args) {
    hearRootOf(this);
    // A script's submit of a form that doesn't POST, while guarded: refused before any listener hears it (round 4),
    // but a sign-in step's under plain code's own sign-in press.
    try {
      if (isForm(this) && !lifted() && !held() && !posts(this, args[0])
          && !pressAllowed(this, args[0] || null)) {
        return note(formNamed(this, args[0] || null));
      }
    } catch (e) { return note('what the guard could not read (a form a script submitted)'); }
    return apply(pageRequestSubmit, this, args);
  }, writable: true, configurable: true});
  // A closed root the page wrote is reached only through its element's internals; a press there by script is its
  // click(): both hear the root first (round 2 of KAN-868's review: a Next outside it clicked its Submit).
  const pageClick = HTMLElement.prototype.click;
  defineProp(HTMLElement.prototype, 'click', {value: function click(...args) {
    hearRootOf(this);
    return apply(pageClick, this, args);
  }, writable: true, configurable: true});
  const closedRootOf = typeof ElementInternals === 'function' && gopd(ElementInternals.prototype, 'shadowRoot');
  if (closedRootOf && closedRootOf.get) defineProp(ElementInternals.prototype, 'shadowRoot', {...closedRootOf,
    get() { const root = apply(closedRootOf.get, this, []); try { if (root) hearRoot(root); } catch (e) {} return root; }});
  const pageDispatch = EventTarget.prototype.dispatchEvent;
  defineProp(EventTarget.prototype, 'dispatchEvent', {value: function dispatchEvent(...args) {
    hearRootOf(this);
    return apply(pageDispatch, this, args);
  }, writable: true, configurable: true});
  const attachShadowOf = EP.attachShadow;
  EP.attachShadow = function (...args) { const root = apply(attachShadowOf, this, args); try { hearRoot(root); } catch (e) {} return root; };
  const isRoot = (x) => { try { return x !== doc() && nodeTypeOf(x) === 11 && !!hostOf(x); } catch (e) { return false; } };
  const hostOf = get(ShadowRoot.prototype, 'host'), rootOf = fn(NP, 'getRootNode');
  for (const kind of ['pointerdown', 'mousedown', 'keydown', 'click']) on(kind, (event) => {
    try { const path = composedPath(event); for (let i = 0; i < path.length; i++) if (isRoot(path[i])) hearRoot(path[i]); } catch (e) {}
  });
  // A root the page wrote is heard as soon as a script reaches it, before it can add a listener of its own there: by
  // an element's shadowRoot, getRootNode() or an event's composedPath() (round 3 of KAN-868's review: the page's
  // listener on a declarative root, added first, heard the submit before the guard's).
  const openRootOf = gopd(EP, 'shadowRoot');
  if (openRootOf && openRootOf.get) defineProp(EP, 'shadowRoot', {...openRootOf,
    get() { const root = apply(openRootOf.get, this, []); try { if (root) hearRoot(root); } catch (e) {} return root; }});
  const pageRootNode = NP.getRootNode;
  defineProp(NP, 'getRootNode', {value: function getRootNode(...args) {
    const root = apply(pageRootNode, this, args);
    try { if (isRoot(root)) hearRoot(root); } catch (e) {}
    return root;
  }, writable: true, configurable: true});
  const pagePath = EvP.composedPath;
  defineProp(EvP, 'composedPath', {value: function composedPath(...args) {
    const path = apply(pagePath, this, args);
    try { for (let i = 0; i < path.length; i++) if (isRoot(path[i])) hearRoot(path[i]); } catch (e) {}
    return path;
  }, writable: true, configurable: true});
  const inShadow = (form) => { try { return rootOf(form) !== ownerDoc(form); } catch (e) { return true; } };
  const submit = HTMLFormElement.prototype.submit;
  HTMLFormElement.prototype.submit = function () {
    if (!isForm(this)) return apply(submit, this, []);
    let go = false;
    try {
      // Under plain code's click, a page script may post a step's form, but never one with a button that sends
      // or one bound for the final URL (a Continue whose handler calls the application form's submit()).
      const step = !inShadow(this) && fromPress(this, null) && !postsFinal(this, null) && (password(this) || !hadSends(this));
      go = lifted() || step || !posts(this, null)
        || (!inShadow(this) && (relay(this, null) || frameLoad(this, null) || uploadPost(this, null)))
        || (!startSent && !inShadow(this) && posts(this, null) && intoItself(this, null)  // KAN-725's copy, once, into this page
          && startPost(postTarget(this, null), ownEntries(this, null)) && (startSent = true));
    } catch (e) {}  // a form the guard can't read is not posted
    if (!go && readyOf(doc()) === 'loading' && relayLike(this, null)) {  // judged once the rest of the page is there
      const form = this;
      listen(doc(), 'DOMContentLoaded', () => {
        if (!relay(form, null)) return note(formNamed(form, null));
        posting = {form, by: null, press: false};
        apply(submit, form, []);
      });
      return;
    }
    if (!go) return note(formNamed(this, null));
    posting = {form: this, by: null, press: fromPress(this, null)};
    return apply(submit, this, []);
  };

  // The moment of sending (KAN-710): the page's own handlers run after the guard's submit listener, and may set the
  // form's action, rename or take away its Submit, or add to what it sends (its formdata event). The navigation the
  // submission makes carries what is really sent, its URL and entries, and the guard judges it again there, as it
  // leaves: a form post of this page by the same rules, with the URL it goes to; one whose entries the form's own
  // fields don't make, never; another document's post into this frame (a frame's form bound for the top page, a
  // widget's into its own frame) only when it is bound for no final URL and its form has no button that sends.
  const NavP = W.NavigateEvent && NavigateEvent.prototype;
  const navData = NavP && getter(NavigateEvent, 'formData'), navTo = NavP && getter(NavigateEvent, 'destination');
  const navFrom = NavP && getter(NavigateEvent, 'sourceElement'), destURL = W.NavigationDestination && getter(NavigationDestination, 'url');
  const FD = FormData, fdEntries = fn(FD.prototype, 'entries');
  const fdNext = (() => { try { const it = fdEntries(new FD()); return fn(Object.getPrototypeOf(it), 'next'); } catch (e) { return null; } })();
  const fileName = get(File.prototype, 'name');
  const entriesOf = (data) => {
    const out = [], it = fdEntries(data);
    for (let r = fdNext(it); !r.done; r = fdNext(it)) {
      const value = r.value[1];
      push(out, r.value[0] + '=' + (typeof value === 'string' ? value : '\u0000' + fileName(value) + ':' + blobSize(value)));
    }
    return out;
  };
  let reading = false;  // the guard reads a form's entries: no page handler of its formdata event runs meanwhile
  on('formdata', (event) => { if (reading) stopNow(event); });
  const ownEntries = (form, by) => {
    reading = true;
    try {
      try { return entriesOf(new FD(form, by || null)); } catch (e) { return entriesOf(new FD(form)); }
    } finally {
      reading = false;
    }
  };
  const sameEntries = (form, by, data) => {
    const sent = entriesOf(data), own = ownEntries(form, by);
    return sent.length === own.length && every(sent, (e) => any(own, (o) => o === e))
      && every(own, (o) => any(sent, (e) => e === o));
  };
  const leaves = (form, by, href, data) => {  // the form post of this page, as it leaves: may it go?
    if (!sameEntries(form, by, data)) return false;
    if (inShadow(form)) return false;
    if (relay(form, by, href) || frameLoad(form, by, href) || uploadPost(form, by, href)) return true;
    const apply_ = fromPress(form, by) || (!!posting && posting.form === form && posting.press && accountClick());
    if (apply_ && password(form) && !postsFinal(form, by, href)) return true;
    if (profileClick() && profileStep(by || form) && (!postsFinal(form, by, href) || profileOwnPage(form, by, href))) return true;
    const final = isEl(by) ? sends(by) : formSends(form);
    if (held() && !final && (!by || !formSends(form) || (!!press && contains(by, press.target)))) return true;
    return !final && apply_ && !postsFinal(form, by, href) && !hadSends(form);
  };
  const hist = W.history, replaceState = fn(History.prototype, 'replaceState'), histState = get(History.prototype, 'state');
  if (navData && navTo && destURL && W.navigation) listen(W.navigation, 'navigate', judged((event) => {
    const data = navData(event);
    if (data === null || lifted()) return;  // only a form's post is judged here
    const href = destURL(navTo(event)), from = navFrom ? navFrom(event) : null;
    if (startPost(href, entriesOf(data))) { startGone = true; return; }  // the Posting's Apply's one post (KAN-725)
    let go;
    if (isEl(from) && ownerDoc(from) === doc()) {
      // A script's form.submit() in a link's click names the link: the form is the one the guard last let post.
      const own = isForm(from) ? from : formOf(from);
      const form = own || (posting && posting.form), by = own ? (own === from ? null : from) : posting && posting.by;
      go = !!form && leaves(form, by, href, data);
    } else if (isEl(from)) {
      const form = isForm(from) ? from : formOf(from);
      go = !isFinal('POST', href) && !!form && !formSends(form) && sameEntries(form, form === from ? null : from, data);
    } else {
      go = !isFinal('POST', href);
    }
    if (go) return;
    prevent(event);
    // A navigation cancelled here is one Playwright waits on: a same-page one tells it this one is done.
    try { replaceState(hist, histState(hist), '', pageURL()); } catch (e) {}
    note(named('POST', href) + ' as it left');
  }), true);

  // The final application request.
  const fetch = W.fetch, Prom = Promise, then = fn(Prom.prototype, 'then'), reject = (x) => apply(Prom.reject, Prom, [x]);
  const ReqP = Request.prototype, reqUrl = get(ReqP, 'url'), reqMethod = get(ReqP, 'method');
  const reqClone = fn(ReqP, 'clone'), reqText = fn(ReqP, 'text');
  const isRequest = (x) => { try { reqUrl(x); return true; } catch (e) { return false; } };
  const blobSize = get(Blob.prototype, 'size'), blobText = fn(Blob.prototype, 'text');
  const isBlob = (x) => { try { blobSize(x); return true; } catch (e) { return false; } };
  const paramsText = fn(URLSearchParams.prototype, 'toString');
  const paramsOf = (x) => { try { return paramsText(x); } catch (e) { return null; } };
  const refused = (method, url) => (note(named(method, url)), reject(new TypeErr('Blocked by the @NAME@')));
  // Read once (KAN-710, KAN-783): the request is made here, as fetch would make it, and that one request is judged and
  // sent, so a URL whose words change on a second read, an init whose getter or Proxy says another method or body on a
  // second read, or a Request that instanceof can't see, sends what was judged. Its body is judged from the request.
  const Req = Request;
  W.fetch = function (input, init) {
    let request;
    try {
      request = arguments.length > 1 ? new Req(input, init) : new Req(input);
    } catch (e) {
      return reject(e);
    }
    const url = reqUrl(request), method = reqMethod(request);
    if (isFinal(method, url, null)) return refused(method, url);
    // A body is read first (a Request's, a Blob's, any): Ashby's submit is named only there.
    if (!test(READS, method)) {
      const self = this;
      return then(then(reqText(reqClone(request)), undefined, () => ''),
        (said) => isFinal(method, url, said) ? refused(method, url) : apply(fetch, self, [request]));
    }
    return apply(fetch, this, [request]);
  };
  // A body as text, where it can be read at once: a string, URLSearchParams, bytes (an ArrayBuffer or a view of one), or
  // form data's entries (Ashby's multipart `operations`, PR 477's third review). A Blob or a document can't be read at
  // once, so a non-GET with one to Ashby, whose submit is named only in its body, is blocked (PR 477's second review:
  // XHR's and the beacon's Blob and bytes bodies went unread).
  const abLen = get(ArrayBuffer.prototype, 'byteLength'), isView = ArrayBuffer.isView;
  const decoder = new TextDecoder(), decode = fn(TextDecoder.prototype, 'decode');
  const isBytes = (x) => { try { abLen(x); return true; } catch (e) { return apply(isView, ArrayBuffer, [x]); } };
  const bodyText = (b) => {
    if (typeof b === 'string') return b;
    const p = paramsOf(b);
    if (p !== null) return p;
    try { if (isBytes(b)) return decode(decoder, b); } catch (e) {}
    try { const e = entriesOf(b); let t = ''; for (let i = 0; i < e.length; i++) t += e[i] + '\n'; return t; } catch (e) {}
    return null;
  };
  // An XHR's or a beacon's body, read once (KAN-783): one the browser sends as it is (a Blob, bytes, form data,
  // URLSearchParams, and for an XHR a document), else the text the browser would make of it, made here once, so a
  // toString or Symbol.toPrimitive of the page's that says another body on a second read sends what was judged.
  const fdHas = fn(FD.prototype, 'has');
  const once = (b, docs) => {
    if (b === undefined || b === null || typeof b === 'string') return b;
    if (typeof b === 'object' || typeof b === 'function') {
      if (isBlob(b) || isBytes(b) || paramsOf(b) !== null) return b;
      try { fdHas(b, ''); return b; } catch (e) {}
      if (docs) { try { if (nodeTypeOf(b) === 9) return b; } catch (e) {} }
    }
    return Str(b);
  };
  // What the guard judges of a body sent as it is: its text, a FormData, undefined for none, or null for one it can't
  // read at once (a Blob, a document), which to Ashby is blocked (unread).
  const readable = (b) => {
    if (b === undefined || b === null) return undefined;
    const t = bodyText(b);
    return t !== null ? t : isFormData(b) ? b : null;
  };
  const unread = (method, url, b) => !test(READS, text(method) || 'GET') && readable(b) === null && test(ASHBY, resolve(text(url), base()) || '');
  // What each XHR opened, kept where its page can't change it: only once the browser's open() took it, so an open()
  // that throws (a forbidden method, a bad URL) leaves the request and what is kept of it as they were (KAN-783).
  const opened = new WeakMap(), wmGet = fn(WeakMap.prototype, 'get'), wmSet = fn(WeakMap.prototype, 'set');
  const open = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {
    const m = Str(method), u = Str(url);  // read once, and opened as read
    const args = [m, u];
    for (let i = 2; i < arguments.length; i++) args[i] = arguments[i];
    const done = apply(open, this, args);
    wmSet(opened, this, [m, resolve(u, base()) || u]);
    return done;
  };
  const send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function (body) {
    const kept = wmGet(opened, this);
    // Opened by no open() of this guard's (another realm's, or before the guard went on): it can't be judged, so it
    // isn't sent while the guard is on (KAN-783).
    if (!kept && !lifted()) {
      note('a request it could not read');
      throw new DOMExc('Blocked by the @NAME@', 'NetworkError');
    }
    const method = kept ? kept[0] : '', url = kept ? kept[1] : '', sent = once(body, true);
    if (isFinal(method, url, readable(sent)) || unread(method, url, sent)) {
      note(named(method, url));
      throw new DOMExc('Blocked by the @NAME@', 'NetworkError');
    }
    return apply(send, this, arguments.length ? [sent] : []);
  };
  // The beacon on Navigator's prototype, where a page's call of it from there comes too.
  const beacon = Navigator.prototype.sendBeacon;
  if (beacon) {
    Navigator.prototype.sendBeacon = function (url, data) {
      const u = Str(url), sent = once(data, false);  // each read once, and sent as read (KAN-783)
      if (isFinal('POST', u, readable(sent)) || unread('POST', u, sent)) { note(named('POST', u)); return false; }
      return apply(beacon, this, arguments.length > 1 ? [u, sent] : [u]);
    };
  }
  // A send the browser keeps and makes by itself later, or as the page closes (the review of KAN-957): no listener is
  // left to judge it as it goes, and Playwright routes none of it. So none is kept while the guard is on, whatever its
  // body says, refused as the browser refuses one past its quota, which a page must expect. Only the application's is
  // noted: a page's own analytics kept for later is no press of anyone's, and no Handoff.
  const later = W.fetchLater;
  if (typeof later === 'function') defineProp(W, 'fetchLater', {value: function fetchLater(input, init) {
    if (lifted()) return apply(later, this, arguments);
    let request = null;
    try { request = arguments.length > 1 ? new Req(input, init) : new Req(input); } catch (e) {}
    const method = request === null ? '' : reqMethod(request), url = request === null ? '' : reqUrl(request);
    if (isFinal(method, url, null)) note(named(method, url));
    throw new DOMExc('Blocked by the @NAME@', 'QuotaExceededError');
  }, writable: true, configurable: true});

  // Uploads (KAN-795): a file goes only to the form's own site (apply.upload_origin). A frame that may not take one
  // (another site's: an ad, a widget, a hostile page's trap, any frame under one, or a pop-up a frame opened) is
  // closed to Claude and to page tricks alike while the guard is on (PR 556's reviews):
  // - every click is cancelled at the window before the page hears it: the input behind a closed shadow root's
  //   label, one in the page's HTML (declarative) too, then opens no picker, and nothing else there is pressed;
  // - a script's click(), showPicker(), dispatched click, window.open() and form submission are refused, a detached
  //   element's too: it opens no picker and no pop-up;
  // - every frame in it is inert, and stays so until the page is handed to Lisul, whatever its attributes say later.
  // In a frame that may take one, a file input's picker opens as ever, but a frame that runs no script (a sandbox
  // without allow-scripts) runs no guard, so it is inert there too, and stays so. Each shadow root the page makes or
  // reaches (attachShadow, ElementInternals.shadowRoot) is watched the same way.
  // The frame's origin and its ancestors' are read once, as the document starts: they never change. A top frame whose
  // opener is a frame, not a top frame, is a pop-up a frame opened.
  const ancestorList = [];
  { const found = location.ancestorOrigins; for (let i = 0; found && found[i] !== undefined; i++) push(ancestorList, found[i]); }
  const uploadOrigin = location.protocol === 'about:' ? (ancestorList[0] || 'null') : location.origin;
  let openedByFrame = false;
  try { const by = W.opener; openedByFrame = !!by && by.top !== by; } catch (e) { openedByFrame = true; }
  const frameUploads = !(ancestorList.length === 0 && openedByFrame) && (@UPLOAD_RULE@)(uploadOrigin, ancestorList, @UPLOAD_HOSTS@);
  // Off only on a page handed to Lisul (lift() with its note): the drive guard's copy on_open puts on a live run's
  // page starts lifted with no note, and a pop-up's stays so (no DriveGuard arms it), so that is no hand-over.
  const handedOver = () => lifted() && S.note !== null;
  const uploadsNow = () => handedOver() || frameUploads;
  const closed = () => !uploadsNow();  // a frame closed to every press
  const uploadFrom = uploadOrigin === 'null' ? 'another site' : uploadOrigin;
  const isFile = (el) => tag(el) === 'INPUT' && lower(typeOf(el)) === 'file';
  const labelControl = getter(HTMLLabelElement, 'control');  // composedPath and eventType: the ping section's
  const picker = (el) => {
    if (isFile(el)) return true;
    const label = up(el, 'label');
    const control = label && labelControl ? read([labelControl], label, null) : null;
    return !!control && isFile(control);
  };
  const refusePicker = () => note(@UPLOAD_BLOCKED@ + ' (' + uploadFrom + ')');
  const refusePress = (what) => note(what + " in another site's frame (" + uploadFrom + ')');
  const pressIn = judged((event) => {
    if (!closed()) return;
    const path = composedPath(event), at = path.length ? path[0] : targetGet(event);
    prevent(event);
    stopNow(event);
    if (picker(at)) refusePicker();
    else if (user(event)) refusePress('a click');
  });
  on('click', pressIn);
  on('submit', judged((event) => { if (closed()) { prevent(event); stopNow(event); refusePress('a form'); } }));
  const nativeOpen = W.open;
  if (typeof nativeOpen === 'function') defineProp(W, 'open', {value: function open(...args) {
    if (closed()) { refusePress('a pop-up'); return null; }
    return apply(nativeOpen, this, args);
  }, writable: true, configurable: true});
  const FP = HTMLFormElement.prototype;
  for (const name of ['submit', 'requestSubmit']) {
    const native = FP[name];
    if (typeof native === 'function') defineProp(FP, name, {value: function (...args) {
      if (closed()) { refusePress('a form'); return undefined; }
      return apply(native, this, args);
    }, writable: true, configurable: true});
  }
  // Every frame of a closed frame, and a frame that runs no script anywhere, is inert while the guard is on; once
  // fenced, it stays so until the hand-over (a sandbox flipped to allow-scripts runs no script until it navigates).
  const ALLOW_SCRIPTS = /(^|\s)allow-scripts(\s|$)/i, FRAMES = 'iframe, frame, object, embed, fencedframe';
  const MO = MutationObserver, observe = fn(MO.prototype, 'observe');
  const fenced = [];
  const isFenced = (f) => any(fenced, (x) => x === f);
  const scriptless = (f) => tag(f) === 'IFRAME' && hasAttr(f, 'sandbox') && !test(ALLOW_SCRIPTS, text(attr(f, 'sandbox')));
  const fence = (f) => {
    if (handedOver() || !isEl(f) || !matches(f, FRAMES)) return;
    if (!isFenced(f) && !closed() && !scriptless(f)) return;
    if (!isFenced(f)) push(fenced, f);
    if (!hasAttr(f, 'inert')) setAttr(f, 'inert', '');
  };
  const fenceIn = (scope) => { const found = all(scope, FRAMES); for (let i = 0; i < found.length; i++) fence(found[i]); };
  const fencer = new MO((records) => {
    for (let i = 0; i < records.length; i++) {
      const r = records[i];
      fence(r.target);
      const added = r.addedNodes;
      for (let j = 0; added && j < nlLen(added); j++) {
        const n = nlItem(added, j);
        if (!isEl(n)) continue;
        fence(n);
        fenceIn(n);
      }
    }
  });
  const fenceWatch = (root) => observe(fencer, root, {childList: true, subtree: true, attributes: true, attributeFilter: ['sandbox', 'inert']});
  fenceWatch(doc());
  const watched = [];
  const watchRoot = (root) => {
    if (!root || any(watched, (x) => x === root)) return;
    push(watched, root);
    listen(root, 'click', pressIn, true);
    try { fenceWatch(root); fenceIn(root); } catch (e) {}
  };
  onControl[onControl.length] = () => {
    if (!handedOver()) { fenceIn(doc()); for (let i = 0; i < watched.length; i++) { try { fenceIn(watched[i]); } catch (e) {} } return; }
    for (let i = 0; i < fenced.length; i++) { try { removeAttr(fenced[i], 'inert'); } catch (e) {} }
    fenced.length = 0;
  };
  const nativeAttach = EP.attachShadow;
  if (typeof nativeAttach === 'function') defineProp(EP, 'attachShadow', {value: function attachShadow(...args) {
    const root = apply(nativeAttach, this, args);
    watchRoot(root);
    return root;
  }, writable: true, configurable: true});
  const internalsRoot = W.ElementInternals ? gopd(ElementInternals.prototype, 'shadowRoot') : null;
  if (internalsRoot && internalsRoot.get) defineProp(ElementInternals.prototype, 'shadowRoot', {...internalsRoot, get() {
    const root = apply(internalsRoot.get, this, []);
    watchRoot(root);
    return root;
  }});
  const nativeClick = HP.click, nativePicker = HTMLInputElement.prototype.showPicker;
  const nativeDispatch = EventTarget.prototype.dispatchEvent;
  defineProp(HP, 'click', {value: function click() {
    if (closed()) { if (isFile(this)) refusePicker(); return undefined; }
    return apply(nativeClick, this, []);
  }, writable: true, configurable: true});
  if (typeof nativePicker === 'function') defineProp(HTMLInputElement.prototype, 'showPicker', {value: function showPicker() {
    if (closed() && isFile(this)) { refusePicker(); throw new DOMExc('Blocked by the @NAME@', 'NotAllowedError'); }
    return apply(nativePicker, this, []);
  }, writable: true, configurable: true});
  defineProp(EventTarget.prototype, 'dispatchEvent', {value: function dispatchEvent(event) {
    let type = '';
    try { type = eventType(event); } catch (e) {}
    if (type === 'click' && isEl(this) && closed()) { if (picker(this)) refusePicker(); return false; }
    return apply(nativeDispatch, this, [event]);
  }, writable: true, configurable: true});

  // Workers (KAN-791): a worker runs none of this script, so its fetch, XHR and beacon go unjudged. While the guard is
  // on, the page makes none: a dedicated or shared worker (from any URL, blob: and data: too), a service worker's
  // registration and a worklet's module are refused, by every name the page could reach the browser's own by (its
  // prototype's constructor too). A dedicated worker made while the page was lifted ends as the guard comes back on.
  // Below this, a CDP Worker closes the shared and service workers as the guard goes on (submit_guard.guard, rearm),
  // and a plain Worker's rules block the final URLs from every worker, and Ashby's GraphQL from a shared or service one.
  const construct = Reflect.construct;
  const refusedWorker = (what) => { note('a ' + what + ' while the page is guarded'); return new DOMExc('Blocked by the @NAME@', 'SecurityError'); };
  const madeLifted = bag(), terminate = W.Worker ? fn(Worker.prototype, 'terminate') : null;
  const wrapWorker = (name, what) => {
    const Native = W[name];
    if (typeof Native !== 'function') return;
    const proto = Native.prototype;
    const Guarded = function (...args) {
      if (new.target === undefined) throw new TypeErr("Failed to construct '" + name + "': Please use the 'new' operator.");
      if (!lifted()) throw refusedWorker(what);
      const made = construct(Native, args, new.target === Guarded ? Native : new.target);
      if (name === 'Worker') put(madeLifted, made);  // ended when the guard comes back on
      return made;
    };
    defineProp(Guarded, 'prototype', {value: proto});
    defineProp(proto, 'constructor', {value: Guarded, writable: true, configurable: true});
    defineProp(W, name, {value: Guarded, writable: true, configurable: true});
  };
  wrapWorker('Worker', 'worker');
  wrapWorker('SharedWorker', 'shared worker');
  const refuseCall = (owner, name, what) => {
    const native = owner && owner.prototype[name];
    if (typeof native !== 'function') return;
    defineProp(owner.prototype, name, {value: function (...args) {
      if (!lifted()) return reject(refusedWorker(what));
      return apply(native, this, args);
    }, writable: true, configurable: true});
  };
  refuseCall(W.ServiceWorkerContainer, 'register', 'service worker');
  refuseCall(W.Worklet, 'addModule', 'worklet');
  onControl[onControl.length] = () => {
    if (lifted()) return;
    for (let i = 0; i < madeLifted.n; i++) { try { terminate(madeLifted[i]); } catch (e) {} }
    madeLifted.n = 0;
  };
})();
"""


# What else the drive guard blocks, while Claude drives: an account step's button on a page that carries a
# captcha (apply.captcha.CARRIED), a sign-in other than Google's, a payment,
# a withdraw or delete of the application, account or profile, and ticking an opt-in to texts or
# marketing while Lisul's sms_opt_in or marketing_opt_in policy says no (the planner's questions
# of those policies; unticking one goes on).
_CONTROLS = r"""
  const CONTROLS = new RegExp([
    String.raw`\b(?:sign\s*in|log\s*in|login|sign\s*up|register|continue|apply|connect)\s+(?:with|using|via|through)\s+`
      + String.raw`(?:linkedin|facebook|apple|github|microsoft|outlook|twitter|x|indeed|glassdoor|amazon|yahoo|seek)\b`,
    String.raw`^\s*pay\s*$|\bpay\s+(?:now|with|by|\$|\d)|\b(?:payment|purchase|checkout)\b`,
    // A withdraw, delete or remove of the application, account or profile ("Delete my account"); a file
    // upload's Delete, Remove or × goes on, so Claude can replace a wrong file.
    String.raw`\b(?:withdraw|delete|remove)\b(?:\s+\S+){0,2}?\s+(?:application|account|profile|candidacy)s?\b`,
  ].join('|'), 'i');
  // Lisul's policy on each (DriveGuard's control: optSms, optMarketing), so the copy on_open puts on takes it too.
  if (S.optSms === undefined) { S.optSms = @SMS_OPT_IN@; S.optMarketing = @MARKETING_OPT_IN@; }
  const OPT_INS = [[/\bsms\b|text messages?|\btext me\b|whatsapp/i, 'optSms'],
                   [/marketing|newsletter|job alerts|talent (?:community|network)|advertis|subscribe/i, 'optMarketing']];
  const optIn = (words) => any(OPT_INS, (o) => S[o[1]] !== true && test(o[0], words));
  const BOX = 'input[type=checkbox], [role=checkbox], [role=switch]';
  const PRESSES = BOX + ', button, input[type=submit], input[type=button], [role=button], a';
  const labelsGet = getter(HTMLInputElement, 'labels'), checkedGet = getter(HTMLInputElement, 'checked');
  const boxWords = (el) => {
    let words = '';
    const labels = read([labelsGet], el, null);
    if (labels) { const ls = nodes(labels); for (let i = 0; i < ls.length; i++) words += (i ? ' ' : '') + innerText(ls[i]); }
    const around = up(el, 'label') || parentEl(el);
    return trim(words) || text(attr(el, 'aria-label')) || (around ? innerText(around) : '');
  };
  // A checkbox's click has ticked it already; a role=checkbox's has yet to.
  const ticks = (el) => typeOf(el) === 'checkbox' ? read([checkedGet], el, false) === true : attr(el, 'aria-checked') !== 'true';
  on('click', judged((event) => {
    const el = up(targetGet(event), PRESSES);
    if (!el || lifted()) return;
    if (!accountClick() && !matches(el, BOX) && !matches(el, 'a:not([role=button])') && carriesCaptcha() && accountStep(el)) {
      prevent(event);
      stopNow(event);
      return note('the "' + slice(trim(wordsOf(el)), 0, 40) + '" click ' + SIGN_IN_CLICK);
    }
    const box = matches(el, BOX);
    const words = box ? boxWords(el) : wordsOf(el);
    if (box ? !(ticks(el) && optIn(words)) : !(test(CONTROLS, words) || (signsIn(el) && !accountClick()))) return;
    prevent(event);
    stopNow(event);
    note('the "' + slice(trim(words), 0, 40) + '" click');
  }));
  // A page that carries a captcha, its invisible kind too (apply.captcha.CARRIED), in this frame or a same-origin
  // one around it: an account step's button there runs the captcha, so it is Lisul's to press, never Claude's, and
  // plain code's account click never comes (apply.account_pages hands off first). AMD's iCIMS email step, KAN-703.
  const CAPTCHA_CARRIED = @CAPTCHA_CARRIED@, SIGN_IN_CLICK = @SIGN_IN_CLICK@;
  const winGet = (name) => { const d = gopd(W, name) || gopd(Window.prototype, name); return (self) => apply(d.get, self, []); };
  const parentGet = winGet('parent'), docGet = winGet('document');
  const carriesCaptcha = () => {
    for (let w = W; ; ) {
      try { if (docQs(docGet(w), CAPTCHA_CARRIED)) return true; } catch (e) { return false; }
      let above = w;
      try { above = parentGet(w); } catch (e) { return false; }
      if (above === w) return false;
      w = above;
    }
  };
  // An account step: a form with a password box, or one with an email or username box and few fields else (an
  // email step's Next): at most one more, or three on a page whose path signs in or makes an account.
  const ACCOUNT_PATH = /(?:^|[\/_.-])(?:log-?in|sign-?in|sign-?up|log-?on|register|registration|account)(?:$|[\/_.-])/i;
  const accountStep = (el) => {
    const scope = formOf(el) || doc();
    if (one(scope, 'input[type=password]')) return true;
    const shown = [], ns = all(scope, 'input, select, textarea');
    for (let i = 0; i < ns.length; i++) {
      if (!test(/^(hidden|submit|button|reset|image|checkbox|radio)$/, typeOf(ns[i])) && seen(ns[i])) push(shown, ns[i]);
    }
    return shown.length <= (test(ACCOUNT_PATH, location.pathname) ? 4 : 2) && any(shown, (n) => typeOf(n) === 'email'
      || test(/e-?mail|user|login/i, text(attr(n, 'name')) + ' ' + text(attr(n, 'id')) + ' ' + text(attr(n, 'autocomplete'))));
  };
  // A sign-in or new account's own button, or its form sent another way (Enter): plain code's alone.
  const signsIn = (el) => { const form = formOf(el); return !!form && !matches(el, 'a') && password(form); };
  on('submit', judged((event) => {
    if (lifted() || accountClick()) return;
    const form = targetGet(event);
    if (!isForm(form)) return;
    if (carriesCaptcha() && accountStep(submitterGet(event) || form)) {
      prevent(event);
      stopNow(event);
      return note('a sign-in ' + SIGN_IN_CLICK);
    }
    if (!password(form)) return;
    prevent(event);
    stopNow(event);
    note('a sign-in');
  }));
  // Ask Claude's drive (DriveGuard.asking): each trusted act judged on the real element, its text and attributes,
  // by send_click's words. The hook sees a snapshot's role and name only; this sees type=password and the rest.
  // Read through apply.natives, taken here as the guard starts (KAN-783): no getter or method of the page's runs in it.
  const askFacts = @ASK_ELEMENT@;
  const SECRET = new RegExp(@ASK_SECRET@, 'i'), ATTESTS = new RegExp(@ASK_ATTEST@, 'i'), RESEND = new RegExp(@ASK_RESEND@, 'i');
  const DASHES = /[-_]+/g;
  const undashed = (s) => {
    let out = '', last = 0;
    DASHES.lastIndex = 0;
    for (let m = match(DASHES, s); m !== null; m = match(DASHES, s)) { out += slice(s, last, m.index) + ' '; last = m.index + m[0].length; }
    return out + slice(s, last);
  };
  const asking = (event) => S.asking && event.isTrusted && !lifted();
  const refuse = (event, what) => {
    prevent(event);
    stopNow(event);
    note(what);
  };
  on('beforeinput', judged((event) => {
    if (!asking(event)) return;
    const facts = askFacts(targetGet(event)), said = text(facts.text);
    if (facts.type === 'password' || test(SECRET, undashed(said + ' ' + text(facts.attrs)))) refuse(event, 'typing in a password or code field');
    else if (test(ATTESTS, said) && !S.askTick) refuse(event, 'typing in "' + slice(said, 0, 40) + '"');
  }));
  on('click', judged((event) => {
    if (!asking(event)) return;
    const el = up(targetGet(event), PRESSES);
    if (!el) return;
    const words = text(askFacts(el).text);
    if (matches(el, BOX)) {
      if (ticks(el) && test(ATTESTS, words) && !S.askTick) refuse(event, 'the "' + slice(words, 0, 40) + '" tick');
    } else if (test(RESEND, words)) refuse(event, 'the "' + slice(words, 0, 40) + '" click');
  }));
"""


# The Ask section's read of an element (send_click.ELEMENT's), with the natives it reads through taken once, as the
# drive guard starts, before any page code (KAN-783); ELEMENT evaluated on its own takes them as it runs.
ASK_ELEMENT = "(() => {" + NATIVES + "  return (" + send_click.ELEMENT_BODY + ");\n})()"


# The drive guard in a captcha's own frame: while Claude drives (DriveGuard.arm), every click, tap and key
# there is refused before the captcha's own code hears it, so Claude never ticks, types in or solves one.
# Lisul's own clicks go through once Claude stops (DriveGuard.rest), for the captcha wait.
CAPTCHA_TRY = "a click or key in a captcha"
# The page's own worker, refused while the page is guarded (KAN-791, the guard script's `refusedWorker`): the
# page's code made it, not a model's click, and the refusal sent nothing. So a drive goes on past it, and the
# worker stays refused. As a Handoff it stopped every SmartRecruiters form (live, 2026-11-13: "Apply blocked a
# worker while the page is guarded while Claude filled the form"), whose page makes one as it opens.
PAGE_WORKER = re.compile(r"^a (?:worker|shared worker|service worker|worklet) while the page is guarded$")
# An ad or analytics pixel's own form post, made by the page's script with no click (Meta's Pixel posts its event
# to facebook.com/tr into a hidden frame): refused, and nothing of the application in it. As a Handoff it held
# Tesla's form (live, 2026-11-27: "Apply blocked a form submission (POST https://www.facebook.com/tr/, ...").
PAGE_TRACKER = re.compile(
    r"^a form submission \((?:POST|GET) https://(?:[\w-]+\.)*(?:facebook\.com/tr|google-analytics\.com|doubleclick\.net"
    r"|bat\.bing\.com|analytics\.tiktok\.com|px\.ads\.linkedin\.com)\b[^)]*, by a script\)$")


def drive_blocks(blocked: list[str]) -> list[str]:
    """What in `blocked` (DriveGuard.blocked) stops a model's drive: all but a click or key it tried in a
    captcha (refused there, untouched), a worker the page itself made (refused, PAGE_WORKER) and an ad or
    analytics pixel's own post (refused, PAGE_TRACKER)."""
    return [b for b in blocked if b != CAPTCHA_TRY and not PAGE_WORKER.match(b) and not PAGE_TRACKER.match(b)]
_IN_CAPTCHA = r"""
    const eventType = get(EvP, 'type');
    const refuse = (event) => {
      if (S.lifted || !S.driving || !event.isTrusted) return;
      prevent(event);
      stopNow(event);
      if (eventType(event) === 'pointerdown' || eventType(event) === 'keydown') warn('Apply drive guard blocked @TRY@');
    };
    for (const kind of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'dblclick', 'auxclick',
                        'touchstart', 'touchend', 'keydown', 'keypress', 'keyup', 'beforeinput', 'input', 'paste']) {
      on(kind, refuse);
    }
"""


def _script(key: str, name: str, extra: str = "", in_captcha: str = "", held: str = "false", note: str = "",
            port: bool = False, late: bool = False, at_open: bool = False) -> str:
    """The guard's script under its own key, so two guards can share a page, naming itself `name` in the note on
    what it blocked: off while lifted, and blocking `extra`'s controls too; `in_captcha` runs in a captcha's own
    frame, which the guard leaves alone; `note` is Lisul's note on a lifted page. Its state is set only by its
    control event (CONTROL), named with this run's token for `key`. `port`: a plain Worker's copy
    (apply.plain.guards), whose page events are all untrusted: it also counts a press the worker extension marks
    (Apply's own, or Lisul's from the tile) as a touch, and tells the extension what it blocked and what Lisul
    pressed, since no console reaches Apply there. `late`: the copy put into a document already open, after its own
    code, which may have wrapped addEventListener and heard the control event's name: it takes no lift or allowance."""
    box = name.lower().replace(" ", "-") + "-blocked"
    script = _TEMPLATE
    for placeholder, value in {"@PORT_TOUCH@": PORT_TOUCH if port else "", "@PORT_SAID@": PORT_SAID if port else "",
                               "@TELL@": "" if key != REHEARSAL else TELL_PORT if port else TELL_CDP, "@NOTE@": note or NO_NOTE,
                               "@EXTRA@": extra, "@CAPTCHA@": in_captcha, "@HELD@": held,
                               "@CAPTCHA_HOSTS@": json.dumps(captcha.HOSTS),
                               "@CAPTCHA_PATHS@": json.dumps(captcha.PATHS),
                               "@CAPTCHA_PATH_HOSTS@": json.dumps(captcha.PATH_HOSTS), "@CONTROL@": control_type(key),
                               "@TELL_TYPE@": TELL_TYPE, "@TELL_PREFIX@": TELL_PREFIX, "@TOUCH@": touch_type(key),
                               "@KEY@": key, "@NAME@": name, "@BOX@": box, "@MARK@": MARKS[key], "@LATE@": _js(late),
                               "@AT_OPEN@": _js(at_open), "@UPLOAD_RULE@": upload_origin.RULE_JS,
                               "@UPLOAD_HOSTS@": json.dumps(upload_origin.JOB_SYSTEM_HOSTS),
                               "@UPLOAD_BLOCKED@": json.dumps(upload_origin.BLOCKED),
                               "@BLOCKED_CSS@": json.dumps(BLOCKED_CARD[0]), "@BLOCKED_WORDS@": json.dumps(BLOCKED_CARD[1]),
                               "@CARD@": json.dumps(CARD), "@CORNER@": json.dumps(CORNER), "@TONES@": json.dumps(TONES)}.items():
        script = script.replace(placeholder, value)
    return script


# This run's secrets, each a random value of its own, so one a page learns gives it no other (PR 477's second review:
# the install mark, which a page can read, once carried the control's token). TOKENS name each guard's control
# event, so only Apply's own scripts can set its state; TOUCHES name the worker extension's touch; TELL names the
# rehearsal guard's tell. MARKS name each guard's install mark on window, which any page can read: they name nothing
# else. The drive guard's token is its own: its copy put into a page already open is a block-only one (LATE).
REHEARSAL, DRIVE = "applyRehearsal", "applyDrive"
TOKENS = {REHEARSAL: secrets.token_hex(16), DRIVE: secrets.token_hex(16)}
TOUCHES = {REHEARSAL: secrets.token_hex(16), DRIVE: secrets.token_hex(16)}
MARKS = {REHEARSAL: secrets.token_hex(16), DRIVE: secrets.token_hex(16)}
TELL = secrets.token_hex(16)
BOTH = (REHEARSAL, DRIVE)


def control_type(key: str) -> str:
    """The event that sets guard `key`'s state."""
    return f"__{key}Control{TOKENS[key]}"


def touch_type(key: str) -> str:
    """The event a plain Worker's extension sends before each press it makes (PORT_TOUCH)."""
    return f"__apply_touch{TOUCHES[key]}"


# What the rehearsal's guard tells Apply: on a CDP Worker a console line with this prefix, on a plain Worker an event
# of this name, which the worker extension's relay hears (both carry the token). The guard alone says them.
TELL_PREFIX = f"__apply:{TELL}:"
TELL_TYPE = f"__apply_tell{TELL}"
TELL_CDP = "\n    apply(debugFn, con, ['@TELL_PREFIX@' + said]);"
TELL_PORT = "\n    dispatch(doc(), new Custom('@TELL_TYPE@', {detail: said}));"
TELLS = ("__applyLisulPressed", "__applyFillAgain", "__applyDismissHold", "__applyDismissApplied")

# A plain Worker's additions (port=True): the worker extension sends its touch (the token's) on the page before each
# press it makes (Apply's own, and Lisul's from the tile), and hears `__apply_said`.
# A touch on the window counts only as a touch (the note shows); one on an element, sent right before the extension's
# click on it, makes that one click Apply's or Lisul's press.
PORT_TOUCH = ("\n  on('@TOUCH@', (event) => { stopNow(event); touched = true; const at = targetGet(event);"
              " S.touchAt = isEl(at) ? at : null; S.touchUntil = S.touchAt ? now() + 1000 : 0; });")
PORT_SAID = "\n      dispatch(doc(), new Custom('__apply_said', {detail: '@NAME@ blocked ' + what}));"

NO_NOTE = "  const showNote = () => {};"
# How Apply's notes on a job site's page look: a WorkIt card (the Apply window's colors and face, theme.css), styled
# from `all:initial` so the site's own CSS changes nothing in it. It lets clicks through to the page under it but for
# its buttons, so it never stands between the student and a field. Its tone is a colored edge and its data-tone.
CARD = ("all:initial;box-sizing:border-box;display:block;width:340px;max-width:calc(100vw - 32px);padding:12px 36px 12px 14px;"
        "background:#fff;color:#121a28;font:14px/20px 'Inter Variable',Inter,-apple-system,BlinkMacSystemFont,system-ui,sans-serif;"
        "border:1px solid #e8e8e8;border-radius:10px;box-shadow:0 2px 4px rgba(18,26,40,.04),0 10px 24px rgba(18,26,40,.12);"
        "pointer-events:none;text-align:left;white-space:pre-line;")
# Under a captcha's challenge (reCAPTCHA's is z-index 2000000000), so its Verify stays pressable.
CORNER = "position:fixed;bottom:16px;right:16px;z-index:1999999999;"
TONES = {"fix": "#c02a3d", "check": "#f2a516", "done": "#6d3fd8"}  # WorkIt's danger, warning and brand
# The card the guard shows when it blocked a send the student or Apply's own press caused: what it blocked goes to
# the console (`warn`) and Apply's logs, never the card.
BLOCKED_CARD = (CARD + CORNER + "border-left:4px solid " + TONES["fix"] + ";", "WorkIt blocked this step, so nothing was sent.")
# Lisul's note on a lifted page (lift): what Apply found wrong, its Fill again, a held Submit's Dismiss and a × that
# hides it; and on a held page of a Posting he applied to already (KAN-621) the red "You already applied" note,
# whose second press of Dismiss tells Apply. Only his own press of a button counts. Its words are the student's:
# Apply's detail stays in its logs (rehearsal.Rehearsed.line).
NOTE = r"""
  const onBody = (f) => { if (document.body) f(); else document.addEventListener('DOMContentLoaded', f); };
  const FONT = "font:500 13px/18px 'Inter Variable',Inter,-apple-system,BlinkMacSystemFont,system-ui,sans-serif;";
  const PRIMARY = 'all:initial;' + FONT + 'pointer-events:auto;cursor:pointer;margin:10px 8px 0 0;padding:6px 12px;'
    + 'border-radius:8px;background:#6d3fd8;color:#fff;border:1px solid #6d3fd8';
  const SECONDARY = 'all:initial;' + FONT + 'pointer-events:auto;cursor:pointer;margin:10px 8px 0 0;padding:6px 12px;'
    + 'border-radius:8px;background:#fff;color:#121a28;border:1px solid #d9d9d9';
  const CLOSE = 'all:initial;position:absolute;top:6px;right:8px;pointer-events:auto;cursor:pointer;padding:2px 6px;'
    + 'font:18px/20px system-ui,sans-serif;color:#8893a4';
  const span = (words, css) => { const s = document.createElement('span'); s.textContent = words; s.style.cssText = 'all:initial;display:block;' + css; return s; };
  const button = (words, act, css) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = words;
    b.style.cssText = css || SECONDARY;
    b.addEventListener('click', (event) => {
      event.stopPropagation();
      if (user(event)) act(b);
    });
    return b;
  };
  // The card's head: WorkIt's name in its purple, then what the note asks in a line.
  const head = (title) => {
    const h = document.createElement('div');
    h.style.cssText = 'all:initial;display:block';
    h.appendChild(span('WorkIt', "display:inline;font:700 12px/16px 'Inter Variable',Inter,-apple-system,system-ui,sans-serif;color:#6d3fd8"));
    h.appendChild(document.createTextNode(' '));
    h.appendChild(span(title, "display:inline;font:600 14px/20px 'Inter Variable',Inter,-apple-system,system-ui,sans-serif;color:#121a28"));
    return h;
  };
  const body = (words) => span(words, "margin-top:4px;font:400 13px/18px 'Inter Variable',Inter,-apple-system,system-ui,sans-serif;color:#3b3e46;white-space:pre-line");
  const showNote = () => onBody(() => {
    const n = S.note;
    if (!S.lifted || !n) return;
    const warning = String(n.warning || ''), wrong = n.wrong !== false, holding = String(n.held || '');
    const box = document.getElementById('@BOX@') || document.createElement('div');
    box.id = '@BOX@';
    box.setAttribute('role', 'status');
    const tone = holding || (warning && wrong) ? 'fix' : warning ? 'check' : 'done';
    box.setAttribute('data-tone', tone);
    box.style.cssText = @CARD@ + @CORNER@ + 'border-left:4px solid ' + @TONES@[tone];
    box.textContent = '';
    if (holding) {
      box.appendChild(head('Check this answer before you submit'));
      box.appendChild(body(holding + '\nFix it on the form, then press Dismiss.'));
    } else if (warning) {
      box.appendChild(head(wrong ? 'Please fix this before you submit' : 'Please check before you submit'));
      box.appendChild(body(warning));
    } else {
      box.appendChild(head('Your application is filled in'));
      box.appendChild(body('Look it over, then press Submit on the form when you are ready.'));
    }
    if (holding) box.appendChild(button('Dismiss', () => tell('__applyDismissHold'), PRIMARY));  // his say that it is fixed
    if (n.again === true) box.appendChild(button('Fill again', () => tell('__applyFillAgain'), holding ? SECONDARY : PRIMARY));
    const close = button('×', () => { box.style.display = 'none'; }, CLOSE);  // hides the note on this page only
    close.setAttribute('aria-label', 'Hide this note');
    box.appendChild(close);
    if (!box.parentNode) (document.body || document.documentElement).appendChild(box);
    box.style.display = 'block';
  });
  const dropNote = () => onBody(() => { const box = document.getElementById('@BOX@'); if (box) box.remove(); });
  const showApplied = () => {
    const run = () => {
      if (window !== window.top || S.applied === null || S.appliedDismissed || document.getElementById('apply-already-applied')) return;
      const box = document.createElement('div');
      box.id = 'apply-already-applied';
      box.setAttribute('role', 'alert');
      box.setAttribute('data-tone', 'fix');
      box.style.cssText = @CARD@ + 'position:fixed;top:16px;left:50%;transform:translateX(-50%);z-index:1999999999;'
        + 'width:420px;border-left:4px solid ' + @TONES@.fix;
      box.appendChild(head('You already applied on ' + S.applied));
      box.appendChild(body('WorkIt keeps Submit blocked on this page, so you don’t apply twice.'));
      let asked = false;
      box.appendChild(button('Dismiss', (b) => {
        if (!asked) {
          asked = true;
          b.textContent = 'Yes, I’m sure: unblock this page';  // no word the guard blocks (submit, send...)
          return;
        }
        S.appliedDismissed = true;
        box.remove();
        tell('__applyDismissApplied');
      }, SECONDARY));
      (document.body || document.documentElement).appendChild(box);
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
  };
  onControl.push((cmd) => {
    if (has(cmd, 'lift') || has(cmd, 'renote')) S.lifted ? showNote() : dropNote();
    if (has(cmd, 'applied')) showApplied();
    if (S.appliedDismissed) { const box = document.getElementById('apply-already-applied'); if (box) box.remove(); }
  });
"""


# Lever's Apply with LinkedIn button never loads in a Worker's Chrome and spins on
# "Loading..." the whole rehearsal; Apply never uses it (it fills the LinkedIn URL field).
HIDE_LINKEDIN_BUTTON = r"""
(() => {
  const style = document.createElement('style');
  style.textContent = '.awli-application-row { display: none !important; }';
  const add = () => (document.head || document.documentElement).appendChild(style);
  document.head ? add() : document.addEventListener('DOMContentLoaded', add);
})();
"""


def rehearsal_script(port: bool = False) -> str:
    """SCRIPT, or with `port` a plain Worker's copy of it."""
    return _script(REHEARSAL, "Apply rehearsal", held="S.lifted && !S.paused && S.held", note=NOTE, port=port) \
        + HIDE_LINKEDIN_BUTTON


def drive_script(sms_opt_in: bool = False, marketing_opt_in: bool = False, port: bool = False, late: bool = False,
                 at_open: bool = False) -> str:
    """The drive guard's script, letting through ticking an opt-in to texts or
    marketing that Lisul's policy says yes to (`port`: a plain Worker's copy; `late`: the block-only copy for a
    document already open, after its own code; `at_open`: on_open's copy for a live run's page, lifted until a
    DriveGuard arms it)."""
    controls = _CONTROLS.replace("@SMS_OPT_IN@", _js(sms_opt_in)).replace("@MARKETING_OPT_IN@", _js(marketing_opt_in))
    for name, value in {"@CAPTCHA_CARRIED@": json.dumps(captcha.CARRIED), "@SIGN_IN_CLICK@": json.dumps(captcha.SIGN_IN_CLICK),"@ASK_ELEMENT@": ASK_ELEMENT, "@ASK_SECRET@": json.dumps(send_click.SECRET.pattern),
                        "@ASK_ATTEST@": json.dumps(send_click.ATTEST.pattern), "@ASK_RESEND@": json.dumps(send_click.RESEND.pattern)}.items():
        controls = controls.replace(name, value)
    return _script(DRIVE, "Apply drive guard", extra=controls,
                   in_captcha=_IN_CAPTCHA.replace("@TRY@", CAPTCHA_TRY), port=port, late=late, at_open=at_open)


def _js(yes: bool) -> str:
    return "true" if yes else "false"


# Lifted once the page is Lisul's (lift()).
SCRIPT = rehearsal_script()

DRIVE_BLOCKED = "Apply drive guard blocked "  # how the drive guard tells what it blocked, on the page's console
# What the drive guard hears on the page's console: its own blocks, and a rehearsal guard's, which
# stops Claude's click on a button that sends before the drive guard sees it.
HEARD = (DRIVE_BLOCKED, "Apply rehearsal blocked ")


_opening = threading.local()
GUARDED = "_apply_guarded_at_open"  # set on a page (and a CDP page's context) that on_open guarded
# Set on a page whose documents the drive guard's init script has run in before their own code (on_open, guard()),
# and on a context that has that init script.
DRIVE_AT_OPEN = "_apply_drive_at_open"
# Set on a page the rehearsal's guard holds from before its documents' code (on_open in a rehearsal, guard()).
REHEARSAL_AT_OPEN = "_apply_rehearsal_at_open"


@contextmanager
def guarding_on_open():
    """Each page a JobSite opens on this thread, inside this, is guarded before its first load (on_open): a page
    whose own script sends as it loads, or soon after, sends nothing. Without it, guard() came only after that
    load, and Fill again's fresh page was unguarded for it (KAN-682)."""
    _opening.on = True
    try:
        yield
    finally:
        _opening.on = False


def on_open(page: Page) -> None:
    """A JobSite calls this between making a page and its first navigation. Inside guarding_on_open, the guard
    goes on then; guard() later sees it and needs no reload. Outside it (a live run's page), the drive guard's init
    script goes on then, so it runs before the page's code (PR 477's second review)."""
    _drive_at_open(page)
    if not getattr(_opening, "on", False):
        return  # a live run's page: no rehearsal's guard holds it
    setattr(page, REHEARSAL_AT_OPEN, True)
    if _plain(page):
        _plain(page).guard(page, reload=False)
    else:
        if not getattr(page.context, GUARDED, False):
            page.context.route(ROUTED, _refuse)
            page.context.add_init_script(SCRIPT)
            setattr(page.context, GUARDED, True)
            _end_workers(page)
    setattr(page, GUARDED, True)


def guard(page: Page) -> None:
    """Put the guard on an open page, every page its context opens later and
    all their workers. The page is loaded again under it, so the guard runs
    before the page's own code. A page on_open guarded already needs nothing
    more. A plain Worker's page: apply.plain.guards."""
    if getattr(page, GUARDED, False) or (not _plain(page) and getattr(page.context, GUARDED, False)):
        return
    setattr(page, REHEARSAL_AT_OPEN, True)
    _drive_at_open(page)  # loaded again under it too: a DriveGuard never puts its copy in after the page's code
    if _plain(page):
        return _plain(page).guard(page)
    page.context.route(ROUTED, _refuse)
    page.context.add_init_script(SCRIPT)
    _end_workers(page)
    # Its document is enough: a page whose last tracker never loads (Scale AI's, Coinbase's, live) would time out.
    page.reload(wait_until="domcontentloaded")


def _end_workers(page) -> None:
    """As the rehearsal's guard goes on a CDP Worker's context (KAN-791): its shared workers closed and its service
    workers unregistered and stopped. Neither runs the guard script, and Playwright routes no shared worker's request,
    so one made before the guard (or while Lisul had the page) could post the application after it. The guard script
    refuses new ones and ends the dedicated workers itself. A plain Worker's rules block what these would send."""
    session = page.context.new_cdp_session(page)
    try:
        for target in session.send("Target.getTargets")["targetInfos"]:
            if target["type"] == "shared_worker":
                try:
                    session.send("Target.closeTarget", {"targetId": target["targetId"]})
                except Exception:
                    pass  # it closed on its own meanwhile
        heard: list[list[dict]] = []
        session.on("ServiceWorker.workerRegistrationUpdated", lambda event: heard.append(event["registrations"]))
        session.send("ServiceWorker.enable")
        for _ in range(200):  # its first event lists every registration (an empty list too); each send hears events
            if heard:
                break
            session.send("Target.getTargets")
            time.sleep(0.01)
        if not heard:
            raise RuntimeError("the service workers never listed: the guard can't tell none is left")
        for registration in heard[0]:
            if not registration.get("isDeleted"):
                session.send("ServiceWorker.unregister", {"scopeURL": registration["scopeURL"]})
        session.send("ServiceWorker.stopAllWorkers")
        session.send("ServiceWorker.disable")
    finally:
        session.detach()


def _drive_at_open(page) -> None:
    """The drive guard's init script on a page's context, before its first load (on_open, and guard()'s reload), so
    it runs before each document's code (PR 477's second review), in a rehearsal too: a DriveGuard never puts its full
    copy in after a page's code, which could hear its control's name there and lift it in each later document (PR
    477's third review). It starts lifted, as no guard: a DriveGuard arms it, with Lisul's opt-ins, by the control in
    the open documents and an init script for each one after. A plain Worker whose drive guard is armed already keeps
    it: its one registration is every tab's, so on_open's lifted copy would lift another form's (PR 477's third
    review), and a new tab there starts armed."""
    context = page.context
    if not getattr(context, DRIVE_AT_OPEN, False):
        if not (_plain(page) and _plain(page).drive_armed(page)):
            context.add_init_script(drive_script(at_open=True))
        setattr(context, DRIVE_AT_OPEN, True)
    setattr(page, DRIVE_AT_OPEN, True)



def _drive_at_open_context(page) -> None:
    """The drive guard's init script on `page`'s context, once: each document the context loads from now has it."""
    context = page.context
    if not getattr(context, DRIVE_AT_OPEN, False):
        context.add_init_script(drive_script())
        setattr(context, DRIVE_AT_OPEN, True)


# --- the guards' control (KAN-710): their state, set only by Apply

# Sends each [type, detail] event in a frame, from an isolated world, so no page script sees it: on the window, or
# with a mark on the one element that has it (the element plain code presses). A frame inside that element, where its
# press could land, refuses it. Says "heard" when a guard took one, "none" when the frame has no such element.
DISPATCH = r"""(events, mark) => {
  let at = window;
  if (mark) {
    at = document.querySelector('[data-apply-press="' + mark + '"]');
    if (!at) return 'none';
    at.removeAttribute('data-apply-press');
    if (at.querySelector('iframe, frame, object, embed, fencedframe, portal')) return 'frame';
  }
  let heard = false;
  for (const [type, detail] of events) {
    const event = new CustomEvent(type, {detail, cancelable: true});
    at.dispatchEvent(event);
    heard = heard || event.defaultPrevented;
  }
  return heard ? 'heard' : 'unheard';
}"""
WORLD = "apply-guard"  # the CDP isolated world DISPATCH runs in


def _events(cmd: dict, keys=BOTH) -> list[list[str]]:
    return [[control_type(key), json.dumps(cmd)] for key in keys]


def control(page, cmd: dict, keys=BOTH, element=None) -> str:
    """Set the guards' state in every frame of `page` now (`element`: only in the frame that holds it, as the target
    the press must land on). "heard" when a guard took it, "frame" when a frame inside `element` refuses it, else
    "unheard" (no guard: a page going away, or one never guarded)."""
    mark = None
    if element is not None:
        mark = secrets.token_hex(8)
        try:
            element.evaluate("(el, mark) => el.setAttribute('data-apply-press', mark)", mark)
        except Exception:
            return "unheard"
    if _plain(page):
        return _plain(page).control(page, _events(cmd, keys), mark)
    said = []
    for session, frame in _cdp_frames(page):
        said.append(_in_world(session, frame, f"({DISPATCH})({json.dumps(_events(cmd, keys))}, {json.dumps(mark)})"))
    return "frame" if "frame" in said else "heard" if "heard" in said else "unheard"


def _init(page, cmd: dict, keys=BOTH) -> None:
    """The same state at the start of each document the page's context loads from now (before any page code, after
    the guards' own init scripts), so a page loaded from it starts so."""
    events = json.dumps(_events(cmd, keys))
    try:
        page.context.add_init_script(f"for (const [t, d] of {events}) dispatchEvent(new CustomEvent(t, {{detail: d}}));")
    except Exception:
        pass  # a context closing: nothing more loads in it


def _cdp_frames(page) -> list:
    """(CDP session, frame id) of every frame of a CDP Worker's page: its own session's, and each out-of-process
    frame's."""
    sessions = page.__dict__.setdefault("_apply_cdp", {})
    found, seen = [], set()
    try:
        frames = list(page.frames)
    except Exception:
        return []
    for frame in frames:
        if frame not in sessions:
            try:
                sessions[frame] = page.context.new_cdp_session(page if frame == page.main_frame else frame)
            except Exception:
                sessions[frame] = None  # part of its parent's session
        session = sessions[frame]
        if session is None:
            continue
        try:
            tree = session.send("Page.getFrameTree")["frameTree"]
        except Exception:
            continue
        stack = [tree]
        while stack:
            node = stack.pop()
            stack.extend(node.get("childFrames") or [])
            if node["frame"]["id"] not in seen:
                seen.add(node["frame"]["id"])
                found.append((session, node["frame"]["id"]))
    return found


def _in_world(session, frame: str, expression: str) -> str:
    """`expression` in the frame's isolated world (the same world while its document stays), "" if it can't run."""
    worlds = session.__dict__.setdefault("_apply_worlds", {})
    for _ in range(2):
        try:
            if frame not in worlds:
                worlds[frame] = session.send("Page.createIsolatedWorld", {"frameId": frame, "worldName": WORLD})[
                    "executionContextId"]
            answer = session.send("Runtime.evaluate", {"expression": expression, "contextId": worlds[frame],
                                                       "returnByValue": True})
            if "exceptionDetails" not in answer:
                return str(answer.get("result", {}).get("value", ""))
        except Exception:
            pass
        worlds.pop(frame, None)  # its document went: a new one has a world of its own
    return ""


def _tells(page) -> dict:
    """What hears the rehearsal guard's tells on a CDP Worker's page, by name (TELLS): its console lines with this
    run's prefix, which no page script can write."""
    hears = page.__dict__.get("_apply_tells")
    if hears is None:
        hears = page.__dict__["_apply_tells"] = {}

        def heard(message) -> None:
            text = message.text
            if not text.startswith(TELL_PREFIX):
                return
            try:
                name, args = json.loads(text.removeprefix(TELL_PREFIX))
            except ValueError:
                return
            if name in hears and isinstance(args, list):
                hears[name](*args)

        page.on("console", heard)
    return hears


def let_account_click(page, let: bool = True) -> None:
    """Let Apply's own next click on an account form's button through both guards (Workday's "Submit" in its Sign
    in with email view, Sonos's, live), in every frame; `let=False` puts the guards back. It is a sign-in's press
    (`signIn`, KAN-868), so a sign-in step's form that doesn't POST goes on too."""
    control(page, {"account": let, "signIn": let})


@contextmanager
def paused(page):
    """Both guards on, though the page is Lisul's (lifted), while Apply types an emailed code (apply.email_code)."""
    control(page, {"pause": True})
    try:
        yield
    finally:
        control(page, {"pause": False})


def lift(page: Page, pressed: Callable[[str], None] | None = None, again: Callable[[], None] | None = None,
         warning: str = "", wrong: bool = True, bound: bool = False, held: str = "",
         dismiss: Callable[[], None] | None = None) -> None:
    """Hand a guarded page to Lisul once Apply is done with it: no Filler or
    Claude drives it any more, so a Submit on it can only be his, and it goes
    through, on this page and every page he loads from it. `pressed` hears
    the words of each button he clicks that sends, with `account=True` when it is a sign-in, account
    or verification code step's (the script's signInStep: it sends no application); `again`, when he presses
    the note's Fill again. Both are called on the page's own thread, and only for his own press (the guard tells
    Apply; a page script can't). A `warning` goes on the note, red when an answer is `wrong`, amber (WorkIt's warning) when
    it only names fields left blank. `bound`: the page was lifted before
    (a paused rehearsal, resumed), so what hears his presses is there already, and
    its note keeps the Fill again button. A `held` reason (a legal answer the
    Pre-submit review found wrong) keeps his Submit blocked, with a red note
    and a Dismiss button that calls `dismiss`, until renote() says it holds no more."""
    if _plain(page):
        return _plain(page).lift(page, pressed, again, warning, wrong, bound, held, dismiss)
    hears = _tells(page)
    for name, heard in (("__applyLisulPressed", pressed and (lambda words, account=False: pressed(words, account=account))),
                        ("__applyFillAgain", again), ("__applyDismissHold", dismiss)):
        if heard:
            hears[name] = heard
    page.context.unroute(ROUTED, _refuse)
    cmd = {"lift": note(bool(again or bound), warning, wrong, held)}
    _init(page, cmd)
    control(page, cmd)


def note(again: bool, warning: str, wrong: bool, held: str) -> dict:
    """The note on a lifted page: its Fill again button, its warning (red when `wrong`), and what holds Submit."""
    return {"again": again, "warning": warning, "wrong": wrong, "held": held}


def rearm(page: Page) -> None:
    """Put the guard back on a page lift() handed to Lisul, for Resume: Apply
    drives it again. No reload, so what he typed on the page stays; a page
    loaded from it later is guarded too (after lift's script, this one runs)."""
    if _plain(page):
        return _plain(page).rearm(page)
    page.context.route(ROUTED, _refuse)
    _init(page, {"lift": None})
    control(page, {"lift": None})
    _end_workers(page)


def renote(page: Page, warning: str = "", wrong: bool = True, held: str = "") -> None:
    """Say the note of a page already lifted anew: Lisul answered in the window
    what it said was left blank, or dismissed what held its Submit (`held` is
    what holds it still). Its Fill again button stays. A page still guarded
    (one Lisul already applied to, KAN-621) stays guarded."""
    if _plain(page):
        return _plain(page).renote(page, warning, wrong, held)
    cmd = {"renote": note(True, warning, wrong, held)}
    _init(page, cmd, (REHEARSAL,))  # after lift's: a page loaded from it says the same
    control(page, cmd, (REHEARSAL,))


def _plain(page):
    """apply.plain.guards when `page` is a plain Worker's (a PortPage), else None."""
    if getattr(page, "plain", False) is not True:  # a Mock's attribute is no plain page
        return None
    from apply.plain import guards
    return guards


def warn_applied(page: Page, day: str, dismissed: Callable[[], None] | None = None) -> None:
    """Show the red "You already applied on <day>, don't submit" note on a held page, this one and every page
    loaded from it (in its top frame). The guard stays on: Submit is blocked. `dismissed` hears his second press of
    Dismiss (None: the page has it already)."""
    if _plain(page):
        return _plain(page).warn_applied(page, day, dismissed)
    if dismissed:
        _tells(page)["__applyDismissApplied"] = dismissed
    _init(page, {"applied": day}, (REHEARSAL,))
    control(page, {"applied": day}, (REHEARSAL,))


def applied_dismissed(page: Page) -> None:
    """Lisul dismissed the note: no page loaded from now on shows it (lift() then takes the guard off)."""
    if _plain(page):
        return _plain(page).applied_dismissed(page)
    _init(page, {"appliedDismissed": True}, (REHEARSAL,))
    control(page, {"appliedDismissed": True}, (REHEARSAL,))


def _arm_every_page(page) -> None:
    """Arm on_open's drive guard (still lifted, as no guard) in the open documents of every other page of `page`'s
    context: a pop-up the page opened before its DriveGuard (PR 477's third review). A page a DriveGuard or lift()
    has set already keeps what it has: Lisul's held page stays his."""
    try:
        pages = list(page.context.pages)
    except Exception:
        return
    for other in pages:
        if other is not page:
            control(other, {"arm": True}, (DRIVE,))


def _refuse(route: Route) -> None:
    if route.request.method in ("GET", "HEAD", "OPTIONS"):
        return route.fallback()
    route.abort("blockedbyclient")


class DriveGuard:
    """The drive guard on a page Claude fill drives, in a live run as in a
    rehearsal: the guard's script, which also blocks a sign-in other than
    Google's, a payment, withdrawing or deleting the application, account or
    profile and ticking an opt-in, on the open page (in every frame, after its
    own code) and on every page its context opens later (before theirs).
    There's no route: the page is never reloaded under it, so a form a sign-in
    or gate led to stays as it is. It's lifted only for Claude fill's own
    submit click, and put back on before Claude drives again; a rehearsal's
    own guard is never lifted. Ticking an opt-in to texts or marketing goes
    on only where Lisul's sms_opt_in or marketing_opt_in policy says yes.
    On a plain Worker's page it is apply.plain.guards.PlainDriveGuard."""

    def __new__(cls, page: Page, *args, **kwargs):
        plain = _plain(page)
        if plain and cls is DriveGuard:
            return super().__new__(plain.PlainDriveGuard)
        return super().__new__(cls)

    def __init__(self, page: Page, sms_opt_in: bool = False, marketing_opt_in: bool = False):
        self._page = page
        self._blocked: list[str] = []
        self._driving = False
        page.context.on("console", self._heard)
        self._open(page, sms_opt_in, marketing_opt_in)

    def _open(self, page, sms_opt_in: bool, marketing_opt_in: bool) -> None:
        """The drive guard on the page (PR 477's second review). A page on_open or guard() made has it from before its
        code, as every page its context loads from now does: only Lisul's opt-ins are set, by the control. Any other
        page gets the init script from now. In its open document, under the rehearsal's guard, the full copy, as
        before (the rehearsal's guard blocks every send); else the block-only copy (LATE): one put in after the page's
        code, which may have heard its control event's name or replaced a built-in it reads with, takes no lift or
        allowance, so a send there is left to Lisul."""
        opts = {"arm": True, "lift": None, "optSms": sms_opt_in, "optMarketing": marketing_opt_in}
        _drive_at_open_context(page)
        _init(page, opts, (DRIVE,))  # each document from now: armed, on_open's copy too
        if not getattr(page, DRIVE_AT_OPEN, False):
            self._late(sms_opt_in, marketing_opt_in, getattr(page, REHEARSAL_AT_OPEN, False))
        control(page, opts, (DRIVE,))
        _arm_every_page(page)
        self._arm_pop_ups(opts)

    def _late(self, sms_opt_in: bool, marketing_opt_in: bool, held: bool, page=None) -> None:
        """The copy for the open document's frames (of `page`, else the guard's own): under the rehearsal's guard,
        which ran before the page's code and blocks every send itself, the full one, as before; else the block-only
        one (LATE)."""
        self._in_frames(drive_script(sms_opt_in, marketing_opt_in, late=not held), page)

    def _pop_ups(self) -> list:
        """Every open page the guard's page opened, and each one those opened (KAN-796). The control reaches only the
        page it is sent to, so a pop-up open before the guard armed (on_open's copy, lifted until a DriveGuard arms
        it) stayed lifted, and Claude could press its Submit."""
        try:
            pages = list(self._page.context.pages)
        except Exception:
            return []
        mine, found, grew = {id(self._page)}, [], True
        while grew:
            grew = False
            for other in pages:
                if id(other) in mine:
                    continue
                try:
                    opener = other.opener()
                    closed = other.is_closed()
                except Exception:
                    continue  # a page going away
                if opener is not None and id(opener) in mine and not closed:
                    mine.add(id(other))
                    found.append(other)
                    grew = True
        return found

    def _arm_pop_ups(self, cmd: dict) -> None:
        """`cmd` (one that arms) in each pop-up of the page too, or a Handoff: a pop-up whose drive guard won't hear
        it, even with the block-only copy put in, is one Claude could press a Submit in, so Apply doesn't drive
        (KAN-796: it fails closed)."""
        for pop_up in self._pop_ups():
            if control(pop_up, cmd, (DRIVE,)) == "heard":
                continue
            self._late(False, False, False, pop_up)
            if control(pop_up, cmd, (DRIVE,)) != "heard":
                raise Handoff(f"A pop-up of the form ({urlsplit(pop_up.url).hostname or pop_up.url}) runs no guard "
                              "Apply can turn on, so Apply doesn't drive the form. Close the pop-up, or finish the "
                              "form yourself.")

    def _to_pop_ups(self, cmd: dict, keys=(DRIVE,)) -> None:
        """`cmd` in each pop-up of the page, as far as it reaches (one that lifts or rests: nothing to fail closed)."""
        for pop_up in self._pop_ups():
            control(pop_up, cmd, keys)

    def blocked(self) -> list[str]:
        """What it, or a rehearsal's guard on the page, has blocked so far, as
        "the "Submit" click"."""
        try:
            self._page.evaluate("0")  # hears what the page said while the Worker's thread was in `claude -p`
        except Exception:
            pass  # a page that went away has said all it will
        return list(self._blocked)

    def forget(self) -> None:
        """Clear what it has blocked so far, once Claude fill has made sense of it."""
        self._blocked.clear()

    def lift(self, pop_ups: bool = False) -> None:
        """Off on the page: for Claude fill's own submit click there, where its pop-ups stay guarded (KAN-796), or,
        with `pop_ups`, the page and its pop-ups Lisul's (or a Filler's) again."""
        control(self._page, {"lift": {}}, (DRIVE,))
        if pop_ups:
            self._to_pop_ups({"lift": {}})
        self.rest()

    def rest(self) -> None:
        """Claude stopped driving: a captcha's frame takes Lisul's clicks
        again, for the captcha wait. The rest of the guard stays on."""
        self._set_driving(False)

    def let_account_click(self, element=None, sign_in: bool = False) -> bool:
        """Let plain code's next click sign in or make an account: its button,
        and its POST form, go through this guard and a rehearsal's. A button
        that sends the form, a form that has one, and the application request
        are blocked still. Given the `element` it presses, only in that
        element's frame and only for a press on it (KAN-710): a frame inside
        it, or another form a script posts meanwhile, is blocked still. False when
        the element holds a frame, where the press could land: it must not be pressed. `sign_in`: the press is
        a sign-in step's own (apply.account_pages), whose GET form may go on when it is one (KAN-868)."""
        if element is None:
            control(self._page, {"account": True, "signIn": sign_in})
            return True
        return control(self._page, {"account": "element", "signIn": sign_in}, element=element) != "frame"

    def may_press(self, element) -> bool:
        """Whether plain code may press `element`: False when it holds a frame (KAN-710), where the press could land
        on another form (a sandboxed frame runs no guard at all)."""
        return control(self._page, {}, (), element=element) != "frame"

    def let_profile_click(self, let: bool = True) -> None:
        """Let plain code's next click send a profile step's pop-up, one before the application
        (Microsoft's "Create your profile", KAN-647): its button only, never the application request."""
        control(self._page, {"profile": let})

    def let_upload_post(self, let: bool = True) -> None:
        """Let the page's own script post the file plain code just attached (iCIMS's résumé parse, KAN-691):
        a form holding a chosen file, by no button that sends, never to a final URL, until let off again."""
        control(self._page, {"upload": let})

    def let_start_click(self) -> None:
        """The open page is the Posting's own, as Claude fill's first drive begins (KAN-725): its Apply button,
        in a form of a hidden token alone (TAL.net's), may open the application once, until anything is
        answered on it. Gone with the page's document, and at the next arm()."""
        control(self._page, {"start": True})

    def arm(self) -> None:
        """On before Claude drives, on the page and every pop-up of it (KAN-796), with no allowance left."""
        control(self._page, {"arm": True, "lift": None, "account": False, "profile": False, "upload": False, "start": False,
                             "signIn": False}, (DRIVE,))
        control(self._page, {"account": False, "profile": False, "upload": False, "start": False, "signIn": False},
                (REHEARSAL,))
        self._arm_pop_ups({"arm": True, "lift": None, "account": False, "profile": False, "upload": False,
                           "start": False, "signIn": False})
        self._to_pop_ups({"account": False, "profile": False, "upload": False, "start": False, "signIn": False},
                         (REHEARSAL,))
        self._set_driving(True)

    def asking(self, on: bool, may_tick: bool = False) -> None:
        """Ask Claude drives now, or not: the Ask section judges each trusted act on the real element, in each
        document loaded meanwhile too. `may_tick`: his message could name a box, so a tick isn't stopped here;
        the hook and the read-back hold it to that box's own text."""
        cmd = {"asking": on, "askTick": may_tick}
        _init(self._page, cmd, (DRIVE,))
        control(self._page, cmd, (DRIVE,))
        self._to_pop_ups(cmd)

    def _set_driving(self, driving: bool) -> None:
        """Claude drives now, or not: so a captcha's frame refuses every click
        and key, or lets them through. A frame loaded later (a challenge
        opening) starts the same way, by the init script."""
        if driving == self._driving:
            return
        self._driving = driving
        _init(self._page, {"driving": driving}, (DRIVE,))
        control(self._page, {"driving": driving}, (DRIVE,))
        self._to_pop_ups({"driving": driving})

    def _heard(self, message) -> None:
        for said in HEARD:
            if message.text.startswith(said):
                self._blocked.append(message.text.removeprefix(said))
                return

    def _in_frames(self, script: str, page=None) -> None:
        for frame in (page or self._page).frames:
            try:
                frame.evaluate(script)
            except Exception:
                continue  # a frame that went away, or one that refuses scripts
