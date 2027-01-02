import type { Metadata } from "next";

import { publicPageMetadata } from "@/lib/share-card";

import { LegalPage } from "../legal-page";

export const metadata: Metadata = publicPageMetadata({
  title: "Privacy Policy",
  description: "What WorkIt collects, why, who it shares it with, and the choices you have.",
  path: "/privacy",
});

/**
 * The public Privacy Policy. Every statement describes what the code does
 * today; the business decisions in it (operator, age, retention, privacy
 * rights) are the team's, recorded on KAN-462 on 2026-10-31. Change this page
 * together with the behaviour it describes. The desktop app's section (KAN-848)
 * describes the app as it ships, after section 3.4 of
 * docs/desktop_application_auto_apply.md; W10 there lists what the app must
 * do before it ships for this section to be true.
 */
export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy Policy">
      <p>
        WorkIt (<a href="https://workitjobs.ai">workitjobs.ai</a>) helps students find job postings,
        build and tailor resumes, fill job applications and track them. This policy says what
        information WorkIt collects, why, who it shares it with, and the choices you have.
        &ldquo;WorkIt&rdquo;, &ldquo;we&rdquo; and &ldquo;us&rdquo; mean WorkIt, a project run by
        its student founders.
      </p>

      <h2>Information You Give Us</h2>
      <ul>
        <li>
          <strong>Your account.</strong> Your name, email address and password. Supabase Auth, our
          sign-in provider, stores your password. WorkIt&apos;s own database does not.
        </li>
        <li>
          <strong>Google or LinkedIn sign-in.</strong> If you sign in with Google or LinkedIn, the
          provider shares your name, email address and basic profile details with our sign-in
          provider. We use them only to create your account and sign you in. We do not ask for
          access to your email, contacts, files or calendar.
        </li>
        <li>
          <strong>Your profile.</strong> Your phone number, headline, contact email, links
          (LinkedIn, portfolio, GitHub and one other) and an optional profile photo.
        </li>
        <li>
          <strong>Your resumes.</strong> Resume files you upload, the text we read from them, and
          resumes you build in WorkIt. We keep a copy of each resume you send with an application,
          so you can see what an employer received.
        </li>
        <li>
          <strong>Your experiences.</strong> The education, work, projects, bullets and skills you
          add to your experience bank.
        </li>
        <li>
          <strong>Your saved filters.</strong> The name you give each set of Jobs page filters you
          save, and the work styles, experience levels, job types, start dates, pay range, roles and
          locations it holds, and whether you need visa sponsorship.
        </li>
        <li>
          <strong>Your application answers.</strong> Answers to questions that hiring systems ask on
          most applications: work authorization, sponsorship, citizenship and visa status, security
          clearance, your home address (street, city, state, postal code and country), when you can
          start and for which terms, whether you can work on-site or full-time, whether you would
          relocate and where you want to work, the languages you speak, the pay you expect, whether
          you are 18 or older, the roles you are interested in, and screening questions such as
          whether you have relatives at a company or in public office, who referred you, past
          government work, a non-compete agreement and other pending offers. You can also give
          voluntary self-identification answers: gender, Hispanic or Latino, race, veteran status,
          disability, sexual orientation, transgender status, pronouns and the communities you
          belong to. All of these are optional, and you can choose not to answer.
        </li>
        <li>
          <strong>Your Answer bank.</strong> Short answers to questions that forms ask once, such as
          how you heard about a company, which you write or approve, so later forms can be filled
          from them.
        </li>
        <li>
          <strong>Your written answers.</strong> The answers to an application&apos;s written
          questions, such as &ldquo;Why do you want to work here?&rdquo;, with the plan and checks
          kept with each one, and any question about a missing fact that WorkIt asks you and your
          answer to it.
        </li>
        <li>
          <strong>Your writing.</strong> Up to three samples of your own writing, and the style card
          your Claude builds from them through the WorkIt connector, so written answers sound like
          you.
        </li>
        <li>
          <strong>Your documents.</strong> An unofficial transcript, if you upload one.
        </li>
        <li>
          <strong>Your applications.</strong> The job postings you save or apply to, each
          application&apos;s stage and dates, the resume you sent with it, and the interviews,
          assessments, offers and replies you add to it, with any meeting link and note you write.
        </li>
      </ul>

      <h2>Information We Collect Automatically</h2>
      <ul>
        <li>
          <strong>Session cookies.</strong> WorkIt sets cookies that keep you signed in. WorkIt does
          not use advertising or analytics cookies.
        </li>
        <li>
          <strong>AI feature use.</strong> We count how many times you use each AI feature each day,
          to apply daily limits. For each call WorkIt makes to an AI model, we also record the
          feature, the model, whether it answered and how much text it used, under your account, so
          our team can see how much AI each feature uses. This record holds no text you wrote and
          nothing the AI wrote.
        </li>
        <li>
          <strong>Notifications and emails.</strong> The notifications WorkIt shows you, such as new
          job matches. If you turn on New Matches in Settings, we email you your best new matches
          once a day. We keep a record of each notice email we send to an address, and we keep a
          list of addresses that bounced or complained, so we never email them again.
        </li>
        <li>
          <strong>Bot checks.</strong> The sign-up and sign-in forms use Cloudflare Turnstile to
          tell people from bots. Turnstile reads signals from your browser to do this, under
          Cloudflare&apos;s privacy policy.
        </li>
        <li>
          <strong>Server logs.</strong> Our hosting providers, Cloudflare and Supabase, keep
          standard request logs: your IP address, the time, the address requested, the status code
          and basic browser details. These logs are deleted within 30 days.
        </li>
      </ul>

      <h2>Job Postings</h2>
      <p>
        The Jobs page shows job postings that we read from public company job boards on hiring
        systems such as Greenhouse. These postings describe jobs, not you.
      </p>

      <h2>How We Use Your Information</h2>
      <ul>
        <li>To create your account and sign you in.</li>
        <li>To match you with job postings and show how well each one fits.</li>
        <li>To build, tailor and download your resumes.</li>
        <li>To fill job applications when you ask, and to track your applications.</li>
        <li>To run Scout, the job assistant, and the other AI features you use.</li>
        <li>To email you new job matches, if you turn them on.</li>
        <li>To keep WorkIt working, secure and within its daily limits.</li>
      </ul>
      <p>We do not sell your information. We do not use it for advertising.</p>

      <h2>AI Features</h2>
      <p>
        Resume import, resume tailoring, the resume editor&apos;s assistant, adding experiences with
        AI, and Scout send text to AI model providers. This text comes from your experiences,
        resumes and the job postings you look at. Before any text leaves WorkIt, we remove your
        name, email address, phone number and links, and any other email address, web address or
        phone number in it. On the website and in the Chrome extension, your application answers,
        including self-identification answers, are not sent to AI model providers. WorkIt Auto
        Apply, our desktop app, sends some of them, as its own section below says.
      </p>
      <p>
        The AI model providers WorkIt uses are Google (Gemini) and Groq. Some of these
        providers&apos; free plans let them use the text they receive to improve their services.
        Because we remove your identity details first, that text does not include your name or
        contact details.
      </p>
      <p>
        Job matching turns your experiences and skills into numbers that can be compared with job
        postings (embeddings). It does this with an AI model that runs on a computer the WorkIt team
        operates, so that text is not sent to an AI model provider.
      </p>
      <p>
        AI output can be wrong. WorkIt checks that tailored resume text and written answers do not
        add facts you did not give, but you should still review what the AI wrote.
      </p>

      <h2>The WorkIt Chrome Extension</h2>
      <p>
        The WorkIt Chrome extension fills job applications on hiring systems with your WorkIt
        information. It fills an application only when you click to start it, either in the
        extension or with Auto Apply. It never submits an application. You review what it filled and
        click Submit yourself. It calls no AI model.
      </p>
      <ul>
        <li>
          <strong>What it reads.</strong> WorkIt&apos;s sign-in cookie, so that it can get your
          information from WorkIt as you; it reads no other cookie. On the job sites it works on,
          and on any other site you allow it, it reads the application form, so it can fill it. To
          notice that you submitted an application, it watches for the job site&apos;s own submit
          request and reads only that request&apos;s address and whether it succeeded, never what
          was sent. It also reads a job&apos;s questions from the hiring system&apos;s public job
          pages.
        </li>
        <li>
          <strong>What it keeps in your browser.</strong> A copy of what it fills from: your
          profile, experiences, preferences, application answers (self-identification answers
          included), resume files and transcript. It deletes that copy within seconds of you signing
          out of WorkIt, or when another account signs in. It also keeps, and does not delete when
          you sign out: your Workday login for each company, with its password, if you let the
          extension make or use Workday accounts; the sites you allowed it on; its settings; the
          state of your current batch of applications; the job systems you asked us to support; and
          which tips it has shown you. Your Workday passwords stay in your browser and are never
          sent to WorkIt. Removing the extension deletes everything it keeps.
        </li>
        <li>
          <strong>What it sends to WorkIt.</strong> The written questions of each application it
          fills, so your Claude can answer them, and any answer you write or edit there; answers you
          give on a form that WorkIt can reuse, for your Answer bank; self-identification answers
          you choose to save; each application&apos;s progress, whether you submitted it, and which
          resume you sent; a resume you upload from the extension; the job postings you save, track
          or mark applied from a job site; and the web address of the posting you are on, to get
          that hiring system&apos;s filling rules. If you ask us to support a job system, it sends
          only that site&apos;s address, with no account.
        </li>
        <li>
          <strong>Fill numbers.</strong> After each fill, the extension sends counts: the job
          system, the extension&apos;s version, how many fields it filled, guessed, skipped or left
          for you, which errors happened and how long it took. They hold no answers, no values and
          no web address, and are stored without your account. They are on unless you turn off
          &ldquo;Send fill numbers&rdquo; in the extension&apos;s settings.
        </li>
        <li>
          <strong>Problem reports.</strong> Only when you press Send on a report, the extension
          sends it with your account: the job system and the posting&apos;s web address, each
          field&apos;s name, label, type and choices, what the extension did with it, the errors,
          your note, and, unless you untick &ldquo;Include the page&apos;s layout&rdquo;, the
          form&apos;s page layout (its HTML). Before it sends, it removes what you typed into the
          form and replaces the words it recognizes from your profile and answers, and any email
          address, phone number or file name, with placeholders. This removal is automatic and may
          miss something, so leave out anything private from your note. We keep each report for 1
          year.
        </li>
        <li>
          <strong>Limited Use.</strong> WorkIt&apos;s use of information received from the WorkIt
          Chrome extension adheres to the{" "}
          <a href="https://developer.chrome.com/docs/webstore/program-policies/limited-use">
            Chrome Web Store User Data Policy
          </a>
          , including the Limited Use requirements. We use it only to fill and track your job
          applications and to fix the extension. We do not sell it, use it for advertising or for
          creditworthiness, or let people read it except with your consent, for security, or to
          comply with the law.
        </li>
      </ul>

      <h2>The WorkIt Connector for Claude</h2>
      <p>
        You can add WorkIt to your own Claude account as a connector, so that your Claude writes the
        answers to your applications&apos; written questions. Claude can connect only after you sign
        in to WorkIt and click Allow. WorkIt then gives Claude a token that reaches the connector
        and nothing else. We keep only a scrambled copy (a hash) of each token. A token lasts 1
        hour, and Claude renews it while you use the connector; one unused for 90 days stops
        working.
      </p>
      <ul>
        <li>
          <strong>What Claude can read:</strong> one application at a time: its company, job title,
          job posting and the written questions it still has unanswered, WorkIt&apos;s research
          notes on that company, your experience bank and skills, your writing samples and style
          card, and, so that your answers don&apos;t all tell the same story, the names of the
          stories your recent answers at other companies led with. Once an application&apos;s
          questions are all answered, Claude can read those answers again to check them before you
          submit. Claude never gets your contact details, your application answers (including
          self-identification answers), your resume files or anything else from your other
          applications.
        </li>
        <li>
          <strong>What Claude can save:</strong> answers to that application&apos;s written
          questions, with the plan behind each one; a question for you when an answer needs a fact
          you haven&apos;t given; a review of an application&apos;s answers; your style card; and
          research notes on a company, with the web pages they come from. WorkIt keeps each answer
          with the application, and the extension fills it into the application&apos;s open tab. You
          review it and submit the application yourself. Company research notes describe the
          company, not you, and WorkIt shares them with every student who applies there. To check a
          note, WorkIt reads the web page Claude names for it.
        </li>
        <li>
          <strong>What WorkIt does not collect:</strong> your Claude conversations, your Claude
          memory, chat history or files. WorkIt calls no AI model for the connector; Claude writes
          with your own Claude plan, under Anthropic&apos;s terms and privacy policy.
        </li>
        <li>
          <strong>Stopping it:</strong> in WorkIt, Settings &gt; Integrations &gt; Claude &gt;
          Disconnect deletes every token Claude holds, so it stops at once; you can also remove
          WorkIt in Claude&apos;s connector settings. Deleting your WorkIt account deletes its
          connector tokens and saved answers.
        </li>
      </ul>

      <h2>The WorkIt App</h2>
      <p>
        The WorkIt app, our desktop app for Mac and Windows (named WorkIt Auto Apply until December
        2026), fills job applications with your WorkIt information, in Chrome windows of its own.
        You sign in to it with your WorkIt account.
      </p>
      <ul>
        <li>
          <strong>What stays on your computer.</strong> The profiles of its Chrome windows with
          their sign-ins to job sites. Your WorkIt sign-in, and the job-site accounts it makes for
          you with their passwords, are kept in one encrypted file on your computer, whose key is in
          the macOS Keychain or in Windows Credential Manager; WorkIt never receives your job-site
          passwords. While a form is open, the app also keeps its record (the answers and a
          screenshot), its step-by-step log and the files it gives the form; they are deleted once
          WorkIt has what you sent, or once you let the form go. If WorkIt can&apos;t be reached
          when you submit, the app keeps that application&apos;s questions and answers until it
          sends them.
        </li>
        <li>
          <strong>WorkIt&apos;s own pages in the app.</strong> On a Mac, the app shows WorkIt&apos;s
          website (Jobs, the Application Tracker, Application Info, Experiences and Documents) in
          its window, signed in as you. Those pages send WorkIt what they send in a browser. The app
          keeps their sign-in in memory only, while it runs.
        </li>
        <li>
          <strong>What the app sends to WorkIt.</strong> What each of its AI calls needs, with your
          private details hidden (next item); your applications&apos; stages; the answers you
          approve or edit, and the short answers its AI drafts for your Answer bank, marked for your
          review; the answers you give to the questions it asks you, kept with your WorkIt profile
          (you see, change or remove them in the app&apos;s Answers tab and in Application Info),
          except an answer for one application&apos;s essay, which goes only into the AI calls that
          write that application&apos;s essays and is not kept; each application you submit, with
          its questions and the answers the form sent (never a password or an SSN, but any
          self-identification answers it asked, such as gender or disability, are among them), which
          WorkIt shows on that application&apos;s page; your Auto Apply queue, as the Chrome
          extension does; the searches and filters you use in Find jobs; whether to write optional
          cover letters, when you change it in the app&apos;s Settings; and, only when you send a
          report from the app&apos;s &ldquo;Report a problem&rdquo; form, what you write there and,
          if you choose to include them, one application&apos;s record and its step-by-step log,
          with your personal details hidden in the log. If you allow it, we may email you about your
          report. We use a report only to fix the problem it shows, and we delete it once that
          problem is fixed. The app sends no analytics and no automatic crash reports.
        </li>
        <li>
          <strong>Your Answer bank.</strong> Your answers to short questions that forms ask once,
          such as how you heard about a company: the ones you write, edit or delete in the
          app&apos;s Answers tab, and the ones the app&apos;s AI drafts, which are marked for your
          review. WorkIt keeps them on your account, so the app and the Chrome extension fill later
          forms from them. It never keeps an essay, a follow-up question or an answer about one
          company there. The app reads the bank from WorkIt each time it starts and holds it only
          while it runs.
        </li>
        <li>
          <strong>What its AI calls send.</strong> The app writes and checks answers with AI through
          WorkIt. WorkIt builds each prompt from what the app sends and sends it to Groq or Google
          (Gemini) with WorkIt&apos;s own key, so the provider does not get your WorkIt account. The
          app sends what the answers need, such as the job posting, the form&apos;s questions, your
          answers on it (self-identification answers included), your experiences, your writing
          samples and your style card. When the app can&apos;t match one of your answers to a
          field&apos;s choices, it sends that question, your answer and the choices, and AI picks
          the one that fits; when two buttons could go on to a form&apos;s next page, it sends their
          names, and AI says which one. It replaces private details, such as your name, contact
          details and street address, with placeholders, and puts the real values back into the
          answer on your computer. Before a prompt goes on, WorkIt&apos;s server also hides contact
          details it finds in it. The app cannot find other people&apos;s names inside your stories,
          so leave out anything private about other people.
        </li>
        <li>
          <strong>What the AI providers can do with it.</strong> Google&apos;s free tier lets Google
          use the prompts and answers it receives to improve its products, and lets people at Google
          read them for that. Groq does not keep them by default, but it can log them for up to 30
          days to fix errors or look into abuse. WorkIt keeps no prompt or answer from the app: our
          logs name only your account, the kind of call, the model size and the tokens used, and we
          count your tokens each day for the app&apos;s daily limit.
        </li>
        <li>
          <strong>Job sites.</strong> The app types your answers into each job site&apos;s form in
          its own Chrome window, as you would, and can sign in to job sites or create accounts on
          them for you. A job site and its employer get what you submit, and they handle it under
          their own privacy policies.
        </li>
        <li>
          <strong>Company logos.</strong> To show each company&apos;s logo, the app asks Brandfetch
          for it by the company&apos;s website, as WorkIt&apos;s website does, so Brandfetch learns
          which companies&apos; logos were asked for. Where Brandfetch has none, the logo comes from
          the company&apos;s job board, or from Google&apos;s website icons, the same way.
        </li>
        <li>
          <strong>The Worker extension.</strong> WorkIt Auto Apply Worker, the app&apos;s Chrome
          extension, works only in the app&apos;s own Chrome windows, never in your own Chrome
          profiles. It sends what it reads from a page only to the app on your computer, never to
          WorkIt or to anyone else. WorkIt&apos;s use of what it reads follows the Chrome Web Store
          User Data Policy, including its Limited Use requirements.
        </li>
        <li>
          <strong>Google Chrome and updates.</strong> The app&apos;s windows are Google Chrome, and
          Google&apos;s privacy policy covers what Chrome itself sends to Google. The app checks for
          updates and downloads them from our servers on Cloudflare, which keep standard request
          logs, as our other servers do.
        </li>
        <li>
          <strong>Stopping it.</strong> &ldquo;Remove all my data&rdquo; in the app&apos;s settings
          deletes everything the app keeps on your computer, its key in the Keychain or Credential
          Manager included. On Windows, uninstalling the app keeps your saved job-site passwords
          unless you choose to delete them. What the app sent to WorkIt is part of your WorkIt
          account, which you can delete as below.
        </li>
      </ul>

      <h2>Who We Share Information With</h2>
      <ul>
        <li>
          <strong>Service providers that run WorkIt:</strong> Supabase (sign-in, database and file
          storage), Cloudflare and Vercel (hosting; Cloudflare also serves the desktop app&apos;s
          downloads and updates, and runs Turnstile), Amazon Web Services (a server that sends job
          match emails through Amazon SES), GitHub (automated jobs that read our database, such as
          the daily job that deletes old records), and the AI model providers above.
        </li>
        <li>
          <strong>Company logos.</strong> To show a company&apos;s logo, your browser asks
          Brandfetch for it by the company&apos;s website, so Brandfetch learns which
          companies&apos; logos were asked for.
        </li>
        <li>
          <strong>Your own Claude.</strong> If you add the WorkIt connector, Claude gets what the
          connector section above says, under Anthropic&apos;s terms and privacy policy.
        </li>
        <li>
          <strong>Employers, only when you apply.</strong> When you fill an application on a hiring
          system and submit it, the employer and its hiring system get what you submit. WorkIt does
          not send it for you.
        </li>
        <li>
          <strong>When the law requires it.</strong> We answer a request for your information only
          when it comes with valid legal process, such as a subpoena, court order or search warrant.
          We tell you about the request before we share anything, unless the law does not let us.
        </li>
      </ul>

      <h2>How Long We Keep Information</h2>
      <p>
        We keep your information while your account exists. When you close your account, we delete
        your information within 30 days, and delete it from our backups within a further 30 days.
        Some records are deleted sooner, by a job that runs every day:
      </p>
      <ul>
        <li>Request logs: within 30 days.</li>
        <li>
          The daily counts that enforce limits (AI feature use, and what the extension writes each
          day): after 30 days.
        </li>
        <li>
          The record of AI calls, the record of how each resume upload was read (which reader, the
          time and counts, no resume text), the extension&apos;s fill counts and the log of its
          requests for form-filling rules: after 90 days.
        </li>
        <li>Notifications you have read: after 90 days. Unread ones stay until you read them.</li>
        <li>
          The daily counts of the desktop app&apos;s AI use: after 90 days. For the accounts of
          WorkIt&apos;s own developers, we keep these counts for as long as the account exists, to
          see how much our testing uses.
        </li>
        <li>Problem reports sent from the Chrome extension: after 1 year.</li>
        <li>
          Answers to the survey shown when you remove the extension, which name no account: after 1
          year.
        </li>
        <li>
          The record of each notice email sent to an address: after 1 year. An address that bounced
          or complained stays on our do-not-email list, so we never email it again.
        </li>
        <li>A report you send from the desktop app: once we fix the problem it shows.</li>
      </ul>

      <h2>Your Choices</h2>
      <ul>
        <li>
          You can change or delete your profile, profile photo, resumes, experiences, saved filters,
          application answers and tracked applications in WorkIt at any time.
        </li>
        <li>You can turn off New Matches emails in Settings &gt; Notifications.</li>
        <li>
          You can delete your student account in Settings. Deleting it deletes its profile, its
          files and everything linked to it, for good. For other privacy requests, email{" "}
          <a href="mailto:team@workitjobs.ai">team@workitjobs.ai</a>.
        </li>
      </ul>

      <h2>Your Privacy Rights</h2>
      <p>
        Wherever you live, you can ask to see, correct, export or delete your information. Email{" "}
        <a href="mailto:team@workitjobs.ai">team@workitjobs.ai</a>, and we answer within 30 days.
      </p>

      <h2>Security</h2>
      <p>
        Every request for your information goes through WorkIt&apos;s server, which checks that you
        are signed in and that the information is yours. No system is perfectly secure, and we
        cannot promise that your information will never be accessed without permission.
      </p>

      <h2>Children</h2>
      <p>
        WorkIt is for students looking for jobs and internships. You must be at least 16 years old
        to use it. If we learn that a user is under 16, we delete the account.
      </p>

      <h2>Where Your Information Is Stored</h2>
      <p>
        WorkIt stores your information in the United States. Our database, sign-in and file storage
        run on Supabase in Amazon Web Services&apos; us-east-1 region (Northern Virginia). Our API
        runs on Cloudflare in eastern North America, and requests to WorkIt pass through
        Cloudflare&apos;s worldwide network on the way. The AI model providers above may process the
        text we send them in other countries. The WorkIt app keeps its own data on your computer.
      </p>

      <h2>Changes to This Policy</h2>
      <p>
        When we change this policy, we update the date at the top of this page. Before an important
        change takes effect, we tell you by email and with a notice in WorkIt, at least 14 days
        ahead.
      </p>

      <h2>Contact</h2>
      <p>
        Questions about this policy: <a href="mailto:team@workitjobs.ai">team@workitjobs.ai</a>
      </p>
    </LegalPage>
  );
}
